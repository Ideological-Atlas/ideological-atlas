"""Turn a generated portrait into the flat editorial silhouette of the atlas.

The generator is asked for a flat black bust on white, but it sometimes returns the
inverted polarity or a much more detailed ink drawing. This step normalises polarity,
keeps the largest figure as one solid mass and preserves only the significant enclosed
white details (spectacles, eyes, collar), which is the approved paper-cut identity.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
CANVAS = 1254
DETAIL_RATIO = 0.00035
# Approved cards keep their interior white cuts below ~5% of the figure box; anything
# larger is a white face or a white garment mass and would break the flat identity.
DETAIL_MAX_RATIO = 0.06
# Some renders are stencil-like: the face is left white and the outline is open at the
# neck, so the solid mass is recovered by sealing the silhouette before filling it.
SEAL_ITERATIONS = 14


def normalize(source: Image.Image) -> Image.Image:
    rgba = source.convert("RGBA")
    if np.asarray(rgba)[:, :, 3].min() < 255:
        backdrop = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        backdrop.alpha_composite(rgba)
        rgba = backdrop
    gray = np.asarray(rgba.convert("L")).astype(np.float32)
    ink, mass = choose_ink_and_mass(gray)
    if not mass.any():
        raise SystemExit("Generated image has no figure")
    ys, xs = np.where(mass)
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    bbox_area = int((y1 - y0) * (x1 - x0))
    # Interior white detail: keep only areas small enough to read as a paper-cut line.
    details = ndimage.binary_fill_holes(ink) & ~ink
    if details.any():
        labels, count = ndimage.label(details, structure=np.ones((3, 3)))
        if count:
            sizes = ndimage.sum(details, labels, range(1, count + 1))
            keep = (
                np.where(
                    (sizes >= DETAIL_RATIO * details.size) & (sizes <= DETAIL_MAX_RATIO * bbox_area)
                )[0]
                + 1
            )
            details = np.isin(labels, keep)
    person = mass & ~details
    pad = max(6, int(max(y1 - y0, x1 - x0) * 0.06))
    y0, y1 = max(0, y0 - pad), min(mass.shape[0], y1 + pad)
    x0, x1 = max(0, x0 - pad), min(mass.shape[1], x1 + pad)
    crop = person[y0:y1, x0:x1]
    side = max(crop.shape)
    canvas = np.zeros((side, side), bool)
    offset_y = (side - crop.shape[0]) // 2
    offset_x = (side - crop.shape[1]) // 2
    canvas[offset_y : offset_y + crop.shape[0], offset_x : offset_x + crop.shape[1]] = crop
    page = np.full((side, side), 255, np.uint8)
    page[canvas] = 0
    image = Image.fromarray(page).filter(ImageFilter.MedianFilter(3))
    return image.resize((CANVAS, CANVAS), Image.Resampling.LANCZOS)


def clean_ink(gray: np.ndarray) -> np.ndarray:
    ink = gray < otsu_threshold(gray)
    labels, count = ndimage.label(ink, structure=np.ones((3, 3)))
    if count:
        sizes = ndimage.sum(ink, labels, range(1, count + 1))
        threshold = max(0.08 * float(sizes.max()), 0.0004 * ink.size)
        ink = np.isin(labels, np.where(sizes >= threshold)[0] + 1)
    return ink


def choose_ink_and_mass(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pick polarity and silhouette style that best match an atlas card.

    The render may be black on white or white on black, and it may be a flat silhouette or
    an open stencil whose face is left white. The atlas figure is a solid mass that fills
    most of its box, keeps a white margin on top and reaches the bottom of the canvas.
    """
    height, _width = gray.shape
    best = None
    for invert in (False, True):
        candidate = 255 - gray if invert else gray
        ink = clean_ink(candidate)
        if not ink.any():
            continue
        plain = ndimage.binary_fill_holes(ink)
        sealed = ndimage.binary_closing(ink, structure=np.ones((3, 3)), iterations=SEAL_ITERATIONS)
        sealed = ndimage.binary_fill_holes(sealed)
        sealed = ndimage.binary_erosion(
            sealed, structure=np.ones((3, 3)), iterations=SEAL_ITERATIONS
        )
        sealed = ndimage.binary_fill_holes(sealed | ink)
        for mass in (plain, sealed):
            ys, xs = np.where(mass)
            if not len(xs):
                continue
            score = abs(fill_ratio(mass) - 0.65)
            score += 0.6 if ys.min() <= 2 else 0.0
            score += 0.4 if mass.mean() > 0.8 else 0.0
            score += 0.1 if ys.max() >= height - 3 else 0.0
            if best is None or score < best[0]:
                best = (score, ink, mass)
    if best is None:
        empty = np.zeros_like(gray, bool)
        return empty, empty
    return best[1], best[2]


def fill_ratio(mask: np.ndarray) -> float:
    ys, xs = np.where(mask)
    if not len(xs):
        return 0.0
    box = (ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1)
    return float(mask.sum()) / max(1, box)


def choose_mass(ink: np.ndarray) -> np.ndarray:
    """Pick between the drawn shape and its sealed version.

    A flat silhouette already fills its box; a stencil leaves the face open, so the sealed
    version (closed, filled and eroded back) is the one that matches a solid bust.
    """
    plain = ndimage.binary_fill_holes(ink)
    sealed = ndimage.binary_closing(ink, structure=np.ones((3, 3)), iterations=SEAL_ITERATIONS)
    sealed = ndimage.binary_fill_holes(sealed)
    sealed = ndimage.binary_erosion(sealed, structure=np.ones((3, 3)), iterations=SEAL_ITERATIONS)
    sealed = ndimage.binary_fill_holes(sealed | ink)
    candidates = [plain, sealed]
    return min(candidates, key=lambda mask: abs(fill_ratio(mask) - 0.65))


def otsu_threshold(gray: np.ndarray) -> float:
    """Split ink from paper robustly when the generated render is not pure black/white."""
    histogram = np.bincount(gray.astype(np.uint8).ravel(), minlength=256).astype(float)
    total = histogram.sum()
    if total == 0:
        return 128.0
    levels = np.arange(256)
    weight_background = np.cumsum(histogram)
    weight_foreground = total - weight_background
    valid = (weight_background > 0) & (weight_foreground > 0)
    cumulative_mean = np.cumsum(histogram * levels)
    mean_background = np.divide(
        cumulative_mean, weight_background, out=np.zeros(256), where=weight_background > 0
    )
    mean_foreground = np.divide(
        (cumulative_mean[-1] - cumulative_mean),
        weight_foreground,
        out=np.zeros(256),
        where=weight_foreground > 0,
    )
    variance = weight_background * weight_foreground * (mean_background - mean_foreground) ** 2
    variance[~valid] = -1
    return float(np.argmax(variance)) or 128.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", nargs="+", help="Generated PNGs: <uuid>.png")
    parser.add_argument("--outdir", default=str(MEDIA))
    args = parser.parse_args()
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for source in args.sources:
        path = Path(source)
        uuid = path.stem
        target = outdir / f"{uuid}-silhouette-v1.png"
        normalize(Image.open(path)).save(target)
        written.append(str(target))
    print(json.dumps({"written": written}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
