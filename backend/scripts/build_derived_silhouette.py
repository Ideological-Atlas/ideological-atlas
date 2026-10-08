"""Derive the reviewed Adolf Hitler atlas silhouette from a reference portrait.

Image generation refuses this subject (see ``previous_attempts`` in
``content/editorial/silhouette-review.json``), so the card asset is rebuilt locally
from the credited 1938 profile print: the head and shoulders are separated from the
black paper of the print, the shoulders are widened to the card framing, the shirt
collar keeps the white cut of the other cards and the bust is exported in pure black
on transparency.

Run it with a Python that has Pillow, as with ``generate_flags.py``:

    python backend/scripts/build_derived_silhouette.py --source /tmp/profile.jpg
"""

from __future__ import annotations

import argparse
import hashlib
from collections import deque
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "content/fixtures/connected-media"
UUID = "ceab605665615d1c9131432fcc4298b6"

THRESHOLD = 19  # the print is black on black: hair and face float just above the paper
SMOOTH = 5.0
CANVAS = 1254
INK_TOP, INK_HEIGHT, CUT_Y = 68, 1098, 1166
HEAD_WIDTH_RATIO = 0.455  # head width as a share of the canvas, like the approved silhouettes
FLARE_START, FLARE_EDGE = 900, 70
COLLAR_LEVEL = 186
COLLAR_BOX = (150, 880, 660, 1130)
COLLAR_MIN_AREA = 400
EMBLEM_BOX = (540, 1110, 700, 1279)  # tie emblem, retouched out of the stored reference
EMBLEM_DONOR = (540, 960, 700, 1110)


