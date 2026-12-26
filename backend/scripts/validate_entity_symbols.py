"""Validate the reviewed real-mark adaptations used by organisations and regimes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SYMBOL_STYLE = "adapted-symbol"
FORBIDDEN_SVG = ("<image", "<foreignObject", "<script", "href=", "url(")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_entity_symbols(fixtures: Path) -> list[str]:
    errors: list[str] = []
    catalogue = load(fixtures / "13_connected_catalogue.json")
    decisions_path = fixtures.parent / "editorial/symbol-decisions.json"
    if not decisions_path.exists():
        return ["Missing reviewed symbol-decision ledger"]
    decisions = {row["entity_uuid"]: row for row in load(decisions_path)}
    all_targets = [
        entity
        for entity in catalogue["entities"]
        if entity["status"] != "retired" and entity["entity_type"] in {"organizacion", "regimen"}
    ]
    targets = [
        entity for entity in all_targets if (entity.get("media") or {}).get("style") == SYMBOL_STYLE
    ]
    expected = {entity["uuid"] for entity in targets}
    if len(decisions) < 121 or not expected <= set(decisions):
        errors.append("Symbol-decision ledger is incomplete")
    seen_hashes: dict[str, str] = {}
    for entity in targets:
        media = entity.get("media") or {}
        decision = decisions.get(entity["uuid"], {})
        filename = Path(media.get("path", "")).name
        path = fixtures / "connected-media" / filename
        if not re.fullmatch(rf"{entity['uuid']}-symbol-v\d+\.svg", filename):
            errors.append(f"Unexpected symbol name: {entity['name_es']}")
        if media.get("role") != "symbol" or media.get("style") != SYMBOL_STYLE:
            errors.append(f"Unadapted organisation/regime symbol: {entity['name_es']}")
        if media.get("path") != f"Connected/{filename}" or media.get("original_path") != media.get(
            "path"
        ):
            errors.append(f"Unexpected symbol path: {entity['name_es']}")
        if media.get("fit") != "cover" or media.get("framing") != "50% 50%":
            errors.append(f"Unexpected symbol framing: {entity['name_es']}")
        if not path.is_file():
            errors.append(f"Missing adapted symbol: {filename}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != decision.get("sha256"):
            errors.append(f"Stale symbol decision: {entity['name_es']}")
        if digest in seen_hashes:
            errors.append(f"Repeated organisation/regime symbol: {entity['name_es']}")
        seen_hashes[digest] = entity["name_es"]
        if decision.get("status") != "reviewed" or decision.get("asset_path") != media.get("path"):
            errors.append(f"Unreviewed adapted symbol: {entity['name_es']}")
        if not decision.get("source_url") or not decision.get("review_note"):
            errors.append(f"Incomplete symbol provenance: {entity['name_es']}")
        source = path.read_text(encoding="utf-8")
        if 'viewBox="0 0 600 360"' not in source or "#fff8e8" not in source:
            errors.append(f"Symbol does not follow the visual system: {entity['name_es']}")
        if any(token in source for token in FORBIDDEN_SVG):
            errors.append(f"Symbol contains an unsupported embedded resource: {entity['name_es']}")
        if not re.search(r'<rect width="600" height="360" fill="#[0-9a-fA-F]{6}"/>', source):
            errors.append(f"Symbol lacks its categorical background: {entity['name_es']}")
    return errors


def main() -> int:
    errors = validate_entity_symbols(ROOT / "content/fixtures")
    for error in errors:
        print(f"ERROR: {error}")
    if not errors:
        print("Adapted organisation and regime symbols passed.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
