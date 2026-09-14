"""Integrity checks for the content fixtures shipped in content/fixtures."""

import json
import statistics
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_CANDIDATES = (Path("/content/fixtures"), REPO_ROOT / "content" / "fixtures")

AXIS = "ideology.ideologyaxis"
AXIS_RULE = "ideology.ideologyaxisconditioner"
CONDITIONER = "ideology.ideologyconditioner"
CONDITIONER_RULE = "ideology.ideologyconditionerconditioner"
SECTION_RULE = "ideology.ideologysectionconditioner"
AXIS_DEFINITION = "ideology.ideologyaxisdefinition"
CONDITIONER_DEFINITION = "ideology.ideologyconditionerdefinition"
IDEOLOGY = "ideology.ideology"

TAXONOMY_VALUES = {
    "tipo": {"doctrina", "escuela", "corriente", "partido", "movimiento", "figura", "régimen"},
    "alcance": {"universal", "nacional", "regional", "sectorial"},
    "epoca": {"clásica", "moderna", "contemporánea", "transhistórica"},
    "estado": {"vigente", "histórica"},
}

# Familias de ejes que miden lo mismo en niveles distintos: el segundo elemento es el eje
# de referencia (el más específico) y el tercero el signo con el que se alinea.
TWIN_FAMILIES: dict[str, tuple[list[tuple[int, int]], int]] = {
    "social": ([(35, 1), (38, 1)], 38),
    "economico": ([(37, 1), (45, 1), (86, 1)], 86),
    "estado": ([(36, 1), (39, 1), (70, 1)], 70),
    "religion": ([(59, 1), (255, 1)], 255),
    "sanidad": ([(55, 1), (183, 1)], 183),
    "militar-estructura": ([(64, 1), (170, 1)], 170),
    "militar-intervencion": ([(68, -1), (171, 1)], 171),
    "laboral-flexibilidad": ([(101, 1), (227, 1)], 227),
    "laboral-salarios": ([(46, 1), (102, 1)], 102),
    "fiscal-redistribucion": ([(52, 1), (117, 1)], 117),
    "fiscal-herencias": ([(99, 1), (128, 1)], 128),
    "territorio": ([(44, 1), (77, 1)], 77),
}


def fixtures_dir() -> Path:
    for candidate in FIXTURE_CANDIDATES:
        if (candidate / "03_axes.json").exists():
            return candidate
    raise unittest.SkipTest("Content fixtures not available in this environment")


def load(name: str) -> list[dict[str, Any]]:
    return json.loads((fixtures_dir() / name).read_text(encoding="utf-8"))


