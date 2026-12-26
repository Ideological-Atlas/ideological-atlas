"""Validate figure colours and transparent silhouette assets."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEUTRAL = "#64748b"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_geometric_silhouette(path: Path, decision: dict) -> list[str]:
    """Geometric generation already has alpha; it needs no background-removal copy."""
    if not path.is_file():
        return [f"Missing geometric portrait: {path.name}"]
    errors = []
    raw = path.read_bytes()
    alpha = decision.get("alpha_review", {})
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or len(raw) < 26 or raw[25] != 6:
        errors.append(f"Geometric portrait is not RGBA: {path.name}")
    if alpha.get("mode") != "RGBA" or alpha.get("alpha_extrema") != [0, 255]:
        errors.append(f"Geometric transparency was not reviewed: {path.name}")
    if hashlib.sha256(raw).hexdigest() != alpha.get("sha256"):
        errors.append(f"Geometric portrait review hash is stale: {path.name}")
    return errors


def validate_figure_visuals(fixtures: Path) -> list[str]:
    errors: list[str] = []
    catalogue = load(fixtures / "13_connected_catalogue.json")
    color_ledger = load(fixtures.parent / "editorial/figure-color-decisions.json")
    silhouette_ledger = load(fixtures.parent / "editorial/silhouette-review.json")
    colors = {row["entity_uuid"]: row for row in color_ledger}
    silhouettes = {
        row["entity_uuid"]: row for row in silhouette_ledger if row.get("status") == "reviewed"
    }
    figures = [
        entity
        for entity in catalogue["entities"]
        if entity["status"] != "retired" and entity["entity_type"] in {"figura", "opinion"}
    ]
    figure_ids = {entity["uuid"] for entity in figures}
    silhouettes_required = {
        entity["uuid"] for entity in figures if entity.get("media", {}).get("style") == "silhouette"
    }
    if set(colors) != figure_ids or len(colors) != len(figure_ids):
        errors.append("Figure colour ledger must cover every active figure once")
    if set(silhouettes) != silhouettes_required or len(silhouettes) != len(silhouettes_required):
        errors.append("Silhouette ledger must cover every silhouette figure once")
    for entity in figures:
        color_decision = colors.get(entity["uuid"], {})
        silhouette = silhouettes.get(entity["uuid"], {})
        media = entity.get("media") or {}
        if entity["color"] == NEUTRAL:
            errors.append(f"Figure kept the neutral atlas colour: {entity['name_es']}")
        if color_decision.get("color") != entity["color"] or not color_decision.get("reason"):
            errors.append(f"Figure colour decision is stale: {entity['name_es']}")
        if media.get("style") != "silhouette":
            continue
        if media.get("style") != "silhouette" or media.get("fit") != "contain":
            errors.append(f"Figure does not use a contained silhouette: {entity['name_es']}")
        if silhouette.get("visual_style") == "geometric":
            if silhouette.get("path") != media.get("path"):
                errors.append(f"Silhouette ledger is stale: {entity['name_es']}")
            errors.extend(
                validate_geometric_silhouette(
                    fixtures / "connected-media" / Path(media["path"]).name, silhouette
                )
            )
            continue
        filename = f"{entity['uuid']}-silhouette-transparent-v3.png"
        if media.get("path") != f"Connected/{filename}":
            errors.append(f"Figure does not use its transparent silhouette: {entity['name_es']}")
        if silhouette.get("path") != media.get("path"):
            errors.append(f"Silhouette ledger is stale: {entity['name_es']}")
        opaque = silhouette.get("opaque_path")
        if not opaque or not (fixtures / "connected-media" / Path(opaque).name).is_file():
            errors.append(f"Opaque silhouette was not retained: {entity['name_es']}")
        alpha = silhouette.get("alpha_review") or {}
        if alpha.get("status") != "reviewed" or int(alpha.get("transparent_pixels", 0)) < 100_000:
            errors.append(f"Silhouette background was not removed: {entity['name_es']}")
        if int(alpha.get("white_detail_pixels", 0)) < 100:
            errors.append(f"Silhouette lost its white interior details: {entity['name_es']}")
        path = fixtures / "connected-media" / filename
        if path.is_file():
            header = path.read_bytes()[:26]
            if header[:8] != b"\x89PNG\r\n\x1a\n" or header[25] != 6:
                errors.append(f"Silhouette is not transparent RGBA: {entity['name_es']}")
    by_name = {entity["name_es"]: entity for entity in figures}
    if by_name["Ada Colau"]["color"] == by_name["Adolf Hitler"]["color"]:
        errors.append("Ada Colau and Adolf Hitler must not share a colour")
    return errors


def main() -> int:
    errors = validate_figure_visuals(ROOT / "content/fixtures")
    for error in errors:
        print(f"ERROR: {error}")
    if not errors:
        print("Figure colours and transparent silhouettes passed.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
