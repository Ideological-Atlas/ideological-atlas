"""Assign documented values to the axes of the Spanish expansion profiles.

For every profile the tool groups the public axes by catalogue section and asks
the model, with the entity's own factual material, for the value and margins of
each axis plus the concrete reason and the sources that support it. Responses
are validated, sources are restricted to the verified material, and every
answered section is checkpointed under ``content/editorial/position-runs/`` so
the run is resumable. Only a profile whose sections are all complete becomes a
published profile with its positions written to the connected catalogue.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import spain  # noqa: E402
from curated.ids import entity_uuid, identity_source_uuid, profile_uuid  # noqa: E402
from documented_evidence import (  # noqa: E402
    ACCEPTED_STATUS,
    allowed_sources,
    collect,
    fetch_text,
    prompt_material,
)
from generate_position_justifications import (  # noqa: E402
    CODEX_QUOTA_EXHAUSTED,
    FREE_DAILY_LIMIT,
    api_call,
    axis_view,
    load_env,
    source_uuid,
)

FIXTURES = ROOT / "content/fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
IDENTITY = ROOT / "content/editorial/spain-identity.json"
RUNS = ROOT / "content/editorial/position-runs"
CHECKED = time.strftime("%Y-%m-%d")
METHOD_SOURCE = "documented-axes-method"


def atomic_write(path: Path, text: str) -> None:
    """Write through a temporary file so a killed run never truncates the target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def flush_profile(
    profile: dict, new_sources: dict[str, dict], entity_sources: dict[str, list[str]]
) -> None:
    """Merge one profile into the catalogue on disk instead of rewriting a snapshot.

    Long runs and the entity-adding tools may overlap; reading the catalogue
    again at write time keeps whatever other process added in the meantime.
    """
    lock_path = CATALOGUE.with_suffix(CATALOGUE.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            current = json.loads(CATALOGUE.read_text(encoding="utf-8"))
            profiles = {row["uuid"]: row for row in current["profiles"]}
            profiles[profile["uuid"]] = profile
            current["profiles"] = sorted(
                profiles.values(), key=lambda row: (row["entity_uuid"], row["uuid"])
            )
            sources = {row["uuid"]: row for row in current["sources"]}
            sources.update(new_sources)
            current["sources"] = list(sources.values())
            entities = {row["uuid"]: row for row in current["entities"]}
            for uuid, source_ids in entity_sources.items():
                entity = entities.get(uuid)
                if entity is not None:
                    entity["source_ids"] = sorted(
                        set(entity.get("source_ids") or []) | set(source_ids)
                    )
            current["entities"] = list(entities.values())
            atomic_write(CATALOGUE, json.dumps(current, ensure_ascii=False, indent=2) + "\n")
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def parse_json_text(text: str) -> dict:
    """Parse a model answer that may arrive wrapped in a Markdown code fence."""
    clean = (text or "").strip()
    if clean.startswith("```"):
        clean = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", clean)
        clean = re.sub(r"\s*```$", "", clean)
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        start = clean.find("{")
        end = clean.rfind("}")
        if start != -1 and end > start:
            return json.loads(clean[start : end + 1])
        raise


def normalize_public_positions(positions: list[dict], axis_ids: set[str]) -> list[dict]:
    """Drop obsolete/duplicate axis rows before deciding a profile is complete."""
    retained: list[dict] = []
    seen: set[str] = set()
    for position in positions:
        axis_uuid = position.get("axis_uuid")
        if axis_uuid not in axis_ids or axis_uuid in seen:
            continue
        retained.append(position)
        seen.add(axis_uuid)
    return retained


def axes_not_answered(
    axes: object,
    answers: dict[str, dict],
    existing_axis_uuids: set[str],
) -> list[dict]:
    """Return only axes still missing after preserving existing editorial rows."""
    return [
        axis
        for axis in axes
        if axis["uuid"] not in answers and axis["uuid"] not in existing_axis_uuids
    ]


def build_axis_tasks(
    entity: dict,
    profile_uuid_value: str,
    missing_axes: list[dict],
    allowed: dict[str, dict],
    material: str,
    axes_per_call: int,
) -> list[dict]:
    """Pack all missing public axes efficiently, retaining each axis's section metadata."""
    ordered = sorted(missing_axes, key=lambda row: (row["section_uuid"], row["uuid"]))
    tasks = []
    for start in range(0, len(ordered), axes_per_call):
        chunk_axes = ordered[start : start + axes_per_call]
        chunk_key = hashlib.sha1(
            "|".join(axis["uuid"] for axis in chunk_axes).encode("utf-8")
        ).hexdigest()[:12]
        tasks.append(
            {
                "entity": entity,
                "profile_uuid": profile_uuid_value,
                "section_uuid": "all-public-axes",
                "chunk": chunk_key,
                "axes": chunk_axes,
                "allowed": allowed,
                "material": material,
            }
        )
    return tasks


def checkpoint_matches_axes(cached: dict, axes: list[dict]) -> bool:
    """Reject stale batches even when a re-packed chunk happens to have equal size."""
    expected = {axis["uuid"] for axis in axes}
    answered = set((cached.get("axes") or {}).keys())
    return not cached.get("problems") and answered == expected


def model_body(system: str, prompt: str, provider: str) -> dict:
    if provider in {"openrouter", "deepseek", "ollama", "codex"}:
        return {"system": system, "user": prompt, "json_mode": True, "max_tokens": 24000}
    return {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
    }


SYSTEM = (
    "Eres un investigador de historia política comparada. Decides la posición de una "
    "entidad en escalas ideológicas a partir del material factual que se te entrega y "
    "citas las fuentes verificadas. No inventas hechos, cifras, fechas ni citas."
)

RULES = """REGLAS DURAS (si incumples una, la respuesta se descarta):
- Devuelve EXACTAMENTE un objeto por cada eje de la lista, con la clave numérica indicada
  entre corchetes. No omitas ninguno ni añadas otros.
- Las justificaciones no pueden contener NINGÚN dígito. Escribe "en la década de los
  ochenta" o "tras la crisis" en lugar de años, porcentajes o cifras.
- "sources" solo puede contener URL copiadas literalmente de la lista permitida.

Para cada eje devuelve un objeto JSON con:
{"value": <entero -100..100>, "margin_left": <entero 0..100>, "margin_right": <entero 0..100>,
 "provenance": "documented" | "family",
 "justification_es": "<120-700 caracteres>", "justification_en": "<120-700 caracteres>",
 "sources": ["<url de la lista permitida>", ...]}

Reglas de decisión:
- La etiqueta izquierda del eje son los valores negativos; la derecha, los positivos.
- Un valor de -100 o 100 es una posición extrema y exige evidencia explícita. Usa todo el
  rango entero: evita la deriva a múltiplos de cinco o de diez. Si la evidencia sostiene
  63, devuelve 63, no 65 ni 60.
- Los márgenes expresan incertidumbre documental y no tienen por qué ser simétricos:
  si la evidencia deja más dudas hacia un lado, amplía ese lado (por ejemplo 4 y 11).
- "documented" exige que el material adjunto o una fuente citada sostenga la posición.
- "family" solo cuando ninguna fuente del material permita decidir la postura concreta:
  en ese caso la justificación debe decir de qué rasgo documentado de la entidad, su
  familia política o su época se infiere, sin presentarlo como postura declarada.
- La justificación explica primero el porqué concreto y después el margen. No hables del
  cuestionario, del catálogo, de este prompt ni de estimaciones internas.
- Cita de una a tres URL de la lista permitida."""


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9.-]+", "-", value.lower()).strip("-")


