"""Vectorisation core for the adapted-symbol cards.

The cards are monochrome vectorisations of the documented real mark, composed in the
atlas card identity (categorical colour, dark overlay, two soft highlight circles and
the ivory baseline). Two extraction modes are used:

* ``extract_mask`` for logos and wordmarks: the solid shapes of the mark.
* ``extract_outline`` for coats of arms, seals and flags: the drawn contours so the
  internal details of a heraldic emblem survive at card size.

Requires ``numpy``, ``scipy``, ``Pillow`` and ``vtracer``; see
``backend/scripts/requirements-symbols.txt``.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import vtracer
from PIL import Image, ImageFilter
from scipy import ndimage

IVORY = "#fff8e8"
OVERLAY = "#101827"


def distance(array: np.ndarray, color) -> np.ndarray:
    return np.sqrt(np.sum((array.astype(float) - np.array(color, float)) ** 2, axis=2))


def label_components(mask: np.ndarray) -> tuple[np.ndarray, int]:
    return ndimage.label(mask, structure=np.ones((3, 3)))


def _downscale(image: Image.Image, max_dimension: int) -> Image.Image:
    if max(image.size) <= max_dimension:
        return image
    factor = max_dimension / max(image.size)
    return image.resize(
        (max(1, int(image.width * factor)), max(1, int(image.height * factor))),
        Image.Resampling.LANCZOS,
    )


def _foreground(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Separate the mark from a white page or from a flat coloured backdrop."""
    opaque = alpha > 40
    near_white = (rgb.min(axis=2) > 232) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 28)
    white_share = float((opaque & near_white).sum()) / max(1, int(opaque.sum()))
    coloured_share = float((opaque & ~near_white).sum()) / max(1, int(opaque.sum()))
    if white_share > 0.15 and coloured_share > 0.20:
        return opaque & ~near_white
    if (alpha < 20).mean() > 0.04:
        return opaque & (alpha >= 20)
    edge = np.concatenate([rgb[0, :, :], rgb[-1, :, :], rgb[:, 0, :], rgb[:, -1, :]], axis=0)
    return distance(rgb, np.median(edge, axis=0)) > 38


def extract_mask(image: Image.Image, focus: str = "all") -> np.ndarray:
    """Solid silhouettes of a logo, cropping and centring the mark on a 1400x800 page."""
    image = _downscale(image.convert("RGBA"), 2200)
    pixels = np.asarray(image).astype(np.uint8)
    rgb = pixels[:, :, :3].astype(np.int16)
    alpha = pixels[:, :, 3]
    height, width = alpha.shape
    base = _foreground(rgb, alpha)

    # A big solid rectangle is often the plate behind the mark: keep its contents instead.
    labels, _ = label_components(base)
    remove = np.zeros_like(base)
    extracted = np.zeros_like(base)
    for index, box in enumerate(ndimage.find_objects(labels), 1):
        if box is None:
            continue
        component = labels[box] == index
        area = int(component.sum())
        y0, y1 = box[0].start, box[0].stop
        x0, x1 = box[1].start, box[1].stop
        fill = area / max(1, (y1 - y0) * (x1 - x0))
        if (
            fill > 0.90
            and (y1 - y0) * (x1 - x0) > 0.03 * height * width
            and (x1 - x0) > 0.18 * width
            and (y1 - y0) > 0.18 * height
        ):
            sub = pixels[y0:y1, x0:x1]
            opaque = sub[:, :, 3] > 40
            colours = sub[:, :, :3][opaque]
            if len(colours):
                inner = distance(sub[:, :, :3], np.median(colours, axis=0)) > 45
                if 0.01 < inner.mean() < 0.45:
                    remove[box] |= component
                    extracted[box] |= inner
    if remove.any():
        base = (base & ~remove) | extracted

    labels, _ = label_components(base)
    components = []
    for index, box in enumerate(ndimage.find_objects(labels), 1):
        if box is None:
            continue
        area = int((labels[box] == index).sum())
        if area < max(8, base.size * 0.000008):
            continue
        components.append((index, area, box))
    if not components:
        return np.zeros_like(base)
    keep = [max(components, key=lambda item: item[1])] if focus == "largest" else components
    mask = np.zeros_like(base)
    for index, _, box in keep:
        mask[box] |= labels[box] == index

    ys, xs = np.where(mask)
    if not len(xs):
        return mask
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    pad = max(4, int(max(y1 - y0, x1 - x0) * 0.04))
    y0, y1 = max(0, y0 - pad), min(height, y1 + pad)
    x0, x1 = max(0, x0 - pad), min(width, x1 + pad)
    crop = mask[y0:y1, x0:x1]
    page = np.full((800, 1400), 255, np.uint8)
    crop_height, crop_width = crop.shape
    factor = min(1280 / crop_width, 720 / crop_height)
    new_width, new_height = max(1, int(crop_width * factor)), max(1, int(crop_height * factor))
    resized = (
        np.asarray(
            Image.fromarray((crop * 255).astype(np.uint8)).resize(
                (new_width, new_height), Image.Resampling.LANCZOS
            )
        )
        > 80
    )
    offset_y, offset_x = (800 - new_height) // 2, (1400 - new_width) // 2
    page[offset_y : offset_y + new_height, offset_x : offset_x + new_width][resized] = 0
    return np.asarray(Image.fromarray(page).filter(ImageFilter.MedianFilter(3)))


