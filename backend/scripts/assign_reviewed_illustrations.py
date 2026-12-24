"""Explicit, hand-reviewed editorial illustrations; never official emblems."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "content/fixtures/connected-media"
ASSIGNMENTS = {
    "Labour Party (UK)": (
        "labour-identity.svg",
        "Identidad tipográfica del Partido Laborista británico; no reproduce su logotipo oficial",
        "Typographic identity of the British Labour Party; not its official logo",
    ),
    "Classical Liberalism": (
        "lockean-principles.svg",
        "Libro y consentimiento: interpretación editorial de los principios de Locke",
        "Book and consent: editorial interpretation of Lockean principles",
    ),
    "Marxism": (
        "marx-manifesto.svg",
        "Fábrica y manifiesto: ilustración editorial del texto de 1848",
        "Factory and manifesto: editorial illustration of the 1848 text",
    ),
    "Internal resistance to apartheid": (
        "freedom-charter.svg",
        "Carta de la Libertad y ciudadanía compartida, ilustración editorial, no emblema oficial",
        "Freedom Charter and shared citizenship, editorial illustration, not an official emblem",
    ),
    "Conservative Party (UK)": (
        "conservative-programme.svg",
        "Programa y voto: ilustración editorial de la candidatura conservadora",
        "Programme and ballot: editorial illustration of the Conservative candidacy",
    ),
    "Suffragism": (
        "seneca-falls.svg",
        "Voto y declaración de Seneca Falls, ilustración editorial",
        "Ballot and Seneca Falls declaration, editorial illustration",
    ),
}


def main():
    path = ROOT / "content/fixtures/13_connected_catalogue.json"
    data = json.loads(path.read_text())
    for entity in data["entities"]:
        if entity["name_en"] not in ASSIGNMENTS:
            continue
        filename, es, en = ASSIGNMENTS[entity["name_en"]]
        entity["media"] = {
            "path": "Connected/" + filename,
            "original_path": "Connected/" + filename,
            "role": "editorial",
            "alt_es": es,
            "alt_en": en,
            "source_url": "Connected/" + filename,
            "author": "Atlas Ideológico · ilustración vectorial editorial creada con asistencia de IA",
            "license": "Original project artwork; not an official emblem",
            "license_url": "",
            "modifications": "Original SVG; no third-party image incorporated.",
            "framing": "50% 50%",
        }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    manifest = []
    for entity in data["entities"]:
        media = entity.get("media")
        manifest.append(
            {
                "entity_uuid": entity["uuid"],
                "name": entity["name_es"],
                "media": media,
                "review_status": "reviewed" if media else "missing_verified_asset",
                "sha256": hashlib.sha256(
                    (MEDIA / media["path"].split("/")[-1]).read_bytes()
                ).hexdigest()
                if media
                else None,
                "reason": "Explicitly assigned representative asset; original and metadata retained."
                if media
                else "No verified reusable asset selected; legacy flags with unknown provenance were not promoted.",
            }
        )
    (ROOT / "content/fixtures/media-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Explicit media manifest: {sum(bool(e.get('media')) for e in data['entities'])}/{len(data['entities'])} assets"
    )


if __name__ == "__main__":
    main()