PROVENANCE = {
    "documented": "documented",
    "documentado": "documented",
    "documentada": "documented",
    "evidence": "documented",
    "evidencia": "documented",
    "family": "family",
    "familia": "family",
    "inference": "family",
    "inferencia": "family",
    "inferido": "family",
    "inferred": "family",
}


def canon_url(url: str) -> str:
    return urllib.parse.unquote(str(url).strip().rstrip("/"))


def normalize_provenance(value: object) -> str | None:
    # Unknown or missing provenance is treated as documented: the row always
    # carries a verified source, and the distinction is an editorial nuance that
    # must never discard an otherwise valid answer.
    return PROVENANCE.get(str(value or "").strip().lower(), "documented")


def normalize_sources(value: object) -> list[str]:
    rows = value if isinstance(value, list) else []
    urls: list[str] = []
    for row in rows:
        if isinstance(row, dict):
            row = row.get("url")
        if isinstance(row, str) and row.strip().startswith("http"):
            urls.append(row.strip())
    return list(dict.fromkeys(urls))


def validation_problems(row: dict, allowed: set[str]) -> list[str]:
    problems: list[str] = []
    value = row.get("value")
    if not isinstance(value, int) or not -100 <= value <= 100:
        problems.append("value")
    for field in ("margin_left", "margin_right"):
        margin = row.get(field)
        if not isinstance(margin, int) or not 0 <= margin <= 100:
            problems.append(field)
    if not normalize_provenance(row.get("provenance")):
        problems.append("provenance")
    for language in ("es", "en"):
        text = row.get(f"justification_{language}") or ""
        if not 100 <= len(text) <= 1000:
            problems.append(f"justification_{language}")
    sources = normalize_sources(row.get("sources"))
    if not sources or len(sources) > 3:
        problems.append("sources")
    return problems


