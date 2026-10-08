"""Add connected-atlas metadata to the existing ideology fixture.

This migration deliberately keeps every existing UUID and every axis definition. It gives the
current catalogue an explicit entity type and editorial fields so the new API can be introduced
without pretending that the old ``parent_uuid`` is a complete relationship graph.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

TYPE_MAP = {
    "doctrina": "pensamiento",
    "escuela": "pensamiento",
    "corriente": "pensamiento",
    "partido": "organizacion",
    "movimiento": "movimiento",
    "figura": "figura",
    "régimen": "regimen",
}

# Only links that have been checked as canonical pages are seeded here. The remaining entries
# intentionally stay empty until editorial review confirms the identity of the page.
KNOWN_WIKIPEDIA: dict[str, dict[str, str]] = {
    "Chavismo": {
        "es": "https://es.wikipedia.org/wiki/Chavismo",
        "en": "https://en.wikipedia.org/wiki/Chavismo",
    },
    "Franquismo (ES)": {"es": "https://es.wikipedia.org/wiki/Franquismo"},
    "Peronismo": {
        "es": "https://es.wikipedia.org/wiki/Peronismo",
        "en": "https://en.wikipedia.org/wiki/Peronism",
    },
    "Kirchnerismo": {"es": "https://es.wikipedia.org/wiki/Kirchnerismo"},
    "Liberalismo": {
        "es": "https://es.wikipedia.org/wiki/Liberalismo",
        "en": "https://en.wikipedia.org/wiki/Liberalism",
    },
    "Socialismo": {
        "es": "https://es.wikipedia.org/wiki/Socialismo",
        "en": "https://en.wikipedia.org/wiki/Socialism",
    },
    "Conservadurismo": {
        "es": "https://es.wikipedia.org/wiki/Conservadurismo",
        "en": "https://en.wikipedia.org/wiki/Conservatism",
    },
    "Marxismo": {
        "es": "https://es.wikipedia.org/wiki/Marxismo",
        "en": "https://en.wikipedia.org/wiki/Marxism",
    },
    "Anarquismo": {
        "es": "https://es.wikipedia.org/wiki/Anarquismo",
        "en": "https://en.wikipedia.org/wiki/Anarchism",
    },
}


def migrate(path: Path) -> int:
    entries: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    changed = 0
    for entry in entries:
        fields = entry.get("fields", {})
        if entry.get("model") != "ideology.ideology":
            continue
        old_type = str(fields.get("tipo") or "doctrina")
        name = str(fields.get("name_es") or fields.get("name") or "")
        additions = {
            "entity_type": TYPE_MAP.get(old_type, "pensamiento"),
            "stage_label_es": fields.get("epoca") or "sin periodo",
            "stage_label_en": fields.get("epoca") or "undated",
            "period_start": None,
            "period_end": None,
            "profile_status": "borrador",
            "wikidata_id": None,
            "wikipedia_urls": KNOWN_WIKIPEDIA.get(name, {}),
            "image_alt_es": name,
            "image_alt_en": str(fields.get("name_en") or name),
            "image_source": None,
            "image_credit": None,
            "image_license": None,
            "image_is_editorial": True,
        }
        for key, value in additions.items():
            if key not in fields:
                fields[key] = value
                changed += 1
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=Path("content/fixtures"))
    args = parser.parse_args()
    if (args.fixtures / "13_connected_catalogue.json").exists():
        raise SystemExit(
            "Legacy migration is disabled once the reviewed connected catalogue exists"
        )
    changed = migrate(args.fixtures / "05_ideologies.json")
    print(f"updated {changed} connected-atlas fields")


if __name__ == "__main__":
    main()