def extract_white(image: Image.Image, focus: str = "all") -> np.ndarray:
    """Keep the light artwork of a logo drawn in white over a coloured backdrop."""
    image = _downscale(image.convert("RGB"), 2200)
    rgb = np.asarray(image).astype(np.int16)
    base = rgb.min(axis=2) > 190
    return _page_from_mask(base)


def _page_from_mask(base: np.ndarray, focus: str = "all") -> np.ndarray:
    height, width = base.shape
    labels, _ = label_components(base)
    components = []
    for index, box in enumerate(ndimage.find_objects(labels), 1):
        if box is None:
            continue
        area = int((labels[box] == index).sum())
        if area < max(8, base.size * 0.000008):
            continue
        components.append((index, area, box))
    if not components:
        return np.zeros_like(base)
    keep = [max(components, key=lambda item: item[1])] if focus == "largest" else components
    mask = np.zeros_like(base)
    for index, _, box in keep:
        mask[box] |= labels[box] == index
    ys, xs = np.where(mask)
    if not len(xs):
        return mask
    y0, y1 = ys.min(), ys.max() + 1
    x0, x1 = xs.min(), xs.max() + 1
    pad = max(4, int(max(y1 - y0, x1 - x0) * 0.04))
    y0, y1 = max(0, y0 - pad), min(height, y1 + pad)
    x0, x1 = max(0, x0 - pad), min(width, x1 + pad)
    crop = mask[y0:y1, x0:x1]
    page = np.full((800, 1400), 255, np.uint8)
    crop_height, crop_width = crop.shape
    factor = min(1280 / crop_width, 720 / crop_height)
    new_width, new_height = max(1, int(crop_width * factor)), max(1, int(crop_height * factor))
    resized = (
        np.asarray(
            Image.fromarray((crop * 255).astype(np.uint8)).resize(
                (new_width, new_height), Image.Resampling.LANCZOS
            )
        )
        > 80
    )
    offset_y, offset_x = (800 - new_height) // 2, (1400 - new_width) // 2
    page[offset_y : offset_y + new_height, offset_x : offset_x + new_width][resized] = 0
    return np.asarray(Image.fromarray(page).filter(ImageFilter.MedianFilter(3)))


