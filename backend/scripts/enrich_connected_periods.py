"""Add conservative reference periods for the historical regime profiles."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

PERIODS = {
    "Franquismo (ES)": (1939, 1975),
    "Estalinismo": (1924, 1953),
    "Nacionalsocialismo": (1933, 1945),
    "Salazarismo": (1932, 1968),
    "Pinochetismo": (1973, 1990),
    "Fujimorismo": (1990, 2000),
    "Putinismo": (2000, None),
    "Erdoğanismo": (2003, None),
    "Chavismo": (1999, None),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=Path("content/fixtures"))
    args = parser.parse_args()
    path = args.fixtures / "05_ideologies.json"
    entries = json.loads(path.read_text(encoding="utf-8"))
    changed = 0
    for entry in entries:
        if entry.get("model") != "ideology.ideology":
            continue
        fields = entry["fields"]
        period = PERIODS.get(fields.get("name_es"))
        if period is None:
            continue
        fields["period_start"], fields["period_end"] = period
        fields["stage_label_es"] = "Periodo de referencia"
        fields["stage_label_en"] = "Reference period"
        changed += 1
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"enriched {changed} historical regime periods")


if __name__ == "__main__":
    main()
