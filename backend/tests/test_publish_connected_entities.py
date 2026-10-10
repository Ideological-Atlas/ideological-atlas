import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import boto3
from botocore.exceptions import ClientError

from tests.support import BaseTestCase, table

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/publish_connected_entities.py"
spec = importlib.util.spec_from_file_location("publish_connected_entities", SCRIPT)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
content_version_key = publisher.content_version_key


class SelectivePublisherTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.assets = self.root / "connected-media"
        self.assets.mkdir()
        self.session = boto3.Session(region_name="eu-west-3")
        self.s3 = self.session.client("s3")
        self.s3.create_bucket(
            Bucket="release-media",
            CreateBucketConfiguration={"LocationConstraint": "eu-west-3"},
        )
        self.entities = []
        self.profiles = []
        self.manifest = []
        for uuid, kind in (("party", "organizacion"), ("founder", "figura")):
            media = {
                "path": f"Connected/{uuid}.svg",
                "role": "symbol" if uuid == "party" else "portrait",
                "alt_es": uuid,
                "alt_en": uuid,
                "source_url": "https://example.org/mark",
                "author": "Author",
                "license": "Attribution",
            }
            raw = f"<svg>{uuid}</svg>".encode()
            (self.assets / f"{uuid}.svg").write_bytes(raw)
            self.entities.append(
                {
                    "uuid": uuid,
                    "entity_type": kind,
                    "name_es": uuid,
                    "name_en": uuid,
                    "description_es": "Identidad",
                    "description_en": "Identity",
                    "status": "published",
                    "source_ids": ["source"],
                    "media": media,
                }
            )
            self.profiles.append(
                {
                    "uuid": f"{uuid}-profile",
                    "entity_uuid": uuid,
                    "name_es": "Etapa",
                    "name_en": "Stage",
                    "editorial_version": "1",
                    "status": "published",
                    "source_ids": ["source"],
                    "interpretation_es": "Evidencia directa",
                    "interpretation_en": "Direct evidence",
                    "positions": [
                        {
                            "axis_uuid": "axis",
                            "status": "no_evidence",
                            "value": None,
                            "justification_es": "Sin declaración directa",
                            "justification_en": "No direct statement",
                            "source_ids": [],
                        }
                    ],
                }
            )
            self.manifest.append(
                {
                    "entity_uuid": uuid,
                    "media": media,
                    "review_status": "reviewed",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
        self.catalogue = {
            "entities": self.entities,
            "profiles": self.profiles,
            "sources": [
                {
                    "uuid": "source",
                    "title": "Source",
                    "url": "https://example.org/statement",
                    "publisher": "Author",
                    "accessed": "2026-10-09",
                }
            ],
            "relations": [
                {
                    "uuid": "founding",
                    "source_uuid": "party",
                    "target_uuid": "founder",
                    "relation_type": "led_by",
                    "source_ids": ["source"],
                    "status": "published",
                }
            ],
        }
        self.write("13_connected_catalogue.json", self.catalogue)
        self.write(
            "03_axes.json",
            [{"model": "ideology.ideologyaxis", "pk": 1, "fields": {"uuid": "axis"}}],
        )
        self.write("media-manifest.json", self.manifest)
        self.backup = self.root / "backup.json"
        self.unrelated = {"pk": "USER#private", "sk": "ANSWER#axis", "value": 32}
        table().put(self.unrelated)

    def write(self, name, data):
        (self.root / name).write_text(json.dumps(data))

    def selection(self):
        return publisher.build_selection(self.root, {"party", "founder"})

    def publish(self, *, apply=True, selection=None, backup=None):
        return publisher.publish(
            selection or self.selection(),
            self.session,
            table_name="ideological_atlas_test",
            bucket="release-media",
            backup=backup or self.backup,
            apply=apply,
        )

    def test_dry_run_never_writes_records_media_or_backup(self):
        result = self.publish(apply=False)
        self.assertFalse(result["applied"])
        self.assertEqual(table().table.scan()["Items"], [self.unrelated])
        self.assertNotIn("Contents", self.s3.list_objects_v2(Bucket="release-media"))
        self.assertFalse(self.backup.exists())

    def test_drafts_block_apply_before_contacting_aws(self):
        self.entities[0]["status"] = "draft"
        self.write("13_connected_catalogue.json", self.catalogue)
        session = Mock()
        with self.assertRaisesRegex(ValueError, "Publication blocked"):
            publisher.publish(
                self.selection(),
                session,
                table_name="unused",
                bucket="unused",
                backup=self.backup,
                apply=True,
            )
        session.assert_not_called()
        session.resource.assert_not_called()
        self.assertFalse(self.backup.exists())

    def test_draft_entities_and_profiles_are_hidden_by_public_api(self):
        for entity in self.entities:
            entity["status"] = "draft"
        for profile in self.profiles:
            profile["status"] = "draft"
        self.write("13_connected_catalogue.json", self.catalogue)
        table().batch_put(self.selection()["items"])
        for locale in ("es", "en"):
            client = self.api()
            headers = {"Accept-Language": locale}
            response = client.get("/api/entities/", headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["results"], [])
            self.assertEqual(response.json()["count"], 0)
            self.assertEqual(
                client.get("/api/entities/facets/").json(),
                {
                    "traditions": [],
                    "topics": [],
                    "places": [],
                },
            )
            self.assertNotIn(
                "party", client.get("/api/entities/facet-labels/", headers=headers).json()
            )
            self.assertEqual(client.get("/api/entities/party/", headers=headers).status_code, 404)
            self.assertEqual(
                client.get("/api/profiles/party-profile/", headers=headers).status_code, 404
            )

    def test_publication_sets_pointers_is_idempotent_and_preserves_user_answers(self):
        first = self.publish()
        self.assertTrue(first["applied"])
        self.assertEqual(
            table().get("ENTITY#party", "META")["published_profile_uuids"], ["party-profile"]
        )
        self.assertIsNone(table().get("PROFILE#party-profile", "META")["positions"][0]["value"])
        self.assertEqual(table().get("USER#private", "ANSWER#axis"), self.unrelated)
        version = table().get(**content_version_key())
        second = self.publish(backup=self.root / "repeat.json")
        self.assertEqual(second["changed_records"], 0)
        self.assertEqual(second["new_media"], [])
        self.assertEqual(table().get(**content_version_key()), version)
        for locale in ("es", "en"):
            response = self.api().get("/api/entities/party/", headers={"Accept-Language": locale})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(response.json()["profiles"]), 1)
            self.assertEqual(len(response.json()["relations"]), 1)
            self.assertEqual(self.api().get("/api/profiles/party-profile/").status_code, 200)

    def test_conflicting_live_media_blocks_all_database_writes(self):
        self.s3.put_object(Bucket="release-media", Key="Connected/party.svg", Body=b"different")
        with self.assertRaisesRegex(ValueError, "Live media differs"):
            self.publish()
        self.assertIsNone(table().get("ENTITY#party", "META"))
        self.assertFalse(self.backup.exists())

    def test_changed_shared_source_is_not_overwritten(self):
        table().put({"pk": "SOURCE#source", "sk": "META", "title": "Another release"})
        with self.assertRaisesRegex(ValueError, "Existing shared source differs"):
            self.publish()
        self.assertIsNone(table().get("ENTITY#party", "META"))

    def test_missing_live_profiles_are_not_removed(self):
        table().put({"pk": "ENTITY#party", "sk": "META", "profile_uuids": ["newer-stage"]})
        with self.assertRaisesRegex(ValueError, "profiles absent"):
            self.publish()

    def test_conditional_conflict_cannot_partially_publish(self):
        original = publisher.read_changes

        def race(selection, live_table):
            changes = original(selection, live_table)
            live_table.put_item(Item={"pk": "ENTITY#party", "sk": "META", "concurrent": True})
            return changes

        with (
            patch.object(publisher, "read_changes", side_effect=race),
            self.assertRaises(ClientError),
        ):
            self.publish()
        self.assertIsNone(table().get("ENTITY#founder", "META"))
        self.assertIsNone(table().get(**content_version_key()))

    def test_selective_rollback_preserves_private_data_and_shared_assets(self):
        self.publish()
        version = table().get(**content_version_key())
        preview = publisher.restore(
            self.backup, self.session, table_name="ideological_atlas_test", apply=False
        )
        self.assertGreater(preview["changed_records"], 0)
        self.assertIsNotNone(table().get("ENTITY#party", "META"))
        publisher.restore(
            self.backup, self.session, table_name="ideological_atlas_test", apply=True
        )
        self.assertIsNone(table().get("ENTITY#party", "META"))
        self.assertEqual(table().get("USER#private", "ANSWER#axis"), self.unrelated)
        self.assertIsNotNone(table().get("SOURCE#source", "META"))
        self.assertNotEqual(table().get(**content_version_key()), version)
        self.assertEqual(len(self.s3.list_objects_v2(Bucket="release-media")["Contents"]), 2)
        self.assertEqual(
            publisher.restore(
                self.backup, self.session, table_name="ideological_atlas_test", apply=True
            )["changed_records"],
            0,
        )

    def test_rollback_refuses_to_erase_later_edits(self):
        self.publish()
        table().update("ENTITY#party", "META", {"description_es": "Later edit"})
        with self.assertRaisesRegex(ValueError, "changed since publication"):
            publisher.restore(
                self.backup, self.session, table_name="ideological_atlas_test", apply=True
            )

    def test_missing_asset_and_unknown_axis_fail_before_writing(self):
        (self.assets / "party.svg").unlink()
        with self.assertRaisesRegex(ValueError, "Missing asset"):
            self.selection()
        self.profiles[0]["positions"][0]["axis_uuid"] = "unknown"
        self.write("13_connected_catalogue.json", self.catalogue)
        with self.assertRaisesRegex(ValueError, "Unknown axis"):
            self.selection()

    def test_detailed_justifications_keep_their_own_provenance(self):
        self.write(
            "14_position_justifications.json",
            {
                "model": "older-generator",
                "generated_at": "old",
                "sources": [],
                "profiles": [
                    {
                        "profile_uuid": "party-profile",
                        "entity_uuid": "party",
                        "model": "editorial-direct-evidence",
                        "generated_at": "2026-10-09",
                        "sections": [
                            {
                                "section_uuid": "section",
                                "axes": {
                                    "axis": {
                                        "es": "Sin evidencia",
                                        "en": "No evidence",
                                        "source_ids": [],
                                        "status": "ok",
                                    }
                                },
                            }
                        ],
                    }
                ],
            },
        )
        self.publish()
        row = table().get("JUSTIFICATION#party-profile", "SECTION#section")
        self.assertEqual(row["model"], "editorial-direct-evidence")
        self.assertEqual(row["generated_at"], "2026-10-09")
        self.assertEqual(row["axes"]["axis"]["source_ids"], [])
        from app.cli.import_content import Importer

        importer = Importer(self.root, self.assets, None, True)
        importer._import_justifications()
        self.assertEqual(importer.items[0]["model"], "editorial-direct-evidence")
        self.assertEqual(importer.items[0]["generated_at"], "2026-10-09")

        # Axis evidence status and detailed text quality are different contracts.
        details = json.loads((self.root / "14_position_justifications.json").read_text())
        details["profiles"][0]["sections"][0]["axes"]["axis"]["status"] = "no_evidence"
        self.write("14_position_justifications.json", details)
        with self.assertRaisesRegex(ValueError, "literal_error"):
            self.selection()

    def test_atomic_limit_is_checked_before_uploads(self):
        selection = self.selection()
        selection["items"].extend({"pk": f"SOURCE#extra{n}", "sk": "META"} for n in range(100))
        with self.assertRaisesRegex(ValueError, "atomic DynamoDB"):
            self.publish(selection=selection)
        self.assertFalse(self.backup.exists())
        self.assertNotIn("Contents", self.s3.list_objects_v2(Bucket="release-media"))
