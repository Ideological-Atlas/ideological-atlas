"""Explicit CSS-only framing decision; the licensed original bytes are unchanged."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "content/fixtures/13_connected_catalogue.json"
data = json.loads(path.read_text())
for entity in data["entities"]:
    if entity["uuid"] == "81b2569c34a557b49aeb70f6790b15d8":
        entity["media"].update(
            fit="cover",
            framing="50% 0%",
            modifications="Wikimedia thumbnail; CSS upper-portrait framing for small cards. Original file retained unchanged.",
        )
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