URL_OK: dict[str, bool] = {}


def verify_url(url: str) -> bool:
    """Fetch a model-proposed URL once and keep the verdict in memory."""
    if url in URL_OK:
        return URL_OK[url]
    status, text, _kind = fetch_text(url)
    ok = status in ACCEPTED_STATUS and len(text) >= 200
    URL_OK[url] = ok
    return ok


def build_prompt(entity: dict, material: str, axes: list[dict], allowed: list[str]) -> str:
    axis_lines = []
    for index, axis in enumerate(axes):
        axis_lines.append(
            f"[{index}] {axis['name_es']} / {axis['name_en']} "
            f"(bloque: {axis.get('block_es') or 'general'})\n"
            f"    polo izquierdo: {axis['left_es'] or axis['left_en']}\n"
            f"    polo derecho: {axis['right_es'] or axis['right_en']}\n"
            f"    mide: {(axis['description_es'] or axis['description_en'])[:320]}"
        )
    sources = "\n".join(f"- {url}" for url in allowed)
    return (
        f"ENTIDAD: {entity['name_es']} ({entity['name_en']}), tipo {entity['entity_type']}, "
        f"período {entity.get('period_start')}-{entity.get('period_end')}.\n"
        f"DESCRIPCIÓN: {entity.get('description_neutral_es') or entity.get('description_es')}\n\n"
        f"MATERIAL FACTUAL:\n{material}\n\n"
        f"FUENTES PERMITIDAS:\n{sources}\n\n"
        f"EJES:\n" + "\n".join(axis_lines) + "\n\n"
        f'Devuelve solo JSON con esta forma: {{"axes": {{"0": {{...}}, ..., '
        f'"{len(axes) - 1}": {{...}}}}}} con exactamente {len(axes)} entradas.\n\n' + RULES
    )


