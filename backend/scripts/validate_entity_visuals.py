"""Validate full-bleed pictograms for thoughts and movements."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from build_entity_visuals import VERSION

ROOT = Path(__file__).resolve().parents[2]


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_entity_visuals(fixtures: Path) -> list[str]:
    errors: list[str] = []
    catalogue = load(fixtures / "13_connected_catalogue.json")
    ledger_path = fixtures.parent / "editorial/entity-visual-decisions.json"
    if not ledger_path.exists():
        return ["Missing thought and movement visual ledger"]
    ledger = load(ledger_path)
    decisions = {row["entity_uuid"]: row for row in ledger}
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    targets = [entities[entity_uuid] for entity_uuid in decisions if entity_uuid in entities]
    target_ids = {entity["uuid"] for entity in targets}
    if set(decisions) != target_ids or len(decisions) != len(target_ids):
        errors.append("Visual ledger contains missing or retired thought and movement entities")
    for row in ledger:
        if not row.get("meaning_es", "").strip():
            errors.append(f"Nobody said what the icon stands for: {row['name_es']}")
    for entity in catalogue["entities"]:
        path = (entity.get("media") or {}).get("path", "")
        if "-visual-" in path and entity["uuid"] not in decisions:
            errors.append(f"Icon without a reviewed decision: {entity['name_es']}")

    hashes: dict[str, str] = {}
    for entity in targets:
        media = entity.get("media") or {}
        decision = decisions.get(entity["uuid"], {})
        filename = f"{entity['uuid']}-visual-{VERSION}.svg"
        path = fixtures / "connected-media" / filename
        if media.get("style") != "illustration" or media.get("fit") != "cover":
            errors.append(f"Thought or movement is not full-bleed: {entity['name_es']}")
        if media.get("path") != f"Connected/{filename}":
            errors.append(f"Unexpected visual path: {entity['name_es']}")
        if not path.is_file():
            errors.append(f"Missing visual asset: {filename}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != decision.get("sha256"):
            errors.append(f"Stale visual decision: {entity['name_es']}")
        if digest in hashes:
            errors.append(f"Repeated visual asset: {entity['name_es']} and {hashes[digest]}")
        hashes[digest] = entity["name_es"]
        source = path.read_text(encoding="utf-8")
        if 'viewBox="0 0 600 360"' not in source or "#fff8e8" not in source:
            errors.append(f"Visual does not follow the atlas system: {entity['name_es']}")
        if any(
            token in source for token in ("<image", "<foreignObject", "<script", "href=", "url(")
        ):
            errors.append(f"Visual contains an unsupported resource: {entity['name_es']}")
    return errors


def main() -> int:
    errors = validate_entity_visuals(ROOT / "content/fixtures")
    for error in errors:
        print(f"ERROR: {error}")
    if not errors:
        print("Thought and movement visuals passed.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
