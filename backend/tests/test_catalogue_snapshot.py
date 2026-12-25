"""Precomputed catalogue: where it lives, when it is trusted and what replaces it."""

import unittest
from unittest.mock import patch

import boto3

from tests.support import AXIS_UUID, COMPLEXITY_UUID, BaseTestCase, seed_content
from tests.test_catalogue import entity
from tests.test_connected_discovery import profile

BUCKET = "private-catalogue"


class SnapshotTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        from app.core.config import settings
        from app.db.client import table
        from app.db.keys import content_gsi
        from app.repositories.content import bump_version
        from app.services import catalogue_snapshot, content_cache, profile_index

        self.cache, self.index = content_cache, profile_index
        catalogue_snapshot._client.cache_clear()
        self.addCleanup(catalogue_snapshot._client.cache_clear)
        self.s3 = boto3.client("s3", region_name="eu-west-3")
        self.s3.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "eu-west-3"}
        )
        configured = patch.object(settings, "catalogue_bucket", BUCKET)
        configured.start()
        self.addCleanup(configured.stop)
        # Edits count as old at once, except in the test about recent ones.
        self.settle = patch.object(content_cache, "SETTLE_SECONDS", -5)
        self.settle.start()
        self.addCleanup(self.settle.stop)

        seed_content()
        self.stage = profile("ent", "stage", {AXIS_UUID: 80}, context_answers={"x": "sí"})
        owner = entity("ent", "Uno", profile_uuids=["stage"], published_profile_uuids=["stage"])
        for kind, record in (("ENTITY", owner), ("PROFILE", self.stage)):
            key = {"pk": f"{kind}#{record['uuid']}", "sk": "META"}
            table().put({**key, **content_gsi(kind, record["uuid"]), **record})
        bump_version()
        self.forget()

    def forget(self) -> None:
        """What a new instance knows: nothing."""
        self.cache.invalidate_content()
        self.index.clear_profile_index()

    def without_partitions(self):
        from app.db.client import DynamoTable

        return patch.object(DynamoTable, "query", side_effect=AssertionError("partition read"))

    def test_a_new_instance_starts_from_the_snapshot(self) -> None:
        first = self.cache.get_content()
        index = self.index.profile_index(first)
        self.forget()
        with self.without_partitions():
            second = self.cache.get_content()
            again = self.index.profile_index(second)
            self.assertTrue(second.ideologies)
        for collection in self.cache.COLLECTIONS:
            self.assertEqual(
                len(getattr(first, collection)), len(getattr(second, collection)), collection
            )
        self.assertEqual(index, again)
        self.assertEqual(again["stage"].positions, {AXIS_UUID: (80, 0, 0)})
        self.assertEqual(again["stage"].context, {"x": "sí"})

    def test_broken_or_outdated_snapshots_fall_back_to_the_table(self) -> None:
        from app.repositories import content as repository

        self.cache.get_content()
        repository.put_complexity({"name_es": "Otro", "complexity": 1}, COMPLEXITY_UUID)
        self.forget()
        content = self.cache.get_content()
        self.assertEqual(content.complexities[COMPLEXITY_UUID]["name_es"], "Otro")

        self.s3.put_object(
            Bucket=BUCKET,
            Key="catalogue/content.json.gz",
            Body=b"not gzip",
            Metadata={"version": content.version, "format": "1"},
        )
        self.forget()
        self.assertIn(COMPLEXITY_UUID, self.cache.get_content().complexities)

    def test_missing_bucket_is_not_fatal(self) -> None:
        for listed in self.s3.list_objects_v2(Bucket=BUCKET).get("Contents", []):
            self.s3.delete_object(Bucket=BUCKET, Key=listed["Key"])
        self.s3.delete_bucket(Bucket=BUCKET)
        with self.assertLogs("ideological_atlas", level="WARNING"):
            self.assertIn(COMPLEXITY_UUID, self.cache.get_content().complexities)

    def test_what_is_read_right_after_an_edit_is_not_stored(self) -> None:
        with patch.object(self.cache, "SETTLE_SECONDS", 3600):
            self.assertFalse(self.cache.get_content().settled)
            self.assertNotIn("Contents", self.s3.list_objects_v2(Bucket=BUCKET))
        reloaded = self.cache.get_content(force_reload=True)
        self.assertTrue(reloaded.settled)
        self.assertEqual(self.s3.list_objects_v2(Bucket=BUCKET)["KeyCount"], 1)

    def test_editing_a_question_keeps_the_index_and_editing_a_profile_updates_it(self) -> None:
        from app.repositories import content as repository

        self.index.profile_index(self.cache.get_content())
        repository.put_complexity({"name_es": "Otro", "complexity": 1}, COMPLEXITY_UUID)
        self.forget()
        content = self.cache.get_content()
        with self.without_partitions():
            self.assertIn("stage", self.index.profile_index(content))

        _, token = self.create_verified_user(is_superuser=True)
        with patch("app.api.routers.connected.check_editorial_references"):
            response = self.api().patch(
                "/api/admin/connected/profiles/stage/",
                headers=self.auth_headers(token),
                json={"name_es": "Otra etapa"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.forget()
        content = self.cache.get_content()
        with self.without_partitions():
            stage = self.index.profile_index(content)["stage"]
        self.assertEqual(stage.data["name_es"], "Otra etapa")
        self.assertEqual(stage.positions, {AXIS_UUID: (80, 0, 0)})

    def publish_new_value(self, value: int) -> None:
        """What a publication does: write the profile and announce another version."""
        from app.db.client import table
        from app.db.keys import content_gsi
        from app.repositories.content import bump_version

        stage = profile("ent", "stage", {AXIS_UUID: value})
        key = {"pk": "PROFILE#stage", "sk": "META"}
        table().put({**key, **content_gsi("PROFILE", "stage"), **stage})
        bump_version()

    def test_visitors_keep_the_previous_index_while_the_new_one_is_prepared(self) -> None:
        from app.worker.handler import handler

        def value() -> int:
            index = self.index.profile_index(self.cache.get_content(force_reload=True))
            return index["stage"].positions[AXIS_UUID][0]

        self.assertEqual(value(), 80)
        self.publish_new_value(-20)
        unread = patch.object(
            self.index, "build_index", side_effect=AssertionError("whole partition read")
        )
        with unread:
            self.assertEqual(value(), 80)
            # A new instance has nothing in memory and starts from the stored one.
            self.forget()
            self.assertEqual(value(), 80)
            with patch.object(self.index.catalogue_snapshot, "read_stored") as download:
                self.assertEqual(value(), 80)
                download.assert_not_called()

        # The panel always gets the version it asks for.
        panel = self.index.all_profiles(self.cache.get_content())
        self.assertEqual(panel["stage"].positions[AXIS_UUID][0], -20)

        self.publish_new_value(35)
        self.forget()
        self.assertEqual(handler({"action": "build_catalogue"}), {"status": 0})
        self.forget()
        with unread:
            self.assertEqual(value(), 35)

    def test_an_index_that_nobody_prepares_is_built_in_the_end(self) -> None:
        self.index.profile_index(self.cache.get_content())
        self.publish_new_value(-20)
        with patch.object(self.index, "REBUILD_GRACE_SECONDS", -10):
            index = self.index.profile_index(self.cache.get_content(force_reload=True))
        self.assertEqual(index["stage"].positions[AXIS_UUID][0], -20)

    def test_profiles_follow_the_version_of_other_instances(self) -> None:
        from app.db.client import table
        from app.db.keys import content_version_key

        self.assertEqual(self.cache.get_profile("stage")["name_es"], "stage")
        self.assertIsNone(self.cache.get_profile("later"))
        # Another instance edits the profile and publishes a new one.
        for uuid in ("stage", "later"):
            table().put({**self.stage, "name_es": "Editado", "pk": f"PROFILE#{uuid}", "sk": "META"})
        table().put({**content_version_key(), "version": "20260101000000bbbbbb"})
        self.assertEqual(self.cache.get_profile("later")["name_es"], "Editado")
        self.cache.get_content(force_reload=True)
        self.assertEqual(self.cache.get_profile("stage")["name_es"], "Editado")

    def test_recent_profiles_are_bounded(self) -> None:
        with patch.object(self.cache, "MAX_RECENT_PROFILES", 2):
            content = self.cache.get_content()
            from app.db.client import table

            for number in range(4):
                table().put({**self.stage, "pk": f"PROFILE#p{number}", "sk": "META"})
                self.cache.get_profile(f"p{number}")
            self.assertEqual(list(content.recent_profiles), ["p2", "p3"])

    def test_build_command_leaves_both_objects_ready(self) -> None:
        from app.worker.handler import handler

        self.assertEqual(handler({"action": "build_catalogue"}), {"status": 0})
        self.assertEqual(self.s3.list_objects_v2(Bucket=BUCKET)["KeyCount"], 2)


if __name__ == "__main__":
    unittest.main()
