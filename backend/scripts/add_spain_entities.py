"""Create the Spanish expansion entities, media and draft profiles.

Entities and identity sources are published immediately; each profile is written
as ``draft`` with no positions. ``generate_documented_positions.py`` fills the
axes from documented evidence and publishes the profile. Running the command
again replaces the same stable identifiers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from add_curated_entities import (  # noqa: E402
    DEFAULT_MOTIF,
    editorial_media,
    figure_media,
    first_sentence,
    load,
)
from curated import spain  # noqa: E402
from curated.ids import entity_uuid, identity_source_uuid, profile_uuid  # noqa: E402

FIXTURES = ROOT / "content/fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
MANIFEST = FIXTURES / "media-manifest.json"
MEDIA = FIXTURES / "connected-media"
IDENTITY = ROOT / "content/editorial/spain-identity.json"
COPY = ROOT / "content/editorial/spain-copy.json"
PORTRAITS = ROOT / "content/editorial/spain-portraits.json"
SILHOUETTE_REVIEW = ROOT / "content/editorial/silhouette-review.json"
CHECKED = "2026-09-15"


def atomic_write(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


METHOD_SOURCE = "documented-axes-method"
ENTITY_NOTE = (
    "Identidad y descripción propias del proyecto a partir del material de referencia "
    "citado. Las posiciones del perfil están documentadas eje a eje con sus fuentes; "
    "no son estimaciones de familia salvo cuando la fila lo declara."
)
INTERPRETATION_ES = (
    "Perfil general del período democrático. Cada eje se decide con el material factual "
    "recopilado para la entidad y cita las fuentes que sostienen el valor; los márgenes "
    "reflejan la incertidumbre documental de cada lado. Las filas sin evidencia suficiente "
    "declaran la inferencia de familia que las resuelve."
)
INTERPRETATION_EN = (
    "General profile of the democratic period. Every axis is decided from the factual "
    "material collected for the entity and cites the sources supporting the value; margins "
    "reflect the documentary uncertainty on each side. Rows without enough evidence declare "
    "the family inference that resolves them."
)


def method_source() -> dict:
    return {
        "uuid": METHOD_SOURCE,
        "title": "Método documentado de posiciones (ampliación española)",
        "url": (
            "https://github.com/Ideological-Atlas/ideological-atlas/blob/main/"
            "backend/scripts/generate_documented_positions.py"
        ),
        "publisher": "Atlas Ideológico · herramienta de altas documentadas",
        "accessed": CHECKED,
        "locator": (
            "Cada fila cita las fuentes usadas; este registro documenta el método, no una "
            "postura de la entidad."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    catalogue = load(CATALOGUE)
    manifest = {row["entity_uuid"]: row for row in load(MANIFEST)}
    identity = load(IDENTITY)
    copy = load(COPY) if COPY.exists() else {}
    portraits = load(PORTRAITS) if PORTRAITS.exists() else {}
    review_ledger = (
        {row["entity_uuid"]: row for row in load(SILHOUETTE_REVIEW)}
        if SILHOUETTE_REVIEW.exists()
        else {}
    )

    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    profiles = {profile["uuid"]: profile for profile in catalogue["profiles"]}
    previous_profiles = {uuid: dict(profile) for uuid, profile in profiles.items()}
    sources = {source["uuid"]: source for source in catalogue["sources"]}
    sources[METHOD_SOURCE] = method_source()

    existing_names = {
        entity["name_es"]
        for uuid, entity in entities.items()
        if uuid not in {entity_uuid(item["name_en"]) for item in spain.ALL}
    }
    for item in spain.ALL:
        if item["name_es"] in existing_names:
            raise SystemExit(f"Spanish entry duplicates an existing identity: {item['name_es']}")

    created = 0
    missing: list[str] = []
    for item in spain.ALL:
        uuid = entity_uuid(item["name_en"])
        record = identity.get(uuid, {})
        texts = copy.get(uuid, {})
        if not record.get("wikidata"):
            missing.append(f"{item['name_es']}: identity")
            continue
        if not texts.get("neutral_es"):
            missing.append(f"{item['name_es']}: copy")
            continue

        identity_source = identity_source_uuid(uuid)
        reference = record.get("wiki_es") or record.get("wiki_en")
        if reference:
            identity_url = (
                f"https://es.wikipedia.org/wiki/{reference.replace(' ', '_')}"
                if record.get("wiki_es")
                else f"https://en.wikipedia.org/wiki/{record['wiki_en'].replace(' ', '_')}"
            )
        else:
            identity_url = f"https://www.wikidata.org/wiki/{record['wikidata']}"
        sources[identity_source] = {
            "uuid": identity_source,
            "title": f"Identidad / Identity: {item['name_es']}",
            "url": identity_url,
            "publisher": "Wikipedia / Wikidata",
            "accessed": CHECKED,
            "locator": (
                f"Wikidata {record['wikidata']}. Identidad, cronología y contexto "
                "institucional; no es evidencia de las posiciones numéricas."
            ),
        }

        portrait = portraits.get(uuid)
        if item["kind"] == "figura" and portrait:
            media = figure_media(item, uuid, portrait)
            review_ledger[uuid] = {
                "entity_uuid": uuid,
                "name": item["name_es"],
                "path": media["path"],
                "status": "pending",
                "review_note": (
                    "Silueta pendiente. El retrato de referencia está acreditado con su "
                    "autoría y licencia; la interfaz muestra el aviso de silueta pendiente."
                ),
                "author": media["author"],
                "reviewed_at": CHECKED,
                "tool": "not derived",
                "prompt": (
                    f"Commons reference: {portrait['commons_file']}. Black silhouette "
                    "derivative still required."
                ),
            }
        else:
            media = editorial_media(
                uuid,
                item["name_es"],
                item["name_en"],
                item["color"],
                item.get("motif") or DEFAULT_MOTIF.get(item["kind"], "institution"),
            )
            media["fit"] = "cover"
            # Each plate carries its identifier so two entities that share colour
            # and motif never produce byte-identical assets.
            plate = MEDIA / Path(media["path"]).name
            plate.write_text(
                plate.read_text(encoding="utf-8") + f"<!-- {uuid} -->\n", encoding="utf-8"
            )

        entity = {
            "uuid": uuid,
            "entity_type": item["kind"],
            "name_es": item["name_es"],
            "name_en": item["name_en"],
            "aliases": sorted({item["name_es"], item["name_en"]}),
            "description_es": first_sentence(texts["neutral_es"]),
            "description_en": first_sentence(texts["neutral_en"]),
            "description_neutral_es": texts["neutral_es"],
            "description_neutral_en": texts["neutral_en"],
            "description_supporter_es": texts["support_es"],
            "description_supporter_en": texts["support_en"],
            "description_detractor_es": texts["critique_es"],
            "description_detractor_en": texts["critique_en"],
            "traditions": [],
            "topics": [],
            "places": ["España"],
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
            "source_ids": [identity_source, METHOD_SOURCE],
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
            "editorial_version": "documented-spain-1",
            "status": "draft",
            "scope": "general",
            "scope_axis_uuids": [],
            "scope_label_es": "",
            "scope_label_en": "",
            "interpretation_es": INTERPRETATION_ES,
            "interpretation_en": INTERPRETATION_EN,
            "source_ids": [identity_source, METHOD_SOURCE],
            "positions": [],
        }
        previous = previous_profiles.get(profile["uuid"]) or {}
        for field in ("positions", "context_answers", "context_assessments", "status"):
            if previous.get(field):
                profile[field] = previous[field]
        profiles[profile["uuid"]] = profile

        asset = MEDIA / Path(media["path"]).name
        manifest[uuid] = {
            "entity_uuid": uuid,
            "name": item["name_es"],
            "media": media,
            "review_status": "pending" if item["kind"] == "figura" and portrait else "reviewed",
            "sha256": hashlib.sha256(asset.read_bytes()).hexdigest(),
            "reason": (
                "Credited Wikimedia reference portrait retained; reviewed silhouette pending."
                if item["kind"] == "figura" and portrait
                else "Editorial plate written by add_spain_entities.py; not an official emblem."
            ),
        }
        created += 1

    catalogue.update(
        entities=list(entities.values()),
        profiles=sorted(profiles.values(), key=lambda row: (row["entity_uuid"], row["uuid"])),
        sources=list(sources.values()),
    )
    if not args.dry_run:
        atomic_write(CATALOGUE, json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n")
        atomic_write(
            MANIFEST, json.dumps(list(manifest.values()), ensure_ascii=False, indent=2) + "\n"
        )
        atomic_write(
            SILHOUETTE_REVIEW,
            json.dumps(list(review_ledger.values()), ensure_ascii=False, indent=2) + "\n",
        )
    print(
        f"spain_added={created} total_entities={len(catalogue['entities'])} "
        f"total_profiles={len(catalogue['profiles'])} missing={len(missing)}"
    )
    for line in missing[:40]:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
