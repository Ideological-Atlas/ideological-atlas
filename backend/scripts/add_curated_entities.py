"""Add the curated movements, organisations, figures and regimes to the catalogue.

Every curated entity receives one published general profile that answers the
same public axes as the rest of the catalogue. Values are a documented,
weighted combination of the already catalogued positions named in
``backend/scripts/curated/``: the tool never invents an unbounded score, widens
the margin to reflect the inference and states in every row that entity-specific
sources are still required. Running it again replaces the same identifiers
instead of duplicating content.

Media:

* movements, organisations and regimes get a deterministic editorial SVG plate;
* figures use the locally derived silhouettes built by
  ``build_curated_silhouettes.py`` from the person's Wikidata portrait.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import figures, movements, organizations, regimes  # noqa: E402
from curated.ids import (  # noqa: E402
    BLEND_SOURCE_UUID,
    entity_uuid,
    identity_source_uuid,
    profile_uuid,
)

FIXTURES = ROOT / "content/fixtures"
MEDIA = FIXTURES / "connected-media"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
MANIFEST = FIXTURES / "media-manifest.json"
IDENTITY = ROOT / "content/editorial/curated-identity.json"
PORTRAITS = ROOT / "content/editorial/curated-portraits.json"
SILHOUETTE_REVIEW = ROOT / "content/editorial/silhouette-review.json"
CHECKED = "2026-09-15"

BLEND_JUSTIFICATION_ES = (
    "Estimación provisional: media ponderada de {anchors}. El margen amplía la incertidumbre "
    "declarada y la dispersión entre referencias; requiere fuentes propias de esta entidad."
)
BLEND_JUSTIFICATION_EN = (
    "Provisional estimate: weighted mean of {anchors}. The margin widens the declared "
    "uncertainty and the dispersion between references; entity-specific sources are still required."
)
BLEND_INTERPRETATION_ES = (
    "Perfil completo provisional elaborado por el proyecto para esta "
    "entidad. Cada posición combina,"
    "de forma ponderada y explícita, las posiciones ya catalogadas de las "
    "referencias indicadas en cada"
    "eje; no es una investigación documental propia. Los márgenes "
    "incorporan la incertidumbre declarada"
    "de esas referencias y su dispersión. Sustituir fila por fila con "
    "fuentes de la entidad antes de"
    "presentar el perfil como revisión histórica definitiva."
)
BLEND_INTERPRETATION_EN = (
    "Complete provisional profile produced by the project for this entity. "
    "Each position is an explicit"
    "weighted combination of the already catalogued positions of the "
    "references named on that axis; it is"
    "not independent documentary research. Margins incorporate those "
    "references' declared uncertainty and"
    "their dispersion. Replace row by row with entity-specific sources "
    "before presenting the profile as a"
    "definitive historical review."
)
ENTITY_NOTE = (
    "Identidad y descripción propias del proyecto. Posiciones provisionales "
    "combinadas a partir de las"
    "referencias indicadas; pendientes de sustitución por fuentes de la entidad."
)

MOTIFS = {
    "book": (
        "Libro abierto",
        "Open book",
        '<path d="M190 102q55-20 110 12 55-32 110-12v150q-55-20-110 '
        '12-55-32-110-12Z"/><path d="M300 114v150m-86-124 62 12m-62 28 62 '
        '12m48-40 62-12m-62 52 62-12"/>',
    ),
    "production": (
        "Producción y organización económica",
        "Production and economic organisation",
        '<path d="M178 253V125l80 48v-48l80 48v-48l70 48V92h24v161Z"/><path '
        'd="M210 216h25m40 0h25m40 0h25"/>',
    ),
    "assembly": (
        "Representación y deliberación",
        "Representation and deliberation",
        '<path d="M165 246a135 135 0 0 1 270 0m-35 0a100 100 0 0 0-200 0m35 '
        '0a65 65 0 0 1 130 0"/><path d="M280 240v-38h40v38m-163-14 43 8m9-82 30 '
        '30m63-75v42m62 3-28 30m59 52 43-8"/>',
    ),
    "network": (
        "Red descentralizada",
        "Decentralised network",
        '<path d="m225 112 145 5 52 118-132 27-97-62Z M225 112l65 '
        '150m80-145-177 83m229 35-197-123"/><circle cx="225" cy="112" '
        'r="13"/><circle cx="370" cy="117" r="13"/><circle cx="422" cy="235" '
        'r="13"/><circle cx="290" cy="262" r="13"/><circle cx="193" cy="200" '
        'r="13"/>',
    ),
    "institution": (
        "Instituciones y autoridad",
        "Institutions and authority",
        '<path d="m178 142 122-60 122 60Zm12 26h220m-210 '
        '91h200m-190-89v85m57-85v85m57-85v85m57-85v85"/>',
    ),
    "world": (
        "Relaciones entre territorios",
        "Relations between territories",
        '<circle cx="300" cy="175" r="91"/><ellipse cx="300" cy="175" rx="43" '
        'ry="91"/><path d="M209 175h182m-169-46h156m-156 92h156M155 90l27 '
        '20m243 138 25 23"/>',
    ),
    "ecology": (
        "Relación entre sociedad y medio ambiente",
        "Society and the environment",
        '<path d="M270 264V145m0 57c-85 0-97-61-99-102 77-4 113 32 99 '
        '102Zm0-36c-2-87 64-97 134-100-5 77-42 111-134 100Z m-50 97h128"/>',
    ),
    "care": (
        "Cuidados y protección",
        "Care and protection",
        '<path d="m168 198 65 51h120l79-65m-240-1 62 27h75q32 0 '
        '32-24h-76l-43-32h-56m98-14c-83-51-35-101 7-62 43-39 89 11-7 62Z"/>',
    ),
    "equality": (
        "Igualdad y derechos",
        "Equality and rights",
        '<path d="M300 89v172m-66 0h132M200 129h200m-182 3-38 83h76Zm162 0-38 '
        '83h76Z"/><circle cx="300" cy="91" r="10"/>',
    ),
    "peace": (
        "Rama de olivo y acción no violenta",
        "Olive branch and non-violent action",
        '<path d="M201 263q117-62 190-175M248 227q-40-73-29-104 61 21 47 '
        "88m25-25q-19-74 9-106 43 39 9 95m28-44q-1-58 35-74 22 39-23 64m-99 "
        '105q63 18 103-12-24-39-85-10"/>',
    ),
    "science": (
        "Conocimiento y tecnología",
        "Knowledge and technology",
        '<circle cx="300" cy="176" r="14"/><ellipse cx="300" cy="176" rx="118" '
        'ry="42"/><ellipse cx="300" cy="176" rx="118" ry="42" '
        'transform="rotate(60 300 176)"/><ellipse cx="300" cy="176" rx="118" '
        'ry="42" transform="rotate(120 300 176)"/>',
    ),
    "workers": (
        "Trabajo y cooperación",
        "Labour and cooperation",
        '<path d="M165 226v-81l70 26 65-30 70 30 65-26v81l-65 24-70-36-65 '
        '36Zm70-55 65 43 70-43M235 250v-79m135 79v-79"/>',
    ),
}

DEFAULT_MOTIF = {
    "movimiento": "assembly",
    "organizacion": "institution",
    "regimen": "institution",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def first_sentence(text: str) -> str:
    """Short catalogue description: the first sentence of the neutral text."""
    cut = text.find(". ")
    return text[: cut + 1] if cut != -1 else text


def editorial_media(uuid: str, name_es: str, name_en: str, color: str, motif: str) -> dict:
    es, en, paths = MOTIFS[motif]
    filename = f"{uuid}-editorial.svg"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 360">'
        f'<rect width="600" height="360" fill="{html.escape(color)}"/>'
        '<rect width="600" height="360" fill="#101827" opacity=".4"/>'
        '<circle cx="520" cy="10" r="220" fill="white" opacity=".04"/>'
        '<circle cx="35" cy="365" r="240" fill="white" opacity=".05"/>'
        f'<g fill="none" stroke="#fff8e8" stroke-width="6" stroke-linecap="round" '
        f'stroke-linejoin="round">{paths}</g>'
        '<path d="M236 306h128" stroke="#fff8e8" stroke-width="2" opacity=".45"/></svg>\n'
    )
    (MEDIA / filename).write_text(svg, encoding="utf-8")
    return {
        "path": f"Connected/{filename}",
        "original_path": f"Connected/{filename}",
        "role": "editorial",
        "alt_es": f"{es}: ilustración editorial de {name_es}; no es un emblema oficial",
        "alt_en": f"{en}: editorial illustration for {name_en}; not an official emblem",
        "source_url": f"Connected/{filename}",
        "author": "Atlas Ideológico · ilustración vectorial editorial creada con asistencia de IA",
        "license": "Original project artwork; not an official emblem",
        "license_url": "",
        "modifications": "Original vector illustration; no third-party raster assets incorporated.",
        "framing": "50% 50%",
        "style": "illustration",
        "fit": "contain",
    }


def figure_media(entry: dict, uuid: str, record: dict) -> dict:
    """Credited reference portrait. The atlas shows a silhouette or a pending notice."""
    return {
        "path": record["path"],
        "original_path": record["path"],
        "role": "portrait",
        "alt_es": f"Retrato de referencia acreditado de {entry['name_es']}; "
        "pendiente de silueta revisada",
        "alt_en": f"Credited reference portrait of {entry['name_en']}; reviewed silhouette pending",
        "source_url": record["source_url"],
        "author": record["author"],
        "license": record["license"],
        "license_url": record.get("license_url", ""),
        "modifications": (
            "Wikimedia reference retained unchanged and credited. Figures are shown "
            "as reviewed black"
            "silhouettes in this atlas, so this portrait stays as a reference and "
            "the interface shows the"
            "pending notice until a silhouette derivative is approved. No endorsement is implied."
        ),
        "framing": "50% 25%",
        "style": "photograph",
        "fit": "cover",
    }


def anchor_names(anchors: dict[str, float]) -> str:
    return ", ".join(f"{name} ({round(weight * 100)} %)" for name, weight in anchors.items())


def blend_positions(
    axis_uuids: list[str],
    anchors: dict[str, dict[str, dict]],
    weights: dict[str, float],
    justification_es: str,
    justification_en: str,
) -> list[dict]:
    positions = []
    for axis in axis_uuids:
        usable = []
        for name, weight in weights.items():
            position = anchors[name].get(axis)
            if (
                position
                and position.get("status") == "numeric"
                and position.get("value") is not None
            ):
                usable.append((weight, position))
        if not usable:
            positions.append(
                {
                    "axis_uuid": axis,
                    "status": "no_evidence",
                    "justification_es": "Ninguna de las referencias usadas documenta este "
                    "eje para la entidad.",
                    "justification_en": "None of the references used documents this axis "
                    "for the entity.",
                    "source_ids": [BLEND_SOURCE_UUID],
                }
            )
            continue
        total = sum(weight for weight, _ in usable)
        mean = sum(weight * position["value"] for weight, position in usable) / total
        variance = (
            sum(weight * (position["value"] - mean) ** 2 for weight, position in usable) / total
        )
        dispersion = variance**0.5
        margin_left = min(
            100,
            round(
                sum(weight * position.get("margin_left", 0) for weight, position in usable) / total
                + 0.5 * dispersion
                + 6
            ),
        )
        margin_right = min(
            100,
            round(
                sum(weight * position.get("margin_right", 0) for weight, position in usable) / total
                + 0.5 * dispersion
                + 6
            ),
        )
        positions.append(
            {
                "axis_uuid": axis,
                "status": "numeric",
                "value": max(-100, min(100, round(mean))),
                "margin_left": margin_left,
                "margin_right": margin_right,
                "justification_es": justification_es,
                "justification_en": justification_en,
                "source_ids": [BLEND_SOURCE_UUID],
            }
        )
    return positions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    catalogue = load(CATALOGUE)
    manifest = {row["entity_uuid"]: row for row in load(MANIFEST)}
    identity = load(IDENTITY)
    portraits = load(PORTRAITS) if PORTRAITS.exists() else {}
    review_ledger = (
        {row["entity_uuid"]: row for row in load(SILHOUETTE_REVIEW)}
        if SILHOUETTE_REVIEW.exists()
        else {}
    )

    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    profiles = {profile["uuid"]: profile for profile in catalogue["profiles"]}
    existing_profiles = {uuid: dict(profile) for uuid, profile in profiles.items()}
    sources = {source["uuid"]: source for source in catalogue["sources"]}

    published_profiles: dict[str, str] = {}
    for profile in catalogue["profiles"]:
        if profile.get("status") != "published" or profile.get("scope", "general") != "general":
            continue
        entity = entities.get(profile["entity_uuid"])
        if not entity or entity.get("status") != "published":
            continue
        published_profiles[entity["name_es"]] = profile["uuid"]
    anchor_positions = {
        name: {position["axis_uuid"]: position for position in profiles[uuid]["positions"]}
        for name, uuid in published_profiles.items()
    }

    curated = (
        [("movimiento", item) for item in movements.MOVEMENTS]
        + [("organizacion", item) for item in organizations.ORGANIZATIONS]
        + [("figura", item) for item in figures.FIGURES]
        + [("regimen", item) for item in regimes.REGIMES]
    )
    curated_uuids = {entity_uuid(item["name_en"]) for _kind, item in curated}
    # Re-running replaces the same identifiers; only unrelated duplicates are an error.
    existing_names = {
        entity["name_es"] for uuid, entity in entities.items() if uuid not in curated_uuids
    }
    for _kind, item in curated:
        if item["name_es"] in existing_names:
            raise SystemExit(f"Curated entry duplicates an existing identity: {item['name_es']}")

    sources[BLEND_SOURCE_UUID] = {
        "uuid": BLEND_SOURCE_UUID,
        "title": "Combined provisional positions (curated additions)",
        "url": (
            "https://github.com/Ideological-Atlas/ideological-atlas/blob/main/"
            "backend/scripts/add_curated_entities.py"
        ),
        "publisher": "Atlas Ideológico · curated addition tool",
        "accessed": CHECKED,
        "locator": (
            "Weighted combination of already catalogued positions, recorded per entity in "
            "backend/scripts/curated/. Provisional until replaced by entity-specific sources."
        ),
    }

    created = 0
    position_count = 0
    for kind, item in curated:
        uuid = entity_uuid(item["name_en"])
        record = identity.get(uuid, {})
        if not record.get("wikidata"):
            raise SystemExit(
                f"Missing verified identity for {item['name_es']}; run verify_curated_identities.py"
            )
        anchors = item["anchors"]
        for name in anchors:
            if name not in anchor_positions:
                raise SystemExit(f"Unknown anchor reference {name!r} for {item['name_es']}")
        axis_uuids = sorted({axis for name in anchors for axis in anchor_positions[name]})
        justification_es = BLEND_JUSTIFICATION_ES.format(anchors=anchor_names(anchors))
        justification_en = BLEND_JUSTIFICATION_EN.format(anchors=anchor_names(anchors))

        if kind == "figura":
            portrait = portraits.get(uuid)
            if not portrait:
                raise SystemExit(
                    f"Missing reference portrait for {item['name_es']}; "
                    "run build_curated_portraits.py"
                )
            media = figure_media(item, uuid, portrait)
            review_ledger[uuid] = {
                "entity_uuid": uuid,
                "name": item["name_es"],
                "path": media["path"],
                "status": "pending",
                "review_note": (
                    "Silueta pendiente. El retrato de referencia está acreditado con su "
                    "autoría y licencia;"
                    "la interfaz muestra el aviso de silueta pendiente en lugar de la fotografía."
                ),
                "author": media["author"],
                "reviewed_at": CHECKED,
                "tool": "not derived",
                "prompt": (
                    f"Commons reference: {portrait['commons_file']}. A local deterministic "
                    "derivation was tested and discarded for insufficient likeness; an approved "
                    "silhouette is still required."
                ),
            }
        else:
            media = editorial_media(
                uuid,
                item["name_es"],
                item["name_en"],
                item["color"],
                item.get("motif", DEFAULT_MOTIF[kind]),
            )

        identity_source = identity_source_uuid(uuid)
        reference = record.get("wiki_es") or record.get("wiki_en")
        sources[identity_source] = {
            "uuid": identity_source,
            "title": f"Identidad / Identity: {item['name_es']}",
            "url": (
                f"https://es.wikipedia.org/wiki/{reference.replace(' ', '_')}"
                if record.get("wiki_es")
                else f"https://en.wikipedia.org/wiki/{record['wiki_en'].replace(' ', '_')}"
            ),
            "publisher": "Wikipedia / Wikidata",
            "accessed": CHECKED,
            "locator": (
                f"Wikidata {record['wikidata']}. Identity, chronology and institutional "
                "context only; not evidence for numerical positions."
            ),
        }

        aliases = [item["name_es"], item["name_en"], *item.get("aliases", [])]
        entity = {
            "uuid": uuid,
            "entity_type": kind,
            "name_es": item["name_es"],
            "name_en": item["name_en"],
            "aliases": sorted({alias for alias in aliases if alias}),
            "description_es": first_sentence(item["es"]["neutral"]),
            "description_en": first_sentence(item["en"]["neutral"]),
            "description_neutral_es": item["es"]["neutral"],
            "description_neutral_en": item["en"]["neutral"],
            "description_supporter_es": item["es"]["support"],
            "description_supporter_en": item["en"]["support"],
            "description_detractor_es": item["es"]["critique"],
            "description_detractor_en": item["en"]["critique"],
            "traditions": item.get("traditions", []),
            "topics": item.get("topics", []),
            "places": item.get("places", []),
            "period_start": item.get("start"),
            "period_end": item.get("end"),
            "color": item["color"],
            "status": "published",
            "wikidata_id": record["wikidata"],
            "wikipedia_urls": {
                **(
                    {"es": f"https://es.wikipedia.org/wiki/{record['wiki_es'].replace(' ', '_')}"}
                    if record.get("wiki_es")
                    else {}
                ),
                **(
                    {"en": f"https://en.wikipedia.org/wiki/{record['wiki_en'].replace(' ', '_')}"}
                    if record.get("wiki_en")
                    else {}
                ),
            },
            "wikipedia_checked": CHECKED,
            "media": media,
            "source_ids": [identity_source, BLEND_SOURCE_UUID],
            "editorial_note": ENTITY_NOTE,
        }
        entities[uuid] = entity

        profile = {
            "uuid": profile_uuid(uuid),
            "entity_uuid": uuid,
            "name_es": f"Perfil general de {item['name_es']}",
            "name_en": f"General profile of {item['name_en']}",
            "period_start": item.get("start"),
            "period_end": item.get("end"),
            "editorial_version": "curated-blend-1",
            "status": "published",
            "scope": "general",
            "scope_axis_uuids": [],
            "scope_label_es": "",
            "scope_label_en": "",
            "interpretation_es": BLEND_INTERPRETATION_ES,
            "interpretation_en": BLEND_INTERPRETATION_EN,
            "source_ids": [identity_source, BLEND_SOURCE_UUID],
            "positions": blend_positions(
                axis_uuids, anchor_positions, anchors, justification_es, justification_en
            ),
        }
        profiles[profile["uuid"]] = profile
        # Keep the editorial context layer: a rebuilt blend must not drop the
        # documented answers and their justifications.
        previous = existing_profiles.get(profile["uuid"]) or {}
        for field in ("context_answers", "context_assessments"):
            if previous.get(field):
                profiles[profile["uuid"]][field] = previous[field]
        position_count += len(profile["positions"])

        asset = MEDIA / Path(media["path"]).name
        manifest[uuid] = {
            "entity_uuid": uuid,
            "name": item["name_es"],
            "media": media,
            "review_status": "reviewed",
            "sha256": hashlib.sha256(asset.read_bytes()).hexdigest(),
            "reason": (
                "Editorial plate written by add_curated_entities.py; not an official emblem."
                if kind != "figura"
                else (
                    "Credited Wikimedia reference portrait retained; reviewed silhouette "
                    "still pending."
                )
            ),
        }
        created += 1

    catalogue.update(
        entities=list(entities.values()),
        profiles=sorted(profiles.values(), key=lambda item: (item["entity_uuid"], item["uuid"])),
        sources=list(sources.values()),
    )
    if not args.dry_run:
        CATALOGUE.write_text(
            json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        MANIFEST.write_text(
            json.dumps(list(manifest.values()), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        SILHOUETTE_REVIEW.write_text(
            json.dumps(list(review_ledger.values()), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"entities={len(catalogue['entities'])} profiles={len(catalogue['profiles'])} "
        f"sources={len(catalogue['sources'])} curated_added={created} positions={position_count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
