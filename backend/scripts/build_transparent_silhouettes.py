"""Remove the exterior background from reviewed silhouettes while keeping white details."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
REVIEW = ROOT / "content/editorial/silhouette-review.json"


def transparent_asset(source: Path, target: Path) -> tuple[int, int]:
    image = Image.open(source).convert("RGB")
    pixels = np.asarray(image)
    luminance = pixels.mean(axis=2)
    ink = luminance < 140
    # Close small openings around collars and shoulders before filling.
    person = ndimage.binary_closing(ink, structure=np.ones((3, 3), dtype=bool), iterations=7)
    person = ndimage.binary_fill_holes(person)
    person = ndimage.binary_dilation(person, iterations=2) | ink
    alpha = (person * 255).astype(np.uint8)
    white = luminance >= 225
    rgb = np.zeros_like(pixels)
    rgb[white] = 255
    rgba = np.dstack([rgb, alpha])
    Image.fromarray(rgba, "RGBA").save(target)
    return int((~person).sum()), int((person & white).sum())


def main() -> None:
    decisions = json.loads(REVIEW.read_text(encoding="utf-8"))
    for decision in decisions:
        if decision.get("status") != "reviewed":
            continue
        source_path = decision.get("opaque_path") or decision["path"]
        source_candidate = FIXTURES / "connected-media" / Path(source_path).name
        if "transparent" in source_candidate.name or not source_candidate.is_file():
            candidates = sorted(
                (
                    path
                    for path in MEDIA.glob(f"{decision['entity_uuid']}-silhouette-v*.png")
                    if "transparent" not in path.name
                ),
                key=lambda path: path.stat().st_mtime,
                reverse=True,
            )
            if not candidates:
                raise SystemExit(f"Missing opaque silhouette source: {decision['name']}")
            source_candidate = candidates[0]
        source = source_candidate
        target = MEDIA / f"{decision['entity_uuid']}-silhouette-transparent-v3.png"
        transparent, white_details = transparent_asset(source, target)
        decision["opaque_path"] = f"Connected/{source.name}"
        decision["path"] = f"Connected/{target.name}"
        decision["alpha_review"] = {
            "status": "reviewed",
            "background_method": "closed subject mask preserving enclosed white details",
            "transparent_pixels": transparent,
            "white_detail_pixels": white_details,
        }
        decision["modifications"] = (
            "Reference retained unchanged. Silhouette exterior made transparent while preserving "
            "the black silhouette and enclosed white details."
        )
    REVIEW.write_text(json.dumps(decisions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Built {len(decisions)} transparent silhouettes")


if __name__ == "__main__":
    main()
