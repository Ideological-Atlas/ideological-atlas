import unittest
from unittest.mock import patch

from tests.support import (
    AXIS_TWO_UUID,
    AXIS_UUID,
    COMPLEXITY_UUID,
    CONDITIONER_UUID,
    IDEOLOGY_UUID,
    SECTION_UUID,
    BaseTestCase,
    seed_content,
)


class AxisAnswerTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def test_unverified_users_can_save_answers(self) -> None:
        _, token = self.create_verified_user(email="unverified@example.com")
        from app.repositories import users as users_repo

        user = users_repo.get_by_email("unverified@example.com")
        users_repo.update_user(user["uuid"], {"is_verified": False})

        response = self.api().post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=self.auth_headers(token),
            json={"value": 50},
        )

        self.assertEqual(response.status_code, 201)

    def test_upsert_and_list_and_delete_axis_answer(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        created = client.post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=headers,
            json={"value": 42, "margin_left": 5, "margin_right": 7},
        )
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        self.assertEqual(body["axis_uuid"], AXIS_UUID)
        self.assertEqual(body["value"], 42)
        self.assertEqual(body["margin_left"], 5)
        self.assertFalse(body["is_indifferent"])

        listed = client.get(f"/api/answers/axis/{SECTION_UUID}/list/", headers=headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 1)
        self.assertEqual(listed.json()["results"][0]["uuid"], body["uuid"])

        deleted = client.delete(f"/api/answers/axis/{AXIS_UUID}/delete/", headers=headers)
        self.assertEqual(deleted.status_code, 204)

        missing = client.delete(f"/api/answers/axis/{AXIS_UUID}/delete/", headers=headers)
        self.assertEqual(missing.status_code, 404)

    def test_upsert_overwrites_existing_answer(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        first = client.post(f"/api/answers/axis/{AXIS_UUID}/", headers=headers, json={"value": 10})
        second = client.post(f"/api/answers/axis/{AXIS_UUID}/", headers=headers, json={"value": 90})

        self.assertEqual(first.json()["uuid"], second.json()["uuid"])
        self.assertEqual(second.json()["value"], 90)

    def test_indifferent_answer_clears_margins(self) -> None:
        _, token = self.create_verified_user()

        response = self.api().post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=self.auth_headers(token),
            json={"value": 50, "margin_left": 10, "margin_right": 10, "is_indifferent": True},
        )

        self.assertEqual(response.status_code, 201, response.text)
        self.assertTrue(response.json()["is_indifferent"])
        self.assertIsNone(response.json()["value"])
        self.assertIsNone(response.json()["margin_left"])

    def test_unknown_axis_returns_404(self) -> None:
        _, token = self.create_verified_user()

        response = self.api().post(
            f"/api/answers/axis/{'9' * 32}/",
            headers=self.auth_headers(token),
            json={"value": 50},
        )

        self.assertEqual(response.status_code, 404)

    def test_value_out_of_range_is_rejected(self) -> None:
        _, token = self.create_verified_user()

        response = self.api().post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=self.auth_headers(token),
            json={"value": 500},
        )

        self.assertEqual(response.status_code, 400)

    def test_conditioner_answer_flow(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        created = client.post(
            f"/api/answers/conditioner/{CONDITIONER_UUID}/",
            headers=headers,
            json={"answer": "catolica"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["conditioner_uuid"], CONDITIONER_UUID)
        self.assertEqual(created.json()["answer"], "catolica")

        listed = client.get(f"/api/answers/conditioner/{COMPLEXITY_UUID}/list/", headers=headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 1)

        deleted = client.delete(
            f"/api/answers/conditioner/{CONDITIONER_UUID}/delete/", headers=headers
        )
        self.assertEqual(deleted.status_code, 204)


class CompletedAnswerTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def test_generate_from_user_answers(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        client.post(f"/api/answers/axis/{AXIS_UUID}/", headers=headers, json={"value": 42})

        response = client.post("/api/answers/completed/generate/", headers=headers)
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertEqual(len(body["answers"]["axis"]), 1)
        self.assertEqual(body["answers"]["axis"][0]["value"], 42)
        self.assertIsNotNone(body["completed_by"])

    def test_generate_is_idempotent_by_hash(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        first = client.post("/api/answers/completed/generate/", headers=headers)
        second = client.post("/api/answers/completed/generate/", headers=headers)

        self.assertEqual(first.json()["uuid"], second.json()["uuid"])

    def test_latest_returns_404_without_snapshot(self) -> None:
        _, token = self.create_verified_user()
        response = self.api().get(
            "/api/answers/completed/latest/", headers=self.auth_headers(token)
        )

        self.assertEqual(response.status_code, 404)

    def test_latest_and_retrieve(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        created = client.post("/api/answers/completed/generate/", headers=headers).json()
        latest = client.get("/api/answers/completed/latest/", headers=headers)
        retrieved = client.get(f"/api/answers/completed/{created['uuid']}/")

        self.assertEqual(latest.status_code, 200)
        self.assertEqual(latest.json()["uuid"], created["uuid"])
        self.assertEqual(retrieved.status_code, 200)

    def test_anonymous_generate_requires_payload(self) -> None:
        response = self.api().post("/api/answers/completed/generate/", json={})
        self.assertEqual(response.status_code, 400)

    def test_anonymous_generate_with_payload(self) -> None:
        response = self.api().post(
            "/api/answers/completed/generate/",
            json={
                "axis": [{"uuid": AXIS_UUID, "value": 30, "margin_left": 0, "margin_right": 0}],
                "conditioners": [{"uuid": CONDITIONER_UUID, "value": "laica"}],
            },
        )

        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertEqual(len(body["answers"]["axis"]), 1)
        self.assertIsNone(body["completed_by"])

    def test_copy_answers_to_user_profile(self) -> None:
        _, source_token = self.create_verified_user(email="source@example.com")
        _, target_token = self.create_verified_user(email="target@example.com")
        client = self.api()

        client.post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=self.auth_headers(source_token),
            json={"value": 55},
        )
        snapshot = client.post(
            "/api/answers/completed/generate/", headers=self.auth_headers(source_token)
        ).json()

        copied = client.post(
            f"/api/answers/completed/{snapshot['uuid']}/copy/",
            headers=self.auth_headers(target_token),
        )
        self.assertEqual(copied.status_code, 201, copied.text)

        listed = client.get(
            f"/api/answers/axis/{SECTION_UUID}/list/",
            headers=self.auth_headers(target_token),
        )
        self.assertEqual(listed.json()["count"], 1)
        self.assertEqual(listed.json()["results"][0]["value"], 55)


class AffinityEndpointTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def test_ideology_affinity_for_authenticated_user(self) -> None:
        _, token = self.create_verified_user()
        client = self.api()

        client.post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=self.auth_headers(token),
            json={"value": 80},
        )

        response = client.get(
            f"/api/ideologies/{IDEOLOGY_UUID}/affinity/", headers=self.auth_headers(token)
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["target_ideology"]["uuid"], IDEOLOGY_UUID)
        self.assertEqual(body["total_affinity"], 100.0)
        self.assertEqual(body["complexities"][0]["complexity"]["uuid"], COMPLEXITY_UUID)

        section = body["complexities"][0]["sections"][0]
        self.assertEqual(section["section"]["uuid"], SECTION_UUID)
        self.assertEqual(section["axes"][0]["axis"]["uuid"], AXIS_UUID)
        self.assertEqual(section["axes"][0]["my_answer"]["value"], 80)
        self.assertEqual(section["axes"][0]["their_answer"]["value"], 80)

    def test_ideology_affinity_anonymous_requires_source(self) -> None:
        response = self.api().get(f"/api/ideologies/{IDEOLOGY_UUID}/affinity/")
        self.assertEqual(response.status_code, 400)

    def test_ideology_affinity_with_source_snapshot(self) -> None:
        snapshot = (
            self.api()
            .post(
                "/api/answers/completed/generate/",
                json={
                    "axis": [{"uuid": AXIS_UUID, "value": 80, "margin_left": 0, "margin_right": 0}],
                    "conditioners": [],
                },
            )
            .json()
        )

        response = self.api().get(
            f"/api/ideologies/{IDEOLOGY_UUID}/affinity/?source_answer_uuid={snapshot['uuid']}"
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total_affinity"], 100.0)

    def test_ideology_affinity_unknown_source_returns_404(self) -> None:
        response = self.api().get(
            f"/api/ideologies/{IDEOLOGY_UUID}/affinity/?source_answer_uuid={'7' * 32}"
        )
        self.assertEqual(response.status_code, 404)

    def test_completed_answer_affinity_between_two_snapshots(self) -> None:
        client = self.api()

        first = client.post(
            "/api/answers/completed/generate/",
            json={
                "axis": [{"uuid": AXIS_UUID, "value": 100, "margin_left": 0, "margin_right": 0}],
                "conditioners": [],
            },
        ).json()
        second = client.post(
            "/api/answers/completed/generate/",
            json={
                "axis": [{"uuid": AXIS_UUID, "value": 100, "margin_left": 0, "margin_right": 0}],
                "conditioners": [{"uuid": CONDITIONER_UUID, "value": "laica"}],
            },
        ).json()

        response = client.get(
            f"/api/answers/completed/{second['uuid']}/affinity/?source_answer_uuid={first['uuid']}"
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total_affinity"], 100.0)

    def test_completed_answer_affinity_requires_source_when_anonymous(self) -> None:
        snapshot = (
            self.api()
            .post(
                "/api/answers/completed/generate/",
                json={
                    "axis": [{"uuid": AXIS_UUID, "value": 10, "margin_left": 0, "margin_right": 0}],
                    "conditioners": [],
                },
            )
            .json()
        )

        response = self.api().get(f"/api/answers/completed/{snapshot['uuid']}/affinity/")
        self.assertEqual(response.status_code, 400)

    def test_comparing_inline_answers_matches_a_snapshot_and_stores_nothing(self) -> None:
        client = self.api()
        target = client.post(
            "/api/answers/completed/generate/",
            json={"axis": [{"uuid": AXIS_UUID, "value": 100}], "conditioners": []},
        ).json()
        mine = {
            "axis": [{"uuid": AXIS_UUID, "value": 60, "margin_left": 0, "margin_right": 10}],
            "conditioners": [{"uuid": CONDITIONER_UUID, "value": "laica"}],
        }
        paths = [
            f"/api/answers/completed/{target['uuid']}/affinity/",
            f"/api/ideologies/{IDEOLOGY_UUID}/affinity/",
        ]

        with patch("app.db.client.DynamoTable.put") as put:
            inline = [client.post(path, json=mine) for path in paths]
        put.assert_not_called()

        source = client.post("/api/answers/completed/generate/", json=mine).json()["uuid"]
        for path, response in zip(paths, inline, strict=True):
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIsNotNone(response.json()["total_affinity"])
            stored = client.get(f"{path}?source_answer_uuid={source}")
            self.assertEqual(response.json(), stored.json())

    def test_comparing_inline_answers_with_an_unknown_result_returns_404(self) -> None:
        response = self.api().post(
            f"/api/answers/completed/{'7' * 32}/affinity/", json={"axis": [], "conditioners": []}
        )
        self.assertEqual(response.status_code, 404)

    def test_partial_overlap_between_axes(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        client.post(f"/api/answers/axis/{AXIS_TWO_UUID}/", headers=headers, json={"value": 0})

        response = client.get(f"/api/ideologies/{IDEOLOGY_UUID}/affinity/", headers=headers)

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["total_affinity"])


class BulkAnswersTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        self.session = self.register_user()
        self.headers = self.auth_headers(self.session["access"])

    def save(self, **body):
        response = self.api().put("/api/answers/bulk/", headers=self.headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def saved(self) -> dict:
        body = self.api().get("/api/answers/me/", headers=self.headers).json()
        return {row["axis_uuid"]: row for row in body["axis"]}

    def test_fill_keeps_what_the_account_already_had(self) -> None:
        self.save(axis=[{"uuid": AXIS_UUID, "value": 10}])
        result = self.save(
            axis=[
                {"uuid": AXIS_UUID, "value": 90},
                {"uuid": AXIS_TWO_UUID, "value": None, "is_indifferent": True},
                {"uuid": "9" * 32, "value": 1},
            ],
            conditioners=[{"uuid": CONDITIONER_UUID, "value": "laica"}],
        )

        self.assertEqual(result, {"saved_axes": 1, "saved_conditioners": 1, "skipped": 2})
        self.assertEqual(self.saved()[AXIS_UUID]["value"], 10)
        self.assertTrue(self.saved()[AXIS_TWO_UUID]["is_indifferent"])

    def test_overwrite_replaces_and_keeps_the_identifier(self) -> None:
        self.save(axis=[{"uuid": AXIS_UUID, "value": 10}])
        before = self.saved()[AXIS_UUID]
        self.save(axis=[{"uuid": AXIS_UUID, "value": 90}], mode="overwrite")
        after = self.saved()[AXIS_UUID]
        self.assertEqual((after["value"], after["uuid"]), (90, before["uuid"]))

    def test_limits_are_enforced(self) -> None:
        too_many = [{"uuid": AXIS_UUID, "value": 1}] * 401
        for body in ({"axis": too_many}, {"axis": [{"uuid": AXIS_UUID, "value": 101}]}):
            response = self.api().put("/api/answers/bulk/", headers=self.headers, json=body)
            self.assertEqual(response.status_code, 400)


class SharedResultTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def generate(self, body, headers=None):
        return self.api().post("/api/answers/completed/generate/", json=body, headers=headers)

    def test_invalid_anonymous_input_is_a_client_error(self) -> None:
        for body in (
            {"axis": "text", "conditioners": []},
            {"axis": [{"value": 3}], "conditioners": []},
            {"axis": [{"uuid": AXIS_UUID, "value": 5000}], "conditioners": []},
            {"axis": [{"uuid": "9" * 32, "value": 5}], "conditioners": []},
            {"axis": [{"uuid": AXIS_UUID, "value": None}], "conditioners": []},
            {},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.generate(body).status_code, 400)

    def test_anonymous_results_expire_in_a_year_and_owned_ones_do_not(self) -> None:
        import time

        from app.repositories import completed as completed_repo

        body = {"axis": [{"uuid": AXIS_UUID, "value": 5}], "conditioners": []}
        first, second = self.generate(body).json(), self.generate(body).json()
        self.assertEqual(first["uuid"], second["uuid"])
        item = completed_repo.get_by_uuid(first["uuid"])
        self.assertAlmostEqual(item["ttl"], time.time() + 365 * 86400, delta=60)

        completed_repo.table().update(item["pk"], item["sk"], {"ttl": int(time.time()) - 1})
        path = f"/api/answers/completed/{first['uuid']}/"
        self.assertEqual(self.api().get(path).status_code, 404)

        _, token = self.create_verified_user()
        owned = self.generate(None, self.auth_headers(token)).json()
        self.assertNotIn("ttl", completed_repo.get_by_uuid(owned["uuid"]))

    def test_indifference_survives_sharing_and_copying(self) -> None:
        body = {"axis": [{"uuid": AXIS_UUID, "is_indifferent": True}], "conditioners": []}
        shared = self.generate(body).json()
        self.assertTrue(shared["answers"]["axis"][0]["is_indifferent"])

        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        self.api().post(f"/api/answers/completed/{shared['uuid']}/copy/", headers=headers)
        mine = self.api().get("/api/answers/me/", headers=headers).json()["axis"]
        self.assertTrue(mine[0]["is_indifferent"])

        owned = self.generate(None, headers).json()
        self.assertTrue(owned["answers"]["axis"][0]["is_indifferent"])

    def test_private_author_is_hidden_from_everybody_else(self) -> None:
        from app.repositories import users as users_repo

        user, token = self.create_verified_user()
        headers = self.auth_headers(token)
        self.api().post(f"/api/answers/axis/{AXIS_UUID}/", headers=headers, json={"value": 5})
        shared = self.generate(None, headers).json()["uuid"]
        path = f"/api/answers/completed/{shared}/"
        affinity = f"{path}affinity/?source_answer_uuid={shared}"

        self.assertIsNone(self.api().get(path).json()["completed_by"])
        self.assertIsNone(self.api().get(affinity).json()["target_user"])
        mine = self.api().get(path, headers=headers).json()["completed_by"]
        self.assertEqual(mine["uuid"], user["uuid"])

        users_repo.update_user(user["uuid"], {"is_public": True})
        self.assertEqual(self.api().get(path).json()["completed_by"]["uuid"], user["uuid"])
        self.assertEqual(self.api().get(affinity).json()["target_user"]["uuid"], user["uuid"])


if __name__ == "__main__":
    unittest.main()
