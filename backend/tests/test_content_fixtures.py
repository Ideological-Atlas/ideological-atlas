"""Integrity checks for the content fixtures shipped in content/fixtures."""

import json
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
            entry["fields"]
            for entry in cls.axes_entries
            if entry["model"] == AXIS_RULE and entry["fields"].get("active", True)
        ]
        cls.conditioner_rules = [
            entry["fields"]
            for entry in cls.conditioner_entries
            if entry["model"] == CONDITIONER_RULE and entry["fields"].get("active", True)
        ]
        cls.section_rules = [
            entry["fields"]
            for entry in load("02_sections.json")
            if entry["model"] == SECTION_RULE and entry["fields"].get("active", True)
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
        cls.connected_catalogue = json.loads(
            (fixtures_dir() / "13_connected_catalogue.json").read_text(encoding="utf-8")
        )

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

    def test_stances_between_the_ends_fit_under_the_slider(self) -> None:
        found = 0
        for entry in self.axes_entries:
            points = entry["fields"].get("midpoints") or []
            values = [point["value"] for point in points]
            found += bool(points)
            with self.subTest(axis=entry["pk"]):
                self.assertLessEqual(len(points), 3)
                self.assertEqual(values, sorted(set(values)))
                self.assertTrue(set(values) <= {-75, -50, -25, 0, 25, 50, 75})
                for point in points:
                    for language in ("es", "en"):
                        self.assertTrue(0 < len(point[f"label_{language}"]) <= 42, point)
        self.assertGreater(found, 0)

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

    def test_new_questions_do_not_inherit_legacy_scores(self) -> None:
        defined = {entry["fields"]["axis"] for entry in self.axis_definitions}
        replacements = {pk for pk in self.real_axes if pk >= 1000}
        self.assertFalse(defined & replacements, "Changed meanings must not inherit old scores")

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
                if (value > lower or lower <= -100) and value <= upper:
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

    def retired(self, fields: dict[str, Any]) -> bool:
        return fields.get("visible") is False

    def requirements(self, kind: str, pk: int, seen: tuple = ()) -> dict[tuple, set]:
        """Answers that show an item, following its rules to the first question."""
        if (kind, pk) in seen:
            return {}
        rules = self.axis_rules if kind == "axis" else self.conditioner_rules
        owner = "axis" if kind == "axis" else "target_conditioner"
        needed: dict[tuple, set] = {}

        def need(key: tuple, values: set) -> None:
            needed[key] = needed[key] & values if key in needed else set(values)

        for rule in rules:
            if rule[owner] != pk:
                continue
            context = self.conditioners[rule["conditioner"]]
            accepted = set(rule["condition_values_es"])
            if context["type"] == "axis_range":
                source = ("axis", context["source_axis"])
                lower, upper = context["axis_min_value"], context["axis_max_value"]
                inside = {
                    value
                    for value in range(-100, 101)
                    if (value > lower or lower <= -100) and value <= upper
                }
                need(source, inside if "true" in accepted else set(range(-100, 101)) - inside)
            else:
                source = ("conditioner", rule["conditioner"])
                need(source, accepted & set(context["accepted_values_es"]))
            for key, values in self.requirements(*source, (*seen, (kind, pk))).items():
                need(key, values)
        return needed

    def test_every_live_question_can_be_reached(self) -> None:
        items = [("axis", pk) for pk in self.real_axes if not self.retired(self.axes[pk])] + [
            ("conditioner", pk)
            for pk, fields in self.conditioners.items()
            if fields["type"] != "axis_range" and not self.retired(fields)
        ]
        for kind, pk in items:
            for (source, uuid), values in self.requirements(kind, pk).items():
                known = self.axes if source == "axis" else self.conditioners
                with self.subTest(item=(kind, pk), source=(source, uuid)):
                    self.assertFalse(self.retired(known[uuid]), "depends on a retired question")
                    self.assertTrue(values, "its rules contradict each other")

    def test_rule_values_exist_in_both_languages(self) -> None:
        for rule in (*self.section_rules, *self.axis_rules, *self.conditioner_rules):
            context = self.conditioners[rule["conditioner"]]
            spanish, english = context["accepted_values_es"], context["accepted_values_en"]
            self.assertTrue(rule["condition_values_es"], rule["uuid"])
            known = {*spanish, "Indiferente"} if context["type"] != "axis_range" else set(spanish)
            self.assertLessEqual(set(rule["condition_values_es"]), known, rule["uuid"])
            if "[TEST" not in context["name_es"]:
                self.assertEqual(len(spanish), len(english), context["name_es"])

    def test_option_groups_only_name_options_of_their_question(self) -> None:
        multiple = {pk: item for pk, item in self.conditioners.items() if item.get("multiple")}
        self.assertEqual(set(multiple), {38, 41, 42})
        for context in multiple.values():
            options = set(context["accepted_values_es"])
            self.assertFalse(any("|" in option for option in options))
            for name, members in context["option_groups"].items():
                self.assertLessEqual({name, *members}, options)
                self.assertTrue(set(members).isdisjoint(context["option_groups"]))

    def test_indifference_keeps_the_questions_that_need_no_change(self) -> None:
        """Whoever does not care about leaving the EU still lives in it."""
        for rule in (*self.axis_rules, *self.conditioner_rules):
            context = self.conditioners[rule["conditioner"]]
            if context["type"] == "boolean" and "[TEST" not in context["name_es"]:
                self.assertEqual(
                    "Indiferente" in rule["condition_values_es"],
                    "false" in rule["condition_values_es"],
                    context["name_es"],
                )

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

    def test_connected_catalogue_has_valid_references(self) -> None:
        from app.schemas.connected import ConnectedCatalogue

        self.assertTrue(ConnectedCatalogue.model_validate(load("13_connected_catalogue.json")))

    def test_categories_have_published_independent_profiles(self) -> None:
        catalogue = load("13_connected_catalogue.json")
        entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
        published = [p for p in catalogue["profiles"] if p["status"] == "published"]
        kinds = {entities[p["entity_uuid"]]["entity_type"] for p in published}
        # Opinion makers arrive in their own batches, after the code that knows the category.
        self.assertEqual(
            kinds - {"opinion"},
            {"pensamiento", "movimiento", "organizacion", "figura", "regimen"},
        )
        self.assertLess(len({p["entity_uuid"] for p in published}), len(published))
        for profile in published:
            self.assertTrue(profile["source_ids"])
            for position in profile["positions"]:
                if position["status"] == "numeric":
                    self.assertTrue(position["source_ids"])
                    self.assertTrue(position["justification_es"].strip())
                    self.assertTrue(position["justification_en"].strip())

    def test_every_published_profile_answers_public_context_questions(self) -> None:
        catalogue = self.connected_catalogue
        public_contexts = {
            fields["uuid"].replace("-", "")
            for fields in self.conditioners.values()
            if fields.get("visible") is True and fields.get("type") != "axis_range"
        }
        self.assertEqual(len(public_contexts), 35)
        published = [
            profile for profile in catalogue["profiles"] if profile["status"] == "published"
        ]
        self.assertTrue(published)
        for profile in published:
            answers = profile.get("context_answers", {})
            assessments = profile.get("context_assessments", {})
            self.assertTrue(
                answers or assessments,
                f"profile {profile['uuid']} has no context answers or assessments",
            )
            self.assertTrue(
                set(answers).issubset(public_contexts),
                f"profile {profile['uuid']} answers a non-public context question",
            )
            for conditioner_uuid, answer in answers.items():
                conditioner = next(
                    fields
                    for fields in self.conditioners.values()
                    if fields["uuid"].replace("-", "") == conditioner_uuid
                )
                accepted = (
                    conditioner.get("accepted_values_es")
                    or conditioner.get("accepted_values")
                    or []
                )
                self.assertTrue(
                    set(answer.split("|")) <= set(accepted),
                    f"invalid answer for context {conditioner_uuid}",
                )

    def test_context_catalogue_and_dependency_graph_are_complete(self) -> None:
        real_contexts = [
            fields
            for fields in self.conditioners.values()
            if fields.get("type") != "axis_range" and "[TEST" not in (fields.get("name_es") or "")
        ]
        self.assertEqual(len(real_contexts), 35)
        self.assertEqual(len(self.axis_rules), 110)
        self.assertEqual(len(self.conditioner_rules), 39)

    def test_documented_context_assessments_follow_the_editorial_rules(self) -> None:
        """Every applied assessment must be publishable as written."""
        catalogue = self.connected_catalogue
        conditions = {
            fields["uuid"].replace("-", ""): fields
            for fields in self.conditioners.values()
            if fields.get("type") != "axis_range" and "[TEST" not in (fields.get("name_es") or "")
        }
        public_sources = {
            source["uuid"]
            for source in catalogue.get("sources", [])
            if source["uuid"] not in {"legacy-fixture-positions", "legacy-fixture-context"}
        }
        reviewed = {
            entity["uuid"]
            for entity in catalogue["entities"]
            if entity.get("name_es") == "Ada Colau"
        }
        seen = 0
        for profile in catalogue["profiles"]:
            assessments = profile.get("context_assessments") or {}
            if profile["entity_uuid"] in reviewed:
                self.assertTrue(assessments, "reviewed profile has no context assessments")
            for uuid, assessment in assessments.items():
                seen += 1
                self.assertIn(uuid, conditions, f"unknown context question {uuid}")
                status = assessment["status"]
                self.assertIn(status, {"answered", "not_applicable", "no_evidence"})
                if status != "answered":
                    self.assertIsNone(assessment.get("answer"))
                    continue
                conditioner = conditions[uuid]
                accepted = (
                    conditioner.get("accepted_values_es")
                    or conditioner.get("accepted_values")
                    or []
                )
                chosen = assessment["answer"].split("|")
                self.assertTrue(set(chosen) <= set(accepted), assessment["answer"])
                self.assertEqual(len(chosen), len(set(chosen)))
                if len(chosen) > 1:
                    self.assertTrue(conditioner.get("multiple"), conditioner.get("name_es"))
                sources = assessment.get("source_ids") or []
                self.assertTrue(sources, "answered context needs sources")
                self.assertTrue(
                    set(sources) <= public_sources,
                    f"answered context cites an unknown or internal source: {sources}",
                )
                for language in ("es", "en"):
                    text = assessment[f"justification_{language}"]
                    # Dates and figures are welcome: they let anyone check the vote or statement.
                    self.assertGreaterEqual(len(text), 60)
                    self.assertLessEqual(len(text), 700)
        self.assertGreater(seen, 0, "no documented context assessments in the catalogue")

    def test_planning_followups_are_hidden_until_planning_is_selected(self) -> None:
        planning_followups = {40, 41}
        planning_context = 47
        rules = {
            rule["axis"]: rule for rule in self.axis_rules if rule["axis"] in planning_followups
        }

        self.assertEqual(set(rules), planning_followups)
        self.assertTrue(
            all(
                rule["conditioner"] == planning_context and rule["condition_values_es"] == ["true"]
                for rule in rules.values()
            )
        )
        self.assertFalse(
            planning_followups & self.simulated_visible_axes({39: 0}),
            "planning-only follow-ups must stay hidden at the neutral source value",
        )
        self.assertEqual(
            planning_followups & self.simulated_visible_axes({39: -75}),
            planning_followups,
        )

    def test_all_legacy_identities_have_traceable_destinations(self) -> None:
        resolutions = json.loads(
            (fixtures_dir().parent / "editorial/legacy-resolutions.json").read_text()
        )
        entities = {e["uuid"] for e in load("13_connected_catalogue.json")["entities"]}
        self.assertEqual(len(resolutions), len(self.ideologies))
        self.assertEqual(len({row["legacy_uuid"] for row in resolutions}), len(resolutions))
        for row in resolutions:
            self.assertTrue(row["reason"])
            self.assertTrue(set(row["destinations"]) <= entities)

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

    def test_every_active_entity_has_a_complete_comparison_profile(self) -> None:
        """Every active entity has a profile; published ones cover the public axes.

        The Spanish expansion writes each profile as ``draft`` until the
        documented axes are complete, so a draft record is a valid state while
        the batch runs. A published profile must still cover the catalogue.
        """
        entities = {
            item["uuid"]: item
            for item in self.connected_catalogue["entities"]
            if item["status"] != "retired"
        }
        profiles = list(self.connected_catalogue["profiles"])
        published = [item for item in profiles if item["status"] == "published"]
        profile_entities = {item["entity_uuid"] for item in profiles}
        self.assertGreaterEqual(len(entities), 480)
        # An opinion maker who has not stated a leaning can be read but is never compared.
        without_profile = set(entities) - profile_entities
        self.assertLessEqual(
            {entities[uuid]["entity_type"] for uuid in without_profile}, {"opinion"}
        )
        self.assertTrue(all(len(item["positions"]) in {279, 280} for item in published))

    def test_curated_additions_cover_every_required_category(self) -> None:
        """The curated expansion keeps at least the requested volume per category."""
        active = [
            item for item in self.connected_catalogue["entities"] if item["status"] != "retired"
        ]
        counts: dict[str, int] = {}
        for item in active:
            counts[item["entity_type"]] = counts.get(item["entity_type"], 0) + 1
        self.assertGreaterEqual(counts["movimiento"], 88)
        self.assertGreaterEqual(counts["organizacion"], 56)
        self.assertGreaterEqual(counts["figura"], 64)
        self.assertGreaterEqual(counts["regimen"], 60)
        published_general = {
            item["entity_uuid"]
            for item in self.connected_catalogue["profiles"]
            if item["status"] == "published" and item["scope"] == "general"
        }
        published_any = {
            item["entity_uuid"]
            for item in self.connected_catalogue["profiles"]
            if item["status"] == "published"
        }
        any_profile = {item["entity_uuid"] for item in self.connected_catalogue["profiles"]}
        # The Spanish expansion writes each profile as draft until its documented
        # axes are complete; those entities are checked by test_spain_expansion.
        expansion_drafts = {
            item["entity_uuid"]
            for item in self.connected_catalogue["profiles"]
            if item["status"] == "draft"
            and str(item.get("editorial_version", "")).startswith("documented-spain")
        }
        for item in active:
            if item["entity_type"] == "pensamiento":
                continue
            if item["status"] == "draft":
                self.assertTrue(
                    any(
                        profile["entity_uuid"] == item["uuid"] and profile["status"] == "draft"
                        for profile in self.connected_catalogue["profiles"]
                    ),
                    f"Missing own draft profile: {item['name_es']}",
                )
                self.assertTrue(item["media"], f"Missing media: {item['name_es']}")
                continue
            if item["uuid"] in expansion_drafts:
                self.assertTrue(item["media"], f"Missing media: {item['name_es']}")
                continue
            # A few legacy identities only carry a thematic scope (for example Mandela);
            # every other entity must have its own published general profile.
            expected = published_any if item["name_es"] == "Nelson Mandela" else published_general
            if item["entity_type"] == "opinion":
                # Opinion makers may cover one subject only, or be read without comparing.
                read_only = item["uuid"] not in any_profile
                expected = {item["uuid"]} if read_only else published_any
            self.assertIn(item["uuid"], expected, f"Missing published profile: {item['name_es']}")
            self.assertTrue(item["media"], f"Missing media: {item['name_es']}")
            if item.get("wikipedia_urls"):
                self.assertTrue(
                    item.get("wikipedia_checked"), f"Unverified identity: {item['name_es']}"
                )


if __name__ == "__main__":
    unittest.main()
