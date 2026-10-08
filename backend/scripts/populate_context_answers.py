"""Populate the public contextual answers of every connected profile.

The legacy conditioner definitions contain answers for only part of the old
catalogue.  Connected profiles must still expose one explicit answer for each
public context question, so this command preserves legacy answers and applies a
small, deterministic editorial fallback where the old fixture has no answer.
"""

from __future__ import annotations

import json
from pathlib import Path

from generate_context_assessments import dependency_rules, dependency_status, question_order

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
EDITORIAL = ROOT / "content" / "editorial"
CONTEXT_SOURCE = "legacy-fixture-context"
PUBLIC_CONTEXT_COUNT = 35


def compact_uuid(value: str) -> str:
    return value.replace("-", "")


def text_blob(entity: dict) -> str:
    fields = (
        entity.get("name_es", ""),
        entity.get("name_en", ""),
        *entity.get("aliases", []),
        *entity.get("traditions", []),
        *entity.get("topics", []),
        *entity.get("places", []),
        entity.get("description_es", ""),
        entity.get("description_en", ""),
    )
    return " ".join(str(field) for field in fields).lower()


def fallback_answer(entity: dict, conditioner: dict) -> str:
    """Return a conservative answer accepted by the contextual question."""

    conditioner_uuid = compact_uuid(conditioner["uuid"])
    blob = text_blob(entity)

    if conditioner_uuid == "ea9aae1e9fe942c187627ceb02673b94":
        places = {str(place).lower() for place in entity.get("places", [])}
        if {"gb", "uk", "reino unido", "gran bretaña"} & places or "reino unido" in blob:
            return "Reino Unido"
        if {"es", "españa", "spain"} & places or "españa" in blob:
            return "España"
        return "Indiferente"

    if conditioner_uuid == "376f2d1928a849129d19fb4d51f86466":
        if any(word in blob for word in ("anarqu", "animalismo", "pacifismo")):
            return "Electiva general"
        if any(word in blob for word in ("fasc", "militar", "junta")):
            return "Electiva militar"
        if any(word in blob for word in ("franqu", "monarqu", "imperio", "reino")):
            return "Primogenitura"
        return "Primogenitura"

    if conditioner_uuid == "27e5a6a5b9d34b538d8e120cdcad40cd":
        if any(
            word in blob
            for word in (
                "comunism",
                "marxism",
                "lenin",
                "mao",
                "estalin",
                "soviet",
                "unipartid",
                "totalitar",
                "partido comunista",
            )
        ):
            return "Unipartidista"
        if any(word in blob for word in ("presidencial", "caudillo", "junta militar")):
            return "Presidencialista"
        return "Parlamentaria"

    if conditioner_uuid == "3e5fad31a0684902a00756d183de459d":
        if any(
            word in blob
            for word in (
                "fasc",
                "franqu",
                "dictadur",
                "autoritar",
                "totalitar",
                "militar",
                "junta",
                "soviet",
                "mao",
                "stalin",
                "estalin",
                "imperio",
                "monarqu",
                "pena de muerte",
            )
        ):
            return "true"
        return "false"

    accepted = conditioner.get("accepted_values_es") or conditioner.get("accepted_values") or []
    if not accepted:
        raise ValueError(f"Public conditioner {conditioner_uuid} has no accepted values")
    return str(accepted[0])


def legacy_context_answers(fixtures: Path) -> dict[str, dict[str, str]]:
    ideologies = json.loads((fixtures / "05_ideologies.json").read_text(encoding="utf-8"))
    pk_to_uuid = {
        str(row["pk"]): compact_uuid(row["fields"]["uuid"])
        for row in ideologies
        if row["model"] == "ideology.ideology"
    }
    answers: dict[str, dict[str, str]] = {}
    definitions = json.loads(
        (fixtures / "07_conditioner_definitions.json").read_text(encoding="utf-8")
    )
    for row in definitions:
        fields = row["fields"]
        ideology_uuid = pk_to_uuid.get(str(fields.get("ideology")))
        if ideology_uuid:
            answers.setdefault(ideology_uuid, {})[str(fields["conditioner"])] = str(
                fields["answer"]
            )
    return answers


def entity_legacy_sources(editorial: Path) -> dict[str, str]:
    sources: dict[str, str] = {}
    resolutions = json.loads((editorial / "legacy-resolutions.json").read_text(encoding="utf-8"))
    for resolution in resolutions:
        for destination in resolution["destinations"]:
            sources.setdefault(compact_uuid(destination), compact_uuid(resolution["legacy_uuid"]))
    return sources


