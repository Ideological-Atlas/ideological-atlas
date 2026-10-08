"""Materialise one complete, traceable comparison profile for every active entity.

The legacy catalogue already contains one position for every legacy entity/axis pair.
This command makes those values usable by the connected catalogue without silently
claiming that they are newly researched. Existing documentary positions always win;
the imported rows retain their original bilingual rationale and are attributed to a
fixture source so editorial review can replace them incrementally.
"""

from __future__ import annotations

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
EDITORIAL = ROOT / "content" / "editorial"
LEGACY_SOURCE = "legacy-fixture-positions"
LEGACY_JUSTIFICATION_ES = (
    "Estimación heredada de la fixture; conserva el valor y el margen originales "
    "y requiere revisión documental."
)
LEGACY_JUSTIFICATION_EN = (
    "Estimate imported from the legacy fixture; the original value and margin are "
    "retained and documentary review is still required."
)


def stable_profile(entity_uuid: str, suffix: str = "complete") -> str:
    return uuid5(NAMESPACE_URL, f"https://ideologicalatlas.com/profile/{entity_uuid}/{suffix}").hex


def main() -> None:
    path = FIXTURES / "13_connected_catalogue.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    legacy = {
        row["fields"]["uuid"].replace("-", ""): row["fields"]
        for row in json.loads((FIXTURES / "05_ideologies.json").read_text(encoding="utf-8"))
    }
    definitions = json.loads((FIXTURES / "06_axis_definitions.json").read_text(encoding="utf-8"))
    axes = {
        row["pk"]: row["fields"]["uuid"].replace("-", "")
        for row in json.loads((FIXTURES / "03_axes.json").read_text(encoding="utf-8"))
        if row["model"] == "ideology.ideologyaxis"
    }
    resolutions = json.loads((EDITORIAL / "legacy-resolutions.json").read_text(encoding="utf-8"))
    destination_source: dict[str, str] = {}
    for resolution in resolutions:
        for destination in resolution["destinations"]:
            # A direct identity is more authoritative than a split destination.
            destination_source.setdefault(destination, resolution["legacy_uuid"])
    for uuid in legacy:
        destination_source[uuid] = uuid
    # These five editorial stage records were introduced during the connected
    # migration and therefore have no legacy identity of their own. Their
    # fallback is explicit (and documented below), never inferred at runtime.
    destination_source.update(
        {
            # Charter / socialist platform
            "184070d1768856249d7f6e1dc86fc7d8": "949cf24dded943b8916a3a64f634d122",
            "2e489061a6e7501db3982986a5e17530": "949cf24dded943b8916a3a64f634d122",
            # Thatcher stage / neoliberal legacy
            "81b2569c34a557b49aeb70f6790b15d8": "e0f7a5275dde45a5b3dd627bee5fa68d",
            # Constitutional democratic stage
            "355cce0e46345a97be16e305a13e3549": "71be5ab5a5db43b3a01fdf950e3c0343",
            "68dc6655102c54f3a991fef8ad03a7f4": "949cf24dded943b8916a3a64f634d122",
        }
    )

    source = {
        "uuid": LEGACY_SOURCE,
        "title": "Legacy axis definitions (fixture import)",
        "url": "https://github.com/Ideological-Atlas/ideological-atlas/blob/main/content/fixtures/06_axis_definitions.json",
        "publisher": "Atlas Ideológico · archived fixture",
        "accessed": "2026-09-15",
        "locator": (
            "One legacy definition per axis and entity. Values are provisional until "
            "a documentary source replaces this fixture reference."
        ),
    }
    data["sources"] = [item for item in data["sources"] if item["uuid"] != LEGACY_SOURCE]
    data["sources"].append(source)
    entities = {item["uuid"]: item for item in data["entities"]}
    existing_by_entity: dict[str, list[dict]] = {}
    for profile in data["profiles"]:
        existing_by_entity.setdefault(profile["entity_uuid"], []).append(profile)

    by_legacy_axis: dict[str, dict[int, dict]] = {}
    for row in definitions:
        fields = row["fields"]
        legacy_uuid = fields["ideology"]
        # The fixture stores the legacy integer foreign key, not the UUID.
        by_legacy_axis.setdefault(str(legacy_uuid), {})[fields["axis"]] = fields
    legacy_pk_to_uuid = {
        str(row["pk"]): row["fields"]["uuid"].replace("-", "")
        for row in json.loads((FIXTURES / "05_ideologies.json").read_text(encoding="utf-8"))
    }
    by_uuid: dict[str, dict[int, dict]] = {
        legacy_pk_to_uuid[pk]: values
        for pk, values in by_legacy_axis.items()
        if pk in legacy_pk_to_uuid
    }

    generated = 0
    filled = 0
    for entity_uuid, entity in entities.items():
        if entity.get("status") == "retired":
            continue
        legacy_uuid = destination_source.get(entity_uuid)
        source_rows = by_uuid.get(legacy_uuid or "", {})
        if not source_rows:
            raise SystemExit(f"No legacy definitions for active entity {entity_uuid}")
        entity.setdefault("source_ids", [])
        if LEGACY_SOURCE not in entity["source_ids"]:
            entity["source_ids"].append(LEGACY_SOURCE)
        # Publish the complete comparison material, while making its provisional nature explicit.
        entity["status"] = "published"
        note = (
            "Complete provisional positions imported from legacy fixture; replace each "
            "row with documentary evidence during editorial review."
        )
        if entity_uuid in {
            "184070d1768856249d7f6e1dc86fc7d8",
            "2e489061a6e7501db3982986a5e17530",
            "81b2569c34a557b49aeb70f6790b15d8",
            "355cce0e46345a97be16e305a13e3549",
            "68dc6655102c54f3a991fef8ad03a7f4",
        }:
            note += (
                " Fallback mapping is explicit in generate_complete_profiles.py and "
                "requires stage-specific review."
            )
        if note not in entity.get("editorial_note", ""):
            entity["editorial_note"] = f"{entity.get('editorial_note', '').strip()} {note}".strip()

        # Keep retired historical experiments intact, but ensure every public
        # entity has a usable general profile of its own.
        profiles = [
            profile
            for profile in existing_by_entity.get(entity_uuid, [])
            if profile.get("status") == "published"
        ]
        if not profiles:
            profiles = [
                {
                    "uuid": stable_profile(entity_uuid),
                    "entity_uuid": entity_uuid,
                    "name_es": f"Perfil completo de {entity['name_es']}",
                    "name_en": f"Complete profile of {entity['name_en']}",
                    "period_start": entity.get("period_start"),
                    "period_end": entity.get("period_end"),
                    "editorial_version": "legacy-fixture-1",
                    "status": "published",
                    "scope": "general",
                    "scope_axis_uuids": [],
                    "scope_label_es": "",
                    "scope_label_en": "",
                    "interpretation_es": (
                        "Perfil completo provisional generado a partir de las fixtures heredadas. "
                        "Los valores y márgenes conservan la estimación original y sus "
                        "explicaciones "
                        "bilingües; no constituyen evidencia histórica independiente hasta que se "
                        "sustituya la referencia de fixture por fuentes documentales."
                    ),
                    "interpretation_en": (
                        "Complete provisional profile generated from the legacy fixtures. Values, "
                        "margins and bilingual explanations preserve the original estimate; they "
                        "are not independent historical evidence until the fixture reference is "
                        "replaced by documentary sources."
                    ),
                    "source_ids": [LEGACY_SOURCE],
                    "positions": [],
                }
            ]
            data["profiles"].append(profiles[0])
            existing_by_entity[entity_uuid] = profiles
            generated += 1
        for profile in profiles:
            existing = {
                position["axis_uuid"]: position for position in profile.get("positions", [])
            }
            positions = []
            for axis_pk, fields in sorted(source_rows.items()):
                axis_uuid = axes.get(axis_pk)
                if not axis_uuid:
                    continue
                if axis_uuid in existing and existing[axis_uuid].get("source_ids") != [
                    LEGACY_SOURCE
                ]:
                    positions.append(existing[axis_uuid])
                    continue
                indifferent = bool(fields.get("is_indifferent"))
                positions.append(
                    {
                        "axis_uuid": axis_uuid,
                        "status": "not_applicable" if indifferent else "numeric",
                        "value": None if indifferent else fields.get("value"),
                        "margin_left": 0 if indifferent else int(fields.get("margin_left") or 0),
                        "margin_right": 0 if indifferent else int(fields.get("margin_right") or 0),
                        # The complete bilingual legacy text remains in 06_axis_definitions.json;
                        # DynamoDB stores this compact traceable note to stay below 400 KB/item.
                        "justification_es": LEGACY_JUSTIFICATION_ES,
                        "justification_en": LEGACY_JUSTIFICATION_EN,
                        "source_ids": [LEGACY_SOURCE],
                    }
                )
                filled += 1
            profile["positions"] = positions
            profile.setdefault("source_ids", [])
            if LEGACY_SOURCE not in profile["source_ids"]:
                profile["source_ids"].append(LEGACY_SOURCE)
            if not str(profile.get("editorial_version", "")).endswith("legacy-fixture"):
                profile["editorial_version"] = (
                    f"{profile.get('editorial_version', 'documentary-1')}+legacy-fixture"
                )
            if not any(
                marker in profile.get("interpretation_es", "").lower()
                for marker in ("legacy fixture", "posiciones restantes proceden")
            ):
                profile["interpretation_es"] += (
                    " Las posiciones restantes proceden de la fixture heredada y siguen "
                    "pendientes de revisión documental."
                )
                profile["interpretation_en"] += (
                    " The remaining positions come from the legacy fixture and still require "
                    "documentary review."
                )

    data["profiles"].sort(key=lambda item: (item["entity_uuid"], item["uuid"]))
    data["entities"] = list(entities.values())
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"active entities={sum(e.get('status') != 'retired' for e in entities.values())}")
    print(
        f"new profiles={generated}; profiles total={len(data['profiles'])}; "
        f"positions added={filled}"
    )


if __name__ == "__main__":
    main()
