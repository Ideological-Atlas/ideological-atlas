from unittest.mock import patch

from tests.support import (
    AXIS_UUID,
    COMPLEXITY_UUID,
    IDEOLOGY_UUID,
    SECTION_UUID,
    BaseTestCase,
    seed_content,
)


class PerformanceApiTestCase(BaseTestCase):
    def setUp(self):
        super().setUp()
        seed_content()

    def test_bootstrap_matches_existing_structure_and_locale(self):
        client = self.api()
        for language in ("es", "en"):
            headers = {"Accept-Language": language}
            response = client.get("/api/structure/bootstrap/", headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            body = response.json()
            self.assertEqual(
                body["complexities"],
                client.get("/api/structure/complexities/", headers=headers).json()["results"],
            )
            self.assertEqual(
                body["sections"][COMPLEXITY_UUID],
                client.get(f"/api/structure/sections/{COMPLEXITY_UUID}/", headers=headers).json()[
                    "results"
                ],
            )
            self.assertEqual(
                body["axes"][SECTION_UUID],
                client.get(f"/api/structure/sections/{SECTION_UUID}/axes/", headers=headers).json()[
                    "results"
                ],
            )
            self.assertEqual(
                body["conditioners"][COMPLEXITY_UUID],
                client.get(
                    f"/api/structure/conditioners/{COMPLEXITY_UUID}/aggregated/", headers=headers
                ).json()["results"],
            )

    def test_me_requires_verified_user_and_isolates_answers(self):
        client = self.api()
        self.assertEqual(client.get("/api/answers/me/").status_code, 401)
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client.post(f"/api/answers/axis/{AXIS_UUID}/", headers=headers, json={"value": 45})
        response = client.get("/api/answers/me/", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["axis"][0]["value"], 45)
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        _, other = self.create_verified_user(email="other@example.com")
        self.assertEqual(
            client.get("/api/answers/me/", headers=self.auth_headers(other)).json()["axis"], []
        )

    def test_batch_matches_detail_without_creating_snapshot(self):
        from app.repositories import completed

        client = self.api()
        for axis in (
            {"uuid": AXIS_UUID, "value": 40, "margin_left": 10, "margin_right": 0},
            {"uuid": AXIS_UUID, "value": None, "is_indifferent": True},
        ):
            source = {"axis": [axis], "conditioners": []}
            with patch.object(
                completed, "generate_snapshot", side_effect=AssertionError("must not write")
            ):
                response = client.post(
                    "/api/ideologies/affinities/",
                    json={"ideology_uuids": [IDEOLOGY_UUID], "answers": source},
                )
            self.assertEqual(response.status_code, 200, response.text)
            from app.repositories.content import map_ideology_for_calculation
            from app.services.affinity import AffinityCalculator
            from app.services.content_cache import get_content

            content = get_content()
            expected = AffinityCalculator(
                completed.map_answers_for_calculation({"answers": source}, content),
                map_ideology_for_calculation(IDEOLOGY_UUID, content),
            ).calculate_detailed()
            score = response.json()["results"][0]
            self.assertEqual(score["total_affinity"], expected["total"])
            self.assertEqual(
                score["complexities"][0]["affinity"], expected["complexities"][0]["affinity"]
            )
            self.assertNotIn("sections", score["complexities"][0])

    def test_batch_limits_and_partial_missing_results(self):
        client = self.api()
        response = client.post(
            "/api/ideologies/affinities/",
            json={"ideology_uuids": [IDEOLOGY_UUID] * 26, "answers": {}},
        )
        self.assertEqual(response.status_code, 400)
        response = client.post(
            "/api/ideologies/affinities/",
            json={"ideology_uuids": [IDEOLOGY_UUID, "0" * 32], "answers": {}},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(response.json()["results"][0]["relevant_affinity"])
        self.assertEqual(response.json()["errors"], {"0" * 32: "not_found"})

    def test_batch_accepts_authenticated_and_saved_sources_with_identical_scores(self):
        client = self.api()
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        client.post(f"/api/answers/axis/{AXIS_UUID}/", headers=headers, json={"value": 40})
        expected = client.get(f"/api/ideologies/{IDEOLOGY_UUID}/affinity/", headers=headers).json()
        response = client.post(
            "/api/ideologies/affinities/", headers=headers, json={"ideology_uuids": [IDEOLOGY_UUID]}
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json()["results"][0]["total_affinity"], expected["total_affinity"]
        )
        snapshot = client.post("/api/answers/completed/generate/", headers=headers, json={}).json()
        saved = client.post(
            "/api/ideologies/affinities/",
            json={
                "ideology_uuids": [IDEOLOGY_UUID],
                "source_answer_uuid": snapshot["uuid"],
            },
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["results"], response.json()["results"])

    def test_unverified_users_cannot_read_saved_personal_answers(self):
        session = self.register_user()
        headers = self.auth_headers(session["access"])
        client = self.api()
        self.assertEqual(client.get("/api/answers/me/", headers=headers).status_code, 403)
        response = client.post(
            "/api/ideologies/affinities/", headers=headers, json={"ideology_uuids": [IDEOLOGY_UUID]}
        )
        self.assertEqual(response.status_code, 403)

    def test_conflicting_sources_are_rejected(self):
        response = self.api().post(
            "/api/ideologies/affinities/",
            json={
                "ideology_uuids": [IDEOLOGY_UUID],
                "source_answer_uuid": "0" * 32,
                "answers": {},
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_warm_cache_avoids_database_reads_and_rechecks_after_30_seconds(self):
        from app.db.client import DynamoTable
        from app.services import content_cache

        with patch.object(content_cache.time, "monotonic", return_value=100):
            initial = content_cache.get_content()
        with patch.object(DynamoTable, "get", return_value={"version": initial.version}) as read:
            with patch.object(content_cache.time, "monotonic", return_value=129):
                self.assertIs(content_cache.get_content(), initial)
                read.assert_not_called()
            with patch.object(content_cache.time, "monotonic", return_value=131):
                self.assertIs(content_cache.get_content(), initial)
                read.assert_called_once()

    def test_edit_invalidates_prepared_ideology(self):
        from app.repositories import content as repository
        from app.services.content_cache import get_content

        content = get_content()
        first = repository.map_ideology_for_calculation(IDEOLOGY_UUID, content)
        with patch.object(
            repository, "list_axis_definitions", side_effect=AssertionError("cache miss")
        ):
            self.assertIs(repository.map_ideology_for_calculation(IDEOLOGY_UUID, content), first)
        repository.put_axis_definition(IDEOLOGY_UUID, AXIS_UUID, {"value": -90})
        refreshed = repository.map_ideology_for_calculation(IDEOLOGY_UUID, get_content())
        self.assertEqual(refreshed[AXIS_UUID].value, -90)

    def test_warm_inline_batch_does_not_read_or_write_dynamodb(self):
        from app.db.client import DynamoTable
        from app.repositories.content import map_ideology_for_calculation
        from app.services.content_cache import get_content

        map_ideology_for_calculation(IDEOLOGY_UUID, get_content())
        from app.services.content_cache import ensure_profiles

        warm = get_content()
        ensure_profiles(warm)
        self.assertTrue(warm.ideologies)  # legacy definitions are lazy too
        with (
            patch.object(DynamoTable, "get", side_effect=AssertionError("unexpected read")),
            patch.object(DynamoTable, "query", side_effect=AssertionError("unexpected query")),
            patch.object(DynamoTable, "put", side_effect=AssertionError("unexpected write")),
        ):
            response = self.api().post(
                "/api/ideologies/affinities/",
                json={
                    "ideology_uuids": [IDEOLOGY_UUID],
                    "answers": {"axis": [{"uuid": AXIS_UUID, "value": 30}]},
                },
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_bootstrap_never_exposes_hidden_levels_to_anonymous_visitors(self):
        from app.services.content_cache import get_content

        _, token = self.create_verified_user(is_superuser=True)
        get_content().complexities[COMPLEXITY_UUID]["visible"] = False
        client = self.api()
        admin = client.get("/api/structure/bootstrap/", headers=self.auth_headers(token))
        self.assertEqual(len(admin.json()["complexities"]), 1)
        public = client.get("/api/structure/bootstrap/").json()
        self.assertEqual(public["complexities"], [])
        self.assertEqual(public["sections"], {})
        self.assertEqual(public["axes"], {})

    def test_other_instance_changes_are_seen_at_the_next_version_check(self):
        from app.db.client import table
        from app.db.keys import complexity_key, content_version_key
        from app.services import content_cache

        with patch.object(content_cache.time, "monotonic", return_value=100):
            initial = content_cache.get_content()
        table().update(**complexity_key(COMPLEXITY_UUID), values={"name_es": "Updated"})
        table().put({**content_version_key(), "version": "remote-update"})
        with patch.object(content_cache.time, "monotonic", return_value=129):
            self.assertIs(content_cache.get_content(), initial)
        with patch.object(content_cache.time, "monotonic", return_value=130):
            refreshed = content_cache.get_content()
            self.assertEqual(refreshed.version, "remote-update")
            self.assertEqual(refreshed.complexities[COMPLEXITY_UUID]["name_es"], "Updated")
