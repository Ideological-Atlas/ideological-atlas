"""Panel operations that keep, undo or expose data: partial edits, history and accounts."""

import unittest
from urllib.parse import urlencode

from tests.support import (
    AXIS_UUID,
    COMPLEXITY_UUID,
    CONDITIONER_UUID,
    IDEOLOGY_UUID,
    SECTION_UUID,
    BaseTestCase,
    seed_content,
)
from tests.test_catalogue import entity
from tests.test_connected_discovery import profile


class ManagementTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        self.admin, token = self.create_verified_user(is_superuser=True)
        self.headers = self.auth_headers(token)

    def call(self, method: str, path: str, expected: int = 200, json: object = None):
        response = self.api().request(method, f"/api/admin/{path}", headers=self.headers, json=json)
        self.assertEqual(response.status_code, expected, response.text)
        return response.json() if response.content else None

    def item(self, pk: str) -> dict:
        from app.db.client import table

        return table().get(pk=pk, sk="META") or {}

    def latest(self) -> dict:
        return self.call("GET", "audit/")["results"][0]


class PartialUpdateTestCase(ManagementTestCase):
    def test_patch_keeps_whatever_it_does_not_mention(self) -> None:
        for path, pk, change in (
            (f"complexities/{COMPLEXITY_UUID}/", f"COMPLEXITY#{COMPLEXITY_UUID}", "name_en"),
            (f"sections/{SECTION_UUID}/", f"SECTION#{SECTION_UUID}", "name_en"),
            (f"axes/{AXIS_UUID}/", f"AXIS#{AXIS_UUID}", "left_label_en"),
            (f"conditioners/{CONDITIONER_UUID}/", f"CONDITIONER#{CONDITIONER_UUID}", "name_en"),
            (f"ideologies/{IDEOLOGY_UUID}/", f"IDEOLOGY#{IDEOLOGY_UUID}", "color"),
        ):
            with self.subTest(path=path):
                before = self.item(pk)
                self.call("PATCH", path, json={change: "Changed"})
                after = self.item(pk)
                self.assertEqual(after[change], "Changed")
                different = {
                    key
                    for key in before.keys() | after.keys()
                    if (before.get(key) or None) != (after.get(key) or None)
                }
                # Optional texts may be filled with their default, never lost.
                lost = {key for key in different if before.get(key) and key != change}
                self.assertLessEqual(lost, {"modified", "gsi1sk"})

    def test_patch_of_something_missing_is_not_found_and_put_needs_every_field(self) -> None:
        self.call("PATCH", f"tags/{'9' * 32}/", 404, {"name_es": "X"})
        self.call("PUT", f"complexities/{COMPLEXITY_UUID}/", 400, {"name_es": "X"})

    def test_rows_bring_the_values_that_the_form_edits(self) -> None:
        section = self.call("GET", "sections/")["results"][0]
        self.assertEqual(section["abstraction_complexity_uuid"], COMPLEXITY_UUID)
        self.assertIn("name_es", section)
        self.assertIn("name", section)
        level = self.call("GET", "complexities/")["results"][0]
        self.assertIs(level["visible"], True)
        axis = self.call("PATCH", f"axes/{AXIS_UUID}/", json={"left_label_en": "Left"})
        self.assertEqual(axis["left_label_en"], "Left")
        self.assertEqual(axis["section_uuid"], SECTION_UUID)
        ideology = self.call("GET", f"ideologies/{IDEOLOGY_UUID}/")
        self.assertIn("description_supporter_es", ideology)
        self.assertIn("tag_uuids", ideology)
        self.assertNotIn("description_supporter_es", self.call("GET", "ideologies/")["results"][0])

    def test_accepted_values_keep_their_translation(self) -> None:
        from app.db.client import table

        table().update(
            pk=f"CONDITIONER#{CONDITIONER_UUID}",
            sk="META",
            values={
                "type": "categorical",
                "accepted_values_es": ["Sí", "No"],
                "accepted_values_en": ["Yes", "No"],
            },
        )
        for sent in (["Sí", "No", "Quizá"], ["Yes", "No", "Quizá"]):
            self.call("PATCH", f"conditioners/{CONDITIONER_UUID}/", json={"accepted_values": sent})
            stored = self.item(f"CONDITIONER#{CONDITIONER_UUID}")
            self.assertEqual(stored["accepted_values_es"], ["Sí", "No", "Quizá"])
            self.assertEqual(stored["accepted_values_en"], ["Yes", "No", "Quizá"])

    def test_a_context_question_lists_the_conditions_that_reveal_it(self) -> None:
        nested = self.call(
            "POST",
            "conditioners/",
            201,
            {"name_es": "Región", "type": "categorical", "accepted_values": ["Una", "Otra"]},
        )["uuid"]
        # The path names the condition; the body, the question that it reveals.
        self.call(
            "POST",
            f"conditioners/{CONDITIONER_UUID}/rules/",
            201,
            {"conditioner_uuid": nested, "name": "Regla", "condition_values": ["true"]},
        )
        rows = {row["uuid"]: row for row in self.call("GET", "conditioners/")["results"]}
        self.assertEqual(
            [rule["conditioner"]["uuid"] for rule in rows[nested]["condition_rules"]],
            [CONDITIONER_UUID],
        )
        self.assertEqual(rows[CONDITIONER_UUID]["condition_rules"], [])