def largest_component(binary: Image.Image) -> Image.Image:
    """Keep the figure: the print and the paper share the same near-black tone."""
    width, height = binary.size
    pixels = binary.load()
    seen = bytearray(width * height)
    best: list[int] = []
    for start in range(width * height):
        if seen[start] or pixels[start % width, start // width] == 0:
            continue
        queue, component = deque([start]), []
        seen[start] = 1
        while queue:
            index = queue.popleft()
            component.append(index)
            x, y = index % width, index // width
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < width and 0 <= ny < height:
                    neighbour = ny * width + nx
                    if not seen[neighbour] and pixels[nx, ny] != 0:
                        seen[neighbour] = 1
                        queue.append(neighbour)
        if len(component) > len(best):
            best = component
    out = Image.new("L", (width, height), 0)
    drawn = out.load()
    for index in best:
        drawn[index % width, index // width] = 255
    return out


def fill_holes(binary: Image.Image) -> Image.Image:
    width, height = binary.size
    work = ImageChops.invert(binary)
    for seed in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        if work.getpixel(seed) == 255:
            ImageDraw.floodfill(work, seed, 128, thresh=1)
    return work.point(lambda v: 0 if v == 128 else 255)


def bust_mask(photo: Image.Image) -> Image.Image:
    ink = photo.filter(ImageFilter.GaussianBlur(1.4)).point(lambda v: 255 if v > THRESHOLD else 0)
    mask = fill_holes(largest_component(ink))
    mask = mask.filter(ImageFilter.MedianFilter(7))
    return mask.filter(ImageFilter.GaussianBlur(SMOOTH)).point(lambda v: 255 if v > 128 else 0)


def collar_cut(photo: Image.Image, mask: Image.Image) -> Image.Image:
    """White shirt and collar of the print, kept as the negative space of the cards."""
    light = photo.filter(ImageFilter.GaussianBlur(2)).point(
        lambda v: 255 if v > COLLAR_LEVEL else 0
    )
    box = Image.new("L", mask.size, 0)
    ImageDraw.Draw(box).rectangle(COLLAR_BOX, fill=255)
    light = ImageChops.multiply(light, ImageChops.multiply(mask, box))
    light = light.filter(ImageFilter.MedianFilter(5))

    width, height = light.size
    pixels = light.load()
    seen = bytearray(width * height)
    kept = Image.new("L", (width, height), 0)
    drawn = kept.load()
    for start in range(width * height):
        if seen[start] or pixels[start % width, start // width] == 0:
            continue
        queue, component = deque([start]), []
        seen[start] = 1
        while queue:
            index = queue.popleft()
            component.append(index)
            x, y = index % width, index // width
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < width and 0 <= ny < height:
                    neighbour = ny * width + nx
                    if not seen[neighbour] and pixels[nx, ny] != 0:
                        seen[neighbour] = 1
                        queue.append(neighbour)
        if len(component) >= COLLAR_MIN_AREA:
            for index in component:
                drawn[index % width, index // width] = 255
    return kept.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MedianFilter(3))


def head_geometry(mask: Image.Image) -> tuple[int, int, int]:
    """Top of the ink plus the left and right edge of the head."""
    top = mask.getbbox()[1]
    ink_bottom = mask.crop((0, 0, mask.width, CUT_Y)).getbbox()[3]
    span = ink_bottom - top
    pixels = mask.load()
    rows = {}
    for y in range(top, ink_bottom):
        xs = [x for x in range(mask.width) if pixels[x, y] > 128]
        if xs:
            rows[y] = (min(xs), max(xs))
    neck_rows = [y for y in rows if top + 0.35 * span < y < top + 0.75 * span]
    neck = min(neck_rows, key=lambda y: rows[y][1] - rows[y][0])
    head_rows = {y: box for y, box in rows.items() if y <= neck}
    left = min(box[0] for box in head_rows.values())
    right = max(box[1] for box in head_rows.values())
    return top, left, right


def compose(mask: Image.Image, collar: Image.Image) -> Image.Image:
    """Centre the head, widen the shoulders and cut the bust flat at the card edge."""
    top, head_left, head_right = head_geometry(mask)
    scale = HEAD_WIDTH_RATIO * CANVAS / (head_right - head_left)
    offset_x = int(CANVAS / 2 - ((head_left + head_right) / 2) * scale)
    crop = mask.crop((0, top, mask.width, CUT_Y))
    size = (int(crop.width * scale), int(crop.height * scale))
    canvas = Image.new("L", (CANVAS, CANVAS), 255)
    canvas.paste(0, (offset_x, INK_TOP), crop.resize(size, Image.LANCZOS))

    draw = ImageDraw.Draw(canvas)
    start = (
        canvas.crop((0, FLARE_START, CANVAS, FLARE_START + 1))
        .point(lambda v: 255 if v < 128 else 0)
        .getbbox()
    )
    if start:
        left, right = start[0], start[2]
        for y in range(FLARE_START, CUT_Y):
            t = (y - FLARE_START) / (CUT_Y - FLARE_START)
            draw.line(
                [
                    (min(left, int(left + (FLARE_EDGE - left) * t)), y),
                    (max(right, int(right + (CANVAS - FLARE_EDGE - right) * t)), y),
                ],
                fill=0,
            )
    collar_scaled = collar.crop((0, top, collar.width, CUT_Y)).resize(size, Image.LANCZOS)
    canvas.paste(255, (offset_x, INK_TOP), collar_scaled.point(lambda v: 255 if v > 128 else 0))
    draw.rectangle([0, CUT_Y, CANVAS, CANVAS], fill=255)
    return canvas.point(lambda v: 0 if v < 128 else 255).convert("RGB")


def transparent(card: Image.Image) -> Image.Image:
    """Card asset for the coloured silhouette treatment: white page becomes alpha."""
    width, height = card.size
    ink = card.convert("L").point(lambda v: 255 if v < 128 else 0)
    background = ImageChops.invert(ink)
    for seed in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        if background.getpixel(seed) == 255:
            ImageDraw.floodfill(background, seed, 128, thresh=1)
    out = card.convert("RGBA")
    out.putalpha(background.point(lambda v: 0 if v == 128 else 255))
    return out


def retouch_emblem(photo: Image.Image) -> Image.Image:
    """Cover the tie emblem so the stored reference carries no insignia."""
    x0, y0, x1, y1 = EMBLEM_BOX
    donor = photo.crop(EMBLEM_DONOR).resize((x1 - x0, y1 - y0))
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(mask).rectangle((0, 6, x1 - x0, y1 - y0), fill=255)
    photo.paste(donor, (x0, y0), mask.filter(ImageFilter.GaussianBlur(4)))
    return photo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="reference portrait")
    parser.add_argument("--out-dir", default=MEDIA, type=Path)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    photo = Image.open(args.source).convert("L")
    reference_path = args.out_dir / f"{UUID}-reference.jpg"
    retouch_emblem(photo.copy()).save(reference_path, quality=92)

    mask = bust_mask(photo)
    card = compose(mask, collar_cut(photo, mask))
    plain_path = args.out_dir / f"{UUID}-silhouette-v3.png"
    card.save(plain_path)
    card_path = args.out_dir / f"{UUID}-silhouette-transparent-v2.png"
    transparent(card).save(card_path)

    for path in (reference_path, plain_path, card_path):
        print(f"{path.name} {hashlib.sha256(path.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