def extract_outline(image: Image.Image, focus: str = "all") -> np.ndarray:
    """Drawn contours of an emblem, so heraldic interior detail survives."""
    image = _downscale(image.convert("RGBA"), 1800)
    pixels = np.asarray(image).astype(np.uint8)
    rgb = pixels[:, :, :3].astype(np.int16)
    alpha = pixels[:, :, 3]
    opaque = alpha > 35
    near_white = (rgb.min(axis=2) > 230) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 30)
    white_share = float((opaque & near_white).sum()) / max(1, int(opaque.sum()))
    coloured_share = float((opaque & ~near_white).sum()) / max(1, int(opaque.sum()))
    if white_share > 0.15 and coloured_share > 0.20:
        base = opaque & ~near_white
    elif alpha.min() < 30:
        base = (opaque & ~near_white) if coloured_share > 0.02 else opaque
    else:
        edge = np.concatenate([rgb[0, :, :], rgb[-1, :, :], rgb[:, 0, :], rgb[:, -1, :]], axis=0)
        base = distance(rgb, np.median(edge, axis=0)) > 38

    labels, count = label_components(base)
    if count:
        sizes = ndimage.sum(base, labels, range(1, count + 1))
        keep = np.argsort(sizes)[-min(8, count) :] + 1
        base = np.isin(labels, keep)
    ys, xs = np.where(base)
    if not len(xs):
        return np.zeros(base.shape, dtype=np.uint8)
    pad = max(6, int(max(ys.max() - ys.min(), xs.max() - xs.min()) * 0.04))
    y0, y1 = max(0, ys.min() - pad), min(base.shape[0], ys.max() + 1 + pad)
    x0, x1 = max(0, xs.min() - pad), min(base.shape[1], xs.max() + 1 + pad)
    sub = base[y0:y1, x0:x1]
    gray = np.asarray(image.convert("L")).astype(np.float32)[y0:y1, x0:x1]
    gradient_x = ndimage.sobel(gray, axis=1)
    gradient_y = ndimage.sobel(gray, axis=0)
    magnitude = np.hypot(gradient_x, gradient_y)
    inner = magnitude > max(18, float(np.percentile(magnitude, 82)))
    boundary = sub & ~ndimage.binary_erosion(sub, structure=np.ones((3, 3), bool), iterations=2)
    edges = boundary | (inner & ndimage.binary_dilation(sub, iterations=2))
    edges = ndimage.binary_dilation(edges, iterations=2)
    labels, count = label_components(edges)
    if count:
        sizes = ndimage.sum(edges, labels, range(1, count + 1))
        edges = np.isin(labels, np.where(sizes >= 8)[0] + 1)
    canvas = np.full((800, 1400), 255, np.uint8)
    height, width = edges.shape
    factor = min(1280 / width, 720 / height)
    new_width, new_height = max(1, int(width * factor)), max(1, int(height * factor))
    small = (
        np.asarray(
            Image.fromarray(edges.astype(np.uint8) * 255).resize(
                (new_width, new_height), Image.Resampling.NEAREST
            )
        )
        > 80
    )
    offset_y, offset_x = (800 - new_height) // 2, (1400 - new_width) // 2
    canvas[offset_y : offset_y + new_height, offset_x : offset_x + new_width][small] = 0
    return canvas


def trace_to_inner_svg(mask: np.ndarray, path: Path) -> str:
    """Trace a binary mask with vtracer and return the inner markup."""
    png = path.with_suffix(".png")
    Image.fromarray(mask).save(png)
    vtracer.convert_image_to_svg_py(
        str(png),
        str(path),
        colormode="binary",
        hierarchical="stacked",
        mode="spline",
        filter_speckle=8,
        corner_threshold=60,
        length_threshold=4,
        path_precision=2,
    )
    source = path.read_text(encoding="utf-8")
    source = re.sub(r"<\?xml[^>]*>\s*", "", source)
    source = re.sub(r"<!--.*?-->\s*", "", source, flags=re.S)
    source = re.sub(r'\swidth="[^"]+"|\sheight="[^"]+"', "", source, count=2)
    return re.sub(r'fill="#[0-9A-Fa-f]{6}"', "", source)


def compose(inner_svg: str, color: str, out: Path) -> None:
    """Place the traced mark on the atlas card background."""
    match = re.search(r'viewBox="([^"]+)"', inner_svg)
    view_box = match.group(1) if match else "0 0 1400 800"
    _x0, _y0, width, height = (float(value) for value in re.split(r"[ ,]+", view_box))
    scale = min(300 / width, 180 / height)
    draw_width, draw_height = width * scale, height * scale
    x = (600 - draw_width) / 2
    y = 175 - draw_height / 2
    body = re.sub(r"^<svg[^>]*>", "", inner_svg, flags=re.S)
    body = re.sub(r"</svg>\s*$", "", body, flags=re.S)
    out.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 360">'
        f'<rect width="600" height="360" fill="{color}"/>'
        f'<rect width="600" height="360" fill="{OVERLAY}" opacity=".4"/>'
        '<circle cx="520" cy="10" r="220" fill="white" opacity=".04"/>'
        '<circle cx="35" cy="365" r="240" fill="white" opacity=".05"/>'
        f'<g transform="translate({x:.3f} {y:.3f}) scale({scale:.6f})" '
        f'fill="{IVORY}" fill-rule="evenodd">{body}</g>'
        f'<path d="M236 306h128" stroke="{IVORY}" stroke-width="2" opacity=".45"/></svg>\n',
        encoding="utf-8",
    )