class HistoryTestCase(ManagementTestCase):
    def test_update_creation_and_deletion_can_be_undone(self) -> None:
        pk = f"COMPLEXITY#{COMPLEXITY_UUID}"
        before = self.item(pk)
        self.call("PATCH", f"complexities/{COMPLEXITY_UUID}/", json={"name_es": "Otro"})
        entry = self.latest()
        self.assertTrue(entry["revertible"])
        undo = self.call("POST", f"audit/{entry['id']}/revert/")
        self.assertEqual(undo["action"], "revert")
        self.assertEqual(self.item(pk), before)
        # Undoing the undo.
        self.call("POST", f"audit/{undo['id']}/revert/")
        self.assertEqual(self.item(pk)["name_es"], "Otro")

        tag = self.call("POST", "tags/", 201, {"name_es": "Etiqueta"})["uuid"]
        self.call("POST", f"audit/{self.latest()['id']}/revert/")
        self.assertEqual(self.item(f"TAG#{tag}"), {})

    def test_deleted_ideology_comes_back_with_its_positions(self) -> None:
        from app.db.client import table

        before = table().query_all(pk=f"IDEOLOGY#{IDEOLOGY_UUID}")
        self.assertGreater(len(before), 1)
        self.call("DELETE", f"ideologies/{IDEOLOGY_UUID}/", 204)
        self.assertEqual(table().query_all(pk=f"IDEOLOGY#{IDEOLOGY_UUID}"), [])
        self.call("POST", f"audit/{self.latest()['id']}/revert/")
        after = table().query_all(pk=f"IDEOLOGY#{IDEOLOGY_UUID}")
        self.assertEqual({row["sk"] for row in before}, {row["sk"] for row in after})
        meta = self.item(f"IDEOLOGY#{IDEOLOGY_UUID}")
        definitions = [row for row in after if row["sk"].startswith("AXISDEF#")]
        self.assertEqual(meta["axis_definition_count"], len(definitions))

    def test_an_older_change_is_not_undone_over_a_newer_one(self) -> None:
        path = f"complexities/{COMPLEXITY_UUID}/"
        self.call("PATCH", path, json={"name_es": "Primero"})
        first = self.latest()["id"]
        self.call("PATCH", path, json={"name_es": "Segundo"})
        self.call("POST", f"audit/{first}/revert/", 409)
        self.assertEqual(self.item(f"COMPLEXITY#{COMPLEXITY_UUID}")["name_es"], "Segundo")

    def test_unknown_entries_and_entries_without_state(self) -> None:
        self.call("POST", "audit/bm90aGluZw/revert/", 404)
        self.call("POST", "audit/€/revert/", 404)
        from app.repositories import content

        content.track_changes()
        content.record_audit("admin", "upload", "media", "x")
        entry = self.latest()
        self.assertFalse(entry["revertible"])
        self.call("POST", f"audit/{entry['id']}/revert/", 400)


