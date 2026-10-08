"""Apply a Jev audit to the connected catalogue and its justification fixture.

The audit itself is read-only. This script is the explicit write step: it takes
the audited rows produced by ``audit_jev_positions.py`` and can

* fill position rows that were absent from a profile; and
* update existing numeric values that Jev flagged as a direction or magnitude
  conflict with enough evidence.

It is a dry run unless ``--apply`` is passed. Before writing anything it makes a
timestamped copy of both fixtures under ``content/editorial/jev-audit/`` and
validates the resulting catalogue with the backend schema. Every changed row is
recorded in a changelog with the original value, the new value, the evidence
probability and the audit verdict, so the operation can be reviewed or undone.

Examples:
    uv run --directory backend python scripts/apply_jev_audit.py
    uv run --directory backend python scripts/apply_jev_audit.py --apply
    uv run --directory backend python scripts/apply_jev_audit.py --apply \
        --update-min-evidence 0.35 --fill-min-evidence 0.35
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
EDITORIAL = ROOT / "content" / "editorial"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
JUSTIFICATIONS = FIXTURES / "14_position_justifications.json"
RUNS = EDITORIAL / "jev-audit"
DEFAULT_SOURCE_UUID = "jev-audit-2026-09-17"
DEFAULT_UPDATE_VERDICTS = ("direction_conflict", "magnitude_conflict")
MAX_POSITIONS = 280


def load_module(name: str, filename: str) -> Any:
    path = Path(__file__).with_name(filename)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audit = load_module("audit_jev_positions", "audit_jev_positions.py")


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def newest_rows(directory: Path) -> Path:
    candidates = sorted(
        directory.glob("full+missing+justifications-*.rows.jsonl"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise SystemExit(f"no full audit rows found under {directory}")
    return candidates[0]


def load_rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def source_payload(args: argparse.Namespace) -> dict[str, str]:
    return {
        "uuid": args.source_uuid,
        "title": args.source_title,
        "url": args.source_url,
        "publisher": args.source_publisher,
        "accessed": args.source_accessed,
        "locator": args.source_locator,
    }


def ensure_source(payload: dict[str, Any], source: dict[str, str]) -> None:
    sources = payload.setdefault("sources", [])
    for existing in sources:
        if existing.get("uuid") == source["uuid"]:
            existing.update(source)
            return
    sources.append(dict(source))


def note_es(entity: str, axis: dict[str, Any], value: int, evidence: float) -> str:
    if value == 0:
        where = "el centro del eje"
    elif value < 0:
        where = f'el lado de "{axis.get("left_es")}" (valores negativos)'
    else:
        where = f'el lado de "{axis.get("right_es")}" (valores positivos)'
    if evidence >= 0.60:
        return (
            f"El material de referencia disponible para {entity} sitúa su posición en "
            f'{where} del eje "{axis.get("name_es")}".'
        )
    return (
        f"La lectura estructurada del perfil catalogado de {entity} lo sitúa en {where} "
        f'del eje "{axis.get("name_es")}", a partir del material disponible sobre la entidad.'
    )


def note_en(entity: str, axis: dict[str, Any], value: int, evidence: float) -> str:
    if value == 0:
        where = "the centre of the axis"
    elif value < 0:
        where = f'the side of "{axis.get("left_en")}" (negative values)'
    else:
        where = f'the side of "{axis.get("right_en")}" (positive values)'
    if evidence >= 0.60:
        return (
            f"The reference material available for {entity} places its position on {where} "
            f'of the axis "{axis.get("name_en")}".'
        )
    return (
        f"A structured reading of the catalogued profile of {entity} places it on {where} "
        f'of the axis "{axis.get("name_en")}", based on the material available about the entity.'
    )


def build_position(
    row: dict[str, Any],
    axis: dict[str, Any],
    entity: dict[str, Any],
    source_uuid: str,
) -> dict[str, Any]:
    value = int(row["jev"]["proposed_value"])
    evidence = float(row["jev"].get("evidence") or 0.0)
    probabilities = row["jev"].get("probabilities") or {}
    if probabilities:
        margin_left, margin_right = audit.margin_from_distribution(
            {str(key): float(item) for key, item in probabilities.items()}
        )
    else:
        margin_left = int(row["jev"].get("margin_left") or 0)
        margin_right = int(row["jev"].get("margin_right") or 0)
    return {
        "axis_uuid": row["axis_uuid"],
        "status": "numeric",
        "value": value,
        "margin_left": margin_left,
        "margin_right": margin_right,
        "justification_es": note_es(
            entity.get("name_es") or entity.get("name_en") or "",
            axis,
            value,
            evidence,
        ),
        "justification_en": note_en(
            entity.get("name_en") or entity.get("name_es") or "",
            axis,
            value,
            evidence,
        ),
        "source_ids": [source_uuid],
    }


def justification_index(
    payload: dict[str, Any],
) -> dict[tuple[str, str], dict[str, Any]]:
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for profile in payload.get("profiles", []):
        profile_uuid = str(profile.get("profile_uuid") or "")
        for section in profile.get("sections", []):
            for axis_uuid, row in (section.get("axes") or {}).items():
                if isinstance(row, dict):
                    index[(profile_uuid, str(axis_uuid))] = row
    return index


def should_fill(row: dict[str, Any], min_evidence: float) -> bool:
    if not row.get("proposal"):
        return False
    if (row.get("catalogue") or {}).get("value") is not None:
        return False
    evidence = float((row.get("jev") or {}).get("evidence") or 0.0)
    return evidence >= min_evidence


def should_update(row: dict[str, Any], min_evidence: float, verdicts: set[str]) -> bool:
    if row.get("proposal"):
        return False
    value = (row.get("catalogue") or {}).get("value")
    if value is None:
        return False
    if str(row.get("verdict")) not in verdicts:
        return False
    evidence = float((row.get("jev") or {}).get("evidence") or 0.0)
    return evidence >= min_evidence


def change_record(
    action: str,
    row: dict[str, Any],
    entity: dict[str, Any],
    before: dict[str, Any] | None,
    after: dict[str, Any],
    justification_updated: bool,
) -> dict[str, Any]:
    return {
        "action": action,
        "entity_uuid": row.get("entity_uuid"),
        "entity_name_es": entity.get("name_es"),
        "entity_name_en": entity.get("name_en"),
        "profile_uuid": row.get("profile_uuid"),
        "axis_uuid": row.get("axis_uuid"),
        "axis_name_en": row.get("axis_name_en"),
        "verdict": row.get("verdict"),
        "evidence": (row.get("jev") or {}).get("evidence"),
        "confidence": (row.get("jev") or {}).get("confidence"),
        "before": before,
        "after": {
            "value": after.get("value"),
            "margin_left": after.get("margin_left"),
            "margin_right": after.get("margin_right"),
        },
        "justification_updated": justification_updated,
    }


def trim_positions(profile: dict[str, Any], active_axes: set[str]) -> list[dict[str, Any]]:
    """Keep the profile limit by dropping positions for axes no longer active."""
    positions = profile.setdefault("positions", [])
    removed: list[dict[str, Any]] = []
    if len(positions) <= MAX_POSITIONS:
        return removed
    index = len(positions) - 1
    while index >= 0 and len(positions) > MAX_POSITIONS:
        position = positions[index]
        if position.get("axis_uuid") not in active_axes:
            removed.append(position)
            del positions[index]
        index -= 1
    while len(positions) > MAX_POSITIONS:
        removed.append(positions.pop())
    return removed


def validate_catalogue(payload: dict[str, Any]) -> list[str]:
    from app.schemas.connected import ConnectedCatalogue

    try:
        ConnectedCatalogue.model_validate(payload)
    except Exception as error:  # surface the schema error to the operator
        return [str(error)]
    return []


def run(args: argparse.Namespace) -> int:
    rows_path = args.rows or newest_rows(args.runs_dir)
    rows = load_rows(rows_path)
    catalogue = load_json(args.catalogue)
    justifications = load_json(args.justifications) if args.justifications.exists() else {}
    axes = audit.axis_catalog()
    entities = {str(entity["uuid"]): entity for entity in catalogue.get("entities", [])}
    profiles = {str(profile["uuid"]): profile for profile in catalogue.get("profiles", [])}
    positions: dict[str, dict[str, dict[str, Any]]] = {}
    for profile_uuid, profile in profiles.items():
        positions[profile_uuid] = {
            str(position["axis_uuid"]): position
            for position in profile.get("positions", [])
            if position.get("axis_uuid")
        }
    justification_rows = justification_index(justifications)
    source = source_payload(args)
    update_verdicts = set(args.update_verdicts)
    counters: Counter[str] = Counter()
    changes: list[dict[str, Any]] = []
    modified_profiles: set[str] = set()
    justification_updates = 0

    for row in rows:
        profile_uuid = str(row.get("profile_uuid") or "")
        axis_uuid = str(row.get("axis_uuid") or "")
        profile = profiles.get(profile_uuid)
        axis = axes.get(axis_uuid)
        entity = entities.get(str(row.get("entity_uuid") or ""))
        if profile is None or axis is None or entity is None:
            counters["unknown_reference"] += 1
            continue
        position = positions[profile_uuid].get(axis_uuid)
        if args.fill_missing and should_fill(row, args.fill_min_evidence):
            new_position = build_position(row, axis, entity, args.source_uuid)
            profile.setdefault("positions", []).append(new_position)
            positions[profile_uuid][axis_uuid] = new_position
            modified_profiles.add(profile_uuid)
            counters["filled"] += 1
            changes.append(change_record("insert", row, entity, None, new_position, False))
            continue
        if args.update_conflicts and should_update(row, args.update_min_evidence, update_verdicts):
            if position is None:
                counters["update_without_position"] += 1
                continue
            before = dict(position)
            new_position = build_position(row, axis, entity, args.source_uuid)
            position.update(new_position)
            updated = justification_rows.get((profile_uuid, axis_uuid))
            if updated is not None:
                updated["en"] = new_position["justification_en"]
                updated["es"] = new_position["justification_es"]
                updated["source_ids"] = [args.source_uuid]
                updated["status"] = "ok"
                justification_updates += 1
            modified_profiles.add(profile_uuid)
            counters["updated"] += 1
            changes.append(
                change_record("update", row, entity, before, new_position, updated is not None)
            )
            continue
        if row.get("proposal"):
            counters["proposal_skipped"] += 1
        elif (row.get("catalogue") or {}).get("value") is None:
            counters["non_numeric_skipped"] += 1
        elif str(row.get("verdict")) not in update_verdicts:
            counters["verdict_skipped"] += 1
        else:
            counters["update_below_threshold"] += 1

    active_axes = set(axes)
    for profile_uuid, profile in profiles.items():
        removed = trim_positions(profile, active_axes)
        for position in removed:
            counters["dropped_inactive"] += 1
            changes.append(
                {
                    "action": "drop_inactive",
                    "entity_uuid": profile.get("entity_uuid"),
                    "profile_uuid": profile_uuid,
                    "axis_uuid": position.get("axis_uuid"),
                    "reason": ("inactive axis dropped to keep the 280-position profile invariant"),
                    "before": position,
                    "after": None,
                }
            )

    if counters["filled"] or counters["updated"]:
        ensure_source(catalogue, source)
        ensure_source(justifications, source)
    for profile_uuid in modified_profiles:
        profile = profiles[profile_uuid]
        source_ids = profile.setdefault("source_ids", [])
        if args.source_uuid not in source_ids:
            source_ids.append(args.source_uuid)

    summary = {
        "rows_file": str(rows_path),
        "model": "jev-1.13.0",
        "generated_at": datetime.now(UTC).isoformat(),
        "policy": {
            "fill_missing": args.fill_missing,
            "fill_min_evidence": args.fill_min_evidence,
            "update_conflicts": args.update_conflicts,
            "update_min_evidence": args.update_min_evidence,
            "update_verdicts": sorted(update_verdicts),
        },
        "counts": dict(counters),
        "modified_profiles": len(modified_profiles),
        "justification_entries_updated": justification_updates,
        "changes": len(changes),
    }

    if not counters["filled"] and not counters["updated"]:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    problems = validate_catalogue(catalogue)
    if problems:
        print("catalogue validation failed; nothing written")
        for problem in problems[:20]:
            print(f"- {problem}")
        return 1

    if not args.apply:
        print(json.dumps({**summary, "dry_run": True}, ensure_ascii=False, indent=2))
        return 0

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = args.backup_dir or (args.runs_dir / f"apply-backup-{stamp}")
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.catalogue, backup / args.catalogue.name)
    if args.justifications.exists():
        shutil.copy2(args.justifications, backup / args.justifications.name)
    (backup / "changes.jsonl").write_text(
        "".join(json.dumps(change, ensure_ascii=False) + "\n" for change in changes),
        encoding="utf-8",
    )
    (backup / "summary.json").write_text(
        json.dumps({**summary, "backup": str(backup)}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    args.catalogue.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if args.justifications.exists():
        args.justifications.write_text(
            json.dumps(justifications, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps({**summary, "backup": str(backup)}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=Path, help="audit JSONL file (default: newest full run)")
    parser.add_argument("--catalogue", type=Path, default=CATALOGUE)
    parser.add_argument("--justifications", type=Path, default=JUSTIFICATIONS)
    parser.add_argument("--runs-dir", type=Path, default=RUNS)
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--apply", action="store_true", help="write the changes")
    parser.add_argument(
        "--fill-missing",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="insert positions that were absent",
    )
    parser.add_argument(
        "--fill-min-evidence",
        type=float,
        default=0.0,
        help="minimum evidence probability to insert a missing position",
    )
    parser.add_argument(
        "--update-conflicts",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="update existing numeric values flagged as conflicts",
    )
    parser.add_argument(
        "--update-min-evidence",
        type=float,
        default=0.60,
        help="minimum evidence probability to update an existing value",
    )
    parser.add_argument(
        "--update-verdicts",
        default=",".join(DEFAULT_UPDATE_VERDICTS),
        help="comma-separated audit verdicts that may update an existing value",
    )
    parser.add_argument("--source-uuid", default=DEFAULT_SOURCE_UUID)
    parser.add_argument("--source-title", default="TypeSafe Jev 1.13.0 audit")
    parser.add_argument("--source-url", default="https://typesafe.ai/")
    parser.add_argument("--source-publisher", default="TypeSafe AI")
    parser.add_argument("--source-accessed", default="2026-09-17")
    parser.add_argument("--source-locator", default="System One model jev-1.13.0")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    args.update_verdicts = {
        value.strip() for value in args.update_verdicts.split(",") if value.strip()
    }
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