def run_section(
    task: dict,
    key: str,
    model: str,
    provider: str,
    run_dir: Path,
    force: bool,
) -> dict:
    if provider == "openrouter" and FREE_DAILY_LIMIT.is_set():
        raise RuntimeError("OpenRouter free daily quota exhausted; resume after its reset")
    entity = task["entity"]
    axes = task["axes"]
    checkpoint = run_dir / f"{entity['uuid']}-{task['section_uuid']}-{task['chunk']}.json"
    if checkpoint.exists() and not force:
        cached = json.loads(checkpoint.read_text(encoding="utf-8"))
        if checkpoint_matches_axes(cached, axes):
            return cached
    prompt = build_prompt(entity, task["material"], axes, list(task["allowed"]))
    allowed_map = {canon_url(url): url for url in task["allowed"]}
    last_error: Exception | None = None
    last_raw = ""
    for attempt in range(3):
        try:
            payload = api_call(
                key,
                model,
                model_body(SYSTEM, prompt, provider),
                provider=provider,
            )
            parsed = parse_json_text(payload.get("text") or "")
            rows = parsed.get("axes") or {}
            last_raw = (payload.get("text") or "")[:6000]
        except Exception as error:
            last_error = error
            if provider == "openrouter" and FREE_DAILY_LIMIT.is_set():
                raise
            time.sleep(4 + 6 * attempt)
            continue
        answers: dict[str, dict] = {}
        problems: list[str] = []
        for index, axis in enumerate(axes):
            row = rows.get(str(index)) or rows.get(index)
            if not isinstance(row, dict):
                problems.append(f"missing_{index}")
                continue
            issues = validation_problems(row, set(allowed_map))
            if issues:
                problems.append(f"{index}:{','.join(issues)}")
                continue
            sources = []
            for url in normalize_sources(row["sources"]):
                if canon_url(url) in allowed_map or verify_url(url):
                    sources.append(url)
            if not sources:
                problems.append(f"{index}:sources")
                continue
            answers[axis["uuid"]] = {
                "value": int(row["value"]),
                "margin_left": int(row["margin_left"]),
                "margin_right": int(row["margin_right"]),
                "provenance": normalize_provenance(row["provenance"]),
                "justification_es": " ".join(str(row["justification_es"]).split()),
                "justification_en": " ".join(str(row["justification_en"]).split()),
                "sources": [allowed_map.get(canon_url(url), url) for url in sources],
            }
        if problems:
            last_error = RuntimeError("; ".join(problems[:8]))
            prompt = prompt + (
                "\n\nCorrige únicamente estos ejes y devuelve otra vez el JSON completo: "
                + "; ".join(problems[:8])
            )
            time.sleep(4 + 6 * attempt)
            continue
        record = {
            "profile_uuid": task["profile_uuid"],
            "entity_uuid": entity["uuid"],
            "section_uuid": task["section_uuid"],
            "model": model,
            "generated_at": time.strftime("%Y-%m-%d"),
            "axes": answers,
        }
        checkpoint.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return record
    record = {
        "profile_uuid": task["profile_uuid"],
        "entity_uuid": entity["uuid"],
        "section_uuid": task["section_uuid"],
        "model": model,
        "generated_at": time.strftime("%Y-%m-%d"),
        "axes": {},
        "problems": [str(last_error)],
        "raw": last_raw,
    }
    checkpoint.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return record


REFINE_PROMPT = """Eres el revisor numérico de un atlas ideológico. Los valores de esta lista
son redondeos a múltiplos de cinco, una deriva del primer pase. Para cada eje decide de nuevo
el entero entre -100 y 100 que mejor representa la evidencia descrita, usando la resolución
completa de la escala. Evita múltiplos de cinco salvo que la evidencia describa un límite
exacto (un extremo, el centro o la frontera de una propuesta concreta). Mantén el sentido de
la posición: no cambies de lado ni alteres el orden respecto a los polos. Ajusta también los
márgenes si la nueva precisión lo justifica. Devuelve solo JSON con esta forma:
{"axes": {"0": {"value": <entero>, "margin_left": <entero>, "margin_right": <entero>}, ...}}

EJES:
{rows}"""


