import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.cli.catalogue import build
from app.core.config import settings
from app.core.logging import logger
from app.db.client import table
from app.db.keys import (
    axis_key,
    complexity_key,
    conditioner_key,
    content_gsi,
    country_key,
    entity_relation_key,
    ideology_axis_definition_key,
    ideology_conditioner_definition_key,
    ideology_key,
    region_key,
    religion_key,
    section_key,
    tag_key,
)

FIXTURE_FILES = {
    "complexities": "01_complexities.json",
    "sections": "02_sections.json",
    "axes": "03_axes.json",
    "conditioners": "04_conditioners.json",
    "ideologies": "05_ideologies.json",
    "axis_definitions": "06_axis_definitions.json",
    "conditioner_definitions": "07_conditioner_definitions.json",
    "geography": "08_geography.json",
    "religions": "09_religions.json",
    "tags": "10_tags.json",
    "associations": "11_associations.json",
    "relations": "12_entity_relations.json",
}

ENTITY_TYPE_BY_LEGACY_TYPE = {
    "doctrina": "pensamiento",
    "escuela": "pensamiento",
    "corriente": "pensamiento",
    "partido": "organizacion",
    "movimiento": "movimiento",
    "figura": "figura",
    "régimen": "regimen",
}


def _entity_type(value: Any) -> str:
    return ENTITY_TYPE_BY_LEGACY_TYPE.get(str(value or "doctrina"), "pensamiento")


def to_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def to_int(value: Any, default: int = 0) -> int:
    if value in (None, "", "None"):
        return default
    return int(value)


def to_optional_int(value: Any) -> int | None:
    if value in (None, "", "None"):
        return None
    return int(value)


def to_optional_str(value: Any) -> str | None:
    if value in (None, "", "None"):
        return None
    return str(value)


def to_list(value: Any) -> list[Any]:
    if value in (None, "", "None"):
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value.replace("'", '"'))
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def load_fixture(directory: Path, key: str) -> list[dict[str, Any]]:
    path = directory / FIXTURE_FILES[key]
    if not path.exists():
        logger.warning("Fixture %s not found", path)
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else []


# How each kind of the questionnaire is switched off without deleting it.
RETIRED_FLAG = {
    "CONTENT#AXIS": "visible",
    "CONTENT#CONDITIONER": "visible",
    "CONTENT#RULE": "active",
}
# The panel dates what it creates; everything older came from a previous version of the fixtures.
PANEL_START = "2026-09-13"


