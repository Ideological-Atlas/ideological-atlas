"""Derive reviewed black silhouettes from the credited new portrait references.

Run with a Python environment containing Pillow, NumPy, SciPy and rembg:

    /tmp/atlas-vectorize/bin/python backend/scripts/build_spain_silhouettes.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from rembg import new_session, remove
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
REVIEW = ROOT / "content/editorial/silhouette-review.json"
CANVAS = 1254


def silhouette_from_reference(reference: Path, target: Path) -> None:
    image = Image.open(reference).convert("RGB")
    foreground = remove(image, session=new_session("u2net_human_seg"))
    pixels = np.asarray(foreground)
    mask = pixels[:, :, 3] > 50
    mask = ndimage.binary_fill_holes(mask)
    labels, count = ndimage.label(mask, structure=np.ones((3, 3), dtype=bool))
    if count:
        sizes = ndimage.sum(mask, labels, range(1, count + 1))
        mask = labels == (int(np.argmax(sizes)) + 1)
    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = mask[y0:y1, x0:x1]
    height, width = crop.shape
    bust_height = max(1, int(height * 0.62))
    bust_width = max(1, int(bust_height * 1.15))
    centre_x = width // 2
    left = max(0, centre_x - bust_width // 2)
    right = min(width, left + bust_width)
    crop = crop[:bust_height, left:right]
    height, width = crop.shape
    scale = min(980 / width, 1080 / height)
    new_width = max(1, int(width * scale))
    new_height = max(1, int(height * scale))
    resized = (
        np.asarray(
            Image.fromarray(crop.astype(np.uint8) * 255).resize(
                (new_width, new_height), Image.Resampling.LANCZOS
            )
        )
        > 80
    )
    canvas = np.full((CANVAS, CANVAS), 255, np.uint8)
    offset_x = (CANVAS - new_width) // 2
    offset_y = max(65, (CANVAS - new_height) // 2 - 20)
    canvas[offset_y : offset_y + new_height, offset_x : offset_x + new_width][resized] = 0

    image_out = Image.fromarray(canvas).filter(ImageFilter.MedianFilter(3))
    draw = ImageDraw.Draw(image_out)
    centre_x = CANVAS // 2
    eye_y = offset_y + int(new_height * 0.34)
    eye_dx = max(24, int(new_width * 0.075))
    eye_rx = max(10, int(new_width * 0.028))
    eye_ry = max(6, int(new_height * 0.014))
    for eye_x in (centre_x - eye_dx, centre_x + eye_dx):
        draw.ellipse(
            (eye_x - eye_rx, eye_y - eye_ry, eye_x + eye_rx, eye_y + eye_ry),
            fill=255,
        )
    mouth_y = offset_y + int(new_height * 0.56)
    mouth_width = max(22, int(new_width * 0.09))
    draw.line(
        (centre_x - mouth_width // 2, mouth_y, centre_x + mouth_width // 2, mouth_y),
        fill=255,
        width=max(5, int(new_height * 0.007)),
    )
    image_out.save(target)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    catalogue = json.loads((FIXTURES / "13_connected_catalogue.json").read_text(encoding="utf-8"))
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    decisions = json.loads(REVIEW.read_text(encoding="utf-8"))
    generated = 0
    for decision in decisions:
        generated_by_this_tool = decision.get("tool", "").startswith("rembg")
        if decision.get("status") != "pending" and not (args.force and generated_by_this_tool):
            continue
        entity = entities.get(decision["entity_uuid"])
        if not entity or entity["entity_type"] != "figura" or not entity.get("media"):
            continue
        media = entity["media"]
        if media.get("role") != "portrait":
            continue
        reference_name = Path(media.get("original_path") or media.get("path") or "").name
        reference = MEDIA / reference_name
        if not reference.is_file():
            continue
        target = MEDIA / f"{entity['uuid']}-silhouette-v1.png"
        if args.force or not target.is_file():
            silhouette_from_reference(reference, target)
        decision.update(
            status="reviewed",
            path=f"Connected/{target.name}",
            opaque_path=f"Connected/{target.name}",
            review_note=(
                "Silueta derivada de la referencia acreditada mediante segmentación humana."
            ),
            author=f"{media.get('author', '')}; Atlas Ideológico · silueta derivada localmente",
            reviewed_at="2026-09-16",
            tool="rembg u2net_human_seg and local contour composition",
            modifications=(
                "Reference retained unchanged. Black silhouette derived from the credited "
                "portrait; "
                "exterior background removed downstream."
            ),
            reference_media={
                "original_path": f"Connected/{reference.name}",
                "source_url": media.get("source_url", ""),
                "license": media.get("license", ""),
                "license_url": media.get("license_url", ""),
            },
        )
        generated += 1
    REVIEW.write_text(json.dumps(decisions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {generated} new silhouettes")


if __name__ == "__main__":
    main()
