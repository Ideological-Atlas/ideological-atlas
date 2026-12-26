"""Build the explicit media manifest used by the connected catalogue review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=Path("content/fixtures"))
    args = parser.parse_args()
    if (args.fixtures / "13_connected_catalogue.json").exists():
        raise SystemExit("Legacy flag manifest generation is disabled for the connected catalogue")
    entries: list[dict[str, Any]] = json.loads(
        (args.fixtures / "05_ideologies.json").read_text(encoding="utf-8")
    )
    manifest = []
    for entry in entries:
        if entry.get("model") != "ideology.ideology":
            continue
        fields = entry["fields"]
        kind = fields.get("entity_type") or "pensamiento"
        manifest.append(
            {
                "uuid": fields["uuid"],
                "entity_type": kind,
                "path": f"flags/{fields['uuid'].replace('-', '')}.png",
                "role": "silhouette" if kind in {"figura", "opinion"} else "symbol",
                "alt_es": fields.get("image_alt_es") or fields.get("name_es"),
                "alt_en": fields.get("image_alt_en") or fields.get("name_en"),
                "review_status": "pending",
                "source": fields.get("image_source"),
                "credit": fields.get("image_credit"),
                "license": fields.get("image_license"),
            }
        )
    output = args.fixtures / "media-manifest.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(manifest)} media manifest entries to {output}")


if __name__ == "__main__":
    main()