class EditorialTestCase(ManagementTestCase):
    def setUp(self) -> None:
        super().setUp()
        from app.db.client import table
        from app.db.keys import content_gsi
        from app.repositories.content import bump_version

        self.owner, self.stage = "1" * 32, "2" * 32
        stage = profile(self.owner, self.stage, {AXIS_UUID: 80})
        owner = entity(self.owner, "Uno", "One", profile_uuids=[self.stage])
        owner["published_profile_uuids"] = [self.stage]
        source = {"uuid": "source", "title": "Fuente", "url": "https://example.org"}
        source.update(publisher="Prueba", accessed="2026-09-14")
        for kind, record in (("ENTITY", owner), ("PROFILE", stage), ("SOURCE", source)):
            key = {"pk": f"{kind}#{record['uuid']}", "sk": "META"}
            table().put({**key, **content_gsi(kind, record["uuid"]), **record})
        bump_version()

    def test_renaming_keeps_the_stages_and_the_old_address(self) -> None:
        self.call("PATCH", f"connected/entities/{self.owner}/", json={"name_es": "Dos"})
        stored = self.item(f"ENTITY#{self.owner}")
        self.assertEqual(stored["published_profile_uuids"], [self.stage])
        self.assertEqual(stored["former_slugs"], ["uno"])
        found = self.api().get("/api/entities/uno/", headers={"accept-language": "es"})
        self.assertEqual(found.json()["entity"]["slug"], "dos")

    def test_profile_list_is_light_and_an_edit_without_positions_keeps_them(self) -> None:
        row = self.call("GET", "connected/profiles/")["results"][0]
        self.assertNotIn("positions", row)
        self.assertEqual((row["uuid"], row["status"]), (self.stage, "published"))
        detail = self.call("GET", f"connected/profiles/{self.stage}/")
        self.assertEqual(len(detail["positions"]), 1)
        self.call("PATCH", f"connected/profiles/{self.stage}/", json={"status": "draft"})
        self.assertEqual(len(self.item(f"PROFILE#{self.stage}")["positions"]), 1)
        # The entity no longer offers a stage that is not published.
        self.assertEqual(self.item(f"ENTITY#{self.owner}")["published_profile_uuids"], [])
        rows = self.call("GET", "connected/profiles/")["results"]
        self.assertEqual([(row["uuid"], row["status"]) for row in rows], [(self.stage, "draft")])
        self.call("POST", f"audit/{self.latest()['id']}/revert/")
        self.assertEqual(self.item(f"ENTITY#{self.owner}")["published_profile_uuids"], [self.stage])
        self.assertEqual(self.item(f"PROFILE#{self.stage}")["status"], "published")

    def test_export_command_only_changes_what_was_edited(self) -> None:
        import json
        import tempfile
        from pathlib import Path

        from app.cli.catalogue import export

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalogue.json"
            self.assertEqual(export(["--output", str(path)]), 0)
            catalogue = json.loads(path.read_text("utf-8"))
            catalogue["entities"][0].pop("former_slugs")
            catalogue["entities"][0] = dict(reversed(catalogue["entities"][0].items()))
            text = json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n"
            path.write_text(text, "utf-8")
            self.assertEqual(export(["--output", str(path)]), 0)
            self.assertEqual(path.read_text("utf-8"), text)

    def test_download_that_does_not_fit_points_to_the_command(self) -> None:
        from unittest.mock import patch

        self.assertEqual(len(self.call("GET", "connected/export/")["profiles"]), 1)
        with patch("app.api.routers.connected.MAX_EXPORT_BYTES", 10):
            self.assertIn("make", self.call("GET", "connected/export/", 400)["message"])

    def test_editing_something_missing(self) -> None:
        self.call("PATCH", f"connected/entities/{'9' * 32}/", 404, {"name_es": "X"})
        self.call("GET", f"connected/entities/{'9' * 32}/", 404)
        self.call("GET", "connected/nothing/", 404)


class AccountsTestCase(ManagementTestCase):
    def test_list_search_and_statistics(self) -> None:
        self.register_user("ana@example.com")
        self.api().post("/api/events/", json={"name": "home_view"})

        listed = self.call("GET", "users/?limit=1")
        self.assertEqual(len(listed["results"]), 1)
        cursor = urlencode({"cursor": listed["next_cursor"]})
        rest = self.call("GET", f"users/?limit=1&{cursor}")
        self.assertNotEqual(listed["results"][0]["uuid"], rest["results"][0]["uuid"])
        found = self.call("GET", "users/?q=ANA")["results"]
        self.assertEqual([row["email"] for row in found], ["ana@example.com"])
        self.assertEqual(
            set(found[0]),
            {"uuid", "email", "username", "is_verified", "is_staff", "is_active", "date_joined"},
        )

        stats = self.call("GET", "stats/?days=7")
        self.assertEqual(stats["users"], {"total": 2, "verified": 1, "unverified": 1})
        self.assertEqual(stats["events"]["home_view"][0]["count"], 1)
        self.assertEqual(sum(row["count"] for row in stats["signups"]), 2)
        self.assertEqual(stats["complexities"], 1)

    def test_deactivated_account_loses_access_and_deleted_account_disappears(self) -> None:
        other, token = self.create_verified_user(email="otro@example.com")
        self.call("PATCH", f"users/{other['uuid']}/", json={"is_active": False})
        denied = self.api().get("/api/me/", headers=self.auth_headers(token))
        self.assertIn(denied.status_code, {401, 403})
        self.call("DELETE", f"users/{other['uuid']}/", 204)
        self.call("DELETE", f"users/{other['uuid']}/", 404)

    def test_administrators_are_protected(self) -> None:
        self.call("DELETE", f"users/{self.admin['uuid']}/", 403)
        self.call("PATCH", f"users/{self.admin['uuid']}/", 403, {"is_active": False})

    def test_everything_needs_an_administrator(self) -> None:
        _, token = self.create_verified_user(email="otro@example.com")
        for path in ("users/", "stats/", "audit/", "connected/profiles/"):
            response = self.api().get(f"/api/admin/{path}", headers=self.auth_headers(token))
            self.assertEqual(response.status_code, 403, path)

    def test_old_accounts_join_the_listing(self) -> None:
        from app.cli.catalogue import index_users
        from app.db.client import table

        user = self.item(f"USER#{self.admin['uuid']}")
        table().put({key: value for key, value in user.items() if not key.startswith("gsi1")})
        self.assertEqual(self.call("GET", "users/")["results"], [])
        index_users()
        self.assertEqual(len(self.call("GET", "users/")["results"]), 1)


if __name__ == "__main__":
    unittest.main()
