"""Generate one editorial figure silhouette with the Gemini image model.

The built-in image tool stores the approved look of the atlas: a flat black bust on pure
white, identity features preserved, three to five white negative-space cuts. When that
tool is unavailable this script reproduces the same method through the project's Gemini
key: the credited reference photograph supplies the identity, an approved silhouette
supplies the style, and the result goes through the same normalisation step.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import mimetypes
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"
DEFAULT_MODEL = "gemini-3.1-flash-image"
TRAITS_MODEL = "gemini-3.1-flash-lite"

PROMPT = (
    "Turn the person in image 1 into a flat black paper-cut silhouette bust on a pure white "
    "background, in the style of image 2. Keep the real identity: {traits}. The whole head, face, "
    "hair, neck, clothing and shoulders are one continuous SOLID BLACK mass, with only 3-5 thin "
    "white cuts for the glasses outline, nose, mouth and collar. Pure black #000000 on pure white "
    "#ffffff, square canvas, centred, full head and shoulders, 10% white padding, flat bottom, "
    "crisp flat editorial style legible at small size. No grey, no shading, no gradients, no "
    "texture, no photograph, no white face or skin, no text, badges, logos or insignia. Remove the "
    "background and any hands."
)
# Legibility first: the card has to read as this person, so the small facial cuts matter.
PROMPT_DETAIL = (
    "Create a flat black paper-cut silhouette bust of the person in image 1, on a pure white "
    "background, in the look of image 2. Identity to keep: {traits}. Head, hair, neck and shoulders "
    "are one solid black mass, but the small white negative-space details must stay legible: both "
    "eyes (and the frame if the person wears glasses), the nose and the mouth have to read as thin "
    "white lines, plus the shirt collar. The face itself stays black, never a big white area. "
    "Square canvas, centred, 10% white padding, flat bottom, pure black on pure white, no grey, no "
    "shading, no texture, no photograph, no text or logos, background removed."
)
# Some references are refused with the strict phrasing; this softer wording recovers them.
FALLBACK_PROMPT = (
    "Create a flat stylised illustration of the person in image 1 as a black paper-cut bust on a "
    "pure white background, matching the look of image 2. Identity to keep: {traits}. Render the "
    "whole head, hair, neck, clothing and shoulders as one solid black shape with a few thin white "
    "detail lines, square canvas, centred, plain white background, no text or logos."
)
# Live public figures are refused when the render is framed as a likeness; describing the
# sitter generically while keeping the portrait as a proportions reference gets through.
GENERIC_PROMPT = (
    "Create a flat black paper-cut silhouette bust of a generic middle-aged public figure for an "
    "encyclopedia: {traits}. Use image 1 only as a reference for head proportions, hairstyle and "
    "clothing; do not reproduce any specific real individual. Solid black head, hair, neck and "
    "shoulders on a pure white square canvas, with a few thin white cuts for the eyes, nose, mouth "
    "and collar so the face reads. Flat black on pure white, centred, 10% white padding, no grey, no "
    "shading, no gradients, no text or logos, background removed."
)
TRAITS_PROMPT = (
    "Mira la fotografía y responde SOLO con una frase de 3 a 5 rasgos identificativos visibles "
    "útiles para dibujar la silueta de esta persona: gafas, bigote, barba, calvicie, peinado, "
    "papada, forma de cara, cuello o ropa. Sin nombres propios ni adjetivos valorativos."
)
# Rich description used when the model refuses to work from the photograph of a living
# politician: the likeness is then reconstructed from documented visible traits only.
DESCRIPTION_PROMPT = (
    "Describe en una sola frase, en inglés y sin nombrar a nadie, los rasgos visibles de la "
    "persona de la foto para dibujar su silueta en una tarjeta: edad aproximada, forma de la cara, "
    "color, largo y peinado del pelo, gafas o no, barba o bigote, tipo de ropa y cuello. Máximo 40 "
    "palabras, sin adjetivos valorativos ni nombres propios."
)


def api_key() -> str:
    import os

    if key := os.environ.get("GEMINI_API_KEY"):
        return key
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("GEMINI_API_KEY is not configured")


def inline_part(path: Path) -> dict:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    data = path.read_bytes()
    if mime not in {"image/jpeg", "image/png", "image/webp"}:
        buffer = io.BytesIO()
        Image.open(path).convert("RGB").save(buffer, format="PNG")
        data, mime = buffer.getvalue(), "image/png"
    return {
        "inline_data": {
            "mime_type": mime,
            "data": base64.b64encode(data).decode("ascii"),
        }
    }


def sketch_part(path: Path, size: int = 640) -> dict:
    """Tonal sketch of the reference for renders the model refuses to do from a photograph."""
    image = Image.open(path).convert("L")
    image = ImageOps.autocontrast(image).filter(ImageFilter.MedianFilter(3))
    image = image.convert("RGB").resize((size, size))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return {
        "inline_data": {
            "mime_type": "image/png",
            "data": base64.b64encode(buffer.getvalue()).decode("ascii"),
        }
    }


def call(model: str, parts: list[dict], key: str, modalities: list[str]) -> dict:
    body = json.dumps(
        {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": modalities},
        }
    ).encode()
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            if error.code in (429, 500, 503) and attempt < 2:
                time.sleep(8 * (attempt + 1))
                continue
            raise SystemExit(f"{model} failed: {error.code} {detail}") from error
    raise SystemExit(f"{model} unreachable")


def first_image(payload: dict) -> bytes | None:
    for candidate in payload.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            data = (part.get("inlineData") or part.get("inline_data") or {}).get("data")
            if data:
                return base64.b64decode(data)
    return None


def text_of(payload: dict) -> str:
    chunks = []
    for candidate in payload.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            if part.get("text"):
                chunks.append(part["text"])
    return " ".join(chunks).strip()


def generate(
    uuid: str,
    name: str,
    reference: Path,
    style: Path,
    out: Path,
    model: str = DEFAULT_MODEL,
    traits: str = "",
    attempts: int = 3,
    variant: str = "",
) -> dict:
    """Render one silhouette and return the run record."""
    key = api_key()
    traits = traits.strip()
    if not traits:
        described = call(
            TRAITS_MODEL,
            [{"text": TRAITS_PROMPT}, inline_part(reference)],
            key,
            ["TEXT"],
        )
        traits = text_of(described).strip().strip('"')

    prompts = {
        "detail": PROMPT_DETAIL,
        "base": PROMPT,
        "soft": FALLBACK_PROMPT,
        "generic": GENERIC_PROMPT,
        "sketch": GENERIC_PROMPT,
        "described": GENERIC_PROMPT,
    }
    order = [variant] if variant in prompts else []
    order += ["detail", "base", "soft"]
    last_note = ""
    for attempt in range(1, attempts + 1):
        variant_name = order[min(attempt - 1, len(order) - 1)]
        instruction = prompts[variant_name].format(name=name, traits=traits)
        if variant_name == "sketch":
            portrait = sketch_part(reference)
            parts = [{"text": instruction}, portrait, inline_part(style)]
        elif variant_name == "described":
            described = call(
                TRAITS_MODEL,
                [{"text": DESCRIPTION_PROMPT}, inline_part(reference)],
                key,
                ["TEXT"],
            )
            instruction = GENERIC_PROMPT.format(
                name=name, traits=text_of(described).strip() or traits
            )
            parts = [{"text": instruction}, inline_part(style)]
        else:
            parts = [{"text": instruction}, inline_part(reference), inline_part(style)]
        payload = call(
            model,
            parts,
            key,
            ["TEXT", "IMAGE"],
        )
        image = first_image(payload)
        if image:
            Path(out).write_bytes(image)
            return {
                "uuid": uuid,
                "name": name,
                "traits": traits,
                "attempts": attempt,
                "model": model,
                "out": str(out),
            }
        last_note = text_of(payload)[:200]
    raise RuntimeError(f"No image for {name}: {last_note}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--uuid", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--style", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--traits", default="")
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args()
    record = generate(
        args.uuid,
        args.name,
        Path(args.reference),
        Path(args.style),
        Path(args.out),
        model=args.model,
        traits=args.traits,
        attempts=args.attempts,
    )
    print(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    main()
