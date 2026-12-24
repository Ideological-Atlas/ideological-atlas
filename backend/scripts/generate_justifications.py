"""Generate and validate bilingual explanations for ideology definitions.

The generated text is deliberately based only on the catalog already present in the
fixtures. It is an editorial starting point, not runtime content generation.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

DEFAULT_FIXTURES = Path(__file__).resolve().parents[2] / "content" / "fixtures"
PLACEHOLDER_PATTERN = re.compile(r"\[(?:AUTO|TODO|TEST)[^\]]*\]", re.IGNORECASE)
MINIMUM_LENGTH = 180


def load_fixture(fixtures_dir: Path, filename: str) -> list[dict[str, Any]]:
    return json.loads((fixtures_dir / filename).read_text(encoding="utf-8"))


def localized(fields: dict[str, Any], name: str, language: str) -> str:
    for candidate in (f"{name}_{language}", name, f"{name}_es"):
        value = str(fields.get(candidate) or "").strip()
        if value:
            return value
    return ""


def is_scaffolding(fields: dict[str, Any]) -> bool:
    return any(
        str(fields.get(field) or "").strip().startswith("[TEST")
        for field in ("name", "name_es", "name_en")
    )


def first_sentence(value: str, fallback: str) -> str:
    cleaned = " ".join(value.replace("\n", " ").split())
    if not cleaned:
        return fallback
    sentence = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)[0]
    return sentence[:260].rstrip(" ,;:")


def quote_fragment(value: str, fallback: str) -> str:
    return first_sentence(value, fallback).rstrip(".!?")


def ideology_context(ideology: dict[str, Any], language: str) -> str:
    description = localized(ideology, "description_neutral", language)
    if not description:
        description = localized(ideology, "description_supporter", language)
    return first_sentence(description, ideology["name"])


def axis_justification(
    ideology: dict[str, Any], axis: dict[str, Any], definition: dict[str, Any], language: str
) -> str:
    name = localized(ideology, "name", language)
    axis_name = localized(axis, "name", language)
    axis_description = localized(axis, "description", language)
    left_label = localized(axis, "left_label", language)
    right_label = localized(axis, "right_label", language)
    value = definition.get("value")
    context = ideology_context(ideology, language)

    if language == "en":
        if definition.get("is_indifferent"):
            return (
                f"{name} treats {axis_name} as a secondary or open question rather than a defining "
                f"commitment. The ideology therefore remains indifferent between {left_label} and "
                f"{right_label}, allowing this issue to be settled by circumstances or by other "
                f"principles.\n\n{context} This indifference is intentional: it signals that the "
                f"axis does not provide enough information to describe the ideology's core "
                f"position."
            )
        direction = (
            right_label
            if (value or 0) > 0
            else left_label
            if (value or 0) < 0
            else f"a balance between {left_label} and {right_label}"
        )
        measure = quote_fragment(
            axis_description, f"the relationship between {left_label} and {right_label}"
        )
        return (
            f"{name} places {axis_name} towards {direction}, with a reference value of {value} "
            f"out of 100. The axis is described as follows: “{measure}” This wording clarifies "
            f"the kind of political choice represented by the scale and connects the selected "
            f"direction with the ideology's wider principles.\n\n{context} Read together, that "
            f"doctrinal starting point explains why this position is preferred on the axis, while "
            f"still leaving room for the stated margin of variation."
        )

    if definition.get("is_indifferent"):
        return (
            f"{name} considera {axis_name} una cuestión secundaria o abierta, no un compromiso "
            f'definitorio. Por eso se mantiene indiferente entre "{left_label}" y "{right_label}", '
            f"dejando que el asunto se resuelva según las circunstancias o conforme a otros "
            f"principios.\n\n{context} Esta indiferencia es deliberada: indica que este eje no "
            f"aporta información suficiente para describir el núcleo de la ideología."
        )
    direction = (
        right_label
        if (value or 0) > 0
        else left_label
        if (value or 0) < 0
        else f'un equilibrio entre "{left_label}" y "{right_label}"'
    )
    measure = quote_fragment(
        axis_description, f'la relación entre "{left_label}" y "{right_label}"'
    )
    return (
        f'{name} sitúa "{axis_name}" hacia "{direction}", con un valor de referencia de {value} '
        f'sobre 100. El eje se describe así: "{measure}". Esa descripción aclara qué tipo de '
        f"decisión política representa la escala y conecta la dirección elegida con los "
        f"principios generales de la ideología.\n\n"
        f"{context} En conjunto, ese punto de partida doctrinal explica por qué adopta esta "
        f"posición en el eje, manteniendo al mismo tiempo el margen de variación indicado."
    )


def conditioner_justification(
    ideology: dict[str, Any], conditioner: dict[str, Any], definition: dict[str, Any], language: str
) -> str:
    name = localized(ideology, "name", language)
    conditioner_name = localized(conditioner, "name", language)
    answer = str(definition.get("answer") or "").strip()
    description = localized(conditioner, "description", language)
    context = ideology_context(ideology, language)

    if language == "en":
        return (
            f"For “{conditioner_name}”, {name} is associated with the answer “{answer}”. The "
            f"question is framed in this way: “{quote_fragment(description, conditioner_name)}.” "
            f"The answer therefore makes explicit the institutional, cultural or strategic "
            f"setting in which the ideology's principles are being applied.\n\n{context} This "
            f"doctrinal starting point helps explain why “{answer}” is a coherent answer for "
            f"{name}: it adapts the ideology to the condition described without replacing its "
            f"central commitments."
        )
    return (
        f'En "{conditioner_name}", {name} se asocia con la respuesta "{answer}". La pregunta se '
        f'formula en estos términos: "{quote_fragment(description, conditioner_name)}". La '
        f"respuesta hace explícito, por tanto, el contexto institucional, cultural o estratégico "
        f"en el que se aplican los principios de la ideología.\n\n{context} Ese punto de partida "
        f'doctrinal ayuda a entender por qué "{answer}" es una respuesta coherente para {name}: '
        f"adapta la ideología a la condición planteada sin sustituir sus compromisos centrales."
    )


def build_indexes(
    fixtures_dir: Path,
) -> tuple[dict[int, dict[str, Any]], dict[int, dict[str, Any]], dict[int, dict[str, Any]]]:
    ideologies = {
        entry["pk"]: entry["fields"] for entry in load_fixture(fixtures_dir, "05_ideologies.json")
    }
    axes = {
        entry["pk"]: entry["fields"]
        for entry in load_fixture(fixtures_dir, "03_axes.json")
        if entry.get("model") == "ideology.ideologyaxis"
    }
    conditioners = {
        entry["pk"]: entry["fields"]
        for entry in load_fixture(fixtures_dir, "04_conditioners.json")
        if entry.get("model") == "ideology.ideologyconditioner"
    }
    return ideologies, axes, conditioners


def definition_entries(fixtures_dir: Path) -> Iterable[tuple[str, list[dict[str, Any]]]]:
    yield "axis", load_fixture(fixtures_dir, "06_axis_definitions.json")
    yield "conditioner", load_fixture(fixtures_dir, "07_conditioner_definitions.json")


def update_fixture(
    fixtures_dir: Path,
    kind: str,
    entries: list[dict[str, Any]],
    indexes: tuple[dict[int, dict[str, Any]], dict[int, dict[str, Any]], dict[int, dict[str, Any]]],
    overwrite: bool,
) -> int:
    ideologies, axes, conditioners = indexes
    changed = 0
    for entry in entries:
        fields = entry["fields"]
        ideology = ideologies.get(fields.get("ideology"))
        target = (axes if kind == "axis" else conditioners).get(
            fields.get("axis" if kind == "axis" else "conditioner")
        )
        if not ideology or not target or is_scaffolding(ideology) or is_scaffolding(target):
            had_justification = "justification_es" in fields or "justification_en" in fields
            fields.pop("justification_es", None)
            fields.pop("justification_en", None)
            if had_justification:
                changed += 1
            continue
        if not overwrite and fields.get("justification_es") and fields.get("justification_en"):
            continue
        if kind == "axis":
            fields["justification_es"] = axis_justification(ideology, target, fields, "es")
            fields["justification_en"] = axis_justification(ideology, target, fields, "en")
        else:
            fields["justification_es"] = conditioner_justification(ideology, target, fields, "es")
            fields["justification_en"] = conditioner_justification(ideology, target, fields, "en")
        changed += 1
    if changed:
        filename = (
            "06_axis_definitions.json" if kind == "axis" else "07_conditioner_definitions.json"
        )
        (fixtures_dir / filename).write_text(
            json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return changed


def validate(fixtures_dir: Path) -> list[str]:
    errors: list[str] = []
    ideologies, axes, conditioners = build_indexes(fixtures_dir)
    for kind, entries in definition_entries(fixtures_dir):
        for entry in entries:
            fields = entry["fields"]
            ideology = ideologies.get(fields.get("ideology"))
            target = (axes if kind == "axis" else conditioners).get(
                fields.get("axis" if kind == "axis" else "conditioner")
            )
            if not ideology or not target or is_scaffolding(ideology) or is_scaffolding(target):
                continue
            for language in ("es", "en"):
                value = str(fields.get(f"justification_{language}") or "").strip()
                if len(value) < MINIMUM_LENGTH:
                    errors.append(
                        f"{kind} pk={entry.get('pk')} has a short {language} justification"
                    )
                if PLACEHOLDER_PATTERN.search(value):
                    errors.append(f"{kind} pk={entry.get('pk')} has a placeholder")
            if fields.get("justification_es") == fields.get("justification_en"):
                errors.append(f"{kind} pk={entry.get('pk')} has identical translations")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--overwrite", action="store_true", help="Regenerate existing text")
    parser.add_argument("--check", action="store_true", help="Only validate existing text")
    args = parser.parse_args()
    if not args.check and (args.fixtures / "13_connected_catalogue.json").exists():
        raise SystemExit(
            "Automatic legacy justifications are disabled; use documented profile positions"
        )

    if not args.check:
        indexes = build_indexes(args.fixtures)
        changed = sum(
            update_fixture(args.fixtures, kind, entries, indexes, args.overwrite)
            for kind, entries in definition_entries(args.fixtures)
        )
        print(f"Generated {changed} definition justifications")

    errors = validate(args.fixtures)
    if errors:
        print("\n".join(errors[:20]))
        print(f"Validation failed with {len(errors)} error(s)")
        return 1
    print("All definition justifications are valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
