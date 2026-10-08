"""Build the adapted-symbol cards of organisations and regimes from their real mark.

Every card is traced from the retained Commons reference (``<uuid>-symbol-reference.png``)
and composed in the atlas card identity. Entries without a free reference are left
untouched and reported, so the ledger always states which cards are vectorisations of a
documented mark and which ones remain editorial recreations.

Run it with an interpreter that has ``vtracer`` and ``scipy`` installed, for example
``/tmp/atlas-vectorize/bin/python backend/scripts/build_symbol_cards.py``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from symbol_vector_pipeline import (
    compose,
    extract_mask,
    extract_outline,
    extract_white,
    trace_to_inner_svg,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
SOURCES = ROOT / "content/editorial/symbol-sources.json"
LEDGER = ROOT / "content/editorial/symbol-decisions.json"
CHECKED = "2026-09-16"

OUTLINE_PATTERN = re.compile(r"emblem|coat|seal|arms|wappen|crest|flag", re.I)


def build(row: dict, color: str) -> Path:
    reference = MEDIA / Path(row["reference_path"]).name
    if not reference.is_file():
        raise SystemExit(f"Missing reference for {row['name_es']}: {reference}")
    mode = row.get("extraction")
    if mode is None:
        mode = (
            "outline"
            if row["entity_type"] == "regimen" or OUTLINE_PATTERN.search(row["title"])
            else "mask"
        )
    from PIL import Image

    image = Image.open(reference)
    if mode == "outline":
        mask = extract_outline(image)
    elif mode == "white":
        mask = extract_white(image)
    else:
        mask = extract_mask(image, "all")
    if not mask.any():
        raise SystemExit(f"Empty trace for {row['name_es']}")
    target = MEDIA / f"{row['uuid']}-symbol-v1.svg"
    inner = trace_to_inner_svg(mask, MEDIA / f"{row['uuid']}-symbol-trace.svg")
    compose(inner, color, target)
    (MEDIA / f"{row['uuid']}-symbol-trace.svg").unlink(missing_ok=True)
    (MEDIA / f"{row['uuid']}-symbol-trace.png").unlink(missing_ok=True)
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--only", default="", help="Comma separated entity UUIDs to rebuild")
    args = parser.parse_args()
    only = {value.strip() for value in args.only.split(",") if value.strip()}

    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    decisions = {row["entity_uuid"]: row for row in ledger}

    built, skipped = [], []
    for row in sources:
        if row["resolution"] == "unresolved":
            skipped.append(row["name_es"])
            continue
        if only and row["uuid"] not in only:
            continue
        entity = entities[row["uuid"]]
        if args.dry_run:
            built.append(row["name_es"])
            continue
        target = build(row, entity.get("color") or "#64748b")
        decision = decisions[row["uuid"]]
        decision.update(
            asset_path=f"Connected/{target.name}",
            status="reviewed",
            style="adapted-symbol",
            selection=row["title"],
            source_title=row["title"],
            source_url=row["source_url"],
            source_author="Wikimedia Commons; Atlas Ideológico · vectorización de la marca documentada",
            source_license="Consulta la referencia original para la licencia; recreación editorial monocroma",
            source_license_url="",
            rights_status="reference_only_disclosed",
            modifications_es=(
                "Vectorización monocroma trazada desde el archivo de referencia citado; "
                "no reproduce el archivo oficial."
            ),
            modifications_en=(
                "Monochrome vector trace taken from the cited reference file; it does not "
                "reproduce the official file."
            ),
            review_note=(
                "Marca real vectorizada y compuesta en la identidad de tarjeta del atlas; "
                "referencia conservada junto al derivado."
            ),
            reviewed_at=CHECKED,
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        )
        built.append(row["name_es"])

    if not args.dry_run:
        LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"built {len(built)} symbol cards, skipped {len(skipped)} without a free reference")
    for name in skipped:
        print("  no free reference:", name)


if __name__ == "__main__":
    main()
