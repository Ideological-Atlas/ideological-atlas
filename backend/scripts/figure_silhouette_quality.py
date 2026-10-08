"""Score how well a silhouette reads as the person at card size.

The atlas cards are flat black busts; a good one keeps a handful of small white cuts on
the face (eyes, glasses, nose, mouth) and never a large white blob. This module turns that
into a number so a batch can pick the best candidate without a human in the loop, and it
is also used to flag cards that need a new attempt.
"""

from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

MIN_DETAIL_PX = 120
MAX_LARGEST_DETAIL_SHARE = 0.035
MIN_WHITE_SHARE = 0.006
MAX_WHITE_SHARE = 0.09
TARGET_FILL = 0.62


def measure(path) -> dict:
    image = Image.open(path).convert("RGBA")
    pixels = np.asarray(image)
    if pixels[:, :, 3].min() < 255:
        backdrop = Image.new("RGBA", image.size, (255, 255, 255, 255))
        backdrop.alpha_composite(image)
        image = backdrop
    gray = np.asarray(image.convert("L")).astype(np.float32)
    ink = gray < 128
    if ink.mean() > 0.5:  # white figure on black page
        ink = ~ink
    labels, count = ndimage.label(ink, structure=np.ones((3, 3)))
    if not count:
        return {"score": -1.0, "reason": "empty"}
    sizes = ndimage.sum(ink, labels, range(1, count + 1))
    ink = labels == (int(np.argmax(sizes)) + 1)
    mass = ndimage.binary_fill_holes(ink)
    ys, xs = np.where(mass)
    if not len(xs):
        return {"score": -1.0, "reason": "empty"}
    top, bottom = int(ys.min()), int(ys.max())
    left, right = int(xs.min()), int(xs.max())
    box = max(1, (bottom - top + 1) * (right - left + 1))
    fill = float(mass.sum()) / box
    details = mass & ~ink
    face_bottom = top + int((bottom - top) * 0.58)
    facial, largest, white = 0, 0, 0
    if details.any():
        labels, count = ndimage.label(details, structure=np.ones((3, 3)))
        for index, slice_ in enumerate(ndimage.find_objects(labels), 1):
            if slice_ is None:
                continue
            area = int((labels[slice_] == index).sum())
            if area < MIN_DETAIL_PX:
                continue
            white += area
            largest = max(largest, area)
            centroid_y = (slice_[0].start + slice_[0].stop) / 2
            if centroid_y <= face_bottom:
                facial += 1
    white_share = white / box
    largest_share = largest / box
    score = 0.0
    score += min(facial, 6) / 6 * 0.5
    score += 0.25 if MIN_WHITE_SHARE <= white_share <= MAX_WHITE_SHARE else 0.0
    score += 0.15 if largest_share <= MAX_LARGEST_DETAIL_SHARE else 0.0
    score += 0.1 * max(0.0, 1 - abs(fill - TARGET_FILL) / 0.25)
    return {
        "score": round(score, 3),
        "facial_details": facial,
        "white_share": round(white_share, 4),
        "largest_detail_share": round(largest_share, 4),
        "fill": round(fill, 3),
    }


def is_acceptable(path) -> bool:
    metrics = measure(path)
    return (
        metrics["score"] >= 0.7
        and metrics["facial_details"] >= 4
        and metrics["largest_detail_share"] <= MAX_LARGEST_DETAIL_SHARE
        and MIN_WHITE_SHARE <= metrics["white_share"] <= MAX_WHITE_SHARE
    )