class Importer:
    def __init__(
        self, fixtures_dir: Path, media_dir: Path, bucket: str | None, skip_media: bool
    ) -> None:
        self.fixtures_dir = fixtures_dir
        self.media_dir = media_dir
        self.bucket = bucket
        self.skip_media = skip_media
        self.items: list[dict[str, Any]] = []
        self.counters: dict[str, int] = {}
        self.questionnaire: set[tuple[str, str]] = set()

    def add(self, item: dict[str, Any]) -> None:
        if item.get("gsi1pk") in RETIRED_FLAG:
            self.questionnaire.add((item["pk"], item["sk"]))
        self.items.append(item)
        if len(self.items) >= 200:
            self.flush()

    def flush(self) -> None:
        if not self.items:
            return
        table().batch_put(self.items)
        self.items = []

    def bump(self, entity: str) -> None:
        self.counters[entity] = self.counters.get(entity, 0) + 1

    def run(self) -> dict[str, int]:
        connected_path = self.fixtures_dir / "13_connected_catalogue.json"
        connected = None
        if connected_path.exists():
            from app.schemas.connected import ConnectedCatalogue

            connected = ConnectedCatalogue.model_validate_json(connected_path.read_text())
        complexities = load_fixture(self.fixtures_dir, "complexities")
        sections = load_fixture(self.fixtures_dir, "sections")
        axes = load_fixture(self.fixtures_dir, "axes")
        if connected:
            known_axes = {
                row["fields"]["uuid"].replace("-", "")
                for row in axes
                if row["model"] == "ideology.ideologyaxis"
            }
            for profile in connected.profiles:
                referenced = {position.axis_uuid for position in profile.positions} | set(
                    profile.scope_axis_uuids
                )
                if not referenced <= known_axes:
                    raise ValueError(f"Unknown question in profile {profile.uuid}")
        conditioners = load_fixture(self.fixtures_dir, "conditioners")
        ideologies = load_fixture(self.fixtures_dir, "ideologies")
        axis_definitions = load_fixture(self.fixtures_dir, "axis_definitions")
        conditioner_definitions = load_fixture(self.fixtures_dir, "conditioner_definitions")
        geography = load_fixture(self.fixtures_dir, "geography")
        religions = load_fixture(self.fixtures_dir, "religions")
        tags = load_fixture(self.fixtures_dir, "tags")
        associations = load_fixture(self.fixtures_dir, "associations")
        relations = load_fixture(self.fixtures_dir, "relations")

        complexity_map = self._import_complexities(complexities)
        section_map = self._import_sections(sections, complexity_map)
        axis_map = self._import_axes(axes, section_map)
        conditioner_map = self._import_conditioners(conditioners, axis_map)
        religion_map = self._import_named(religions, "RELIGION", religion_key)
        tag_map = self._import_named(tags, "TAG", tag_key)
        country_map = self._import_geography(geography)

        self._import_rules(sections, axes, conditioners, section_map, axis_map, conditioner_map)
        self._import_ideologies(
            ideologies,
            associations,
            country_map,
            religion_map,
            tag_map,
            axis_map,
            conditioner_map,
            axis_definitions,
            conditioner_definitions,
        )
        self._import_relations(relations)
        if connected:
            profiles_by_entity: dict[str, list[str]] = {}
            published_by_entity: dict[str, list[str]] = {}
            for profile in connected.profiles:
                profiles_by_entity.setdefault(profile.entity_uuid, []).append(profile.uuid)
                if profile.status == "published":
                    published_by_entity.setdefault(profile.entity_uuid, []).append(profile.uuid)
            for kind, records in (
                ("ENTITY", connected.entities),
                ("PROFILE", connected.profiles),
                ("SOURCE", connected.sources),
                ("ENTITYRELATION", connected.relations),
            ):
                for record in records:
                    item = {
                        "pk": f"{kind}#{record.uuid}",
                        "sk": "META",
                        **content_gsi(kind, record.uuid),
                        **record.model_dump(),
                    }
                    if kind == "ENTITY":
                        # Keep the profile pointer on the entity so the detail view
                        # never has to read the whole profile partition.
                        item["profile_uuids"] = sorted(profiles_by_entity.get(record.uuid, []))
                        # The cards decide between a single stage and a stage
                        # picker before any request, so the published count
                        # travels with the entity.
                        item["published_profile_uuids"] = sorted(
                            published_by_entity.get(record.uuid, [])
                        )
                    self.add(item)
                    self.bump(kind.lower())
        self._import_justifications()

        self.flush()
        self._retire_missing()
        from app.repositories.content import bump_version

        bump_version()
        return self.counters

    def _retire_missing(self) -> None:
        """Switch off the imported questions, contexts and rules that the fixtures dropped.

        They stay stored, with the answers that point to them. What the panel created has no
        fixture either, and is told apart by its date: the import keeps the one of the fixture.
        """
        for partition, flag in RETIRED_FLAG.items():
            for row in table().query_all(pk=partition, index_name="GSI1"):
                if (row["pk"], row["sk"]) in self.questionnaire or not row.get(flag, True):
                    continue
                if str(row.get("created") or "") >= PANEL_START:
                    logger.warning("Not in the fixtures, left as it is: %s", row["pk"])
                    continue
                table().update(row["pk"], row["sk"], {flag: False})
                self.bump("retired")

    def _drop_old_justifications(self, profile: dict[str, Any]) -> None:
        """Delete the sections that the fixture no longer explains.

        The public endpoint prefers these texts, so an old one would keep
        justifying a value that has changed.
        """
        kept = {f"SECTION#{section['section_uuid']}" for section in profile.get("sections", [])}
        stored = table().query_all(
            pk=f"JUSTIFICATION#{profile['profile_uuid']}", sk_prefix="SECTION#"
        )
        old = [{"pk": row["pk"], "sk": row["sk"]} for row in stored if row["sk"] not in kept]
        if old:
            table().batch_delete(old)

    def _import_justifications(self) -> None:
        """Import detailed position justifications and their verified sources.

        They are stored one item per profile and section (never in the profile
        item) and are read on demand by the public endpoint.
        """
        path = self.fixtures_dir / "14_position_justifications.json"
        if not path.exists():
            return
        payload = json.loads(path.read_text(encoding="utf-8"))
        for source in payload.get("sources", []):
            item = {
                "pk": f"SOURCE#{source['uuid']}",
                "sk": "META",
                **content_gsi("SOURCE", source["uuid"]),
                **source,
            }
            self.add(item)
            self.bump("source")
        for profile in payload.get("profiles", []):
            self._drop_old_justifications(profile)
            for section in profile.get("sections", []):
                axes = section.get("axes", {})
                source_ids = sorted(
                    {source_id for row in axes.values() for source_id in row.get("source_ids", [])}
                )
                self.add(
                    {
                        "pk": f"JUSTIFICATION#{profile['profile_uuid']}",
                        "sk": f"SECTION#{section['section_uuid']}",
                        "profile_uuid": profile["profile_uuid"],
                        "entity_uuid": profile.get("entity_uuid", ""),
                        "section_uuid": section["section_uuid"],
                        "axes": axes,
                        "source_ids": source_ids,
                        "model": profile.get("model", payload.get("model", "")),
                        "generated_at": profile.get(
                            "generated_at", payload.get("generated_at", "")
                        ),
                    }
                )
                self.bump("justification")

    def _import_relations(self, entries: list[dict[str, Any]]) -> None:
        for entry in entries:
            if entry.get("model") != "ideology.entityrelation":
                continue
            fields = entry["fields"]
            relation_uuid = str(fields.get("uuid") or entry.get("pk") or "").replace("-", "")
            source_uuid = str(fields.get("source") or "").replace("-", "")
            target_uuid = str(fields.get("target") or "").replace("-", "")
            if not relation_uuid or not source_uuid or not target_uuid:
                continue
            self.add(
                {
                    **entity_relation_key(relation_uuid),
                    "uuid": relation_uuid,
                    "source_uuid": source_uuid,
                    "target_uuid": target_uuid,
                    "relation_type": fields.get("relation_type") or "related_to",
                    "evidence_status": fields.get("evidence_status") or "legacy",
                    "created": fields.get("created"),
                    "modified": fields.get("modified"),
                }
            )
            self.bump("relations")

    def _import_complexities(self, entries: list[dict[str, Any]]) -> dict[Any, str]:
        mapping: dict[Any, str] = {}
        for entry in entries:
            if entry["model"] != "ideology.ideologyabstractioncomplexity":
                continue
            fields = entry["fields"]
            identifier = fields["uuid"].replace("-", "")
            mapping[entry["pk"]] = identifier
            score = to_int(fields.get("complexity"), 0)
            item = {
                **complexity_key(identifier),
                **content_gsi("COMPLEXITY", f"{score:05d}#{identifier}"),
                "uuid": identifier,
                "name_es": fields.get("name_es") or fields.get("name"),
                "name_en": fields.get("name_en") or fields.get("name"),
                "description_es": fields.get("description_es") or fields.get("description"),
                "description_en": fields.get("description_en"),
                "complexity": score,
                "visible": to_bool(fields.get("visible"), True),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("complexities")
        return mapping

    def _import_sections(
        self, entries: list[dict[str, Any]], complexity_map: dict[Any, str]
    ) -> dict[Any, str]:
        mapping: dict[Any, str] = {}
        for entry in entries:
            if entry["model"] != "ideology.ideologysection":
                continue
            fields = entry["fields"]
            identifier = fields["uuid"].replace("-", "")
            mapping[entry["pk"]] = identifier
            item = {
                **section_key(identifier),
                **content_gsi("SECTION", f"{(fields.get('name_es') or '').lower()}#{identifier}"),
                "uuid": identifier,
                "name_es": fields.get("name_es") or fields.get("name"),
                "name_en": fields.get("name_en") or fields.get("name"),
                "description_es": fields.get("description_es") or fields.get("description"),
                "description_en": fields.get("description_en"),
                "icon": to_optional_str(fields.get("icon")),
                "complexity_uuid": complexity_map.get(fields.get("abstraction_complexity")),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("sections")
        return mapping

    def _import_axes(
        self, entries: list[dict[str, Any]], section_map: dict[Any, str]
    ) -> dict[Any, str]:
        mapping: dict[Any, str] = {}
        for entry in entries:
            if entry["model"] != "ideology.ideologyaxis":
                continue
            fields = entry["fields"]
            identifier = fields["uuid"].replace("-", "")
            mapping[entry["pk"]] = identifier
            item = {
                **axis_key(identifier),
                **content_gsi("AXIS", f"{(fields.get('name_es') or '').lower()}#{identifier}"),
                "uuid": identifier,
                "name_es": fields.get("name_es") or fields.get("name"),
                "name_en": fields.get("name_en") or fields.get("name"),
                "description_es": fields.get("description_es") or fields.get("description"),
                "description_en": fields.get("description_en"),
                "left_label_es": fields.get("left_label_es") or fields.get("left_label"),
                "left_label_en": fields.get("left_label_en") or fields.get("left_label"),
                "right_label_es": fields.get("right_label_es") or fields.get("right_label"),
                "right_label_en": fields.get("right_label_en") or fields.get("right_label"),
                "midpoints": fields.get("midpoints") or [],
                "section_uuid": section_map.get(fields.get("section")),
                "visible": to_bool(fields.get("visible"), True),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("axes")
        return mapping

    def _import_conditioners(
        self, entries: list[dict[str, Any]], axis_map: dict[Any, str]
    ) -> dict[Any, str]:
        mapping: dict[Any, str] = {}
        for entry in entries:
            if entry["model"] != "ideology.ideologyconditioner":
                continue
            fields = entry["fields"]
            identifier = fields["uuid"].replace("-", "")
            mapping[entry["pk"]] = identifier

            accepted_es = to_list(fields.get("accepted_values_es")) or to_list(
                fields.get("accepted_values")
            )
            accepted_en = to_list(fields.get("accepted_values_en")) or accepted_es
            conditioner_type = fields.get("type") or "categorical"
            if conditioner_type == "axis_range":
                accepted_es = ["true", "false"]
                accepted_en = ["true", "false"]

            item = {
                **conditioner_key(identifier),
                **content_gsi(
                    "CONDITIONER", f"{(fields.get('name_es') or '').lower()}#{identifier}"
                ),
                "uuid": identifier,
                "name_es": fields.get("name_es") or fields.get("name"),
                "name_en": fields.get("name_en") or fields.get("name"),
                "description_es": fields.get("description_es") or fields.get("description"),
                "description_en": fields.get("description_en"),
                "accepted_values_es": accepted_es,
                "accepted_values_en": accepted_en,
                "multiple": to_bool(fields.get("multiple"), False),
                "option_groups": fields.get("option_groups") or {},
                "type": conditioner_type,
                "visible": fields.get("visible", True),
                "source_axis_uuid": axis_map.get(fields.get("source_axis")),
                "axis_min_value": to_optional_int(fields.get("axis_min_value")),
                "axis_max_value": to_optional_int(fields.get("axis_max_value")),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("conditioners")
        return mapping

    def _import_named(
        self, entries: list[dict[str, Any]], entity: str, key_builder: Any
    ) -> dict[Any, str]:
        mapping: dict[Any, str] = {}
        for entry in entries:
            fields = entry["fields"]
            identifier = fields["uuid"].replace("-", "")
            mapping[entry["pk"]] = identifier
            item = {
                **key_builder(identifier),
                **content_gsi(entity, f"{(fields.get('name_es') or '').lower()}#{identifier}"),
                "uuid": identifier,
                "name_es": fields.get("name_es") or fields.get("name"),
                "name_en": fields.get("name_en") or fields.get("name"),
                "description_es": fields.get("description_es") or fields.get("description"),
                "description_en": fields.get("description_en"),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump(entity.lower())
        return mapping

    def _import_geography(self, entries: list[dict[str, Any]]) -> dict[Any, str]:
        mapping: dict[Any, str] = {}
        for entry in entries:
            fields = entry["fields"]
            identifier = str(entry["pk"])
            mapping[entry["pk"]] = identifier

            if entry["model"] == "core.country":
                item = {
                    **country_key(int(entry["pk"])),
                    **content_gsi(
                        "COUNTRY", f"{(fields.get('name_es') or '').lower()}#{entry['pk']}"
                    ),
                    "id": int(entry["pk"]),
                    "uuid": fields["uuid"].replace("-", ""),
                    "name_es": fields.get("name_es") or fields.get("name"),
                    "name_en": fields.get("name_en") or fields.get("name"),
                    "code2": fields.get("code2"),
                    "flag": to_optional_str(fields.get("flag")),
                    "created": fields.get("created"),
                    "modified": fields.get("modified"),
                }
                self.bump("countries")
            else:
                item = {
                    **region_key(int(entry["pk"])),
                    **content_gsi(
                        "REGION", f"{(fields.get('name_es') or '').lower()}#{entry['pk']}"
                    ),
                    "id": int(entry["pk"]),
                    "uuid": fields["uuid"].replace("-", ""),
                    "country_id": to_int(fields.get("country"), 0),
                    "name_es": fields.get("name_es") or fields.get("name"),
                    "name_en": fields.get("name_en") or fields.get("name"),
                    "flag": to_optional_str(fields.get("flag")),
                    "created": fields.get("created"),
                    "modified": fields.get("modified"),
                }
                self.bump("regions")

            self.add(item)
        return mapping

    def _import_rules(
        self,
        sections: list[dict[str, Any]],
        axes: list[dict[str, Any]],
        conditioners: list[dict[str, Any]],
        section_map: dict[Any, str],
        axis_map: dict[Any, str],
        conditioner_map: dict[Any, str],
    ) -> None:
        mapping = {
            "ideology.ideologysectionconditioner": ("section", "section"),
            "ideology.ideologyaxisconditioner": ("axis", "axis"),
            "ideology.ideologyconditionerconditioner": ("conditioner", "target_conditioner"),
        }

        for entries, model in (
            (sections, "ideology.ideologysectionconditioner"),
            (axes, "ideology.ideologyaxisconditioner"),
            (conditioners, "ideology.ideologyconditionerconditioner"),
        ):
            kind_key, owner_key = mapping[model]
            kind = {"section": "section", "axis": "axis", "conditioner": "conditioner"}[kind_key]
            owner_map = {
                "section": section_map,
                "axis": axis_map,
                "conditioner": conditioner_map,
            }[kind]

            for entry in entries:
                if entry["model"] != model:
                    continue
                fields = entry["fields"]
                identifier = fields["uuid"].replace("-", "")
                conditioner_uuid = conditioner_map.get(fields.get("conditioner"))
                owner_uuid = owner_map.get(fields.get(owner_key))
                if not conditioner_uuid or not owner_uuid:
                    continue

                item = {
                    "pk": "CONTENT#RULE",
                    "sk": f"{kind}#{identifier}",
                    "gsi1pk": "CONTENT#RULE",
                    "gsi1sk": f"{kind}#{identifier}",
                    "uuid": identifier,
                    "kind": kind,
                    "active": fields.get("active", True),
                    "editorial_note": fields.get("editorial_note"),
                    "owner_uuid": owner_uuid,
                    "conditioner_uuid": conditioner_uuid,
                    "name_es": fields.get("name_es") or fields.get("name"),
                    "name_en": fields.get("name_en") or fields.get("name"),
                    "description_es": fields.get("description_es") or fields.get("description"),
                    "description_en": fields.get("description_en"),
                    "condition_values_es": to_list(fields.get("condition_values_es"))
                    or to_list(fields.get("condition_values")),
                    "condition_values_en": to_list(fields.get("condition_values_en"))
                    or to_list(fields.get("condition_values")),
                    "created": fields.get("created"),
                    "modified": fields.get("modified"),
                }
                self.add(item)
                self.bump("rules")

    def _import_ideologies(
        self,
        ideologies: list[dict[str, Any]],
        associations: list[dict[str, Any]],
        country_map: dict[Any, str],
        religion_map: dict[Any, str],
        tag_map: dict[Any, str],
        axis_map: dict[Any, str],
        conditioner_map: dict[Any, str],
        axis_definitions: list[dict[str, Any]],
        conditioner_definitions: list[dict[str, Any]],
    ) -> None:
        ideology_map: dict[Any, str] = {}

        tag_assignments: dict[str, list[str]] = {}
        country_assignments: dict[str, list[int]] = {}
        region_assignments: dict[str, list[int]] = {}
        religion_assignments: dict[str, list[str]] = {}

        for entry in ideologies:
            fields = entry["fields"]
            identifier = fields["uuid"].replace("-", "")
            ideology_map[entry["pk"]] = identifier

        for entry in associations:
            fields = entry["fields"]
            ideology_uuid = ideology_map.get(fields.get("ideology"))
            if not ideology_uuid:
                continue
            if entry["model"] == "ideology.ideologytag":
                tag_uuid = tag_map.get(fields.get("tag"))
                if tag_uuid:
                    tag_assignments.setdefault(ideology_uuid, []).append(tag_uuid)
            else:
                if fields.get("country") is not None:
                    country_assignments.setdefault(ideology_uuid, []).append(
                        to_int(fields.get("country"))
                    )
                if fields.get("region") is not None:
                    region_assignments.setdefault(ideology_uuid, []).append(
                        to_int(fields.get("region"))
                    )
                if fields.get("religion") is not None:
                    religion_uuid = religion_map.get(fields.get("religion"))
                    if religion_uuid:
                        religion_assignments.setdefault(ideology_uuid, []).append(religion_uuid)

        counts: dict[str, int] = {}
        for entry in axis_definitions:
            ideology_uuid = ideology_map.get(entry["fields"].get("ideology"))
            if ideology_uuid:
                counts[ideology_uuid] = counts.get(ideology_uuid, 0) + 1

        for entry in ideologies:
            fields = entry["fields"]
            identifier = ideology_map[entry["pk"]]
            item = {
                **ideology_key(identifier),
                **content_gsi("IDEOLOGY", f"{(fields.get('name_es') or '').lower()}#{identifier}"),
                "uuid": identifier,
                "name_es": fields.get("name_es") or fields.get("name"),
                "name_en": fields.get("name_en") or fields.get("name"),
                "description_supporter_es": fields.get("description_supporter_es"),
                "description_supporter_en": fields.get("description_supporter_en"),
                "description_detractor_es": fields.get("description_detractor_es"),
                "description_detractor_en": fields.get("description_detractor_en"),
                "description_neutral_es": fields.get("description_neutral_es"),
                "description_neutral_en": fields.get("description_neutral_en"),
                "color": fields.get("color"),
                "flag": to_optional_str(fields.get("flag")),
                "background": to_optional_str(fields.get("background")),
                "visible": True,
                "tipo": fields.get("tipo") or "doctrina",
                "entity_type": fields.get("entity_type") or _entity_type(fields.get("tipo")),
                "stage_label_es": fields.get("stage_label_es") or fields.get("epoca"),
                "stage_label_en": fields.get("stage_label_en") or fields.get("epoca"),
                "period_start": to_optional_int(fields.get("period_start")),
                "period_end": to_optional_int(fields.get("period_end")),
                "profile_status": fields.get("profile_status") or "borrador",
                "wikidata_id": to_optional_str(fields.get("wikidata_id")),
                "wikipedia_urls": fields.get("wikipedia_urls") or {},
                "image_alt_es": fields.get("image_alt_es") or fields.get("name_es"),
                "image_alt_en": fields.get("image_alt_en") or fields.get("name_en"),
                "image_source": to_optional_str(fields.get("image_source")),
                "image_credit": to_optional_str(fields.get("image_credit")),
                "image_license": to_optional_str(fields.get("image_license")),
                "image_is_editorial": to_bool(fields.get("image_is_editorial"), True),
                "alcance": fields.get("alcance") or "universal",
                "epoca": fields.get("epoca") or "moderna",
                "estado": fields.get("estado") or "vigente",
                "parent_uuid": (
                    str(fields.get("parent_uuid")).replace("-", "")
                    if fields.get("parent_uuid")
                    else None
                ),
                "tag_uuids": sorted(set(tag_assignments.get(identifier, []))),
                "country_ids": sorted(set(country_assignments.get(identifier, []))),
                "region_ids": sorted(set(region_assignments.get(identifier, []))),
                "religion_uuids": sorted(set(religion_assignments.get(identifier, []))),
                "axis_definition_count": counts.get(identifier, 0),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("ideologies")

        for entry in axis_definitions:
            fields = entry["fields"]
            ideology_uuid = ideology_map.get(fields.get("ideology"))
            axis_uuid = axis_map.get(fields.get("axis"))
            if not ideology_uuid or not axis_uuid:
                continue

            is_indifferent = to_bool(fields.get("is_indifferent"), False)
            item = {
                **ideology_axis_definition_key(ideology_uuid, axis_uuid),
                "uuid": fields["uuid"].replace("-", ""),
                "ideology_uuid": ideology_uuid,
                "axis_uuid": axis_uuid,
                "value": None if is_indifferent else to_optional_int(fields.get("value")),
                "margin_left": (
                    None if is_indifferent else to_optional_int(fields.get("margin_left"))
                ),
                "margin_right": (
                    None if is_indifferent else to_optional_int(fields.get("margin_right"))
                ),
                "is_indifferent": is_indifferent,
                "justification_es": fields.get("justification_es"),
                "justification_en": fields.get("justification_en"),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("axis_definitions")

        for entry in conditioner_definitions:
            fields = entry["fields"]
            ideology_uuid = ideology_map.get(fields.get("ideology"))
            conditioner_uuid = conditioner_map.get(fields.get("conditioner"))
            if not ideology_uuid or not conditioner_uuid:
                continue

            item = {
                **ideology_conditioner_definition_key(ideology_uuid, conditioner_uuid),
                "uuid": fields["uuid"].replace("-", ""),
                "ideology_uuid": ideology_uuid,
                "conditioner_uuid": conditioner_uuid,
                "answer": fields.get("answer") or "",
                "justification_es": fields.get("justification_es"),
                "justification_en": fields.get("justification_en"),
                "created": fields.get("created"),
                "modified": fields.get("modified"),
            }
            self.add(item)
            self.bump("conditioner_definitions")

    def upload_flags(self) -> int:
        if self.skip_media:
            return 0

        import boto3

        bucket = self.bucket or settings.media_bucket
        if not bucket:
            logger.warning("No media bucket configured, skipping image upload")
            return 0

        client = boto3.client("s3", region_name=settings.aws_region)
        uploaded = 0

        manifest_path = self.fixtures_dir / "media-manifest.json"
        manifest_paths: dict[str, str] = {}
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for entry in manifest:
                path_name = Path(str(entry.get("path") or "")).name
                entity_uuid = str(entry.get("uuid") or "").replace("-", "")
                if path_name and entity_uuid:
                    manifest_paths[path_name] = entity_uuid

        connected_path = self.fixtures_dir / "13_connected_catalogue.json"
        legacy_files = (
            sorted(self.media_dir.iterdir())
            if self.media_dir.exists() and not connected_path.exists()
            else []
        )
        for path in legacy_files:
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                continue
            entity_uuid = manifest_paths.get(path.name, path.stem)
            if manifest_paths and path.name not in manifest_paths:
                logger.warning("Skipping media file missing from manifest: %s", path.name)
                continue
            key = f"Ideology/{path.name}"
            extra = {"ContentType": "image/png" if path.suffix == ".png" else "image/jpeg"}
            client.upload_file(str(path), bucket, key, ExtraArgs=extra)
            uploaded += 1

            item = table().get(**ideology_key(entity_uuid))
            if item:
                table().update(**ideology_key(entity_uuid), values={"flag": key})

        if connected_path.exists():
            import mimetypes

            catalogue = json.loads(connected_path.read_text())
            files: set[str] = set()
            for record in [*catalogue["entities"], *catalogue["profiles"]]:
                media = record.get("media")
                if media:
                    files.update(
                        path for path in [media["path"], media.get("original_path")] if path
                    )
            for key in sorted(files):
                filename = Path(key).name
                path = self.fixtures_dir / "connected-media" / filename
                if not path.is_file():
                    raise ValueError(f"Missing connected media: {filename}")
                content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
                client.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": content_type})
                uploaded += 1
        return uploaded


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == "import-content":
        arguments = arguments[1:]

    parser = argparse.ArgumentParser(
        prog="python -m app.cli import-content",
        description="Load the fixtures into DynamoDB",
    )
    parser.add_argument("--fixtures", default="../content/fixtures")
    parser.add_argument("--media", default="../content/fixtures/flags")
    parser.add_argument("--bucket", default=None)
    parser.add_argument("--skip-media", action="store_true")
    parser.add_argument("--publish", action="store_true")

    args = parser.parse_args(arguments)

    fixtures_dir = Path(args.fixtures).resolve()
    media_dir = Path(args.media).resolve()

    importer = Importer(fixtures_dir, media_dir, args.bucket, args.skip_media)
    counters = importer.run()
    uploaded = importer.upload_flags()
    counters["images"] = uploaded
    build()

    for entity, total in sorted(counters.items()):
        logger.info("Imported %s: %s", entity, total)

    return 0


if __name__ == "__main__":
    sys.exit(main())
