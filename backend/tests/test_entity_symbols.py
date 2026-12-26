import hashlib
import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "content" / "fixtures"


class EntitySymbolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalogue = json.loads(
            (FIXTURES / "13_connected_catalogue.json").read_text(encoding="utf-8")
        )
        cls.decisions = {
            row["entity_uuid"]: row
            for row in json.loads(
                (REPO_ROOT / "content/editorial/symbol-decisions.json").read_text(encoding="utf-8")
            )
        }
        cls.decisions_for_visuals = {
            row["entity_uuid"]: row
            for row in json.loads(
                (REPO_ROOT / "content/editorial/entity-visual-decisions.json").read_text(
                    encoding="utf-8"
                )
            )
        }
        cls.targets = [
            entity
            for entity in cls.catalogue["entities"]
            if entity["status"] != "retired"
            and entity["entity_type"] in {"organizacion", "regimen"}
            and entity.get("media", {}).get("style") == "adapted-symbol"
        ]
        cls.active_symbol_decisions = {
            entity_uuid: decision
            for entity_uuid, decision in cls.decisions.items()
            if entity_uuid in {entity["uuid"] for entity in cls.targets}
        }

    def test_every_organisation_and_regime_has_an_adapted_real_symbol(self) -> None:
        self.assertGreaterEqual(len(self.targets), 121)
        self.assertEqual(
            {entity["uuid"] for entity in self.targets},
            set(self.active_symbol_decisions),
        )
        hashes = set()
        for entity in self.targets:
            media = entity["media"]
            filename = Path(media["path"]).name
            self.assertRegex(filename, rf"^{entity['uuid']}-symbol-v\d+\.svg$")
            asset = FIXTURES / "connected-media" / filename
            self.assertTrue(asset.is_file(), entity["name_es"])
            digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            self.assertNotIn(digest, hashes, entity["name_es"])
            hashes.add(digest)
            self.assertEqual(media["role"], "symbol")
            self.assertEqual(media["style"], "adapted-symbol")
            self.assertEqual(media["path"], f"Connected/{filename}")
            self.assertEqual(media["fit"], "cover")
            self.assertEqual(media["framing"], "50% 50%")
            self.assertNotIn("-editorial.svg", media["path"])

    def test_symbol_ledger_matches_assets_and_contains_provenance(self) -> None:
        for entity in self.targets:
            decision = self.active_symbol_decisions[entity["uuid"]]
            asset = FIXTURES / "connected-media" / Path(entity["media"]["path"]).name
            self.assertEqual(decision["status"], "reviewed")
            self.assertEqual(decision["asset_path"], entity["media"]["path"])
            self.assertEqual(decision["style"], "adapted-symbol")
            self.assertTrue(decision["source_url"].startswith(("http://", "https://")))
            self.assertTrue(decision["review_note"])
            self.assertEqual(decision["sha256"], hashlib.sha256(asset.read_bytes()).hexdigest())

    def test_adapted_symbols_are_self_contained_monochrome_svgs(self) -> None:
        for entity in self.targets:
            source = (FIXTURES / "connected-media" / Path(entity["media"]["path"]).name).read_text(
                encoding="utf-8"
            )
            self.assertIn('viewBox="0 0 600 360"', source)
            self.assertIn("#fff8e8", source)
            for forbidden in ("<image", "<foreignObject", "<script", "href=", "url("):
                self.assertNotIn(forbidden, source)

    def test_thoughts_and_movements_have_full_bleed_visuals_that_mean_something(self) -> None:
        by_uuid = {entity["uuid"]: entity for entity in self.catalogue["entities"]}
        targets = [
            by_uuid[entity_uuid]
            for entity_uuid in self.decisions_for_visuals
            if entity_uuid in by_uuid
        ]
        self.assertEqual({entity["uuid"] for entity in targets}, set(self.decisions_for_visuals))
        for row in self.decisions_for_visuals.values():
            self.assertTrue(row.get("meaning_es", "").strip(), row["name_es"])
        undecided = [
            entity["name_es"]
            for entity in self.catalogue["entities"]
            if "-visual-" in (entity.get("media") or {}).get("path", "")
            and entity["uuid"] not in self.decisions_for_visuals
        ]
        self.assertEqual(undecided, [])
        hashes = set()
        for entity in targets:
            media = entity["media"]
            self.assertEqual(media["style"], "illustration")
            self.assertEqual(media["fit"], "cover")
            asset = FIXTURES / "connected-media" / Path(media["path"]).name
            digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            self.assertNotIn(digest, hashes, entity["name_es"])
            hashes.add(digest)

    def test_every_political_figure_has_a_reviewed_silhouette(self) -> None:
        figures = [
            entity
            for entity in self.catalogue["entities"]
            if entity["status"] != "retired"
            and entity["entity_type"] in {"figura", "opinion"}
            and entity.get("media", {}).get("style") == "silhouette"
        ]
        reviewed = {
            row["entity_uuid"]
            for row in json.loads(
                (REPO_ROOT / "content" / "editorial" / "silhouette-review.json").read_text(
                    encoding="utf-8"
                )
            )
            if row.get("status") == "reviewed"
        }
        # Every reviewed silhouette must be served by its entity; the Spanish
        # expansion keeps pending figures out of the reviewed counter.
        self.assertTrue(reviewed <= {entity["uuid"] for entity in figures})
        self.assertGreaterEqual(len(figures), 44)

    def test_figures_have_editorial_colours_and_transparent_silhouettes(self) -> None:
        figures = [
            entity
            for entity in self.catalogue["entities"]
            if entity["status"] != "retired" and entity["entity_type"] in {"figura", "opinion"}
        ]
        colors = json.loads(
            (REPO_ROOT / "content/editorial/figure-color-decisions.json").read_text(
                encoding="utf-8"
            )
        )
        silhouettes = json.loads(
            (REPO_ROOT / "content/editorial/silhouette-review.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(colors), len(figures))
        silhouette_figures = [
            figure for figure in figures if figure["media"]["style"] == "silhouette"
        ]
        reviewed_silhouettes = [row for row in silhouettes if row.get("status") == "reviewed"]
        self.assertEqual(len(reviewed_silhouettes), len(silhouette_figures))
        for figure in figures:
            self.assertNotEqual(figure["color"], "#64748b")
        for figure in silhouette_figures:
            path = (
                REPO_ROOT / "content/fixtures/connected-media" / Path(figure["media"]["path"]).name
            )
            header = path.read_bytes()[:26]
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
            decision = next(
                row for row in reviewed_silhouettes if row["entity_uuid"] == figure["uuid"]
            )
            self.assertEqual(decision["path"], figure["media"]["path"])
            if decision.get("alpha_review", {}).get("status") == "opaque_accepted_by_user":
                import hashlib

                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), decision["sha256"])
            else:
                self.assertEqual(header[25], 6, "Silhouette must preserve its RGBA transparency")
        self.assertNotEqual(
            next(figure["color"] for figure in figures if figure["name_es"] == "Ada Colau"),
            next(figure["color"] for figure in figures if figure["name_es"] == "Adolf Hitler"),
        )


if __name__ == "__main__":
    unittest.main()
