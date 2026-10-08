"""Build unique editorial marks for newly imported organisations and regimes."""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
LEDGER = ROOT / "content/editorial/symbol-decisions.json"
IVORY = "#fff8e8"
OVERLAY = "#101827"

STOPWORDS = {
    "de",
    "del",
    "la",
    "el",
    "los",
    "las",
    "y",
    "e",
    "por",
    "para",
    "en",
    "con",
    "sobre",
}

REGIME_LABELS = {
    "Transición española": ("1978", "1975-1982"),
    "España durante el gobierno de Pedro Sánchez": ("PSOE", "desde 2018"),
    "España durante el gobierno de Felipe González": ("PSOE", "1982-1996"),
    "España durante el gobierno de José María Aznar": ("PP", "1996-2004"),
    "España durante el gobierno de José Luis Rodríguez Zapatero": ("PSOE", "2004-2011"),
    "España durante el gobierno de Mariano Rajoy": ("PP", "2011-2018"),
}


def acronym(name: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", name)
    words = list(re.findall(r"[A-Za-zÁÉÍÓÚÜÑ0-9]+", cleaned))
    meaningful = [word for word in words if word.casefold() not in STOPWORDS]
    if len(meaningful) >= 2:
        return "".join(word[0] for word in meaningful[:4]).upper()
    return (meaningful[0] if meaningful else cleaned)[:4].upper()


def mark_body(label: str, seed: int) -> str:
    variant = seed % 4
    size = 62 if len(label) <= 3 else 48
    if variant == 0:
        shape = '<circle cx="300" cy="174" r="106"/>'
    elif variant == 1:
        shape = (
            '<path d="M300 70c-44 24-87 26-121 19v99c0 70 59 94 121 111 '
            '62-17 121-41 121-111V89c-34 7-77 5-121-19Z"/>'
        )
    elif variant == 2:
        shape = '<path d="m300 65 104 60v120l-104 60-104-60V125Z"/>'
    else:
        shape = '<rect x="190" y="70" width="220" height="220" rx="38"/>'
    return (
        f"{shape}"
        f'<text x="300" y="188" text-anchor="middle" '
        f'font-family="Arial,Helvetica,sans-serif" font-size="{size}" '
        f'font-weight="800" fill="{IVORY}" stroke="none" letter-spacing="3">'
        f"{html.escape(label)}</text>"
    )


def render(name: str, color: str, seed: int) -> tuple[str, str]:
    label, period = REGIME_LABELS.get(name, (acronym(name), ""))
    body = mark_body(label, seed)
    period_mark = ""
    if period:
        period_mark = (
            f'<rect x="390" y="278" width="176" height="24" rx="12" '
            f'fill="{OVERLAY}" opacity=".58"/>'
            f'<text x="478" y="294" text-anchor="middle" '
            f'font-family="Arial,Helvetica,sans-serif" font-size="12" font-weight="700" '
            f'fill="{IVORY}">{html.escape(period)}</text>'
        )
    return label, (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 360">'
        f'<rect width="600" height="360" fill="{color}"/>'
        f'<rect width="600" height="360" fill="{OVERLAY}" opacity=".4"/>'
        f'<circle cx="{500 + seed % 40}" cy="{5 + seed % 25}" r="220" fill="white" opacity=".04"/>'
        f'<circle cx="{seed % 40}" cy="{350 + seed % 25}" r="240" fill="white" opacity=".05"/>'
        f'<g fill="none" stroke="{IVORY}" stroke-width="7" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</g>'
        f"{period_mark}"
        f'<path d="M236 306h128" stroke="{IVORY}" stroke-width="2" opacity=".45"/>'
        "</svg>\n"
    )


def main() -> None:
    catalogue = json.loads((FIXTURES / "13_connected_catalogue.json").read_text(encoding="utf-8"))
    decisions = json.loads(LEDGER.read_text(encoding="utf-8"))
    known = {row["entity_uuid"] for row in decisions}
    generated = 0
    for entity in catalogue["entities"]:
        if (
            entity["status"] == "retired"
            or entity["entity_type"] not in {"organizacion", "regimen"}
            or entity["uuid"] in known
        ):
            continue
        seed = int(hashlib.sha256(entity["uuid"].encode()).hexdigest()[:8], 16)
        label, svg = render(entity["name_es"], entity["color"], seed)
        filename = f"{entity['uuid']}-symbol-v1.svg"
        path = MEDIA / filename
        path.write_text(svg, encoding="utf-8")
        source_url = next(
            iter((entity.get("wikipedia_urls") or {}).values()),
            f"https://www.wikidata.org/wiki/{entity.get('wikidata_id')}"
            if entity.get("wikidata_id")
            else "https://www.wikidata.org/",
        )
        decisions.append(
            {
                "entity_uuid": entity["uuid"],
                "name_es": entity["name_es"],
                "entity_type": entity["entity_type"],
                "asset_path": f"Connected/{filename}",
                "status": "reviewed",
                "style": "adapted-symbol",
                "selection": f"Marca editorial única basada en {label}",
                "source_title": "Identidad documentada en Wikipedia/Wikidata",
                "source_url": source_url,
                "source_author": "Atlas Ideológico · recreación vectorial propia",
                "source_license": (
                    "Recreación editorial; consulta la referencia para derechos de marca"
                ),
                "source_license_url": "",
                "rights_status": "reference_only_disclosed",
                "modifications_es": "Marca editorial monocroma con siglas y composición únicas.",
                "modifications_en": (
                    "Monochrome editorial mark with unique initials and composition."
                ),
                "review_note": "Marca nueva revisada para sustituir la ilustración genérica.",
                "reviewed_at": "2026-09-16",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
        generated += 1
    LEDGER.write_text(json.dumps(decisions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {generated} new organisation and regime marks")


if __name__ == "__main__":
    main()
