"""Rewrite only the justified positions that break the editorial rules.

The generator answers twenty axes per call, so a handful of rows per run come
back with a stray year, a stub ("no data available") or a text that negates the
pole the catalogue assigns. Regenerating those chunks would pay for the other
nineteen rows again; this command re-asks the model for one axis at a time and
patches the run checkpoints in place.

Examples:
    python backend/scripts/repair_position_justifications.py --dry-run
    python backend/scripts/repair_position_justifications.py --entity "Ada Colau"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_position_justifications import (
    BANNED,
    CATALOGUE,
    PARAGRAPH_RULES,
    RUNS,
    SINGLE_LENGTH_PROFILES,
    SYSTEM_INSTRUCTION,
    _stems,
    api_call,
    axis_view,
    build_prompt,
    ensure_two_paragraphs,
    entity_reference,
    load,
    load_env,
    pole_stance,
    value_label,
    verified_sources,
)

ROOT = Path(__file__).resolve().parents[2]


def defective(row: dict, limits: dict) -> str | None:
    text = str(row.get("es") or "") + str(row.get("en") or "")
    if re.search(r"\d", text):
        return "contains digits"
    if len(str(row.get("es") or "")) < limits["min"] or len(str(row.get("en") or "")) < (
        limits["min"] - 50
    ):
        return "too short"
    low = text.lower()
    for banned in BANNED:
        if banned in low:
            return f"banned text {banned!r}"
    return None


def wrong_side(row: dict, position: dict, axis: dict) -> bool:
    if not position or position.get("status") != "numeric":
        return False
    value = position.get("value")
    if value is None or abs(int(value)) < 10:
        return False
    right = int(value) > 0
    for text, key in (
        (str(row.get("es") or ""), "right_es" if right else "left_es"),
        (str(row.get("en") or ""), "right_en" if right else "left_en"),
    ):
        stems = _stems(axis.get(key) or "")
        if stems and pole_stance(text[:300], stems) == "negates":
            return True
    return False


def newest_run() -> Path:
    folders = [folder for folder in RUNS.glob("*") if folder.is_dir()]
    return max(
        folders,
        key=lambda folder: max((path.stat().st_mtime for path in folder.glob("*.json")), default=0),
        default=RUNS,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument("--entity", default=None, help="only profiles of this entity")
    parser.add_argument("--dry-run", action="store_true", help="list the rows, do not call the API")
    parser.add_argument(
        "--fix-sources",
        action="store_true",
        help="restore the entity's permitted Wikipedia sources on rows that lost them",
    )
    parser.add_argument(
        "--include-conflicts",
        action="store_true",
        help="also rewrite rows whose text argues the opposite side of the assigned value",
    )
    parser.add_argument("--provider", default="openrouter")
    parser.add_argument("--model", default="openai/gpt-oss-20b")
    parser.add_argument("--length", choices=tuple(SINGLE_LENGTH_PROFILES), default="short")
    parser.add_argument(
        "--shard-count", type=int, default=1, help="split the run between parallel processes"
    )
    parser.add_argument("--shard-index", type=int, default=0)
    args = parser.parse_args()

    limits = SINGLE_LENGTH_PROFILES[args.length]
    run_dir = args.run_dir or newest_run()
    catalogue = load(CATALOGUE)
    axes = axis_view()
    sources = {source["uuid"]: source for source in catalogue.get("sources", [])}
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    positions = {}
    for profile in catalogue["profiles"]:
        for position in profile["positions"]:
            positions[(profile["uuid"], position["axis_uuid"])] = position

    env = load_env()
    key = env.get("OPENROUTER_API_KEY") or env.get("DEEPSEEK_API_KEY") or ""
    if not args.dry_run and not key:
        raise SystemExit("OpenRouter key is required to repair rows (.env)")

    fixed = 0
    failed = 0
    for path in sorted(run_dir.glob("*.json")):
        chunk = load(path)
        entity = entities.get(chunk.get("entity_uuid") or "")
        if not entity:
            continue
        if args.entity and args.entity.lower() not in entity.get("name_es", "").lower():
            continue
        if args.shard_count > 1 and (
            int(hashlib.sha1(str(entity.get("uuid")).encode()).hexdigest(), 16) % args.shard_count
            != args.shard_index
        ):
            continue
        if args.fix_sources:
            links = entity.get("wikipedia_urls") or {}
            allowed = [
                {
                    "title": f"Wikipedia ({language})",
                    "url": url,
                    "publisher": "Wikipedia",
                }
                for language, url in links.items()
                if url
            ]
            if entity.get("wikidata_id"):
                allowed.append(
                    {
                        "title": "Wikidata",
                        "url": f"https://www.wikidata.org/wiki/{entity['wikidata_id']}",
                        "publisher": "Wikidata",
                    }
                )
            if not allowed:
                continue
            touched = False
            for row in chunk.get("justifications", []):
                if not row.get("sources"):
                    row["sources"] = allowed[:2]
                    fixed += 1
                    touched = True
            if touched and not args.dry_run:
                path.write_text(
                    json.dumps(chunk, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            continue
        dirty: list[tuple[dict, str]] = []
        for row in chunk.get("justifications", []):
            position = positions.get((chunk.get("profile_uuid", ""), row["axis_uuid"]))
            axis = axes.get(row["axis_uuid"], {})
            why = defective(row, limits)
            if not why and args.include_conflicts and wrong_side(row, position, axis):
                why = "contradicts the assigned pole"
            if why:
                dirty.append((row, why))
        if not dirty:
            continue
        print(f"{entity.get('name_es')} · {len(dirty)} rows · {path.name}")
        if args.dry_run:
            for row, why in dirty:
                print(f"  - {axes.get(row['axis_uuid'], {}).get('name_es')}: {why}")
            continue
        reference = entity_reference(entity, sources)
        touched = False
        for row, why in dirty:
            position = positions.get((chunk["profile_uuid"], row["axis_uuid"]))
            axis = axes.get(row["axis_uuid"])
            if not position or not axis:
                continue
            item = {
                "axis_uuid": row["axis_uuid"],
                "axis": axis,
                "position": position,
                "value_label": value_label(position),
            }
            user = build_prompt(entity, [item], [], "", reference) + (
                f"\n\nLa justificación anterior de ese eje incumple la norma editorial ({why}). "
                "Redáctala de nuevo en los dos idiomas: sin ninguna cifra, sin decir que faltan datos, "
                "sin negar el lado de la escala indicado (tu texto debe sostener ese lado) y explicando "
                "el caso concreto de la entidad con lo que sí está documentado."
            )
            instruction = SYSTEM_INSTRUCTION.replace("{length_range}", limits["range"]).replace(
                "{format_rule}", PARAGRAPH_RULES[1]
            )
            try:
                payload = api_call(
                    key,
                    args.model,
                    {"system": instruction, "user": user, "json_mode": True},
                    provider=args.provider,
                )
                answer = json.loads(payload["text"])
                row_new = (answer.get("justifications") or [{}])[0]
            except Exception as error:
                failed += 1
                print(f"  ! {type(error).__name__}: {str(error)[:120]}")
                continue
            candidate = {
                "es": ensure_two_paragraphs(str(row_new.get("es") or "")),
                "en": ensure_two_paragraphs(str(row_new.get("en") or "")),
            }
            candidate["axis_uuid"] = row["axis_uuid"]
            if defective(candidate, limits):
                failed += 1
                continue
            if args.include_conflicts and wrong_side(candidate, position, axis):
                failed += 1
                continue
            row["es"] = candidate["es"]
            row["en"] = candidate["en"]
            row["sources"] = verified_sources(row_new, {}, False) or row.get("sources", [])
            fixed += 1
            touched = True
            time.sleep(0.2)
        if touched:
            remaining = [defective(row, limits) for row in chunk["justifications"]]
            chunk["problems"] = [
                problem
                for problem in chunk.get("problems", [])
                if "contains digits" not in problem
                and "too short" not in problem
                and "niega el polo" not in problem
            ]
            chunk["status"] = "ok" if not any(remaining) and not chunk.get("missing") else "partial"
            path.write_text(
                json.dumps(chunk, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    print(f"repaired={fixed} failed={failed} run_dir={run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
