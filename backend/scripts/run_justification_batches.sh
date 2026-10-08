#!/usr/bin/env bash
# Generate every pending profile in batches until the provider credit runs out.
#
# Each batch runs the axis generator (first pass plus one fill pass), restores the
# permitted sources, generates the documented contexts, applies them to the
# catalogue and imports the fixtures. The plan lives in
# content/editorial/batches/plan-remaining.json and the entities already
# documented are tracked in content/editorial/batches/done-entities.json, so the
# run is resumable: relaunch after recharging credit and it continues where it
# stopped, skipping everything already cached at no cost.
#
# OpenRouter (default):
#   bash backend/scripts/run_justification_batches.sh
# DeepSeek (needs DEEPSEEK_API_KEY in the environment):
#   PROVIDER=deepseek MODEL=deepseek-flash bash backend/scripts/run_justification_batches.sh
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PLAN="${PLAN:-content/editorial/batches/plan-remaining.json}"
DONE="${DONE:-content/editorial/batches/done-entities.json}"
MANIFEST="${MANIFEST:-/tmp/manifest_current.json}"
LOG="${LOG:-logs/justification-batches.log}"
MIN_CREDIT="${MIN_CREDIT:-0.6}"
PROVIDER="${PROVIDER:-openrouter}"
if [ "$PROVIDER" = "deepseek" ]; then
  MODEL="${MODEL:-deepseek-flash}"
else
  MODEL="${MODEL:-openai/gpt-oss-20b}"
fi

mkdir -p "$(dirname "$LOG")"
log() { echo "[batches] $* $(date -Is)" >>"$LOG"; }

openrouter_credit() {
  python3 - <<'PY'
import json, urllib.request
from pathlib import Path
key = ""
for line in Path(".env").read_text(encoding="utf-8").splitlines():
    if line.startswith("OPENROUTER_API_KEY="):
        key = line.split("=", 1)[1].strip()
request = urllib.request.Request(
    "https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {key}"}
)
data = json.load(urllib.request.urlopen(request, timeout=30))["data"]
print(f"{data['total_credits'] - data['total_usage']:.3f}")
PY
}

deepseek_credit() {
  python3 - <<'PY'
import json, os, urllib.request
key = os.environ.get("DEEPSEEK_API_KEY", "")
if not key:
    raise SystemExit("DEEPSEEK_API_KEY is missing from the environment")
request = urllib.request.Request(
    "https://api.deepseek.com/user/balance", headers={"Authorization": f"Bearer {key}"}
)
data = json.load(urllib.request.urlopen(request, timeout=30))
print(f"{float(data['balance_infos'][0]['total_balance']):.3f}")
PY
}

remaining_credit() {
  if [ "$PROVIDER" = "deepseek" ]; then
    deepseek_credit
  else
    openrouter_credit
  fi
}

export PLAN DONE MANIFEST
export PROVIDER MODEL
log "inicio plan=$PLAN proveedor=$PROVIDER modelo=$MODEL"
total=$(python3 -c "import json;print(len(json.load(open('$PLAN'))['batches']))")
for index in $(seq 1 "$total"); do
  credit=$(remaining_credit)
  log "lote $index/$total credito=$credit"
  if python3 -c "import sys; sys.exit(0 if float('$credit') < float('$MIN_CREDIT') else 1)"; then
    log "saldo insuficiente, paro"
    break
  fi
  python3 - "$index" <<'PY' >>"$LOG" 2>&1
import json, os, sys
from pathlib import Path
index = int(sys.argv[1])
plan = json.loads(Path(os.environ["PLAN"]).read_text(encoding="utf-8"))
done_path = Path(os.environ["DONE"])
done = json.loads(done_path.read_text(encoding="utf-8")) if done_path.exists() else []
covered = [name for batch in plan["batches"][:index] for name in batch["entities"]]
names = list(dict.fromkeys([*done, *covered]))
Path(os.environ["MANIFEST"]).write_text(
    json.dumps({"name": plan["name"], "entities": names}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
done_path.write_text(json.dumps(names, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
batch = plan["batches"][index - 1]
print(
    f"[batches] manifiesto {len(names)} entidades "
    f"({len(batch['entities'])} nuevas, bloque {batch['block']}): "
    + ", ".join(batch["entities"][:3])
    + "..."
)
PY
  log "ejes"
  python3 -u backend/scripts/generate_position_justifications.py --provider "$PROVIDER" --model "$MODEL" \
    --paragraphs 1 --length short --no-vector --chunk-size 20 --concurrency 24 \
    --manifest "$MANIFEST" --output content/fixtures/14_position_justifications.json \
    --report docs/justification-model-comparison.md >>"$LOG" 2>&1
  python3 -u backend/scripts/generate_position_justifications.py --provider "$PROVIDER" --model "$MODEL" \
    --paragraphs 1 --length short --no-vector --chunk-size 20 --concurrency 16 \
    --manifest "$MANIFEST" --output content/fixtures/14_position_justifications.json \
    --report docs/justification-model-comparison.md >>"$LOG" 2>&1
  log "fuentes"
  python3 -u backend/scripts/repair_position_justifications.py --fix-sources >>"$LOG" 2>&1
  log "contextos"
  python3 -u backend/scripts/generate_context_assessments.py --manifest "$MANIFEST" \
    --concurrency 6 --provider "$PROVIDER" --model "$MODEL" \
    --output "/tmp/contexts-batch-$index.json" >>"$LOG" 2>&1
  python3 -u backend/scripts/generate_context_assessments.py \
    --output "/tmp/contexts-batch-$index.json" --apply >>"$LOG" 2>&1
  log "import"
  docker exec ideological_atlas_backend uv run python -m app.cli import-content \
    --fixtures /content/fixtures --media /content/fixtures/flags --publish >>"$LOG" 2>&1
  log "fin lote $index"
done
log "terminado"
