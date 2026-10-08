"""Audit the justified positions before importing them.

Checks the generated texts against the editorial rules: no digits anywhere, a
real source per axis, and a text that asserts the pole the catalogue assigns.
It also prints a sample per entity so the wording can be read before the
fixture reaches the database.

Examples:
    python backend/scripts/review_position_justifications.py
    python backend/scripts/review_position_justifications.py --entity Kirchnerismo --sample 3
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "content" / "editorial" / "justification-runs"
CATALOGUE = ROOT / "content" / "fixtures" / "13_connected_catalogue.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_position_justifications import (  # noqa: E402
    _stems,
    load,
    pole_stance,
    position_direction,
)


def axis_index() -> dict[str, dict]:
    rows = load(ROOT / "content" / "fixtures" / "03_axes.json")
    sections = {
        row["pk"]: row["fields"]
        for row in load(ROOT / "content" / "fixtures" / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    index: dict[str, dict] = {}
    for row in rows:
        if row["model"] != "ideology.ideologyaxis":
            continue
        fields = row["fields"]
        section = sections.get(fields.get("section")) or {}
        index[fields["uuid"].replace("-", "")] = {
            "name_es": fields.get("name_es") or "",
            "left_es": fields.get("left_label_es") or fields.get("left_label") or "",
            "right_es": fields.get("right_label_es") or fields.get("right_label") or "",
            "left_en": fields.get("left_label_en") or fields.get("left_label") or "",
            "right_en": fields.get("right_label_en") or fields.get("right_label") or "",
            "block": section.get("name_es") or "",
        }
    return index


def profile_positions() -> dict[tuple[str, str], dict]:
    """(profile uuid, axis uuid) -> catalogue position."""
    catalogue = load(CATALOGUE)
    positions: dict[tuple[str, str], dict] = {}
    for profile in catalogue["profiles"]:
        for position in profile["positions"]:
            positions[(profile["uuid"], position["axis_uuid"])] = position
    return positions


def is_wrong_side(axis: dict, position: dict, text_es: str, text_en: str) -> bool:
    value = position.get("value") if position.get("status") == "numeric" else None
    if value is None or abs(int(value)) < 10:
        return False
    right = int(value) > 0
    pole_es = axis.get("right_es" if right else "left_es", "")
    pole_en = axis.get("right_en" if right else "left_en", "")
    if _stems(pole_es) and pole_stance(text_es[:300], _stems(pole_es)) == "negates":
        return True
    return bool(_stems(pole_en)) and pole_stance(text_en[:300], _stems(pole_en)) == "negates"


def audit(
    run_dir: Path,
    sample: int,
    entity_filter: str | None,
    conflicts_path: Path | None = None,
) -> int:
    axes = axis_index()
    positions = profile_positions()
    catalogue = load(CATALOGUE)
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    stats = {
        "chunks": 0,
        "partial": 0,
        "rows": 0,
        "no_sources": 0,
        "digits": 0,
        "wrong": 0,
        "conflicts": 0,
    }
    conflicts: list[tuple[str, str, dict]] = []
    samples: dict[str, list[tuple[str, str, dict]]] = {}
    for path in sorted(run_dir.glob("*.json")):
        chunk = load(path)
        name = (entities.get(chunk.get("entity_uuid") or "") or {}).get("name_es") or path.name
        if entity_filter and entity_filter.lower() not in name.lower():
            continue
        stats["chunks"] += 1
        if chunk.get("status") != "ok":
            stats["partial"] += 1
        for row in chunk.get("justifications", []):
            axis = axes.get(row["axis_uuid"], {})
            text_es = str(row.get("es") or "")
            text_en = str(row.get("en") or "")
            stats["rows"] += 1
            if not row.get("sources"):
                stats["no_sources"] += 1
            if re.search(r"\d", text_es + text_en):
                stats["digits"] += 1
            position = positions.get((chunk.get("profile_uuid", ""), row["axis_uuid"])) or {}
            if position and is_wrong_side(axis, position, text_es, text_en):
                stats["wrong"] += 1
                conflicts.append(
                    (
                        name,
                        axis.get("name_es", row["axis_uuid"]),
                        {
                            **row,
                            "note": "El texto justifica el lado contrario al valor asignado.",
                            "value": position.get("value"),
                        },
                    )
                )
            note = str(row.get("conflict") or "").strip()
            if note:
                stats["conflicts"] += 1
                conflicts.append(
                    (
                        name,
                        axis.get("name_es", row["axis_uuid"]),
                        {**row, "note": note, "value": position.get("value")},
                    )
                )
            bucket = samples.setdefault(name, [])
            if len(bucket) < sample:
                bucket.append(
                    (
                        axis.get("name_es", row["axis_uuid"]),
                        position_direction(axis, position) if position else "",
                        row,
                    )
                )
    print(f"chunks={stats['chunks']} partial={stats['partial']} axes={stats['rows']}")
    print(
        f"sin fuentes={stats['no_sources']} con cifras={stats['digits']} "
        f"lado dudoso={stats['wrong']} conflictos declarados={stats['conflicts']}"
    )
    if conflicts_path:
        lines = [
            "# Valores de eje que la justificación contradice",
            "",
            "Avisos recogidos al redactar la justificación. **Ningún valor se ha modificado**:",
            "Cada fila indica el valor actual y hacia qué lado apunta la evidencia documental.",
            "",
        ]
        for entity_name, axis_name, row in conflicts:
            lines += [
                f"## {entity_name} · {axis_name}",
                "",
                f"- Valor actual: {row.get('value')}",
                f"- Aviso: {row['note']}",
                "",
            ]
        conflicts_path.parent.mkdir(parents=True, exist_ok=True)
        conflicts_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"informe de conflictos: {conflicts_path} ({len(conflicts)} filas)")
    for name, rows in sorted(samples.items()):
        print(f"\n## {name}")
        for axis_name, direction, row in rows:
            print(f"\n### {axis_name} · {direction}")
            print(str(row.get("es", "")).strip())
            sources = ", ".join(
                f"{source['title']} ({source.get('publisher') or 'sin editor'})"
                for source in row.get("sources", [])
            )
            print(f"Fuentes: {sources or 'NINGUNA'}")
    return 0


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
    parser.add_argument("--sample", type=int, default=0, help="rows to print per entity")
    parser.add_argument("--entity", default=None)
    parser.add_argument(
        "--conflicts",
        type=Path,
        default=ROOT / "content" / "editorial" / "value-conflicts.md",
        help="write the value-conflict report here",
    )
    parser.add_argument("--no-conflicts-report", action="store_true")
    args = parser.parse_args()
    run_dir = args.run_dir or newest_run()
    if not run_dir.exists():
        raise SystemExit(f"run directory not found: {run_dir}")
    print(f"run dir: {run_dir}")
    return audit(
        run_dir,
        args.sample,
        args.entity,
        None if args.no_conflicts_report else args.conflicts,
    )


if __name__ == "__main__":
    raise SystemExit(main())
