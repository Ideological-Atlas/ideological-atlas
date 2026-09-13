import unittest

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

    def test_requires_verified_user(self) -> None:
        _, token = self.create_verified_user(email="unverified@example.com")
        from app.repositories import users as users_repo

        user = users_repo.get_by_email("unverified@example.com")
        users_repo.update_user(user["uuid"], {"is_verified": False})

        response = self.api().post(
            f"/api/answers/axis/{AXIS_UUID}/",
            headers=self.auth_headers(token),
            json={"value": 50},
        )

        self.assertEqual(response.status_code, 403)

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

    def test_partial_overlap_between_axes(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client = self.api()

        client.post(f"/api/answers/axis/{AXIS_TWO_UUID}/", headers=headers, json={"value": 0})

        response = client.get(f"/api/ideologies/{IDEOLOGY_UUID}/affinity/", headers=headers)

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["total_affinity"])


if __name__ == "__main__":
    unittest.main()