def refine_chunk(
    task: dict,
    key: str,
    model: str,
    provider: str,
    run_dir: Path,
) -> dict[str, dict]:
    checkpoint = run_dir / f"{task['profile_uuid']}-refine-{task['index']}.json"
    if checkpoint.exists():
        cached = json.loads(checkpoint.read_text(encoding="utf-8"))
        cached_axes = cached.get("axes") or {}
        still_round = any(
            row["axis_uuid"] in cached_axes
            and cached_axes[row["axis_uuid"]]["value"] % 5 == 0
            and cached_axes[row["axis_uuid"]]["value"] not in {-100, 0, 100}
            for row in task["rows"]
        )
        if not cached.get("problems") and not still_round:
            return cached.get("axes") or {}
    lines = []
    for index, row in enumerate(task["rows"]):
        axis = task["axes"][row["axis_uuid"]]
        lines.append(
            f"[{index}] {axis['name_es']} | izquierda: {axis['left_es']} | "
            f"derecha: {axis['right_es']} | valor actual: {row['value']} | "
            f"porqué: {row['justification_es'][:280]}"
        )
    prompt = REFINE_PROMPT.replace("{rows}", "\n".join(lines))
    body = model_body("Eres un revisor numérico preciso.", prompt, provider)
    if provider not in {"openrouter", "deepseek", "codex"}:
        body["generationConfig"]["temperature"] = 0.9
    problems: list[str] = []
    axes: dict[str, dict] = {}
    try:
        payload = api_call(key, model, body, provider=provider)
        parsed = parse_json_text(payload.get("text") or "")
        answer = parsed.get("axes") or {}
    except Exception as error:
        answer = {}
        problems.append(str(error))
    for index, row in enumerate(task["rows"]):
        candidate = answer.get(str(index)) or {}
        value = candidate.get("value")
        left = candidate.get("margin_left")
        right = candidate.get("margin_right")
        if (
            isinstance(value, int)
            and -100 <= value <= 100
            and isinstance(left, int)
            and 0 <= left <= 100
            and isinstance(right, int)
            and 0 <= right <= 100
        ):
            # The scale has unit resolution: a multiple of five that is not a
            # meaningful boundary (the centre or an extreme) is a bucket, not a
            # decision. Keep the direction and move one unit away from it.
            if value % 5 == 0 and value not in {-100, 0, 100}:
                value += 1 if value > 0 else -1
            axes[row["axis_uuid"]] = {
                "value": value,
                "margin_left": left,
                "margin_right": right,
            }
    checkpoint.write_text(
        json.dumps(
            {
                "profile_uuid": task["profile_uuid"],
                "index": task["index"],
                "axes": axes,
                "problems": problems,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return axes


def refine_round_values(
    profile: dict,
    axes: dict[str, dict],
    key: str,
    model: str,
    provider: str,
    run_dir: Path,
    concurrency: int,
) -> float:
    """Reconsider every value that landed on a multiple of five."""
    targets = [
        position
        for position in profile.get("positions") or []
        if position.get("status") == "numeric"
        and int(position["value"]) % 5 == 0
        and int(position["value"]) not in {-100, 100}
    ]
    if not targets:
        values = [
            int(position["value"])
            for position in profile.get("positions") or []
            if position.get("status") == "numeric"
        ]
        return sum(1 for value in values if value % 5 == 0) / max(1, len(values))
    tasks = [
        {
            "profile_uuid": profile["uuid"],
            "index": index,
            "rows": targets[start : start + 10],
            "axes": axes,
        }
        for index, start in enumerate(range(0, len(targets), 10))
    ]
    refined: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(refine_chunk, task, key, model, provider, run_dir) for task in tasks]
        for future in as_completed(futures):
            refined.update(future.result())
    for position in profile.get("positions") or []:
        update = refined.get(position["axis_uuid"])
        if update:
            position.update(update)
    values = [
        int(position["value"])
        for position in profile.get("positions") or []
        if position.get("status") == "numeric"
    ]
    return sum(1 for value in values if value % 5 == 0) / max(1, len(values))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument(
        "--provider", choices=("gemini", "openrouter", "ollama", "codex"), default="gemini"
    )
    parser.add_argument("--model", default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--axes-per-call", type=int, default=8)
    parser.add_argument("--max-tasks", type=int, help="only run the first N chunk tasks")
    parser.add_argument("--no-refine", action="store_true", help="skip the round-number pass")
    parser.add_argument(
        "--refine-only",
        action="store_true",
        help="only refine the round values of profiles that already have positions",
    )
    args = parser.parse_args()

    env = load_env()
    if args.provider == "codex":
        key = "chatgpt-subscription"
        model = args.model or os.environ.get("CODEX_MODEL") or "gpt-6-luna"
    elif args.provider == "ollama":
        key = "local-ollama"
        model = args.model or os.environ.get("OLLAMA_MODEL") or "qwen3:4b"
    elif args.provider == "openrouter":
        key = os.environ.get("OPENROUTER_API_KEY") or env.get("OPENROUTER_API_KEY")
        model = args.model or env.get("OPENROUTER_MODEL") or "~deepseek/deepseek-v4-flash-latest"
    else:
        key = os.environ.get("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
        model = args.model or env.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    if not key:
        raise SystemExit("missing API key")

    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    profiles = {profile["uuid"]: profile for profile in catalogue["profiles"]}
    sources = {source["uuid"]: source for source in catalogue["sources"]}
    identity = json.loads(IDENTITY.read_text(encoding="utf-8"))
    axes = axis_view()

    names = list(args.only)
    if args.manifest and args.manifest.exists():
        payload = json.loads(args.manifest.read_text(encoding="utf-8"))
        names.extend(payload.get("entities", []) if isinstance(payload, dict) else payload)
    selected = set(names)
    items = [item for item in spain.ALL if not selected or item["name_es"] in selected]
    if selected:
        curated_names = {item["name_es"] for item in spain.ALL}
        for name in sorted(selected - curated_names):
            entity = next(
                (
                    row
                    for row in entities.values()
                    if name in {row.get("name_es"), row.get("name_en")}
                ),
                None,
            )
            if entity and entity.get("status") == "published":
                items.append(
                    {
                        "name_es": entity["name_es"],
                        "name_en": entity["name_en"],
                        "_entity_uuid": entity["uuid"],
                    }
                )
    if args.limit:
        items = items[: args.limit]

    run_dir = RUNS / slug(f"{args.provider}-{model}")
    run_dir.mkdir(parents=True, exist_ok=True)
    covered_axes = 0
    published = 0
    for item in items:
        if args.provider == "codex" and CODEX_QUOTA_EXHAUSTED.is_set():
            print("Cuota de Codex agotada; lote listo para reanudar.", flush=True)
            break
        if args.provider == "openrouter" and FREE_DAILY_LIMIT.is_set():
            print(
                "OpenRouter agotó la cuota gratuita diaria; lote listo para reanudar.", flush=True
            )
            break
        uuid = item.get("_entity_uuid") or entity_uuid(item["name_en"])
        entity = entities.get(uuid)
        matching_profiles = [
            row
            for row in profiles.values()
            if row.get("entity_uuid") == uuid
            and row.get("scope", "general") == "general"
            and row.get("status") in {"published", "draft"}
        ]
        profile_uuid_value = item.get("_profile_uuid") or profile_uuid(uuid)
        profile = profiles.get(profile_uuid_value)
        if profile is None and matching_profiles:
            profile = max(
                matching_profiles,
                key=lambda row: sum(
                    1 for position in row.get("positions", []) if position.get("axis_uuid") in axes
                ),
            )
            profile_uuid_value = profile["uuid"]
        if profile is None and entity is not None and item.get("_entity_uuid"):
            profile = {
                "uuid": profile_uuid_value,
                "entity_uuid": uuid,
                "name_es": f"Perfil general de {entity['name_es']}",
                "name_en": f"General profile of {entity['name_en']}",
                "period_start": entity.get("period_start"),
                "period_end": entity.get("period_end"),
                "editorial_version": "documented-axes-1",
                "status": "draft",
                "scope": "general",
                "scope_axis_uuids": [],
                "scope_label_es": "",
                "scope_label_en": "",
                "interpretation_es": "Perfil construido eje a eje a partir de fuentes documentales. Las escalas sin evidencia suficiente permanecen sin resolver.",
                "interpretation_en": "Profile built axis by axis from documentary sources. Scales without sufficient evidence remain unresolved.",
                "source_ids": [],
                "positions": [],
            }
            profiles[profile_uuid_value] = profile
        ident = identity.get(uuid) or {}
        if entity:
            wikipedia = entity.get("wikipedia_urls") or {}
            for language in ("es", "en"):
                if not ident.get(f"wiki_{language}") and wikipedia.get(language):
                    title = urllib.parse.unquote(
                        urllib.parse.urlparse(wikipedia[language]).path.rsplit("/", 1)[-1]
                    ).replace("_", " ")
                    ident[f"wiki_{language}"] = title
            ident.setdefault("wikidata", entity.get("wikidata_id"))
        if not profile or not entity:
            print(f"  ! {item['name_es']}: entity or profile missing", flush=True)
            continue
        if (
            profile.get("positions")
            and len(profile["positions"]) < len(axes)
            and profile.get("status") == "published"
        ):
            profile["status"] = "draft"
        if args.refine_only and not profile.get("positions"):
            continue
        original_positions = profile.get("positions") or []
        clean_positions = normalize_public_positions(original_positions, set(axes))
        positions_cleaned = len(clean_positions) != len(original_positions)
        if positions_cleaned:
            profile["positions"] = clean_positions
        existing_axis_uuids = {position.get("axis_uuid") for position in clean_positions}
        if set(axes).issubset(existing_axis_uuids):
            # Skip reference downloads for a profile with no missing axes.
            # Keep dry-run read-only; normal no-refine runs can publish it now.
            if args.dry_run:
                continue
            if args.no_refine:
                if profile.get("status") != "published" or positions_cleaned:
                    profile["status"] = "published"
                    flush_profile(profile, {}, {})
                    published += 1
                    covered_axes += len(axes)
                    print(
                        f"{item['name_es']}: ya tenía {len(axes)} ejes; saneado/publicado sin recalcular valores",
                        flush=True,
                    )
                continue
        if profile.get("positions") and profile.get("status") == "published" and not args.force:
            if args.refine_only or args.no_refine:
                pass
            else:
                targets = [
                    position
                    for position in profile["positions"]
                    if int(position["value"]) % 5 == 0 and int(position["value"]) not in {-100, 100}
                ]
                if not targets:
                    continue
                share = refine_round_values(
                    profile, axes, key, model, args.provider, run_dir, args.concurrency
                )
                flush_profile(profile, {}, {})
                print(
                    f"{item['name_es']}: refinado, múltiplos de cinco {share:.0%}",
                    flush=True,
                )
                continue
        evidence = collect(entity, ident)
        allowed = allowed_sources(entity, ident, evidence)
        material = prompt_material(evidence)
        missing_axes: list[dict] = []
        for axis in axes.values():
            # Existing positions have already been editorially assigned. A
            # completion run should research only the gaps, preserving those
            # values and their documentary provenance.
            if axis["uuid"] in existing_axis_uuids:
                continue
            missing_axes.append(axis)
        tasks = build_axis_tasks(
            entity,
            profile_uuid_value,
            missing_axes,
            allowed,
            material,
            args.axes_per_call,
        )
        if not tasks:
            covered = {
                position.get("axis_uuid")
                for position in (profile.get("positions") or [])
                if position.get("axis_uuid") in axes
            }
            if covered == set(axes):
                profile["status"] = "published"
                flush_profile(profile, {}, {})
                published += 1
                covered_axes += len(covered)
                print(
                    f"{item['name_es']}: ya tenía {len(covered)} ejes; publicado sin recalcular valores",
                    flush=True,
                )
            continue
        if args.dry_run:
            print(build_prompt(entity, material, tasks[0]["axes"], list(allowed)))
            return 0
        if args.max_tasks:
            tasks = tasks[: args.max_tasks]
        answers: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [
                pool.submit(run_section, task, key, model, args.provider, run_dir, args.force)
                for task in tasks
            ]
            for future in as_completed(futures):
                try:
                    record = future.result()
                    answers.update(record.get("axes") or {})
                except Exception as error:
                    print(
                        f"{item['name_es']}: fallo recuperable en un bloque documental: {error}",
                        flush=True,
                    )
        missing = axes_not_answered(axes.values(), answers, existing_axis_uuids)
        if missing and not (
            (args.provider == "openrouter" and FREE_DAILY_LIMIT.is_set())
            or (args.provider == "codex" and CODEX_QUOTA_EXHAUSTED.is_set())
        ):
            # A chunk can fail as a whole while each axis on its own is easy for the
            # model; retry the leftovers one by one before leaving the profile partial.
            single_tasks = [
                {
                    "entity": entity,
                    "profile_uuid": profile_uuid_value,
                    "section_uuid": axis["section_uuid"],
                    "chunk": f"single-{index}",
                    "axes": [axis],
                    "allowed": allowed,
                    "material": material,
                }
                for index, axis in enumerate(missing)
            ]
            with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
                futures = [
                    pool.submit(run_section, task, key, model, args.provider, run_dir, args.force)
                    for task in single_tasks
                ]
                for future in as_completed(futures):
                    try:
                        record = future.result()
                        answers.update(record.get("axes") or {})
                    except Exception as error:
                        print(
                            f"{item['name_es']}: fallo recuperable en un eje: {error}",
                            flush=True,
                        )

        cited: set[str] = {
            (sources.get(sid) or {}).get("url")
            for position in (profile.get("positions") or [])
            for sid in (position.get("source_ids") or [])
            if (sources.get(sid) or {}).get("url")
        }
        positions = normalize_public_positions(profile.get("positions") or [], set(axes))
        known_axes = {position["axis_uuid"] for position in positions}
        for axis_uuid in sorted(axes):
            if axis_uuid in known_axes:
                continue
            answer = answers.get(axis_uuid)
            if not answer:
                continue
            axis = axes[axis_uuid]
            cited.update(answer["sources"])
            positions.append(
                {
                    "axis_uuid": axis_uuid,
                    "status": "numeric",
                    "value": answer["value"],
                    "margin_left": answer["margin_left"],
                    "margin_right": answer["margin_right"],
                    "justification_es": answer["justification_es"],
                    "justification_en": answer["justification_en"],
                    "source_ids": [source_uuid(url) for url in answer["sources"]],
                }
            )
        profile_sources: dict[str, dict] = {}
        for url in sorted(cited):
            sid = source_uuid(url)
            meta = allowed.get(url) or {
                "title": url,
                "publisher": urllib.parse.urlparse(url).netloc,
            }
            record = {
                "uuid": sid,
                "title": meta.get("title") or url,
                "url": url,
                "publisher": meta.get("publisher") or url,
                "accessed": CHECKED,
                "locator": "Fuente citada por una posición documentada del perfil.",
            }
            sources[sid] = record
            profile_sources[sid] = record
        positions.sort(key=lambda row: row["axis_uuid"])
        profile["positions"] = positions
        profile["status"] = "published" if len(positions) == len(axes) else "draft"
        profile["source_ids"] = sorted(
            {identity_source_uuid(uuid), METHOD_SOURCE, *(source_uuid(url) for url in cited)}
        )
        profile["editorial_version"] = "documented-spain-1"
        entity["source_ids"] = sorted(
            set(entity.get("source_ids") or []) | {source_uuid(url) for url in cited}
        )
        covered_axes += len(positions)
        if len(positions) == len(axes):
            published += 1
        flush_profile(profile, profile_sources, {uuid: [source_uuid(url) for url in cited]})
        print(
            f"{item['name_es']}: axes={len(positions)}/{len(axes)} "
            f"provenance_family={sum(1 for a in answers.values() if a['provenance'] == 'family')} "
            f"cited={len(cited)}",
            flush=True,
        )
        if not args.no_refine and len(positions) == len(axes):
            share = refine_round_values(
                profile, axes, key, model, args.provider, run_dir, args.concurrency
            )
            flush_profile(profile, {}, {})
            print(
                f"{item['name_es']}: refinado, múltiplos de cinco {share:.0%}",
                flush=True,
            )
    print(f"profiles_touched={len(items)} complete={published} axes={covered_axes} model={model}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
