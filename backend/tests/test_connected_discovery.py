import unittest

from app.schemas.connected import Profile
from app.services.applicability import active_axes
from app.services.calculation import CalculationItem
from app.services.content_cache import Content
from app.services.discovery import (
    CATEGORIES,
    compare_profile,
    comparison_rows,
    context_comparison_rows,
    discover,
    entity_view,
    includes_context_comparison,
)


def profile(entity: str, uuid: str, values: dict[str, int], **extras) -> dict:
    return dict(
        uuid=uuid,
        entity_uuid=entity,
        name_es=uuid,
        name_en=uuid,
        editorial_version="1",
        status="published",
        source_ids=["source"],
        interpretation_es="Estimación documentada",
        interpretation_en="Documented estimate",
        positions=[
            {
                "axis_uuid": key,
                "status": "numeric",
                "value": value,
                "source_ids": ["source"],
                "justification_es": "Fuente primaria",
                "justification_en": "Primary source",
            }
            for key, value in values.items()
        ],
        **extras,
    )


class ConnectedDiscoveryTests(unittest.TestCase):
    def test_disabled_rule_does_not_hide_question(self):
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"complexity_uuid": "level"}},
            axes={"axis": {"section_uuid": "section"}},
            rules=[
                {
                    "kind": "axis",
                    "owner_uuid": "axis",
                    "conditioner_uuid": "context",
                    "active": False,
                }
            ],
        )
        self.assertEqual(active_axes(content, {}), {"axis"})
        self.assertFalse(content.axis_rules)

    def test_translated_context_and_hidden_source_are_handled(self):
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"complexity_uuid": "level"}},
            axes={
                "axis": {"section_uuid": "section"},
                "source": {"section_uuid": "section", "visible": False},
            },
            conditioners={
                "context": {"type": "select"},
                "derived": {
                    "type": "axis_range",
                    "source_axis_uuid": "source",
                    "axis_min_value": 0,
                },
            },
            rules=[
                {
                    "kind": "axis",
                    "owner_uuid": "axis",
                    "conditioner_uuid": "context",
                    "condition_values_es": ["España"],
                    "condition_values_en": ["Spain"],
                }
            ],
        )
        answers = {"context": CalculationItem(type="conditioner", value="Spain")}
        self.assertEqual(active_axes(content, answers), {"axis"})
        content.rules.append({"kind": "axis", "owner_uuid": "axis", "conditioner_uuid": "derived"})
        content.build_rule_indexes()
        answers["source"] = CalculationItem(type="axis", value=50)
        self.assertEqual(active_axes(content, answers), {"axis"})
        self.assertEqual(active_axes(content, {}), set())

    def test_rule_that_nobody_can_meet_does_not_hide_its_owner(self):
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"complexity_uuid": "level"}},
            axes={
                "axis": {"section_uuid": "section"},
                "retired": {"section_uuid": "section", "visible": False},
            },
            conditioners={
                "derived": {"type": "axis_range", "source_axis_uuid": "retired"},
                "hidden": {"type": "boolean", "visible": False},
            },
        )
        for conditioner in ("derived", "hidden", "missing"):
            with self.subTest(conditioner=conditioner):
                content.rules = [
                    {
                        "kind": "axis",
                        "owner_uuid": "axis",
                        "conditioner_uuid": conditioner,
                        "condition_values": ["true"],
                    }
                ]
                content.build_rule_indexes()
                self.assertEqual(active_axes(content, {}), {"axis"})

    def test_any_context_question_can_be_left_indifferent(self):
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"complexity_uuid": "level"}},
            axes={uuid: {"section_uuid": "section"} for uuid in ("how", "inside")},
            conditioners={
                "leave": {
                    "type": "boolean",
                    "accepted_values_es": ["true", "false"],
                    "accepted_values_en": ["true", "false"],
                }
            },
            rules=[
                {
                    "kind": "axis",
                    "owner_uuid": owner,
                    "conditioner_uuid": "leave",
                    "condition_values_es": values,
                }
                for owner, values in (("how", ["true"]), ("inside", ["false", "Indiferente"]))
            ],
        )
        for value in ("Indiferente", "Indifferent"):
            answers = {"leave": CalculationItem(type="conditioner", value=value)}
            self.assertEqual(active_axes(content, answers), {"inside"})
        self.assertEqual(content.answer_in("leave", "Indiferente", "en"), "Indifferent")
        self.assertEqual(content.answer_in("leave", "Indifferent", "es"), "Indiferente")

    def test_question_with_several_answers(self):
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"complexity_uuid": "level"}},
            axes={"axis": {"section_uuid": "section"}},
            conditioners={
                "faiths": {
                    "uuid": "faiths",
                    "type": "categorical",
                    "multiple": True,
                    "accepted_values_es": ["Todo el islam", "Suní", "Chií", "Budismo"],
                    "accepted_values_en": ["All of Islam", "Sunni", "Shia", "Buddhism"],
                    "option_groups": {"Todo el islam": ["Suní", "Chií"]},
                }
            },
            rules=[
                {
                    "kind": "axis",
                    "owner_uuid": "axis",
                    "conditioner_uuid": "faiths",
                    "condition_values_es": ["Suní"],
                }
            ],
        )
        self.assertEqual(content.answer_in("faiths", "Budismo|Suní", "en"), "Buddhism|Sunni")
        self.assertEqual(
            content.canonical_answer("faiths", "All of Islam"),
            content.canonical_answer("faiths", "Chií|Suní"),
        )
        for value, shown in (("Buddhism|Sunni", {"axis"}), ("Budismo|Chií", set())):
            answers = {
                "faiths": CalculationItem(
                    type="conditioner", value=content.canonical_answer("faiths", value)
                )
            }
            self.assertEqual(active_axes(content, answers), shown)

    def test_range_from_the_end_of_the_axis_includes_that_end(self):
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"complexity_uuid": "level"}},
            axes={"axis": {"section_uuid": "section"}, "source": {"section_uuid": "section"}},
            conditioners={
                "derived": {
                    "type": "axis_range",
                    "source_axis_uuid": "source",
                    "axis_min_value": -100,
                    "axis_max_value": -50,
                }
            },
            rules=[
                {
                    "kind": "axis",
                    "owner_uuid": "axis",
                    "conditioner_uuid": "derived",
                    "condition_values": ["true"],
                }
            ],
        )
        for value, shown in ((-100, True), (-50, True), (-49, False)):
            answers = {"source": CalculationItem(type="axis", value=value)}
            self.assertEqual("axis" in active_axes(content, answers), shown, value)

    def setUp(self):
        self.content = Content(
            complexities={
                "low": {"uuid": "low", "name_es": "Básico", "name_en": "Basic", "complexity": 1},
                "high": {
                    "uuid": "high",
                    "name_es": "Avanzado",
                    "name_en": "Advanced",
                    "complexity": 2,
                },
                "secret": {
                    "uuid": "secret",
                    "name_es": "Oculto",
                    "name_en": "Hidden",
                    "complexity": 99,
                    "visible": False,
                },
            },
            sections={
                "one": {"complexity_uuid": "low"},
                "two": {"complexity_uuid": "high"},
                "three": {"complexity_uuid": "secret"},
            },
            axes={
                **{
                    f"a{i}": {"section_uuid": "two", "name_es": f"Eje {i}", "name_en": f"Axis {i}"}
                    for i in range(10)
                },
                "binary": {"section_uuid": "one", "name_es": "Binario", "name_en": "Binary"},
                "hidden": {"section_uuid": "three", "name_es": "Oculto", "name_en": "Hidden"},
            },
        )
        self.answers = {
            f"a{i}": CalculationItem(
                type="axis", value=50, complexity_uuid="high", section_uuid="two"
            )
            for i in range(10)
        }
        for kind in CATEGORIES:
            self.content.entities[kind] = {
                "uuid": kind,
                "name_es": kind,
                "name_en": kind,
                "description_es": kind,
                "description_en": kind,
                "entity_type": kind,
                "status": "published",
            }
            self.content.profiles[kind] = profile(
                kind, kind, {**{f"a{i}": 50 for i in range(10)}, "binary": 10}
            )

    def test_context_comparison_is_reserved_for_complex_policy(self):
        self.assertFalse(includes_context_comparison({"complexity": 2}))
        self.assertFalse(includes_context_comparison({"complexity": 3}))
        self.assertTrue(includes_context_comparison({"complexity": 4}))
        self.assertFalse(includes_context_comparison(None))

    def test_all_categories_and_stages_compete_at_same_level(self):
        self.content.profiles["later"] = profile(
            "figura", "later", {f"a{i}": -50 for i in range(10)}
        )
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["complexity"]["uuid"], "high")
        self.assertTrue(all(result["categories"].values()))
        self.assertEqual(
            [row["profile_uuid"] for row in result["categories"]["figura"]], ["figura", "later"]
        )

    def test_opinion_makers_never_share_a_ranking_with_political_figures(self):
        before = discover(self.content, self.answers, "es")
        self.content.entities["columnist"] = {
            **self.content.entities["opinion"],
            "uuid": "columnist",
        }
        self.content.profiles["columnist"] = profile(
            "columnist", "columnist", {f"a{i}": 50 for i in range(10)}
        )
        self.content.profiles["economist"] = profile(
            "opinion",
            "economist",
            {f"a{i}": 50 for i in range(10)},
            scope="thematic",
            scope_axis_uuids=["a0", "a1", "a2"],
        )
        after = discover(self.content, self.answers, "es")
        for category in CATEGORIES:
            if category != "opinion":
                self.assertEqual(after["categories"][category], before["categories"][category])
                self.assertEqual(after["thematic"][category], [])
        self.assertEqual(
            {row["profile_uuid"] for row in after["categories"]["opinion"]},
            {"opinion", "columnist"},
        )
        self.assertEqual(
            [row["profile_uuid"] for row in after["thematic"]["opinion"]], ["economist"]
        )

    def display_rows(self, target):
        for collection in (self.content.sections, self.content.axes):
            for uuid, row in collection.items():
                row["uuid"] = uuid
        level = self.content.complexities["high"]
        comparison = compare_profile(self.content, self.answers, target, level, "en")
        rows = comparison_rows(self.content, self.answers, target, level, comparison, "en")
        return comparison, {row["axis_uuid"]: row for row in rows}

    def test_display_rows_name_the_stances_between_both_ends(self):
        self.content.axes["a0"]["midpoints"] = [
            {"label_en": "Mixed", "label_es": "Mixta", "value": 0},
        ]
        _, rows = self.display_rows(Profile.model_validate(self.content.profiles["figura"]))
        self.assertEqual(rows["a0"]["midpoints"], [{"value": 0, "label": "Mixed"}])
        self.assertEqual(rows["a1"]["midpoints"], [])

    def test_display_rows_distinguish_exclusions_without_hiding_axes(self):
        data = self.content.profiles["figura"]
        for index, state in ((1, "open"), (2, "not_applicable"), (3, "no_evidence")):
            data["positions"][index].update(status=state, value=None)
        data["positions"] = [p for p in data["positions"] if p["axis_uuid"] != "a4"]
        self.answers["a5"] = CalculationItem(type="axis", is_indifferent=True)
        self.answers.pop("a6")
        self.content.conditioners["unanswered"] = {"type": "categorical"}
        self.content.rules = [
            {"kind": "axis", "owner_uuid": "a7", "conditioner_uuid": "unanswered"}
        ]
        self.content.build_rule_indexes()
        self.content.axes["a9"]["visible"] = False
        comparison, rows = self.display_rows(Profile.model_validate(data))
        self.assertEqual(set(rows), {f"a{i}" for i in range(9)})
        self.assertIsNone(comparison["affinity"])
        self.assertIsNotNone(rows["a0"]["affinity"])
        self.assertEqual(rows["a0"]["name"], "Axis 0")
        for uuid, reason in {
            "a1": "open",
            "a2": "not_applicable",
            "a3": "no_evidence",
            "a4": "no_evidence",
            "a5": "indifferent",
            "a6": "unanswered",
            "a7": "inactive",
        }.items():
            self.assertEqual(rows[uuid]["reason"], reason)
            self.assertIsNone(rows[uuid]["affinity"])
        self.assertIsNone(rows["a4"]["position"])
        self.assertTrue(rows["a5"]["my_answer"]["is_indifferent"])

    def test_thematic_comparison_displays_outside_scope_without_scoring_it(self):
        target = Profile.model_validate(
            profile(
                "figura",
                "thematic",
                {"a0": 50, "a1": 50, "a2": 50},
                scope="thematic",
                scope_axis_uuids=["a0", "a1", "a2"],
            )
        )
        comparison, rows = self.display_rows(target)
        self.assertTrue(comparison["eligible"])
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows["a3"]["reason"], "outside_scope")
        self.assertIsNone(rows["a3"]["affinity"])

    def test_stage_media_override_is_shared_by_discovery_and_entity_view(self):
        data = self.content.profiles["figura"]
        data["media"] = {
            "path": "Connected/stage.png",
            "role": "portrait",
            "style": "silhouette",
            "alt_es": "Etapa",
            "alt_en": "Stage",
            "author": "Atlas",
            "license": "CC0",
            "source_url": "https://example.org/reference",
        }
        target = Profile.model_validate(data)
        view = entity_view(self.content.entities["figura"], "en", target)
        ranked = discover(self.content, self.answers, "en")["categories"]["figura"][0]["entity"]
        self.assertEqual(ranked["media"]["style"], view["media"]["style"])
        self.assertNotIn("source_url", ranked["media"])
        self.assertEqual(view["image_url"], ranked["image_url"])
        self.assertEqual(view["image_alt"], "Stage")

    def test_one_answer_cannot_qualify_a_ten_question_level(self):
        result = discover(self.content, {"a0": self.answers["a0"]}, "es")
        self.assertIsNone(result["complexity"])
        self.assertFalse(any(result["categories"].values()))

    def test_a_one_question_level_requires_its_one_answer(self):
        result = discover(self.content, {"binary": CalculationItem(type="axis", value=10)}, "en")
        self.assertEqual(result["complexity"]["uuid"], "low")
        self.assertTrue(all(result["categories"].values()))

    def test_level_selection_depends_on_user_not_target_coverage(self):
        for target in self.content.profiles.values():
            target["positions"] = [
                position for position in target["positions"] if position["axis_uuid"] == "binary"
            ]
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["complexity"]["uuid"], "high")
        self.assertFalse(any(result["categories"].values()))

    def test_exact_seventy_percent_coverage_and_insufficient_coverage(self):
        self.content.profiles["figura"] = profile(
            "figura", "figura", {f"a{i}": 50 for i in range(7)}
        )
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["categories"]["figura"][0]["coverage"], 0.7)
        self.content.profiles["figura"]["positions"].pop()
        self.assertEqual(discover(self.content, self.answers, "es")["categories"]["figura"], [])

    def test_opinion_makers_need_twenty_percent_in_the_last_level_only(self):
        for i in range(10, 20):
            self.content.axes[f"a{i}"] = {**self.content.axes["a0"], "name_es": f"Eje {i}"}
            self.answers[f"a{i}"] = self.answers["a0"]
        for complexity, known, eligible in ((4, 4, True), (4, 3, False), (3, 13, False)):
            self.content.complexities["high"]["complexity"] = complexity
            stances = {f"a{i}": 50 for i in range(known)}
            self.content.profiles["opinion"] = profile("opinion", "opinion", stances)
            self.content.profiles["figura"] = profile("figura", "figura", stances)
            result = discover(self.content, self.answers, "es")
            self.assertEqual(bool(result["categories"]["opinion"]), eligible)
            self.assertEqual(result["categories"]["figura"], [])
            comparison = compare_profile(
                self.content,
                self.answers,
                Profile.model_validate(self.content.profiles["opinion"]),
                self.content.complexities["high"],
                "es",
            )
            self.assertEqual(comparison["eligible"], eligible)

    def test_the_last_level_accepts_thirty_percent_coverage(self):
        self.content.complexities["high"]["complexity"] = 4
        for known, eligible in ((3, True), (2, False)):
            self.content.profiles["figura"] = profile(
                "figura", "figura", {f"a{i}": 50 for i in range(known)}
            )
            result = discover(self.content, self.answers, "es")
            self.assertEqual(bool(result["categories"]["figura"]), eligible)
            comparison = compare_profile(
                self.content,
                self.answers,
                Profile.model_validate(self.content.profiles["figura"]),
                self.content.complexities["high"],
                "es",
            )
            self.assertEqual(comparison["eligible"], eligible)

    def test_almost_empty_profile_has_no_affinity(self):
        for sided, eligible in ((39, False), (40, True)):
            values = {f"a{i}": 50 if i < sided else 0 for i in range(100)}
            self.content.profiles["figura"] = profile("figura", "figura", values)
            result = discover(self.content, self.answers, "es")
            self.assertEqual(bool(result["categories"]["figura"]), eligible)
            level = next(x for x in result["levels"] if x["uuid"] == result["complexity"]["uuid"])
            comparison = compare_profile(
                self.content,
                self.answers,
                Profile.model_validate(self.content.profiles["figura"]),
                level,
                "es",
            )
            self.assertEqual(comparison["eligible"], eligible)
            self.assertEqual(comparison["reason"], None if eligible else "undefined_profile")

    def test_indifference_and_context_never_add_matches(self):
        self.answers["a0"].is_indifferent = True
        self.answers["context"] = CalculationItem(
            type="conditioner", value="same", complexity_uuid="high"
        )
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["categories"]["figura"][0]["comparable_axes"], 9)
        self.assertEqual(result["categories"]["figura"][0]["affinity"], 100)

    def test_hidden_conditioned_answers_do_not_reduce_coverage(self):
        self.content.conditioners["context"] = {"type": "categorical"}
        self.content.rules = [
            {
                "kind": "axis",
                "owner_uuid": "a0",
                "conditioner_uuid": "context",
                "condition_values": ["yes"],
            }
        ]
        self.content.build_rule_indexes()
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["categories"]["figura"][0]["user_axes"], 9)

    def test_drafts_hidden_levels_and_malformed_profiles_are_not_results(self):
        self.content.profiles["figura"]["status"] = "draft"
        self.content.profiles["regimen"]["positions"][0]["source_ids"] = []
        self.answers["hidden"] = CalculationItem(type="axis", value=100)
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["categories"]["figura"], [])
        self.assertIn("regimen", result["errors"])
        self.assertNotIn("secret", [level["uuid"] for level in result["levels"]])
        self.assertTrue(result["categories"]["pensamiento"])

    def test_thematic_profiles_are_separate_and_explicitly_scoped(self):
        self.content.profiles["figura"] = profile(
            "figura",
            "figura",
            {f"a{i}": 50 for i in range(3)},
            scope="thematic",
            scope_axis_uuids=[f"a{i}" for i in range(3)],
        )
        result = discover(self.content, self.answers, "es")
        self.assertEqual(result["categories"]["figura"], [])
        self.assertEqual(result["thematic"]["figura"][0]["coverage"], 1)

    def test_ties_remain_visible_and_comparison_matches_discovery(self):
        self.content.profiles["tie"] = profile("figura", "tie", {f"a{i}": 50 for i in range(10)})
        result = discover(self.content, self.answers, "es")
        self.assertTrue(all(row["tied"] for row in result["categories"]["figura"]))
        self.assertEqual([row["rank"] for row in result["categories"]["figura"]], [1, 1])
        comparison = compare_profile(
            self.content,
            self.answers,
            Profile.model_validate(self.content.profiles["figura"]),
            result["complexity"],
            "es",
        )
        self.assertEqual(comparison["affinity"], result["categories"]["figura"][0]["affinity"])
        self.assertEqual(len(comparison["axes"]), 10)

    def test_narrow_theme_does_not_waive_the_level_minimum(self):
        target = Profile.model_validate(
            profile("figura", "narrow", {"a0": 50}, scope="thematic", scope_axis_uuids=["a0"])
        )
        result = compare_profile(
            self.content, self.answers, target, self.content.complexities["high"], "es"
        )
        self.assertEqual(result["minimum_axes"], 3)
        self.assertEqual(result["coverage"], 1)
        self.assertIsNone(result["affinity"])

    def test_context_rows_include_hidden_questions_only_when_decided(self):
        self.content.conditioners["hidden-context"] = {
            "uuid": "hidden-context",
            "type": "categorical",
            "visible": False,
            "name_es": "Contexto oculto",
            "name_en": "Hidden context",
            "description_es": "Pregunta editorial",
            "description_en": "Editorial question",
            "accepted_values_es": ["Sí", "No"],
            "accepted_values_en": ["Yes", "No"],
        }
        data = profile("figura", "context", {f"a{i}": 50 for i in range(10)})
        data["context_assessments"] = {
            "hidden-context": {
                "status": "answered",
                "answer": "Sí",
                "source_ids": ["source"],
                "justification_es": "La fuente lo documenta.",
                "justification_en": "The source documents it.",
            },
            "unresolved": {"status": "no_evidence"},
        }
        target = Profile.model_validate(data)
        self.answers["hidden-context"] = CalculationItem(type="conditioner", value="Sí")
        rows = context_comparison_rows(self.content, self.answers, target, "es")
        self.assertEqual([row["conditioner"]["uuid"] for row in rows], ["hidden-context"])
        self.assertEqual(rows[0]["target_answer"], "Sí")
        self.assertTrue(rows[0]["match"])

    def test_documented_context_answer_replaces_the_inherited_one(self):
        """The inherited answer must never win over a documented assessment."""
        self.content.conditioners["middle-east"] = {
            "uuid": "middle-east",
            "type": "categorical",
            "name_es": "Postura en Oriente Próximo",
            "name_en": "Middle East stance",
            "accepted_values_es": ["Zionism", "Pro-Palestine"],
            "accepted_values_en": ["Zionism", "Pro-Palestine"],
        }
        data = profile("figura", "context-override", {f"a{i}": 50 for i in range(10)})
        data["context_answers"] = {"middle-east": "Zionism"}
        data["context_assessments"] = {
            "middle-east": {
                "status": "answered",
                "answer": "Pro-Palestine",
                "source_ids": ["legacy-fixture-context", "source"],
                "justification_es": "Los archivos documentan su apoyo a la causa palestina.",
                "justification_en": "The record documents support for the Palestinian cause.",
            }
        }
        target = Profile.model_validate(data)
        rows = context_comparison_rows(self.content, self.answers, target, "es")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["target_answer"], "Pro-Palestine")
        self.assertIn("palestina", rows[0]["target_justification"])
        self.assertEqual(rows[0]["target_source_ids"], ["source"])
        self.assertEqual(rows[0]["target_status"], "answered")

    def test_unresolved_assessment_hides_the_inherited_answer(self):
        self.content.conditioners["middle-east"] = {
            "uuid": "middle-east",
            "type": "categorical",
            "name_es": "Postura en Oriente Próximo",
            "name_en": "Middle East stance",
            "accepted_values_es": ["Zionism", "Pro-Palestine"],
            "accepted_values_en": ["Zionism", "Pro-Palestine"],
        }
        data = profile("figura", "context-hidden", {f"a{i}": 50 for i in range(10)})
        data["context_answers"] = {"middle-east": "Zionism"}
        data["context_assessments"] = {"middle-east": {"status": "no_evidence"}}
        target = Profile.model_validate(data)
        self.assertEqual(context_comparison_rows(self.content, self.answers, target, "es"), [])

    def test_answered_context_is_added_with_the_bounded_modifier(self):
        self.content.conditioners["context"] = {
            "uuid": "context",
            "type": "categorical",
            "name_es": "Contexto",
            "name_en": "Context",
        }
        data = profile("figura", "context-score", {f"a{i}": 50 for i in range(10)})
        data["context_assessments"] = {
            "context": {"status": "answered", "answer": "Sí", "source_ids": ["source"]}
        }
        target = Profile.model_validate(data)
        self.answers["context"] = CalculationItem(type="conditioner", value="Sí")
        result = compare_profile(
            self.content, self.answers, target, self.content.complexities["high"], "es"
        )
        self.assertEqual(result["context_modifier"], 5.0)
        self.assertEqual(result["affinity"], 100.0)
