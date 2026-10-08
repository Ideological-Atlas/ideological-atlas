"""Record the reviewed image_gen silhouettes in the editorial ledger.

Input is a JSON list of ``{uuid, name, traits, attempts}`` produced from the generation
run. The ledger keeps the exact prompt, the reviewed identity traits and the path of the
opaque silhouette that the transparency step consumes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
LEDGER = ROOT / "content/editorial/silhouette-review.json"
CHECKED = "2026-09-16"

PROMPT = (
    "Use case: scientific-educational. Asset type: neutral political encyclopedia atlas avatar. "
    "Image 1 is the exact identity reference photograph of {name}; an approved atlas silhouette is "
    "style reference only, not identity. Create ONE square black silhouette bust. Preserve the "
    "actual identity: {traits}. The ENTIRE head, face and skin must be one continuous SOLID BLACK "
    "mass; never draw the face, cheeks, forehead or nose in white. Allow only 3-5 small white "
    "negative-space cuts for brows, nose, mouth and collar. Pure black #000000 on pure white "
    "#ffffff, centered square canvas, full head and shoulders, 10% white safety padding, flat "
    "bottom. Crisp flat paper-cut editorial style, legible at 64 pixels. No stencil, no engraving, "
    "no white facial or beard patches, no grey, shading, gradients, texture, photo detail, text, "
    "badges, logos, medals, insignia, slogans or invented features. Remove background clutter and "
    "hands. Neutral documentary identification only; likeness and actual proportions are more "
    "important than forcing a profile."
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", help="JSON list with uuid, name, traits and attempts")
    parser.add_argument("--tool", default="built-in image_gen")
    parser.add_argument("--model", default="")
    args = parser.parse_args()

    results = json.loads(Path(args.results).read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    entries = {row["entity_uuid"]: row for row in ledger}
    registered = []
    for result in results:
        uuid = result["uuid"]
        entry = entries[uuid]
        opaque = MEDIA / f"{uuid}-silhouette-v1.png"
        if not opaque.is_file():
            raise SystemExit(f"Missing opaque silhouette for {result['name']}")
        reference_author = (entry.get("author") or "").split(";")[0].strip()
        entry.update(
            name=result["name"],
            path=f"Connected/{uuid}-silhouette-transparent-v3.png",
            opaque_path=f"Connected/{opaque.name}",
            status="reviewed",
            tool=args.tool + (f" ({args.model})" if args.model else ""),
            reviewed_at=CHECKED,
            prompt=PROMPT.format(name=result["name"], traits=result["traits"]),
            review_note=(
                f"Silueta generada con la herramienta integrada de imagen y revisada visualmente: "
                f"cara sólida en negro, fondo blanco y detalles en {result['traits']}."
                + (f" Intentos: {result['attempts']}." if result.get("attempts") else "")
            ),
            author=(
                (reference_author or "Wikimedia Commons")
                + "; silhouette: Atlas Ideológico with AI image generation"
            ),
            modifications=(
                "AI-assisted editorial black silhouette derived from the credited reference. "
                "Not a photograph; no endorsement implied. Original reference retained unchanged."
            ),
            sha256=hashlib.sha256(opaque.read_bytes()).hexdigest(),
        )
        entry.pop("alpha_review", None)
        registered.append(result["name"])

    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"registered {len(registered)} generated silhouettes")


if __name__ == "__main__":
    main()