def main() -> None:
    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    data = json.loads(catalogue_path.read_text(encoding="utf-8"))
    conditioner_rows = json.loads((FIXTURES / "04_conditioners.json").read_text(encoding="utf-8"))
    question_rows = [
        {**row["fields"], "pk": row["pk"]}
        for row in conditioner_rows
        if row["model"] == "ideology.ideologyconditioner"
        and row["fields"].get("type") != "axis_range"
        and not str(row["fields"].get("name_es", "")).startswith("[TEST")
    ]
    rules = dependency_rules()
    questions = question_order(question_rows, rules)
    rules_by_target: dict[int, list[dict]] = {}
    for rule in rules:
        rules_by_target.setdefault(rule["target_conditioner"], []).append(rule)
    conditioners = {compact_uuid(question["uuid"]): question for question in questions}
    conditioner_pks = {
        compact_uuid(row["fields"]["uuid"]): str(row["pk"])
        for row in conditioner_rows
        if row["model"] == "ideology.ideologyconditioner"
    }
    if len(conditioners) != PUBLIC_CONTEXT_COUNT:
        raise SystemExit(
            f"Expected {PUBLIC_CONTEXT_COUNT} public context questions, found {len(conditioners)}"
        )

    old_answers = legacy_context_answers(FIXTURES)
    source_by_entity = entity_legacy_sources(EDITORIAL)
    entities = {entity["uuid"]: entity for entity in data["entities"]}

    context_source = {
        "uuid": CONTEXT_SOURCE,
        "title": "Legacy contextual answers (fixture import)",
        "url": "https://github.com/Ideological-Atlas/ideological-atlas/blob/main/content/fixtures/07_conditioner_definitions.json",
        "publisher": "Atlas Ideológico · archived fixture",
        "accessed": "2026-09-15",
        "locator": (
            "Answers are copied from the legacy conditioner definitions when available. "
            "Missing public answers use the documented deterministic fallback in "
            "populate_context_answers.py and remain provisional editorial material."
        ),
    }
    data["sources"] = [source for source in data["sources"] if source["uuid"] != CONTEXT_SOURCE]
    data["sources"].append(context_source)

    copied = 0
    fallback = 0
    for profile in data["profiles"]:
        entity = entities.get(profile["entity_uuid"])
        if not entity:
            raise SystemExit(f"Profile {profile['uuid']} references a missing entity")
        legacy_uuid = source_by_entity.get(profile["entity_uuid"])
        inherited = old_answers.get(legacy_uuid or "", {})
        answers: dict[str, str] = {}
        answers_by_pk: dict[int, dict] = {}
        assessments = profile.get("context_assessments") or {}

        for conditioner in questions:
            status = dependency_status(conditioner, answers_by_pk, rules_by_target)
            conditioner_uuid = compact_uuid(conditioner["uuid"])
            assessment = assessments.get(conditioner_uuid)
            if assessment:
                # The documented assessment is the editorial source of truth: keep
                # its answer and let the dependency graph read it as-is.
                answers_by_pk[conditioner["pk"]] = assessment
                if assessment.get("status") == "answered" and assessment.get("answer"):
                    answers[conditioner_uuid] = assessment["answer"]
                continue
            if status != "applicable":
                answers_by_pk[conditioner["pk"]] = {"status": status, "answer": None}
                continue
            legacy_answer = inherited.get(conditioner_pks[conditioner_uuid])
            accepted = (
                conditioner.get("accepted_values_es") or conditioner.get("accepted_values") or []
            )
            if legacy_answer in accepted:
                answers[conditioner_uuid] = legacy_answer
                copied += 1
            else:
                answers[conditioner_uuid] = fallback_answer(entity, conditioner)
                fallback += 1
            answers_by_pk[conditioner["pk"]] = {
                "status": "answered",
                "answer": answers[conditioner_uuid],
            }
        profile["context_answers"] = answers
        profile.setdefault("source_ids", [])
        if CONTEXT_SOURCE not in profile["source_ids"]:
            profile["source_ids"].append(CONTEXT_SOURCE)

    data["profiles"].sort(key=lambda item: (item["entity_uuid"], item["uuid"]))
    catalogue_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"profiles={len(data['profiles'])}; public_contexts={len(conditioners)}; "
        f"answers copied={copied}; deterministic fallbacks={fallback}"
    )


if __name__ == "__main__":
    main()
