import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/apply_silhouette_review.py"
spec = importlib.util.spec_from_file_location("apply_silhouette_review", SCRIPT)
silhouettes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(silhouettes)


class SilhouetteImportTests(unittest.TestCase):
    def test_supplied_asset_does_not_inherit_photo_credits_or_ai_modifications(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixtures = root / "content/fixtures"
            assets = fixtures / "connected-media"
            editorial = root / "content/editorial"
            assets.mkdir(parents=True)
            editorial.mkdir(parents=True)
            (assets / "supplied.jpg").write_bytes(b"unchanged supplied image")
            (assets / "figure-silhouette-transparent-v3.png").write_bytes(b"obsolete silhouette")
            entity = {
                "uuid": "figure",
                "entity_type": "figura",
                "name_es": "Figura",
                "name_en": "Figure",
                "media": {
                    "author": "Photographer",
                    "license": "CC BY-SA 3.0",
                    "source_url": "https://example.org/photo",
                    "license_url": "https://example.org/license",
                },
            }
            modifications = "User-supplied file, unchanged. Rights pending verification."
            decision = {
                "entity_uuid": "figure",
                "status": "reviewed",
                "path": "Connected/supplied.jpg",
                "author": "Unknown",
                "review_note": "Recognisable black silhouette.",
                "modifications": modifications,
                "reference_media": {
                    "original_path": "Connected/supplied.jpg",
                    "source_url": "Connected/supplied.jpg",
                    "license": "Unverified",
                    "license_url": "",
                },
            }
            catalogue_path = fixtures / "13_connected_catalogue.json"
            catalogue_path.write_text(json.dumps({"entities": [entity]}))
            (fixtures / "media-manifest.json").write_text(json.dumps([{"entity_uuid": "figure"}]))
            (editorial / "silhouette-review.json").write_text(json.dumps([decision]))
            with (
                patch.object(silhouettes, "ROOT", root),
                patch.object(silhouettes, "FIXTURES", fixtures),
            ):
                silhouettes.main()
                first = catalogue_path.read_bytes()
                silhouettes.main()
            self.assertEqual(first, catalogue_path.read_bytes())
            media = json.loads(first)["entities"][0]["media"]
            self.assertEqual(media["modifications"], modifications)
            self.assertEqual(media["source_url"], "Connected/supplied.jpg")
            self.assertEqual(media["license"], "Unverified")
            self.assertEqual(media["license_url"], "")
            self.assertEqual(media["author"], "Unknown")
            self.assertEqual(media["style"], "silhouette")
            self.assertEqual(media["path"], "Connected/supplied.jpg")
