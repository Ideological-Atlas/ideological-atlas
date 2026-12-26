import unittest

from app.services.editorial_coverage import coverage_matrix
from tests import test_connected_discovery as fixtures
from tests.test_connected_discovery import profile


class EditorialCoverageTests(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.ConnectedDiscoveryTests()
        fixture.setUp()
        self.content = fixture.content

    def cell(self):
        return next(
            row
            for row in coverage_matrix(self.content)["cells"]
            if row["level_uuid"] == "high" and row["category"] == "figura"
        )

    def test_the_gate_can_pass_with_every_category(self):
        self.content.complexities = {
            f"level{n}": {**self.content.complexities["high"], "uuid": f"level{n}", "complexity": n}
            for n in range(1, 5)
        }
        self.content.sections = {f"s{n}": {"complexity_uuid": f"level{n}"} for n in range(1, 5)}
        self.content.axes = {
            f"q{n}{i}": {"section_uuid": f"s{n}", "name_es": "Eje", "name_en": "Axis"}
            for n in range(1, 5)
            for i in range(3)
        }
        stances = dict.fromkeys(self.content.axes, 50)
        self.content.profiles = {}
        for kind in list(self.content.entities):
            for copy in (kind, f"{kind}-2"):
                self.content.entities[copy] = {**self.content.entities[kind], "uuid": copy}
                self.content.profiles[copy] = profile(copy, copy, stances)
        self.assertTrue(coverage_matrix(self.content)["passed"])

    def test_two_stages_do_not_count_as_two_entities(self):
        self.content.profiles["second-stage"] = profile(
            "figura", "second-stage", {f"a{i}": 40 for i in range(10)}
        )
        self.assertEqual(self.cell()["eligible_entities"], 1)
        self.assertFalse(self.cell()["passed"])

    def test_distinct_entities_and_coverage_are_required(self):
        self.content.entities["second"] = {**self.content.entities["figura"], "uuid": "second"}
        self.content.profiles["second-stage"] = profile(
            "second", "second-stage", {f"a{i}": 40 for i in range(6)}
        )
        self.assertFalse(self.cell()["passed"])
        self.content.profiles["second-stage"] = profile(
            "second", "second-stage", {f"a{i}": 40 for i in range(7)}
        )
        self.assertTrue(self.cell()["passed"])

    def test_thematic_profiles_cannot_fill_general_gate(self):
        self.content.entities["second"] = {**self.content.entities["figura"], "uuid": "second"}
        self.content.profiles["theme"] = profile(
            "second",
            "theme",
            {f"a{i}": 40 for i in range(10)},
            scope="thematic",
            scope_axis_uuids=[f"a{i}" for i in range(10)],
        )
        self.assertFalse(self.cell()["passed"])
