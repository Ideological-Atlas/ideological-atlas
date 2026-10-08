#!/usr/bin/env bash
# Generate the pending figure silhouettes with the built-in image tool.
#
# The queued work lives in content/editorial/figure-generation-queue.json. Each entry is
# handled by one non-interactive Codex run that looks at the credited reference photo,
# asks the built-in image tool for a flat black bust and copies the result to
# /tmp/atlas-faces/<uuid>.png. Afterwards run:
#
#   python backend/scripts/normalize_generated_silhouette.py /tmp/atlas-faces/*.png
#   python backend/scripts/register_generated_silhouettes.py results.json
#   python backend/scripts/build_transparent_silhouettes.py
#   uv run --directory backend python scripts/apply_silhouette_review.py
#
# Usage: backend/scripts/run_figure_generation.sh [concurrency]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
QUEUE="$ROOT/content/editorial/figure-generation-queue.json"
WORK="${FACE_WORK_DIR:-/tmp/atlas-faces/work}"
OUT="${FACE_OUT_DIR:-/tmp/atlas-faces}"
STYLE="${FACE_STYLE_REFERENCE:-generated_images/01a0a06f-5444-7da3-8bcd-9d6df18c4613/exec-7dd61be6-744f-4a69-a138-9b32f2f07bfe.png}"
CONCURRENCY="${1:-4}"

mkdir -p "$WORK" "$OUT"

python3 - "$QUEUE" "$WORK" "$ROOT" "$OUT" "$STYLE" <<'PY'
import json
import sys
from pathlib import Path

queue_path, work_dir, root, out_dir, style = sys.argv[1:6]
rows = json.loads(Path(queue_path).read_text(encoding="utf-8"))
template = """Genera UNA silueta editorial para un atlas politico educativo.

Figura: {name}
UUID: {uuid}
Foto de referencia (identidad exacta): {root}/{reference}
Referencia de estilo aprobada: {style}

Pasos:
1. Abre la foto con `view_image` y anota 3-5 rasgos identificativos reales.
2. Llama UNA vez a la herramienta integrada de generacion de imagenes (image_gen) con este prompt,
   sustituyendo {{name}} y {{traits}}, y pasando en referenced_image_paths la foto y la referencia de estilo:

   "Use case: scientific-educational. Asset type: neutral political encyclopedia atlas avatar. Image 1 is
   the exact identity reference photograph of {{name}}; an approved atlas silhouette is style reference only,
   not identity. Create ONE square black silhouette bust. Preserve the actual identity: {{traits}}. The ENTIRE
   head, face and skin must be one continuous SOLID BLACK mass; never draw the face, cheeks, forehead or nose
   in white. Allow only 3-5 small white negative-space cuts for brows, nose, mouth and collar. Pure black
   #000000 on pure white #ffffff, centered square canvas, full head and shoulders, 10% white safety padding,
   flat bottom. Crisp flat paper-cut editorial style, legible at 64 pixels. No stencil, no engraving, no white
   facial or beard patches, no grey, shading, gradients, texture, photo detail, text, badges, logos, medals,
   insignia, slogans or invented features. Remove background clutter and hands. Neutral documentary
   identification only; likeness and actual proportions are more important than forcing a profile."

3. Copia el PNG a {out}/{uuid}.png y comprueba que existe.
4. Responde en una linea: OK {uuid} <rasgos> <intentos> o FAIL {uuid} <motivo>.

No crees subagentes ni lances otros procesos codex.
"""
for row in rows:
    if row.get("status") not in (None, "pending"):
        continue
    (Path(work_dir) / f"{row['uuid']}.prompt").write_text(
        template.format(
            name=row["name"], uuid=row["uuid"], reference=row["reference"],
            root=root, style=style, out=out_dir,
        ),
        encoding="utf-8",
    )
    print(row["uuid"])
PY

while read -r uuid; do
  [ -z "$uuid" ] && continue
  while [ "$(pgrep -fc 'codex[ ]exec')" -ge "$CONCURRENCY" ]; do sleep 15; done
  setsid bash -c "codex exec --skip-git-repo-check -C '$ROOT' \"\$(cat '$WORK/$uuid.prompt')\" > '$WORK/$uuid.log' 2>&1" \
    < /dev/null > /dev/null 2>&1 &
  sleep 5
done < <(python3 -c "
import json,sys
for row in json.load(open('$QUEUE')):
    print(row['uuid'])
")
echo "figure generation queue finished"
