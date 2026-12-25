"""Draw the geometric Adolf Hitler portrait of the atlas from hand-placed polygons.

Image generation refused this subject (see ``previous_attempts`` in
``content/editorial/silhouette-review.json``), so the bust is drawn here instead: every
shape is a flat black or white polygon placed over the credited 1937 photograph, in the
approved geometric style of the other figures. It carries no insignia.

Run it with a Python that has Pillow, as with ``generate_flags.py``:

    python backend/scripts/draw_geometric_portrait.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
UUID = "ceab605665615d1c9131432fcc4298b6"
OUTPUT = ROOT / f"content/fixtures/connected-media/{UUID}-silhouette-geometric-v5.png"

BLACK, WHITE = 0, 255
WIDTH, HEIGHT = 1105, 1423
SUPERSAMPLING = 4
MARGIN = 0.055

# Coordinates are pixels of the 960 x 1279 reference photograph; the first shape is the outline.
SHAPES: list[tuple[int, list[tuple[int, int]]]] = [
    # bust
    (
        BLACK,
        [
            (205, 805),
            (207, 665),
            (172, 602),
            (146, 522),
            (140, 458),
            (158, 424),
            (190, 408),
            (182, 330),
            (172, 250),
            (184, 192),
            (228, 136),
            (300, 84),
            (392, 42),
            (482, 25),
            (574, 38),
            (655, 74),
            (720, 130),
            (760, 205),
            (786, 275),
            (806, 342),
            (826, 396),
            (818, 442),
            (808, 484),
            (814, 552),
            (800, 625),
            (787, 725),
            (770, 805),
            (745, 866),
            (704, 900),
            (640, 945),
            (690, 1090),
            (820, 1140),
            (952, 1204),
            (880, 1330),
            (700, 1425),
            (560, 1482),
            (430, 1478),
            (150, 1352),
            (24, 1212),
            (-28, 1052),
            (100, 955),
        ],
    ),
    # face
    (
        WHITE,
        [
            (362, 150),
            (470, 133),
            (560, 138),
            (652, 168),
            (712, 204),
            (746, 268),
            (772, 350),
            (806, 402),
            (799, 444),
            (788, 486),
            (796, 552),
            (780, 650),
            (766, 740),
            (746, 808),
            (720, 860),
            (690, 880),
            (620, 890),
            (520, 862),
            (402, 806),
            (338, 728),
            (308, 640),
            (302, 452),
            (326, 396),
            (336, 410),
            (350, 338),
            (366, 344),
            (392, 268),
            (370, 228),
            (376, 196),
        ],
    ),
    # jaw and cheek shadow
    (
        BLACK,
        [
            (300, 540),
            (346, 662),
            (424, 768),
            (548, 842),
            (470, 846),
            (395, 808),
            (330, 730),
            (300, 640),
        ],
    ),
    (BLACK, [(430, 640), (478, 742), (560, 812), (470, 770)]),
    # ear
    (
        WHITE,
        [
            (160, 462),
            (186, 438),
            (240, 448),
            (284, 476),
            (290, 560),
            (286, 622),
            (262, 648),
            (234, 638),
            (204, 598),
            (178, 538),
        ],
    ),
    (
        BLACK,
        [
            (192, 468),
            (228, 476),
            (270, 510),
            (236, 524),
            (264, 562),
            (270, 590),
            (224, 582),
            (200, 532),
        ],
    ),
    # neck
    (WHITE, [(222, 700), (286, 676), (318, 762), (394, 850), (452, 918), (330, 872), (222, 806)]),
    # shirt and tie gaps
    (
        WHITE,
        [
            (203, 812),
            (310, 884),
            (452, 936),
            (550, 990),
            (526, 1108),
            (516, 1196),
            (380, 1072),
            (190, 862),
        ],
    ),
    (WHITE, [(630, 956), (576, 998), (616, 1108), (632, 1130), (640, 1010)]),
    (
        WHITE,
        [(530, 1128), (554, 1162), (520, 1290), (504, 1440), (440, 1300), (400, 1130), (514, 1214)],
    ),
    (
        WHITE,
        [(618, 1124), (588, 1164), (620, 1290), (632, 1452), (668, 1438), (654, 1280), (638, 1140)],
    ),
    # lapels
    (
        WHITE,
        [
            (98, 985),
            (154, 1090),
            (96, 1122),
            (190, 1200),
            (300, 1420),
            (166, 1208),
            (58, 1116),
            (124, 1080),
        ],
    ),
    (
        WHITE,
        [
            (716, 1130),
            (764, 1214),
            (734, 1250),
            (768, 1284),
            (722, 1412),
            (742, 1294),
            (702, 1254),
            (732, 1216),
        ],
    ),
    # eyebrows
    (
        BLACK,
        [
            (482, 402),
            (526, 364),
            (592, 352),
            (652, 366),
            (690, 392),
            (680, 442),
            (660, 460),
            (652, 408),
            (588, 382),
            (530, 388),
        ],
    ),
    (BLACK, [(710, 392), (752, 374), (796, 392), (802, 412), (758, 402), (714, 424)]),
    # eyes
    (
        BLACK,
        [
            (466, 452),
            (520, 416),
            (572, 402),
            (612, 408),
            (646, 446),
            (604, 426),
            (598, 442),
            (578, 452),
            (556, 440),
            (552, 424),
            (518, 434),
        ],
    ),
    (WHITE, [(564, 412), (582, 414), (574, 426)]),
    (
        BLACK,
        [
            (706, 452),
            (744, 424),
            (780, 428),
            (798, 450),
            (784, 484),
            (774, 448),
            (768, 462),
            (750, 466),
            (738, 456),
            (738, 440),
        ],
    ),
    (WHITE, [(746, 432), (758, 434), (752, 443)]),
    (BLACK, [(498, 474), (560, 500), (622, 474), (580, 518), (530, 506)]),
    (BLACK, [(726, 484), (764, 504), (784, 494), (764, 522)]),
    # nose
    (BLACK, [(714, 440), (722, 486), (752, 552), (720, 510)]),
    (
        BLACK,
        [
            (642, 520),
            (612, 558),
            (608, 600),
            (632, 606),
            (662, 600),
            (690, 592),
            (724, 604),
            (746, 602),
            (772, 574),
            (764, 596),
            (742, 616),
            (700, 612),
            (664, 614),
            (628, 618),
            (622, 600),
            (626, 564),
        ],
    ),
    # moustache
    (
        BLACK,
        [
            (622, 628),
            (666, 622),
            (704, 621),
            (744, 628),
            (766, 646),
            (752, 678),
            (726, 699),
            (690, 690),
            (616, 696),
        ],
    ),
    # mouth and chin
    (
        BLACK,
        [
            (566, 736),
            (612, 708),
            (690, 700),
            (728, 706),
            (750, 734),
            (716, 718),
            (690, 712),
            (622, 722),
        ],
    ),
    (BLACK, [(622, 772), (690, 760), (734, 776), (692, 792)]),
    # folds
    (BLACK, [(596, 582), (584, 640), (548, 700), (562, 640)]),
    (BLACK, [(690, 300), (700, 350), (692, 388), (682, 350)]),
    # hair highlights
    (WHITE, [(330, 112), (430, 74), (540, 66), (450, 88), (400, 108)]),
    (WHITE, [(520, 100), (600, 92), (690, 134), (610, 116)]),
    (WHITE, [(206, 214), (256, 158), (318, 144), (258, 186), (226, 250)]),
    (WHITE, [(252, 300), (320, 190), (338, 230), (290, 290), (262, 362)]),
    (WHITE, [(214, 392), (232, 318), (240, 356), (226, 404)]),
]


def render() -> Image.Image:
    xs = [x for _, points in SHAPES for x, _ in points]
    ys = [y for _, points in SHAPES for _, y in points]
    span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
    scale = min(WIDTH * (1 - MARGIN) / span_x, HEIGHT * (1 - 2 * MARGIN) / span_y)
    left = (WIDTH - scale * span_x) / 2 - scale * min(xs)
    top = (HEIGHT - scale * span_y) / 2 - scale * min(ys)

    def place(points: list[tuple[int, int]]) -> list[tuple[float, float]]:
        return [
            ((x * scale + left) * SUPERSAMPLING, (y * scale + top) * SUPERSAMPLING)
            for x, y in points
        ]

    size = (WIDTH * SUPERSAMPLING, HEIGHT * SUPERSAMPLING)
    ink, alpha = Image.new("L", size, BLACK), Image.new("L", size, 0)
    ImageDraw.Draw(alpha).polygon(place(SHAPES[0][1]), fill=255)
    canvas = ImageDraw.Draw(ink)
    for tone, points in SHAPES:
        canvas.polygon(place(points), fill=tone)
    ink = ink.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    alpha = alpha.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    return Image.merge("RGBA", (ink, ink, ink, alpha))


if __name__ == "__main__":
    render().save(OUTPUT, optimize=True)
