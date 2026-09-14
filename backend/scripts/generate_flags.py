"""Genera banderas para las ideologías que no tienen imagen.

El importador enlaza cada fichero de `content/fixtures/flags` con la ideología cuyo uuid coincide
con el nombre del fichero, así que aquí se dibuja una bandera determinista por ideología: paño
ondeando con el color de la ideología y un emblema heráldico acorde a su familia.

Uso:
    python backend/scripts/generate_flags.py [--force] [--only NOMBRE]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import zlib
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
FLAGS = FIXTURES / "flags"
MANIFEST = FLAGS / ".generated.json"
CLOTH_BASE = ROOT / "backend" / "assets" / "flag-cloth-base.png"
SIZE = 1024

# Símbolos por familia ideológica (clave: subcadenas del nombre o del padre).
SYMBOL_RULES: list[tuple[tuple[str, ...], str]] = [
    (
        (
            "comunismo",
            "marxismo",
            "leninismo",
            "estalinismo",
            "maoísmo",
            "trotskismo",
            "luxemburguismo",
            "hoxhaísmo",
            "eurocomunismo",
            "guevarismo",
            "castrismo",
            "sandinismo",
            "chavismo",
            "consejos",
            "situacionismo",
            "carrillismo",
            "juche",
            "nacionalcomunismo",
            "baazismo",
            "ujamaa",
            "lujo",
        ),
        "hammer_sickle",
    ),
    (
        (
            "anarqu",
            "bakunin",
            "kropotkin",
            "proudhon",
            "mutualis",
            "cantonal",
            "municipalismo",
            "autonomismo",
            "plataformismo",
            "especifismo",
            "insurreccional",
            "okupación",
            "agorismo",
            "abolicionismo penal",
            "cooperativismo",
            "socialismo de mercado",
            "democracia económica",
        ),
        "circle_a",
    ),
    (
        (
            "nacionalsocial",
            "fascismo",
            "falangismo",
            "franquismo",
            "salazar",
            "ustachi",
            "rexismo",
            "integralismo",
            "corporativismo",
            "nacionalsindicalismo",
            "strasserismo",
            "ecoautoritarismo",
            "autoritarismo",
            "totalitarismo",
            "democracia iliberal",
            "neorreaccionarismo",
            "tecnocracia autoritaria",
            "tecnoutoritarismo",
        ),
        "fasces",
    ),
    (
        (
            "pinochetismo",
            "fujimorismo",
            "putinismo",
            "kemalismo",
            "bonapartismo",
            "caudillismo",
            "erdoganismo",
            "régimen",
        ),
        "shield",
    ),
    (
        (
            "transhumanismo",
            "aceleracionismo",
            "ciberlibertarismo",
            "longtermismo",
            "altruismo eficaz",
            "extropianismo",
            "ecomodernismo",
            "nuevo institucional",
            "racionalismo",
            "tecnocracia",
            "meritocracia",
        ),
        "atom",
    ),
    (("monarqu", "carlismo", "foralismo"), "crown"),
    (
        ("repúblic", "republican", "azañismo", "lerrouxismo", "trevijanismo", "cantonalismo"),
        "star5",
    ),
    (
        ("feminismo", "feminista", "transfeminismo", "masculinismo", "antifeminismo", "sufragismo"),
        "venus",
    ),
    (
        (
            "ecolog",
            "ecosocial",
            "ecofasc",
            "ecofemin",
            "decrecimiento",
            "bioregional",
            "verde",
            "animalismo",
            "abolicionismo animal",
            "bienestarismo",
            "derechos de los animales",
            "agrarismo",
            "políticas agroalimentarias",
            "agricultura",
            "pesca",
        ),
        "leaf",
    ),
    (
        (
            "islamismo",
            "salafismo",
            "wahabismo",
            "jomeinismo",
            "hermanos musulmanes",
            "erdoganismo",
            "panarabismo",
            "naserismo",
        ),
        "crescent",
    ),
    (
        (
            "católic",
            "cristian",
            "evangelismo",
            "ortodoxo",
            "solidarismo",
            "democracia cristiana",
            "humanismo cristiano",
            "distributismo",
            "tradicionalismo",
            "sede-vacantismo",
            "teología de la liberación",
            "comunitarismo",
        ),
        "cross",
    ),
    (("sionismo",), "star_of_david"),
    (("hindutva", "hinduismo"), "lotus"),
    (("budismo", "budista"), "dharma"),
    (
        (
            "liberalismo",
            "libertar",
            "neoliberal",
            "ordoliberal",
            "objetivismo",
            "anarcocapitalismo",
            "geolibertarismo",
            "minarquismo",
            "librecambismo",
            "tercera vía",
            "keynesianismo",
            "mercantilismo",
            "fisiocracia",
            "monetarismo",
            "economía de la oferta",
            "elección pública",
            "patrón oro",
            "escuela austriaca",
            "economía social de mercado",
            "economía mixta",
        ),
        "torch",
    ),
    (
        (
            "conservad",
            "paleoconservad",
            "neoconservad",
            "tradicional",
            "reaccionar",
            "bioconservad",
            "cartelización",
        ),
        "book",
    ),
    (
        (
            "sindicalismo",
            "sindical",
            "laborismo",
            "trabajo",
            "cooperativ",
            "socialdemocracia",
            "socialismo",
            "sandinismo",
            "luxemburguismo",
            "morenismo",
            "peronismo",
            "kirchnerismo",
        ),
        "gear",
    ),
    (("pacifismo", "antimilitarismo", "neutralidad", "dove"), "dove"),
    (
        (
            "nacionalismo",
            "nacional",
            "irredentismo",
            "paneslavismo",
            "pangermanismo",
            "panasianismo",
            "panhispanismo",
            "iberoamericanismo",
            "panturquismo",
            "imperialismo",
            "colonialismo",
            "atlantismo",
            "europeísmo",
            "euroescepticismo",
            "globalismo",
            "internacionalismo",
            "cosmopolitismo",
            "soberanismo",
            "indigenismo",
            "panafricanismo",
            "postcolonialismo",
            "afrocentrismo",
            "nacionalismo negro",
            "nacionalismo blanco",
            "antisionismo",
            "regionalismo",
            "localismo",
            "secesionismo",
            "europeísmo",
            "putinismo",
            "kemalismo",
            "bonapartismo",
            "caudillismo",
            "pinochetismo",
            "fujimorismo",
            "democracia iliberal",
            "tecnoutoritarismo",
            "neorreaccionarismo",
            "autoritarismo",
            "totalitarismo",
            "soberanía",
            "estado",
        ),
        "globe",
    ),
    (("salud", "sanidad", "medicina"), "cross"),
    (("educación", "universidad", "escuela"), "book"),
    (("vivienda", "urbanismo", "infraestructura"), "shield"),
    (("cultura", "deporte", "turismo"), "laurel"),
    (("ciencia", "investigación", "espacio"), "atom"),
]

FALLBACK = "laurel"


def symbol_for(name: str, parent_name: str | None) -> str:
    text = f"{name} {parent_name or ''}".lower()
    for keywords, symbol in SYMBOL_RULES:
        if any(keyword in text for keyword in keywords):
            return symbol
    return FALLBACK


def shade(color: str, factor: float) -> tuple[int, int, int, int]:
    color = (color or "#607D8B").lstrip("#")
    r, g, b = (int(color[i : i + 2], 16) for i in (0, 2, 4))
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
        255,
    )


def cloth_geometry(seed: int) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    rng = random.Random(seed)
    top, bottom = 218, 806
    amplitude = 34 + rng.random() * 22
    wavelength = 780 + rng.random() * 470
    phase = rng.random() * math.tau
    top_edge: list[tuple[int, int]] = []
    bottom_edge: list[tuple[int, int]] = []

    for x in range(18, SIZE - 17, 4):
        primary_wave = math.sin((x / wavelength) * math.tau + phase)
        secondary_wave = math.sin((x / (wavelength * 0.47)) * math.tau + phase * 1.7)
        top_edge.append((x, round(top + amplitude * primary_wave + secondary_wave * 12)))
        bottom_edge.append((x, round(bottom + amplitude * primary_wave + secondary_wave * 17)))
    return top_edge, bottom_edge


def make_cloth_mask(
    top_edge: list[tuple[int, int]], bottom_edge: list[tuple[int, int]]
) -> Image.Image:
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).polygon(top_edge + bottom_edge[::-1], fill=255)
    return mask.filter(ImageFilter.GaussianBlur(1.2))


def make_fold_shading(seed: int) -> Image.Image:
    rng = random.Random(seed ^ 0xA5A5A5A5)
    shading = Image.new("L", (SIZE, SIZE), 228)
    shading_draw = ImageDraw.Draw(shading)
    wavelength = rng.randint(120, 180)
    phase = rng.random() * math.tau
    for x in range(18, SIZE - 17):
        wave = math.sin(x / wavelength + phase) + 0.55 * math.sin(x / 68 + phase * 0.7)
        brightness = max(145, min(255, 214 + int(34 * wave)))
        shading_draw.line((x, 0, x, SIZE), fill=brightness)

    folds = Image.new("L", (SIZE, SIZE), 255)
    folds_draw = ImageDraw.Draw(folds)
    for _ in range(16):
        x = rng.randint(0, SIZE)
        width = rng.randint(14, 42)
        wavelength = rng.randint(180, 300)
        path = []
        for y in range(-80, SIZE + 80, 80):
            path.append((x + int(36 * math.sin(y / wavelength)), y))
        folds_draw.line(path, fill=rng.randint(100, 180), width=width)
    shading = ImageChops.multiply(shading, folds.filter(ImageFilter.GaussianBlur(30)))

    highlights = Image.new("L", (SIZE, SIZE), 0)
    highlights_draw = ImageDraw.Draw(highlights)
    for _ in range(8):
        x = rng.randint(0, SIZE)
        path = [(x + int(28 * math.sin(y / 220)), y) for y in range(-80, SIZE + 80, 80)]
        highlights_draw.line(path, fill=255, width=rng.randint(8, 20))
    shading = ImageChops.lighter(shading, highlights.filter(ImageFilter.GaussianBlur(24)))

    noise = ImageOps.autocontrast(Image.effect_noise((SIZE, SIZE), 22))
    noise = Image.eval(noise, lambda value: max(165, min(248, 208 + int((value - 128) * 0.32))))
    return ImageChops.multiply(shading, noise)


@lru_cache(maxsize=1)
def load_cloth_base() -> Image.Image:
    return Image.open(CLOTH_BASE).convert("RGBA")


def recolor_cloth(color: str, seed: int) -> Image.Image:
    base = load_cloth_base()
    if seed % 2:
        base = ImageOps.mirror(base)
    luminance = ImageOps.autocontrast(ImageOps.grayscale(base))
    colored = ImageOps.colorize(
        luminance,
        black=shade(color, 0.24)[:3],
        white=shade(color, 1.15)[:3],
    )
    return Image.merge("RGBA", (*colored.split(), base.getchannel("A")))


def draw_cloth(image: Image.Image, color: str, seed: int) -> None:
    """Dibuja una tela ondulada con pliegues, grano y costuras suaves."""
    if CLOTH_BASE.exists():
        image.alpha_composite(recolor_cloth(color, seed))
        return

    top_edge, bottom_edge = cloth_geometry(seed)
    mask = make_cloth_mask(top_edge, bottom_edge)
    brightness = make_fold_shading(seed)
    channels = []
    for channel in shade(color, 1.0)[:3]:
        channels.append(ImageChops.multiply(Image.new("L", (SIZE, SIZE), channel), brightness))
    cloth = Image.merge("RGBA", (*channels, mask))
    image.alpha_composite(cloth)

    edge = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    edge_draw = ImageDraw.Draw(edge)
    edge_color = shade(color, 0.48)
    edge_draw.line(top_edge, fill=edge_color, width=7, joint="curve")
    edge_draw.line(bottom_edge, fill=edge_color, width=7, joint="curve")
    image.alpha_composite(edge)


def shield_path(cx: int, cy: int, width: int, height: int) -> list[tuple[int, int]]:
    half_w, half_h = width // 2, height // 2
    top = cy - half_h
    return [
        (cx - half_w, top),
        (cx + half_w, top),
        (cx + half_w, cy + half_h // 3),
        (cx, cy + half_h),
        (cx - half_w, cy + half_h // 3),
    ]


FRAME_BY_SYMBOL = {
    "circle_a": "none",
    "globe": "circle",
    "crescent": "arch",
    "star_of_david": "none",
    "gear": "burst",
    "atom": "circle",
    "dharma": "circle",
    "hammer_sickle": "diamond",
    "fasces": "diamond",
    "torch": "arch",
    "cross": "arch",
    "book": "diamond",
    "shield": "diamond",
    "star5": "burst",
    "crown": "arch",
    "venus": "none",
    "leaf": "none",
    "laurel": "arch",
    "lotus": "circle",
    "dove": "none",
}


def draw_emblem_frame(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, frame: str, color: tuple[int, int, int, int]
) -> None:
    if frame == "circle":
        draw.ellipse((cx - 214, cy - 214, cx + 214, cy + 214), outline=color, width=12)
        draw.arc((cx - 238, cy - 238, cx + 238, cy + 238), start=18, end=162, fill=color, width=6)
    elif frame == "diamond":
        points = [(cx, cy - 238), (cx + 214, cy), (cx, cy + 238), (cx - 214, cy)]
        draw.line([*points, points[0]], fill=color, width=12, joint="curve")
    elif frame == "arch":
        draw.arc((cx - 224, cy - 222, cx + 224, cy + 226), start=188, end=352, fill=color, width=12)
        draw.line((cx - 206, cy + 154, cx + 206, cy + 154), fill=color, width=12)
    elif frame == "burst":
        draw.ellipse((cx - 202, cy - 202, cx + 202, cy + 202), outline=color, width=10)
        for index in range(8):
            angle = index * math.tau / 8
            draw.line(
                (
                    cx + 220 * math.cos(angle),
                    cy + 220 * math.sin(angle),
                    cx + 242 * math.cos(angle),
                    cy + 242 * math.sin(angle),
                ),
                fill=color,
                width=8,
            )


def draw_emblem(image: Image.Image, color: str, symbol: str) -> None:
    draw = ImageDraw.Draw(image)
    cx, cy = SIZE // 2, 512
    white = (249, 246, 232, 255)
    dark = (30, 32, 36, 255)
    plate_cy = cy - 6
    draw_emblem_frame(draw, cx, plate_cy, FRAME_BY_SYMBOL.get(symbol, "circle"), white)

    if symbol == "hammer_sickle":
        draw.line([(cx - 90, plate_cy + 90), (cx + 80, plate_cy - 100)], fill=white, width=26)
        draw.line([(cx + 12, plate_cy + 90), (cx - 60, plate_cy - 60)], fill=white, width=22)
        draw.arc(
            [cx - 40, plate_cy - 120, cx + 180, plate_cy + 100],
            start=200,
            end=340,
            fill=white,
            width=24,
        )
    elif symbol == "circle_a":
        draw.ellipse([cx - 130, plate_cy - 120, cx + 130, plate_cy + 140], outline=white, width=22)
        draw.line([(cx - 60, plate_cy + 80), (cx, plate_cy - 80)], fill=white, width=26)
        draw.line([(cx + 60, plate_cy + 80), (cx, plate_cy - 80)], fill=white, width=26)
        draw.line([(cx - 34, plate_cy + 10), (cx + 34, plate_cy + 10)], fill=white, width=20)
    elif symbol == "fasces":
        for offset in range(-60, 61, 30):
            draw.line(
                [(cx + offset, plate_cy - 120), (cx + offset, plate_cy + 120)], fill=white, width=14
            )
        draw.line([(cx - 95, plate_cy - 110), (cx + 95, plate_cy - 110)], fill=white, width=22)
        draw.polygon(
            [(cx, plate_cy - 160), (cx + 26, plate_cy - 118), (cx - 26, plate_cy - 118)], fill=white
        )
    elif symbol == "crown":
        draw.polygon(
            [
                (cx - 130, plate_cy + 80),
                (cx - 90, plate_cy - 70),
                (cx - 40, plate_cy + 10),
                (cx, plate_cy - 90),
                (cx + 40, plate_cy + 10),
                (cx + 90, plate_cy - 70),
                (cx + 130, plate_cy + 80),
            ],
            fill=white,
        )
        draw.rectangle([cx - 130, plate_cy + 80, cx + 130, plate_cy + 120], fill=white)
    elif symbol == "star5":
        points = []
        for index in range(10):
            angle = -math.pi / 2 + index * math.pi / 5
            radius = 140 if index % 2 == 0 else 60
            points.append((cx + radius * math.cos(angle), plate_cy + radius * math.sin(angle)))
        draw.polygon(points, fill=white)
    elif symbol == "venus":
        draw.ellipse([cx - 110, plate_cy - 150, cx + 40, plate_cy], outline=white, width=24)
        draw.line([(cx - 35, plate_cy), (cx - 35, plate_cy + 150)], fill=white, width=24)
        draw.line([(cx - 90, plate_cy + 90), (cx + 20, plate_cy + 90)], fill=white, width=24)
    elif symbol == "leaf":
        draw.polygon(
            [
                (cx - 120, plate_cy + 120),
                (cx - 20, plate_cy - 130),
                (cx + 120, plate_cy + 60),
                (cx, plate_cy + 150),
            ],
            fill=white,
        )
        draw.line([(cx - 110, plate_cy + 130), (cx + 60, plate_cy - 60)], fill=dark, width=16)
    elif symbol == "crescent":
        draw.ellipse([cx - 130, plate_cy - 140, cx + 110, plate_cy + 130], fill=white)
        draw.ellipse([cx - 60, plate_cy - 110, cx + 170, plate_cy + 100], fill=shade(color, 0.62))
        draw.polygon(
            [
                (cx + 60, plate_cy - 90),
                (cx + 92, plate_cy - 20),
                (cx + 168, plate_cy - 20),
                (cx + 106, plate_cy + 24),
                (cx + 128, plate_cy + 92),
                (cx + 60, plate_cy + 50),
                (cx - 8, plate_cy + 92),
                (cx + 14, plate_cy + 24),
                (cx - 48, plate_cy - 20),
                (cx + 28, plate_cy - 20),
            ],
            fill=white,
        )
    elif symbol == "cross":
        draw.rectangle([cx - 26, plate_cy - 160, cx + 26, plate_cy + 150], fill=white)
        draw.rectangle([cx - 110, plate_cy - 60, cx + 110, plate_cy - 6], fill=white)
    elif symbol == "star_of_david":
        for flip in (1, -1):
            draw.polygon(
                [
                    (cx, plate_cy - 150 * flip),
                    (cx + 130 * flip, plate_cy + 90 * flip),
                    (cx - 130 * flip, plate_cy + 90 * flip),
                ],
                outline=white,
                width=22,
            )
    elif symbol == "scales":
        draw.line([(cx, plate_cy - 150), (cx, plate_cy + 150)], fill=white, width=20)
        draw.line([(cx - 130, plate_cy - 90), (cx + 130, plate_cy - 90)], fill=white, width=20)
        for side in (-1, 1):
            draw.arc(
                [cx + side * 130 - 70, plate_cy - 90, cx + side * 130 + 70, plate_cy + 50],
                start=0,
                end=180,
                fill=white,
                width=20,
            )
    elif symbol == "torch":
        draw.rectangle([cx - 16, plate_cy - 10, cx + 16, plate_cy + 150], fill=white)
        draw.polygon(
            [
                (cx, plate_cy - 170),
                (cx + 60, plate_cy - 40),
                (cx, plate_cy - 10),
                (cx - 60, plate_cy - 40),
            ],
            fill=white,
        )
    elif symbol == "gear":
        for index in range(12):
            angle = index * math.tau / 12
            draw.line(
                [
                    (cx + 110 * math.cos(angle), plate_cy + 110 * math.sin(angle)),
                    (cx + 165 * math.cos(angle), plate_cy + 165 * math.sin(angle)),
                ],
                fill=white,
                width=26,
            )
        draw.ellipse([cx - 115, plate_cy - 115, cx + 115, plate_cy + 115], outline=white, width=26)
        draw.ellipse([cx - 45, plate_cy - 45, cx + 45, plate_cy + 45], outline=white, width=20)
    elif symbol == "dove":
        draw.polygon(
            [
                (cx - 140, plate_cy + 40),
                (cx + 40, plate_cy - 120),
                (cx + 60, plate_cy - 20),
                (cx + 150, plate_cy - 40),
                (cx + 40, plate_cy + 60),
                (cx - 20, plate_cy + 140),
            ],
            fill=white,
        )
    elif symbol == "atom":
        for angle in (0, 60, 120):
            orbit = Image.new("RGBA", (320, 160), (0, 0, 0, 0))
            ImageDraw.Draw(orbit).ellipse([6, 6, 314, 154], outline=white, width=16)
            orbit = orbit.rotate(angle, expand=True, resample=Image.BICUBIC)
            image.alpha_composite(orbit, (cx - orbit.width // 2, plate_cy - orbit.height // 2))
        draw.ellipse([cx - 26, plate_cy - 26, cx + 26, plate_cy + 26], fill=white)
    elif symbol == "globe":
        draw.ellipse([cx - 140, plate_cy - 140, cx + 140, plate_cy + 140], outline=white, width=22)
        draw.ellipse([cx - 60, plate_cy - 140, cx + 60, plate_cy + 140], outline=white, width=18)
        draw.line([(cx - 140, plate_cy), (cx + 140, plate_cy)], fill=white, width=18)
        draw.arc(
            [cx - 140, plate_cy - 70, cx + 140, plate_cy + 70],
            start=0,
            end=180,
            fill=white,
            width=16,
        )
        draw.arc(
            [cx - 140, plate_cy - 70, cx + 140, plate_cy + 70],
            start=180,
            end=360,
            fill=white,
            width=16,
        )
    elif symbol == "book":
        draw.polygon(
            [
                (cx - 140, plate_cy - 90),
                (cx, plate_cy - 130),
                (cx + 140, plate_cy - 90),
                (cx + 140, plate_cy + 110),
                (cx, plate_cy + 70),
                (cx - 140, plate_cy + 110),
            ],
            fill=white,
        )
        draw.line([(cx, plate_cy - 130), (cx, plate_cy + 70)], fill=shade(color, 0.62), width=18)
    elif symbol == "shield":
        draw.polygon(shield_path(cx, plate_cy, 220, 300), fill=white)
        draw.polygon(shield_path(cx, plate_cy, 140, 210), fill=shade(color, 0.62))
    elif symbol == "laurel":
        for side in (-1, 1):
            draw.arc(
                [cx + side * 20 - 120, plate_cy - 150, cx + side * 20 + 120, plate_cy + 150],
                start=90 if side > 0 else 270,
                end=270 if side > 0 else 90,
                fill=white,
                width=22,
            )
        draw.polygon(
            [
                (cx, plate_cy - 130),
                (cx + 40, plate_cy - 40),
                (cx + 130, plate_cy - 40),
                (cx + 58, plate_cy + 16),
                (cx + 84, plate_cy + 110),
                (cx, plate_cy + 56),
                (cx - 84, plate_cy + 110),
                (cx - 58, plate_cy + 16),
                (cx - 130, plate_cy - 40),
                (cx - 40, plate_cy - 40),
            ],
            fill=white,
        )
    elif symbol == "lotus":
        for angle in range(0, 360, 45):
            petal = Image.new("RGBA", (180, 320), (0, 0, 0, 0))
            ImageDraw.Draw(petal).ellipse([20, 10, 160, 310], fill=white)
            petal = petal.rotate(angle, resample=Image.BICUBIC)
            image.alpha_composite(petal, (cx - petal.width // 2, plate_cy - petal.height // 2))
        draw.ellipse([cx - 50, plate_cy - 50, cx + 50, plate_cy + 50], fill=shade(color, 0.62))
    elif symbol == "dharma":
        draw.ellipse([cx - 140, plate_cy - 140, cx + 140, plate_cy + 140], outline=white, width=24)
        for index in range(8):
            angle = index * math.tau / 8
            draw.line(
                [(cx, plate_cy), (cx + 140 * math.cos(angle), plate_cy + 140 * math.sin(angle))],
                fill=white,
                width=16,
            )
        draw.ellipse([cx - 34, plate_cy - 34, cx + 34, plate_cy + 34], fill=white)
    else:
        draw.ellipse([cx - 130, plate_cy - 130, cx + 130, plate_cy + 130], outline=white, width=24)


def build_flag(name: str, parent_name: str | None, color: str) -> Image.Image:
    seed = zlib.crc32(name.encode("utf-8"))
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw_cloth(image, color, seed)
    draw_emblem(image, color, symbol_for(name, parent_name))
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Regenera banderas existentes")
    parser.add_argument("--only", help="Genera solo la ideología indicada (nombre en español)")
    args = parser.parse_args()

    entries = json.loads((FIXTURES / "05_ideologies.json").read_text(encoding="utf-8"))
    by_uuid = {
        entry["fields"]["uuid"].replace("-", ""): entry["fields"]
        for entry in entries
        if entry["model"] == "ideology.ideology"
    }
    FLAGS.mkdir(parents=True, exist_ok=True)
    # Solo se sobrescriben las banderas que generó este script; las dibujadas a mano se respetan.
    generated = (
        set(json.loads(MANIFEST.read_text(encoding="utf-8"))) if MANIFEST.exists() else set()
    )
    created = skipped = 0
    for uuid, fields in sorted(by_uuid.items()):
        if args.only and fields["name_es"] != args.only:
            continue
        path = FLAGS / f"{uuid}.png"
        if path.exists() and not args.force:
            skipped += 1
            continue
        if path.exists() and args.force and uuid not in generated:
            skipped += 1
            continue
        parent = by_uuid.get((fields.get("parent_uuid") or "").replace("-", ""), {})
        build_flag(fields["name_es"], parent.get("name_es"), fields.get("color") or "#607D8B").save(
            path
        )
        generated.add(uuid)
        created += 1
    MANIFEST.write_text(json.dumps(sorted(generated), indent=2) + "\n", encoding="utf-8")
    print(f"banderas creadas: {created} | ya existentes: {skipped} | total {len(by_uuid)}")


if __name__ == "__main__":
    main()
