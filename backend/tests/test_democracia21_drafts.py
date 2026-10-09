import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
PARTY = "a07bd7e910415907ac92cec3e8019afd"
MIRIAM = "d232b3884ac0501391e9ebd7159cd5b4"
JUDICIAL = "c5dfc6d162fb420088656bf92e26775a"


class Democracia21DraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((FIXTURES / "13_connected_catalogue.json").read_text())
        cls.entities = {r["uuid"]: r for r in data["entities"] if r["uuid"] in {PARTY, MIRIAM}}
        cls.profiles = {
            r["entity_uuid"]: r for r in data["profiles"] if r["entity_uuid"] in cls.entities
        }
        cls.relations = [
            r for r in data["relations"] if r["source_uuid"] == PARTY and r["target_uuid"] == MIRIAM
        ]
        cls.sources = {r["uuid"]: r for r in data["sources"]}
        cls.manifest = {
            r["entity_uuid"]: r for r in json.loads((FIXTURES / "media-manifest.json").read_text())
        }

    def test_only_explicit_personal_statement_is_scored_without_transfer_to_party(self):
        party = {r["axis_uuid"]: r for r in self.profiles[PARTY]["positions"]}
        person = {r["axis_uuid"]: r for r in self.profiles[MIRIAM]["positions"]}
        self.assertEqual(set(party), set(person))
        self.assertEqual(
            [r["axis_uuid"] for r in person.values() if r["status"] == "numeric"], [JUDICIAL]
        )
        direct = person[JUDICIAL]
        self.assertGreater(direct["value"], 0)
        self.assertEqual(direct["source_ids"], ["miriam-efe-interview-2026-07-18"])
        self.assertIn("Consejo", direct["justification_es"])
        self.assertTrue(self.sources[direct["source_ids"][0]]["locator"])
        self.assertIsNone(party[JUDICIAL]["value"])
        self.assertEqual(party[JUDICIAL]["status"], "no_evidence")
        for rows in (party, person):
            for row in rows.values():
                self.assertTrue(row["justification_es"])
                self.assertTrue(row["justification_en"])
                if row["status"] != "numeric":
                    self.assertIsNone(row["value"])
                    self.assertEqual(row["source_ids"], [])
        for locale in ("es", "en"):
            self.assertFalse(re.search(r"\d", direct[f"justification_{locale}"]))

    def test_profiles_cover_every_current_public_axis_and_context_question(self):
        from app.services.discovery import level_axes

        spec = importlib.util.spec_from_file_location(
            "draft_coverage", ROOT / "backend/scripts/audit_connected_coverage.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        content = module.fixture_content(FIXTURES)
        expected = set().union(
            *(level_axes(content, row["uuid"]) for row in content.visible_complexities())
        )
        questions = {
            r["fields"]["uuid"].replace("-", "")
            for r in json.loads((FIXTURES / "04_conditioners.json").read_text())
            if r["model"] == "ideology.ideologyconditioner"
            and r["fields"].get("type") != "axis_range"
            and not str(r["fields"].get("name_es", "")).startswith("[TEST")
        }
        for profile in self.profiles.values():
            self.assertEqual({r["axis_uuid"] for r in profile["positions"]}, expected)
            self.assertEqual(set(profile["context_assessments"]), questions)
            self.assertEqual(profile["context_answers"], {})
            for row in profile["context_assessments"].values():
                self.assertEqual(row["status"], "no_evidence")
                self.assertIsNone(row["answer"])

    def test_founder_identity_descriptions_and_release_are_explicit(self):
        self.assertEqual(set(self.entities), {PARTY, MIRIAM})
        self.assertEqual(len(self.relations), 1)
        self.assertEqual(self.relations[0]["relation_type"], "led_by")
        self.assertEqual(self.relations[0]["status"], "draft")
        for entity in self.entities.values():
            self.assertEqual(entity["status"], "draft")
            self.assertEqual(self.profiles[entity["uuid"]]["status"], "draft")
            self.assertIn("2026-10-10", entity["editorial_note"])
            for voice in ("neutral", "supporter", "detractor"):
                for locale in ("es", "en"):
                    text = entity[f"description_{voice}_{locale}"]
                    self.assertEqual(len(text.split("\n\n")), 2)
                    self.assertNotIn("—", text)

    def test_media_have_reviewed_hashes_reference_and_transparency(self):
        for uuid, entity in self.entities.items():
            asset = FIXTURES / "connected-media" / Path(entity["media"]["path"]).name
            self.assertEqual(
                hashlib.sha256(asset.read_bytes()).hexdigest(), self.manifest[uuid]["sha256"]
            )
        media = self.entities[MIRIAM]["media"]
        self.assertEqual(media["style"], "silhouette")
        self.assertEqual(media["fit"], "contain")
        self.assertIn("CC BY 3.0", media["license"])
        raw = (FIXTURES / "connected-media" / Path(media["path"]).name).read_bytes()
        self.assertEqual(raw[25], 6)
        ledger = json.loads((ROOT / "content/editorial/silhouette-review.json").read_text())
        decision = next(r for r in ledger if r["entity_uuid"] == MIRIAM)
        self.assertGreater(decision["alpha_review"]["transparent_pixels"], 100_000)
        self.assertGreater(decision["alpha_review"]["white_detail_pixels"], 100)
        self.assertEqual(decision["tool"], "built-in image_gen")
        self.assertIn("Pedro Sánchez", decision["prompt"])
        self.assertTrue(
            (FIXTURES / "connected-media" / Path(media["original_path"]).name).is_file()
        )
        spec = importlib.util.spec_from_file_location(
            "geometric_review", ROOT / "backend/scripts/validate_figure_visuals.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        asset = FIXTURES / "connected-media" / Path(media["path"]).name
        self.assertEqual(module.validate_geometric_silhouette(asset, decision), [])
        stale = {**decision, "alpha_review": {**decision["alpha_review"], "sha256": "stale"}}
        self.assertTrue(module.validate_geometric_silhouette(asset, stale))
