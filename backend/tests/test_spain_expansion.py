"""Integrity checks for the Spanish democratic-period expansion."""

import json
import sys
import unittest
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))

from curated import spain  # noqa: E402
from curated.ids import entity_uuid, identity_source_uuid  # noqa: E402

CATALOGUE = REPO_ROOT / "content" / "fixtures" / "13_connected_catalogue.json"
INTERNAL = {
    "legacy-fixture-positions",
    "legacy-fixture-context",
    "editorial-blend-positions",
    "documented-axes-method",
}


def load_catalogue() -> dict:
    if not CATALOGUE.exists():
        raise unittest.SkipTest("Connected catalogue not available")
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


class SpainSeedTest(unittest.TestCase):
    def test_seed_identifiers_are_unique_and_typed(self) -> None:
        names = [item["name_es"] for item in spain.ALL]
        self.assertEqual(len(names), len(set(names)))
        uuids = [entity_uuid(item["name_en"]) for item in spain.ALL]
        self.assertEqual(len(uuids), len(set(uuids)))
        self.assertEqual(
            {item["kind"] for item in spain.ALL},
            {
                "movimiento",
                "organizacion",
                "figura",
                "regimen",
            },
        )

    def test_every_seed_resolves_to_a_wikidata_item(self) -> None:
        identity_path = REPO_ROOT / "content" / "editorial" / "spain-identity.json"
        if not identity_path.exists():
            self.skipTest("Spanish identity report not generated")
        identity = json.loads(identity_path.read_text(encoding="utf-8"))
        missing = [
            item["name_es"]
            for item in spain.ALL
            if not (identity.get(entity_uuid(item["name_en"])) or {}).get("wikidata")
        ]
        self.assertEqual(missing, [])


