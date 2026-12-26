"""Build the editorial pictograms for thoughts and movements.

Every decision says in `meaning_es` what its icon stands for. Several entities may share an icon:
until December 2026 none could be repeated, so most ended up with one unrelated to the idea.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
LEDGER = ROOT / "content/editorial/entity-visual-decisions.json"
ICON_ROOT = ROOT / "frontend/node_modules/@material-symbols/svg-400/outlined"
GLYPHS = ROOT / "content/editorial/symbol-glyphs.json"
GLYPH_PREFIX = "glyph:"
# Images are cached for a year, so a new drawing needs a new name.
VERSION = "v2"
IVORY = "#fff8e8"
OVERLAY = "#101827"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def icon_path(slug: str) -> tuple[str, str]:
    """Drawing from Material Symbols, or from a free font for the emblems it lacks."""
    if slug.startswith(GLYPH_PREFIX):
        glyph = load_json(GLYPHS)[slug.removeprefix(GLYPH_PREFIX)]
        return glyph["view_box"], glyph["path"]
    source = (ICON_ROOT / f"{slug}.svg").read_text(encoding="utf-8")
    view_box = re.search(r'viewBox="([^"]+)"', source)
    path_data = re.search(r'<path[^>]*d="([^"]+)"', source)
    if not view_box or not path_data:
        raise ValueError(f"Material Symbols icon without a path: {slug}")
    return view_box.group(1), path_data.group(1)


def render(entity: dict, icon_slug: str) -> str:
    view_box, path_data = icon_path(icon_slug)
    seed = int(hashlib.sha256(entity["uuid"].encode("utf-8")).hexdigest()[:12], 16)
    rng = random.Random(seed)
    circle_a = (490 + rng.randint(-35, 35), -18 + rng.randint(-24, 30), 190 + rng.randint(-25, 35))
    circle_b = (15 + rng.randint(-10, 35), 365 + rng.randint(-25, 25), 205 + rng.randint(-25, 40))
    rotation = rng.choice((-2, 0, 2))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 360">'
        f'<rect width="600" height="360" fill="{entity["color"]}"/>'
        f'<rect width="600" height="360" fill="{OVERLAY}" opacity=".4"/>'
        f'<circle cx="{circle_a[0]}" cy="{circle_a[1]}" '
        f'r="{circle_a[2]}" fill="white" opacity=".05"/>'
        f'<circle cx="{circle_b[0]}" cy="{circle_b[1]}" '
        f'r="{circle_b[2]}" fill="white" opacity=".06"/>'
        f'<g transform="translate(300 176) rotate({rotation}) scale(1)">'
        f'<svg x="-132" y="-132" width="264" height="264" viewBox="{view_box}">'
        f'<path d="{path_data}" fill="{IVORY}"/></svg></g>'
        f'<path d="M236 306h128" stroke="{IVORY}" stroke-width="2" opacity=".45"/></svg>\n'
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate without writing assets")
    args = parser.parse_args()
    if not ICON_ROOT.is_dir():
        raise SystemExit("Install frontend dependencies before building entity visuals")

    catalogue = load_json(FIXTURES / "13_connected_catalogue.json")
    ledger = load_json(LEDGER)
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    decisions = {row["entity_uuid"]: row for row in ledger}
    missing = [entity_uuid for entity_uuid in decisions if entity_uuid not in entities]
    if missing:
        raise SystemExit("Entity visual decisions contain missing catalogue entities")
    for entity_uuid in decisions:
        entity = entities[entity_uuid]
        if entity["status"] == "retired" or entity["entity_type"] not in {
            "pensamiento",
            "movimiento",
        }:
            raise SystemExit(
                f"Visual decision points to a non-buildable entity: {entity['name_es']}"
            )
    if not all(row.get("meaning_es", "").strip() for row in ledger):
        raise SystemExit("Every entity visual decision must say what its icon stands for")
    if sum(row.get("status") == "reviewed" for row in ledger) != len(ledger):
        raise SystemExit("Every entity visual decision must be reviewed")

    for row in ledger:
        entity = entities[row["entity_uuid"]]
        filename = f"{entity['uuid']}-visual-{VERSION}.svg"
        path = MEDIA / filename
        source = render(entity, row["icon_slug"])
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != source:
                raise SystemExit(f"Stale entity visual: {entity['name_es']}")
            continue
        path.write_text(source, encoding="utf-8")
        row["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        entity["media"] = {
            "path": f"Connected/{filename}",
            "original_path": f"Connected/{filename}",
            "role": "editorial",
            "alt_es": f"Pictograma editorial de {entity['name_es']}",
            "alt_en": f"Editorial pictogram for {entity['name_en']}",
            "source_url": row["source_url"],
            "author": f"Atlas Ideológico · pictograma editorial sobre {row['source_author']}",
            "license": f"{row['source_license']} (icono base), composición original del proyecto",
            "license_url": row["source_license_url"],
            "modifications": (
                "Icono recoloreado y compuesto en el sistema visual del atlas, "
                "geometría de fondo única por entidad."
            ),
            "framing": "50% 50%",
            "fit": "cover",
            "style": "illustration",
        }

    if args.check:
        print(f"Validated {len(ledger)} thought and movement pictograms")
        return

    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    catalogue_path.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_path = FIXTURES / "media-manifest.json"
    manifest = load_json(manifest_path)
    for row in manifest:
        entity = entities[row["entity_uuid"]]
        media = entity.get("media")
        row["media"] = media
        if media:
            row["sha256"] = hashlib.sha256(
                (MEDIA / Path(media["path"]).name).read_bytes()
            ).hexdigest()
            row["review_status"] = "reviewed"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Built {len(ledger)} thought and movement pictograms")


if __name__ == "__main__":
    main()