class FixtureIntegrityTest(unittest.TestCase):
    """Guards the invariants that keep the conditional logic working."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.axes_entries = load("03_axes.json")
        cls.conditioner_entries = load("04_conditioners.json")
        cls.axis_definitions = load("06_axis_definitions.json")
        cls.conditioner_definitions = load("07_conditioner_definitions.json")
        cls.ideologies = {
            entry["pk"]: entry["fields"]
            for entry in load("05_ideologies.json")
            if entry["model"] == IDEOLOGY
        }

        cls.axes = {
            entry["pk"]: entry["fields"] for entry in cls.axes_entries if entry["model"] == AXIS
        }
        cls.conditioners = {
            entry["pk"]: entry["fields"]
            for entry in cls.conditioner_entries
            if entry["model"] == CONDITIONER
        }
        cls.axis_rules = [
            entry["fields"] for entry in cls.axes_entries if entry["model"] == AXIS_RULE
        ]
        cls.conditioner_rules = [
            entry["fields"]
            for entry in cls.conditioner_entries
            if entry["model"] == CONDITIONER_RULE
        ]
        cls.section_rules = [
            entry["fields"] for entry in load("02_sections.json") if entry["model"] == SECTION_RULE
        ]

        cls.real_axes = [
            pk for pk, fields in cls.axes.items() if "[TEST" not in (fields.get("name_es") or "")
        ]
        cls.axes_by_section: dict[Any, list[int]] = {}
        for pk in cls.real_axes:
            cls.axes_by_section.setdefault(cls.axes[pk].get("section"), []).append(pk)

        cls.definition_by_ideology: dict[int, dict[int, dict[str, Any]]] = {}
        for entry in cls.axis_definitions:
            fields = entry["fields"]
            cls.definition_by_ideology.setdefault(fields["ideology"], {})[fields["axis"]] = fields

    def informed_value(self, ideology: int, axis: int) -> int | None:
        fields = self.definition_by_ideology.get(ideology, {}).get(axis)
        if not fields or fields.get("is_indifferent") or fields.get("value") is None:
            return None
        return fields["value"]

    def derived_conditioners(self) -> dict[int, dict[str, Any]]:
        return {
            pk: fields
            for pk, fields in self.conditioners.items()
            if fields.get("type") == "axis_range"
        }

    def test_rules_reference_existing_items(self) -> None:
        for rule in self.axis_rules:
            self.assertIn(rule["axis"], self.axes, f"axis rule on missing axis {rule['axis']}")
            self.assertIn(
                rule["conditioner"],
                self.conditioners,
                f"axis rule with missing conditioner {rule['conditioner']}",
            )

        for rule in self.section_rules:
            self.assertIn(rule["conditioner"], self.conditioners)

        for rule in self.conditioner_rules:
            self.assertIn(rule["target_conditioner"], self.conditioners)
            self.assertIn(rule["conditioner"], self.conditioners)

        for definition in self.axis_definitions:
            self.assertIn(
                definition["fields"]["axis"],
                self.axes,
                f"axis definition on missing axis {definition['fields']['axis']}",
            )

        for definition in self.conditioner_definitions:
            self.assertIn(definition["fields"]["conditioner"], self.conditioners)

    def test_derived_contexts_point_to_an_existing_axis(self) -> None:
        for pk, fields in self.derived_conditioners().items():
            self.assertIsNotNone(fields.get("source_axis"), f"conditioner {pk} has no source axis")
            self.assertIn(fields["source_axis"], self.axes)

    def test_rule_graph_has_no_cycles(self) -> None:
        edges: dict[tuple[str, int], set[tuple[str, int]]] = {}

        def add(node: tuple[str, int], target: tuple[str, int]) -> None:
            edges.setdefault(node, set()).add(target)

        for rule in self.axis_rules:
            add(("axis", rule["axis"]), ("conditioner", rule["conditioner"]))
        for rule in self.section_rules:
            add(("section", rule["section"]), ("conditioner", rule["conditioner"]))
        for rule in self.conditioner_rules:
            add(("conditioner", rule["target_conditioner"]), ("conditioner", rule["conditioner"]))
        for pk, fields in self.derived_conditioners().items():
            if fields.get("source_axis"):
                add(("conditioner", pk), ("axis", fields["source_axis"]))

        state: dict[tuple[str, int], int] = {}

        def visit(node: tuple[str, int], path: list[tuple[str, int]]) -> None:
            state[node] = 1
            for target in edges.get(node, ()):
                if state.get(target) == 1:
                    cycle = [*path[path.index(target) :], target]
                    self.fail(
                        "conditional cycle detected: "
                        + " -> ".join(f"{kind}{identifier}" for kind, identifier in cycle)
                    )
                if state.get(target, 0) == 0:
                    visit(target, [*path, target])
            state[node] = 2

        for node in list(edges):
            if state.get(node, 0) == 0:
                visit(node, [node])

    def test_no_axis_gates_itself(self) -> None:
        for rule in self.axis_rules:
            conditioner = self.conditioners[rule["conditioner"]]
            self.assertNotEqual(
                conditioner.get("source_axis"),
                rule["axis"],
                f"axis {rule['axis']} is gated by a context derived from itself",
            )

    def test_derived_contexts_do_not_cover_the_whole_axis(self) -> None:
        for pk, fields in self.derived_conditioners().items():
            lower = fields.get("axis_min_value")
            upper = fields.get("axis_max_value")
            covered = sum(
                1
                for value in range(-100, 101)
                if (lower is None or value > lower) and (upper is None or value <= upper)
            )
            self.assertLessEqual(
                covered / 201,
                0.6,
                f"context {pk} ({fields.get('name_es')}) covers {covered}/201 of its axis",
            )

    def test_every_real_axis_scores_against_some_ideology(self) -> None:
        defined = {entry["fields"]["axis"] for entry in self.axis_definitions}
        missing = [pk for pk in self.real_axes if pk not in defined]
        self.assertEqual(missing, [], f"axes without any ideology definition: {missing}")

    def test_no_conditioner_hides_a_whole_section(self) -> None:
        gated: dict[Any, list[int]] = {}
        for rule in self.axis_rules:
            if rule["axis"] in self.real_axes:
                gated.setdefault(rule["conditioner"], []).append(rule["axis"])

        total = len(self.real_axes)
        for conditioner, axes in gated.items():
            share = len(axes) / total
            self.assertLessEqual(
                share,
                0.25,
                f"conditioner {conditioner} gates {len(axes)}/{total} axes",
            )
            by_section: dict[Any, int] = {}
            for axis in axes:
                section = self.axes[axis].get("section")
                by_section[section] = by_section.get(section, 0) + 1
            for section, count in by_section.items():
                self.assertLessEqual(
                    count / len(self.axes_by_section[section]),
                    0.5,
                    f"conditioner {conditioner} gates {count} axes of section {section}",
                )

    def simulated_visible_axes(
        self, answers: dict[int, int | None], indifferent: bool = False
    ) -> set[int]:
        """Mirrors the frontend visibility rules for a fully answered context section."""
        combined: dict[int, str] = {}
        for pk, fields in self.conditioners.items():
            if fields.get("type") != "axis_range" or not fields.get("source_axis"):
                values = fields.get("accepted_values_es") or fields.get("accepted_values") or []
                combined[pk] = str(values[0]) if values else "true"
                continue

            value = answers.get(fields["source_axis"])
            result = "false"
            if value is not None and not indifferent:
                lower = fields.get("axis_min_value")
                upper = fields.get("axis_max_value")
                lower = -1000 if lower is None else lower
                upper = 1000 if upper is None else upper
                if value > lower and value <= upper:
                    result = "true"
            combined[pk] = result

        gated: dict[int, list[dict[str, Any]]] = {}
        for rule in self.axis_rules:
            gated.setdefault(rule["axis"], []).append(rule)

        visible = set()
        for axis in self.real_axes:
            if all(
                combined.get(rule["conditioner"]) in (rule.get("condition_values_es") or ["true"])
                for rule in gated.get(axis, [])
            ):
                visible.add(axis)
        return visible

    def test_no_answer_profile_is_starved_of_questions(self) -> None:
        centre = dict.fromkeys(self.real_axes, 0)
        left = dict.fromkeys(self.real_axes, -100)
        right = dict.fromkeys(self.real_axes, 100)
        indifferent = dict.fromkeys(self.real_axes)

        total = len(self.real_axes)
        shares = {
            "centre": len(self.simulated_visible_axes(centre)) / total,
            "left": len(self.simulated_visible_axes(left)) / total,
            "right": len(self.simulated_visible_axes(right)) / total,
            "indifferent": len(self.simulated_visible_axes(indifferent, True)) / total,
        }

        for profile, share in shares.items():
            self.assertGreaterEqual(
                share, 0.55, f"profile '{profile}' only sees {share:.0%} of the questions"
            )

    # ------------------------------------------------------------------ ideologías

    def test_every_ideology_is_defined_across_every_level(self) -> None:
        sections = {
            entry["pk"]: entry["fields"]
            for entry in load("02_sections.json")
            if entry["model"] == "ideology.ideologysection"
        }
        level_axes = {}
        for axis in self.real_axes:
            complexity = sections[self.axes[axis]["section"]]["abstraction_complexity"]
            level_axes.setdefault(complexity, []).append(axis)

        for ideology in self.ideologies:
            for complexity, axes in level_axes.items():
                informed = sum(
                    1 for axis in axes if self.informed_value(ideology, axis) is not None
                )
                share = informed / len(axes)
                minimum = 0.85 if len(axes) > 100 else 0.9
                self.assertGreaterEqual(
                    share,
                    minimum,
                    f"{self.ideologies[ideology].get('name_es')} only covers {share:.0%} of level "
                    f"{complexity}",
                )

    def test_twin_families_do_not_contradict_each_other(self) -> None:
        for ideology in self.definition_by_ideology:
            name = self.ideologies.get(ideology, {}).get("name_es", ideology)
            for family, (members, reference) in TWIN_FAMILIES.items():
                values = {
                    axis: sign * self.informed_value(ideology, axis)
                    for axis, sign in members
                    if self.informed_value(ideology, axis) is not None
                }
                if len(values) < 2 or reference not in values:
                    continue
                if abs(values[reference]) < 25:
                    # La referencia es neutra: no hay una dirección clara que exigir.
                    continue
                signs = {
                    1 if value >= 25 else -1 if value <= -25 else 0 for value in values.values()
                }
                self.assertLessEqual(
                    len({sign for sign in signs if sign}),
                    1,
                    f"{name} contradicts itself between {family} axes: {values}",
                )

    def test_most_values_keep_a_human_distribution(self) -> None:
        values = [
            fields["value"]
            for definitions in self.definition_by_ideology.values()
            for fields in definitions.values()
            if not fields.get("is_indifferent") and fields.get("value") is not None
        ]
        rounded = sum(1 for value in values if value % 5 == 0) / len(values)
        extremes = sum(1 for value in values if abs(value) == 100) / len(values)
        average = statistics.mean(abs(value) for value in values)

        self.assertLessEqual(rounded, 0.8, f"{rounded:.0%} of the values are multiples of 5")
        self.assertLessEqual(extremes, 0.06, f"{extremes:.0%} of the values sit on a pole")
        self.assertGreaterEqual(average, 45)
        self.assertLessEqual(average, 80)

    def test_margins_follow_the_intensity_of_the_value(self) -> None:
        entries = [
            fields
            for definitions in self.definition_by_ideology.values()
            for fields in definitions.values()
            if not fields.get("is_indifferent")
            and fields.get("value") is not None
            and fields.get("margin_left") is not None
        ]
        asymmetric = sum(
            1 for fields in entries if fields["margin_left"] != fields["margin_right"]
        ) / len(entries)
        self.assertGreaterEqual(asymmetric, 0.3, "margins are too uniform")

        def mean_margin(low: int, high: int) -> float:
            selected = [fields for fields in entries if low <= abs(fields["value"]) < high]
            return statistics.mean(
                (fields["margin_left"] + fields["margin_right"]) / 2 for fields in selected
            )

        self.assertGreater(
            mean_margin(0, 20),
            mean_margin(80, 101),
            "central values must accept a wider range than the poles",
        )

    def test_indifference_stays_below_the_budget(self) -> None:
        for ideology, definitions in self.definition_by_ideology.items():
            indifferent = sum(1 for fields in definitions.values() if fields.get("is_indifferent"))
            share = indifferent / len(definitions)
            self.assertLessEqual(
                share,
                0.25,
                f"{self.ideologies[ideology].get('name_es')} is indifferent "
                f"on {share:.0%} of its axes",
            )

    def test_conditioner_answers_always_use_accepted_values(self) -> None:
        for entry in self.conditioner_definitions:
            fields = entry["fields"]
            conditioner = self.conditioners.get(fields["conditioner"], {})
            if conditioner.get("type") == "axis_range":
                continue
            accepted = conditioner.get("accepted_values_es") or []
            answer = str(fields["answer"])
            self.assertNotIn("'", answer, "multi-value answers cannot match a single answer")
            self.assertIn(
                answer,
                accepted,
                f"{answer!r} is not accepted by conditioner {fields['conditioner']}",
            )

    # ----------------------------------------------------------------- taxonomía

    def test_every_ideology_has_a_valid_taxonomy(self) -> None:
        for fields in self.ideologies.values():
            name = fields.get("name_es")
            for field, allowed in TAXONOMY_VALUES.items():
                value = fields.get(field)
                self.assertIsNotNone(value, f"{name} has no {field}")
                self.assertIn(value, allowed, f"{name} has an invalid {field}: {value}")

    def test_ideology_descriptions_are_detailed_and_consistent(self) -> None:
        stances = ("neutral", "supporter", "detractor")
        for fields in self.ideologies.values():
            name = fields.get("name_es")
            for language in ("es", "en"):
                descriptions = []
                for stance in stances:
                    field = f"description_{stance}_{language}"
                    description = (fields.get(field) or "").strip()
                    descriptions.append(description)
                    self.assertGreaterEqual(
                        len(description),
                        300,
                        f"{name} has a short {field} ({len(description)} characters)",
                    )
                    self.assertGreaterEqual(
                        description.count("\n\n") + 1,
                        2,
                        f"{name} has a single-paragraph {field}",
                    )
                self.assertEqual(
                    len(set(descriptions)),
                    len(stances),
                    f"{name} repeats descriptions in {language}",
                )

            for stance in stances:
                self.assertEqual(
                    fields.get(f"description_{stance}"),
                    fields.get(f"description_{stance}_es"),
                    f"{name} has an outdated legacy {stance} description",
                )

    def test_parents_exist_and_do_not_cycle(self) -> None:
        by_uuid = {fields["uuid"]: fields for fields in self.ideologies.values()}
        for fields in self.ideologies.values():
            parent = fields.get("parent_uuid")
            name = fields.get("name_es")
            if not parent:
                continue
            self.assertIn(parent, by_uuid, f"{name} points to a missing parent")
            seen = {fields["uuid"]}
            current = parent
            while current:
                parent_fields = by_uuid.get(current)
                self.assertIsNotNone(parent_fields, f"{name} has a broken lineage")
                self.assertNotIn(current, seen, f"{name} has a lineage cycle")
                seen.add(current)
                current = (parent_fields or {}).get("parent_uuid")

    def test_figures_and_parties_hang_from_an_ideology(self) -> None:
        for fields in self.ideologies.values():
            if fields.get("tipo") not in {"figura", "partido"}:
                continue
            self.assertIsNotNone(
                fields.get("parent_uuid"), f"{fields.get('name_es')} needs a parent ideology"
            )

    def test_no_two_ideologies_are_clones(self) -> None:
        values = {
            ideology: {
                axis: fields["value"]
                for axis, fields in definitions.items()
                if not fields.get("is_indifferent") and fields.get("value") is not None
            }
            for ideology, definitions in self.definition_by_ideology.items()
        }
        ids = sorted(values)
        for index, left in enumerate(ids):
            for right in ids[index + 1 :]:
                shared = set(values[left]) & set(values[right])
                if len(shared) < 60:
                    continue
                same = sum(1 for axis in shared if values[left][axis] == values[right][axis])
                share = same / len(shared)
                self.assertLess(
                    share,
                    0.9,
                    f"{self.ideologies[left].get('name_es')} and "
                    f"{self.ideologies[right].get('name_es')} are clones ({share:.0%} identical)",
                )


if __name__ == "__main__":
    unittest.main()
