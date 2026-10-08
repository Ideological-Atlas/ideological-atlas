"""The parallel position workers must not overwrite each other's catalogue writes."""

import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))

import generate_documented_positions as generator  # noqa: E402


class CatalogueWriterLockTest(unittest.TestCase):
    def test_concurrent_profile_flushes_preserve_both_updates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            catalogue_path = Path(directory) / "catalogue.json"
            initial = {
                "profiles": [],
                "sources": [],
                "entities": [
                    {"uuid": "entity-a", "source_ids": []},
                    {"uuid": "entity-b", "source_ids": []},
                ],
            }
            catalogue_path.write_text(json.dumps(initial), encoding="utf-8")
            profiles = [
                {"uuid": f"profile-{suffix}", "entity_uuid": f"entity-{suffix}"}
                for suffix in ("a", "b")
            ]

            with (
                patch.object(generator, "CATALOGUE", catalogue_path),
                ThreadPoolExecutor(max_workers=2) as pool,
            ):
                futures = [
                    pool.submit(
                        generator.flush_profile,
                        profile,
                        {f"source-{suffix}": {"uuid": f"source-{suffix}"}},
                        {f"entity-{suffix}": [f"source-{suffix}"]},
                    )
                    for suffix, profile in zip(("a", "b"), profiles, strict=True)
                ]
                for future in futures:
                    future.result()

            saved = json.loads(catalogue_path.read_text(encoding="utf-8"))
            self.assertEqual(
                {row["uuid"] for row in saved["profiles"]},
                {"profile-a", "profile-b"},
            )
            self.assertEqual(
                {row["uuid"] for row in saved["sources"]},
                {"source-a", "source-b"},
            )
            self.assertEqual(
                {row["uuid"]: row["source_ids"] for row in saved["entities"]},
                {"entity-a": ["source-a"], "entity-b": ["source-b"]},
            )


if __name__ == "__main__":
    unittest.main()