class SpainCatalogueTest(unittest.TestCase):
    """Structural invariants for the entities already written to the catalogue."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.catalogue = load_catalogue()
        cls.entities = {entity["uuid"]: entity for entity in cls.catalogue["entities"]}
        cls.profiles = {profile["entity_uuid"]: profile for profile in cls.catalogue["profiles"]}
        cls.sources = {source["uuid"]: source for source in cls.catalogue["sources"]}
        cls.present = [item for item in spain.ALL if entity_uuid(item["name_en"]) in cls.entities]

    def test_present_entities_keep_identity_source_and_media(self) -> None:
        for item in self.present:
            uuid = entity_uuid(item["name_en"])
            entity = self.entities[uuid]
            self.assertEqual(entity["status"], "published")
            self.assertTrue(entity.get("media"), item["name_es"])
            self.assertIn(identity_source_uuid(uuid), entity.get("source_ids") or [])
            self.assertTrue(entity.get("wikidata_id"), item["name_es"])

    def test_published_profiles_document_every_row(self) -> None:
        for item in self.present:
            profile = self.profiles.get(entity_uuid(item["name_en"]))
            self.assertIsNotNone(profile, item["name_es"])
            if profile.get("status") != "published":
                continue
            self.assertGreaterEqual(len(profile["positions"]), 270)
            for position in profile["positions"]:
                self.assertTrue(position.get("justification_es"), position["axis_uuid"])
                self.assertTrue(position.get("justification_en"), position["axis_uuid"])
                # A question without a documented answer must not get an invented value.
                if position["status"] in {"not_applicable", "no_evidence"}:
                    self.assertIsNone(position.get("value"))
                    continue
                self.assertEqual(position["status"], "numeric")
                self.assertIsNotNone(position.get("value"))
                sources = position.get("source_ids") or []
                self.assertTrue(sources, f"{item['name_es']} {position['axis_uuid']}")
                for source_id in sources:
                    self.assertIn(source_id, self.sources)
                    self.assertNotIn(source_id, INTERNAL)

    def test_values_do_not_collapse_into_round_numbers(self) -> None:
        values = [
            position
            for item in self.present
            for position in (self.profiles.get(entity_uuid(item["name_en"])) or {}).get(
                "positions", []
            )
            if position.get("status") == "numeric"
        ]
        if not values:
            self.skipTest("No documented values yet")
        multiples = sum(
            1
            for position in values
            if int(position["value"]) % 5 == 0 and int(position["value"]) not in {-100, 0, 100}
        )
        self.assertLessEqual(multiples / len(values), 0.35)

    def test_margins_are_not_systematically_symmetric(self) -> None:
        margins = [
            position
            for item in self.present
            for position in (self.profiles.get(entity_uuid(item["name_en"])) or {}).get(
                "positions", []
            )
            if position.get("status") == "numeric" and int(position["value"]) not in {-100, 0, 100}
        ]
        if not margins:
            self.skipTest("No documented values yet")
        symmetric = sum(
            1 for position in margins if position["margin_left"] == position["margin_right"]
        )
        self.assertLessEqual(symmetric / len(margins), 0.80)

    def test_context_assessments_follow_the_editorial_rules(self) -> None:
        conditions = {
            row["fields"]["uuid"].replace("-", ""): row["fields"]
            for row in json.loads(
                (REPO_ROOT / "content" / "fixtures" / "04_conditioners.json").read_text(
                    encoding="utf-8"
                )
            )
            if row["model"] == "ideology.ideologyconditioner"
            and row["fields"].get("type") != "axis_range"
            and "[TEST" not in (row["fields"].get("name_es") or "")
        }
        public_sources = {source_id for source_id in self.sources if source_id not in INTERNAL}
        statuses = Counter()
        for item in self.present:
            profile = self.profiles.get(entity_uuid(item["name_en"])) or {}
            assessments = profile.get("context_assessments") or {}
            if not assessments:
                continue
            self.assertEqual(len(assessments), 35, item["name_es"])
            for uuid, assessment in assessments.items():
                self.assertIn(uuid, conditions, item["name_es"])
                statuses[assessment["status"]] += 1
                if assessment["status"] != "answered":
                    self.assertIsNone(assessment.get("answer"))
                    continue
                accepted = (
                    conditions[uuid].get("accepted_values_es")
                    or conditions[uuid].get("accepted_values")
                    or []
                )
                self.assertTrue(
                    set(assessment["answer"].split("|")) <= set(accepted), item["name_es"]
                )
                sources = assessment.get("source_ids") or []
                self.assertTrue(sources, item["name_es"])
                self.assertTrue(set(sources) <= public_sources, item["name_es"])
        self.assertLessEqual(set(statuses) - {"answered", "not_applicable", "no_evidence"}, set())


class DocumentedPositionToolTest(unittest.TestCase):
    def test_profile_cleanup_keeps_one_row_per_public_axis(self) -> None:
        from generate_documented_positions import normalize_public_positions

        positions = [
            {"axis_uuid": "axis-a", "value": -30},
            {"axis_uuid": "removed-axis", "value": 10},
            {"axis_uuid": "axis-a", "value": 80},
            {"axis_uuid": "axis-b", "value": 25},
        ]
        self.assertEqual(
            normalize_public_positions(positions, {"axis-a", "axis-b"}),
            [positions[0], positions[3]],
        )

    def test_json_answers_are_unwrapped(self) -> None:
        from generate_documented_positions import parse_json_text

        self.assertEqual(parse_json_text('{"a": 1}'), {"a": 1})
        self.assertEqual(parse_json_text('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(parse_json_text('Aquí: {"a": 1} fin'), {"a": 1})

    def test_source_urls_are_canonicalised(self) -> None:
        from generate_documented_positions import canon_url, normalize_sources

        self.assertEqual(
            canon_url("https://es.wikipedia.org/wiki/Podemos/"),
            canon_url("https://es.wikipedia.org/wiki/Podemos"),
        )
        self.assertEqual(
            normalize_sources([{"url": "https://a.test"}, "https://b.test", ""]),
            ["https://a.test", "https://b.test"],
        )
