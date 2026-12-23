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


class StructureApiTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def test_list_complexities(self) -> None:
        response = self.api().get("/api/structure/complexities/")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["results"][0]["uuid"], COMPLEXITY_UUID)
        self.assertEqual(body["results"][0]["name"], "Concreto")

    def test_list_complexities_in_english(self) -> None:
        response = self.api().get("/api/structure/complexities/", headers={"Accept-Language": "en"})

        self.assertEqual(response.json()["results"][0]["name"], "Concrete")

    def test_list_sections_by_complexity(self) -> None:
        response = self.api().get(f"/api/structure/sections/{COMPLEXITY_UUID}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["uuid"], SECTION_UUID)

    def test_list_sections_accepts_dashed_uuid(self) -> None:
        dashed = (
            f"{COMPLEXITY_UUID[0:8]}-{COMPLEXITY_UUID[8:12]}-{COMPLEXITY_UUID[12:16]}"
            f"-{COMPLEXITY_UUID[16:20]}-{COMPLEXITY_UUID[20:]}"
        )
        response = self.api().get(f"/api/structure/sections/{dashed}/")

        self.assertEqual(response.json()["count"], 1)

    def test_list_axes_by_section(self) -> None:
        response = self.api().get(f"/api/structure/sections/{SECTION_UUID}/axes/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)
        uuids = {item["uuid"] for item in response.json()["results"]}
        self.assertEqual(uuids, {AXIS_UUID, AXIS_TWO_UUID})

    def test_axes_include_condition_rules(self) -> None:
        response = self.api().get(f"/api/structure/sections/{SECTION_UUID}/axes/")
        axis = next(item for item in response.json()["results"] if item["uuid"] == AXIS_UUID)

        self.assertEqual(len(axis["condition_rules"]), 1)
        rule = axis["condition_rules"][0]
        self.assertEqual(rule["conditioner"]["uuid"], CONDITIONER_UUID)
        self.assertEqual(rule["condition_values"], ["catolica"])
        self.assertEqual(rule["conditioner"]["condition_rules"], [])

    def test_axis_range_rules_keep_their_truth_value(self) -> None:
        from app.services.content_cache import Content
        from app.services.serializers import serialize_rule

        content = Content(
            conditioners={
                "range": {
                    "uuid": "range",
                    "name_es": "Contexto derivado",
                    "type": "axis_range",
                }
            }
        )
        serialized = serialize_rule(
            {
                "uuid": "rule",
                "name_es": "Regla derivada",
                "conditioner_uuid": "range",
                "condition_values_es": ["true"],
            },
            "es",
            content,
        )

        self.assertEqual(serialized["condition_values"], ["true"])

    def test_rule_values_are_written_in_the_language_of_the_options(self) -> None:
        from app.services.content_cache import Content
        from app.services.serializers import serialize_rule

        content = Content(
            conditioners={
                "country": {
                    "uuid": "country",
                    "name_es": "País",
                    "type": "categorical",
                    "accepted_values_es": ["Francia", "España"],
                    "accepted_values_en": ["France", "Spain"],
                }
            }
        )
        rule = {
            "uuid": "rule",
            "conditioner_uuid": "country",
            "condition_values_es": ["España"],
            "condition_values_en": ["España"],
        }
        for language, expected in (("es", "España"), ("en", "Spain")):
            serialized = serialize_rule(rule, language, content)
            self.assertEqual(serialized["condition_values"], [expected])
            self.assertIn(expected, serialized["conditioner"]["accepted_values"])

    def test_list_conditioners_by_complexity(self) -> None:
        response = self.api().get(f"/api/structure/conditioners/{COMPLEXITY_UUID}/aggregated/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        conditioner = response.json()["results"][0]
        self.assertEqual(conditioner["uuid"], CONDITIONER_UUID)
        self.assertEqual(conditioner["accepted_values"], ["catolica", "laica"])

    def test_pagination_limits_results(self) -> None:
        response = self.api().get(f"/api/structure/sections/{SECTION_UUID}/axes/?limit=1")

        body = response.json()
        self.assertEqual(body["count"], 2)
        self.assertEqual(len(body["results"]), 1)
        self.assertIn("limit=1", body["next"])
        self.assertIn("offset=1", body["next"])


class GeographyApiTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        from app.db.client import table
        from app.db.keys import content_gsi, country_key, region_key

        table().batch_put(
            [
                {
                    **country_key(1),
                    **content_gsi("COUNTRY", "espana#1"),
                    "id": 1,
                    "uuid": "1" * 32,
                    "name_es": "España",
                    "name_en": "Spain",
                    "code2": "ES",
                    "flag": None,
                },
                {
                    **region_key(1),
                    **content_gsi("REGION", "madrid#1"),
                    "id": 1,
                    "uuid": "2" * 32,
                    "country_id": 1,
                    "name_es": "Madrid",
                    "name_en": "Madrid",
                    "flag": None,
                },
            ]
        )

    def test_list_countries(self) -> None:
        response = self.api().get("/api/geography/countries/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0], {"id": 1, "name": "España", "code2": "ES"})

    def test_countries_search(self) -> None:
        self.assertEqual(self.api().get("/api/geography/countries/?search=esp").json()["count"], 1)
        self.assertEqual(self.api().get("/api/geography/countries/?search=zz").json()["count"], 0)
        self.assertEqual(self.api().get("/api/geography/countries/?search=ES").json()["count"], 1)

    def test_list_regions_filtered_by_country(self) -> None:
        response = self.api().get("/api/geography/regions/?country_id=1")

        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["country"], 1)

        empty = self.api().get("/api/geography/regions/?country_id=99")
        self.assertEqual(empty.json()["count"], 0)

    def test_regions_search(self) -> None:
        self.assertEqual(self.api().get("/api/geography/regions/?search=mad").json()["count"], 1)
        self.assertEqual(self.api().get("/api/geography/regions/?search=zz").json()["count"], 0)


class IdeologyApiTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        from app.db.client import table
        from app.db.keys import content_gsi, country_key, religion_key, tag_key

        table().batch_put(
            [
                {
                    **country_key(1),
                    **content_gsi("COUNTRY", "espana#1"),
                    "id": 1,
                    "uuid": "c" * 32,
                    "name_es": "España",
                    "name_en": "Spain",
                    "code2": "ES",
                    "flag": None,
                },
                {
                    **tag_key("a" * 32),
                    **content_gsi("TAG", "nacionalista#tag"),
                    "uuid": "a" * 32,
                    "name_es": "Nacionalista",
                    "name_en": "Nationalist",
                    "description_es": None,
                    "description_en": None,
                },
                {
                    **religion_key("b" * 32),
                    **content_gsi("RELIGION", "cristianismo#rel"),
                    "uuid": "b" * 32,
                    "name_es": "Cristianismo",
                    "name_en": "Christianity",
                    "description_es": None,
                    "description_en": None,
                },
            ]
        )
        from app.repositories import content as content_repo

        content_repo.put_ideology(
            {
                "name_es": "Liberalismo",
                "name_en": "Liberalism",
                "description_supporter_es": "Libertad individual",
                "description_supporter_en": "Individual liberty",
                "description_detractor_es": "Egoísmo",
                "description_detractor_en": "Selfishness",
                "description_neutral_es": "Filosofía política",
                "description_neutral_en": "Political philosophy",
                "color": "#f5d033",
                "visible": True,
                "wikipedia_urls": {"es": "https://es.wikipedia.org/wiki/Liberalismo"},
                "tag_uuids": ["a" * 32],
                "country_ids": [1],
                "region_ids": [],
                "religion_uuids": ["b" * 32],
            },
            IDEOLOGY_UUID,
        )

    def test_list_ideologies(self) -> None:
        response = self.api().get("/api/ideologies/")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["count"], 1)
        ideology = body["results"][0]
        self.assertEqual(ideology["uuid"], IDEOLOGY_UUID)
        self.assertEqual(ideology["tags"][0]["name"], "Nacionalista")
        self.assertEqual(ideology["associated_countries"][0]["name"], "España")
        self.assertEqual(ideology["associated_religions"][0]["name"], "Cristianismo")
        self.assertEqual(ideology["entity_type"], "pensamiento")
        self.assertEqual(
            ideology["wikipedia_urls"]["es"], "https://es.wikipedia.org/wiki/Liberalismo"
        )

    def seed_connected_catalogue(self) -> None:
        from app.db.client import table
        from app.db.keys import content_gsi
        from app.services.content_cache import invalidate_content
        from tests.test_connected_discovery import profile

        entity = {
            "uuid": IDEOLOGY_UUID,
            "name_es": "Liberalismo",
            "name_en": "Liberalism",
            "description_es": "Pensamiento liberal",
            "description_en": "Liberal thought",
            "entity_type": "pensamiento",
            "status": "published",
        }
        stage = profile(IDEOLOGY_UUID, "7" * 32, {AXIS_UUID: 80, AXIS_TWO_UUID: 40})
        entity["profile_uuids"] = [stage["uuid"]]
        entity["published_profile_uuids"] = [stage["uuid"]]
        for kind, record in (("ENTITY", entity), ("PROFILE", stage)):
            table().put(
                {
                    "pk": f"{kind}#{record['uuid']}",
                    "sk": "META",
                    **content_gsi(kind, record["uuid"]),
                    **record,
                }
            )
        invalidate_content()

    def test_entity_detail_uses_the_profile_pointer(self) -> None:
        from unittest.mock import patch

        self.seed_connected_catalogue()
        with patch(
            "app.api.routers.connected.profile_index",
            side_effect=AssertionError("the whole profile partition must not be read"),
        ):
            detail = self.api().get(f"/api/entities/{IDEOLOGY_UUID}/")
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(len(detail.json()["profiles"]), 1)
        self.assertNotIn("positions", detail.json()["profiles"][0])

    def test_entities_have_independent_identity_and_profiles(self) -> None:
        self.seed_connected_catalogue()
        response = self.api().get("/api/entities/?entity_type=pensamiento")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["published_profile_uuids"], ["7" * 32])
        detail = self.api().get(f"/api/entities/{IDEOLOGY_UUID}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["entity"]["entity_type"], "pensamiento")
        self.assertEqual(len(detail.json()["profiles"]), 1)

    def test_profile_list_of_one_entity_uses_the_pointer(self) -> None:
        from unittest.mock import patch

        self.seed_connected_catalogue()
        with patch(
            "app.api.routers.connected.profile_index",
            side_effect=AssertionError("the whole profile partition must not be read"),
        ):
            response = self.api().get(f"/api/profiles/?entity_uuid={IDEOLOGY_UUID}")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([stage["uuid"] for stage in response.json()], ["7" * 32])

    def test_profile_axes_remain_visible_without_answers(self) -> None:
        self.seed_connected_catalogue()
        response = self.api().post(
            f"/api/profiles/{'7' * 32}/comparison/",
            json={"answers": {"axis": [], "conditioners": []}},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["levels"])
        self.assertEqual(body["levels"][0]["public_axes"], 2)
        self.assertEqual(body["levels"][0]["profile_axes"], 2)
        self.assertIsNone(body["levels"][0]["affinity"])
        self.assertIsNotNone(body["complexity_uuid"])
        self.assertIsNone(body["comparison"]["affinity"])
        rows = {row["axis_uuid"]: row for row in body["comparison_rows"]}
        self.assertIn(AXIS_UUID, rows)
        self.assertEqual(rows[AXIS_UUID]["position"]["value"], 80)
        self.assertEqual(rows[AXIS_UUID]["reason"], "inactive")
        self.assertIsNone(rows[AXIS_UUID]["my_answer"])
        self.assertIn("description", rows[AXIS_UUID])
        self.assertIn("section_description", rows[AXIS_UUID])
        self.assertEqual(rows[AXIS_UUID]["complexity_uuid"], body["complexity_uuid"])
        response = self.api().post(
            f"/api/profiles/{'7' * 32}/comparison/",
            json={
                "answers": {
                    "axis": [],
                    "conditioners": [
                        {"uuid": CONDITIONER_UUID, "value": "catolica"},
                    ],
                }
            },
        )
        rows = {row["axis_uuid"]: row for row in response.json()["comparison_rows"]}
        self.assertEqual(rows[AXIS_UUID]["reason"], "unanswered")

    def test_section_justifications_are_served_per_section(self) -> None:
        from app.db.client import table
        from app.db.keys import justification_key

        self.seed_connected_catalogue()
        profile_uuid = "7" * 32
        table().put(
            {
                **justification_key(profile_uuid, SECTION_UUID),
                "profile_uuid": profile_uuid,
                "entity_uuid": IDEOLOGY_UUID,
                "section_uuid": SECTION_UUID,
                "model": "gemini-test",
                "generated_at": "2026-09-15T00:00:00Z",
                "axes": {
                    AXIS_UUID: {
                        "es": "Primer párrafo.\n\nSegundo párrafo.",
                        "en": "First paragraph.\n\nSecond paragraph.",
                        "source_ids": ["web-verified", "legacy-fixture-positions"],
                        "status": "ok",
                    }
                },
                "source_ids": ["web-verified"],
            }
        )
        from app.db.keys import content_gsi

        table().put(
            {
                "pk": "SOURCE#web-verified",
                "sk": "META",
                **content_gsi("SOURCE", "web-verified"),
                "uuid": "web-verified",
                "title": "Constitución del Perú",
                "url": "https://www.congreso.gob.pe/constitucion",
                "publisher": "Congreso del Perú",
                "accessed": "2026-09-15",
                "locator": "",
            }
        )
        from app.services.content_cache import invalidate_content

        invalidate_content()
        response = self.api().get(
            f"/api/profiles/{profile_uuid}/justifications/?section={SECTION_UUID}"
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["model"], "gemini-test")
        row = body["items"][AXIS_UUID]
        self.assertIn("Primer párrafo", row["es"])
        self.assertEqual(row["source_ids"], ["web-verified"])
        self.assertEqual([source["uuid"] for source in body["sources"]], ["web-verified"])
        self.assertEqual(response.headers["cache-control"], "public, max-age=60, s-maxage=300")

    def test_section_justifications_fall_back_to_the_profile_text(self) -> None:
        self.seed_connected_catalogue()
        response = self.api().get(
            f"/api/profiles/{'7' * 32}/justifications/?section={SECTION_UUID}"
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["items"][AXIS_UUID]["status"], "fallback")
        self.assertEqual(body["items"][AXIS_UUID]["source_ids"], [])
        self.assertEqual(body["sources"], [])
        missing = self.api().get(f"/api/profiles/{'7' * 32}/justifications/?section={'9' * 32}")
        self.assertEqual(missing.status_code, 404)

    def test_discovery_groups_affinities_by_connected_entity_type(self) -> None:
        self.seed_connected_catalogue()
        response = self.api().post(
            "/api/affinities/discovery/",
            json={
                "answers": {
                    "axis": [
                        {"uuid": AXIS_UUID, "value": 80, "margin_left": 10, "margin_right": 10},
                        {
                            "uuid": AXIS_TWO_UUID,
                            "value": 80,
                            "margin_left": 10,
                            "margin_right": 10,
                            "is_indifferent": False,
                        },
                    ],
                    "conditioners": [{"uuid": CONDITIONER_UUID, "value": "catolica"}],
                }
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["categories"]["pensamiento"][0]["entity"]["uuid"], IDEOLOGY_UUID)
        self.assertEqual(body["categories"]["pensamiento"][0]["comparable_axes"], 2)
        self.assertEqual(body["categories"]["pensamiento"][0]["coverage"], 1.0)

    def test_search_matches_description(self) -> None:
        self.assertEqual(self.api().get("/api/ideologies/?search=libertad").json()["count"], 1)
        self.assertEqual(self.api().get("/api/ideologies/?search=zzz").json()["count"], 0)

    def test_list_ideologies_is_paginated(self) -> None:
        response = self.api().get("/api/ideologies/?limit=1&offset=0")

        body = response.json()
        self.assertEqual(body["count"], 1)
        self.assertEqual(len(body["results"]), 1)
        self.assertIsNone(body["next"])

    def test_list_ideologies_rejects_oversized_pages(self) -> None:
        response = self.api().get("/api/ideologies/?limit=49")

        self.assertEqual(response.status_code, 400)

    def test_list_ideologies_allows_the_local_production_port(self) -> None:
        response = self.api().get(
            "/api/ideologies/?limit=24&offset=0",
            headers={"Origin": "http://localhost:3031"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"), "http://localhost:3031"
        )

    def test_filter_by_country_tag_and_religion(self) -> None:
        self.assertEqual(self.api().get("/api/ideologies/?country=1").json()["count"], 1)
        self.assertEqual(self.api().get("/api/ideologies/?country=2").json()["count"], 0)
        self.assertEqual(self.api().get(f"/api/ideologies/?tag={'a' * 32}").json()["count"], 1)
        self.assertEqual(self.api().get(f"/api/ideologies/?religion={'b' * 32}").json()["count"], 1)

    def test_list_tags_and_religions(self) -> None:
        self.assertEqual(self.api().get("/api/ideologies/tags/").json()["count"], 1)
        self.assertEqual(self.api().get("/api/ideologies/religions/").json()["count"], 1)

    def test_ideology_detail(self) -> None:
        response = self.api().get(f"/api/ideologies/{IDEOLOGY_UUID}/")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["name"], "Liberalismo")
        self.assertEqual(len(body["axis_definitions"]), 1)
        self.assertEqual(body["axis_definitions"][0]["axis_uuid"], AXIS_UUID)

    def test_ideology_detail_localizes_definition_justification(self) -> None:
        from app.db.client import table
        from app.db.keys import ideology_axis_definition_key

        table().update(
            **ideology_axis_definition_key(IDEOLOGY_UUID, AXIS_UUID),
            values={
                "justification_es": "Explicación doctrinal en español.",
                "justification_en": "Doctrinal explanation in English.",
            },
        )

        spanish = self.api().get(f"/api/ideologies/{IDEOLOGY_UUID}/")
        english = self.api().get(
            f"/api/ideologies/{IDEOLOGY_UUID}/",
            headers={"Accept-Language": "en"},
        )

        self.assertEqual(
            spanish.json()["axis_definitions"][0]["justification"],
            "Explicación doctrinal en español.",
        )
        self.assertEqual(
            english.json()["axis_definitions"][0]["justification"],
            "Doctrinal explanation in English.",
        )

    def test_ideology_detail_unknown_returns_404(self) -> None:
        self.assertEqual(self.api().get(f"/api/ideologies/{'9' * 32}/").status_code, 404)

    def test_axis_definitions_list(self) -> None:
        response = self.api().get(f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/")

        self.assertEqual(response.json()["count"], 1)

    def test_conditioner_definitions_list(self) -> None:
        response = self.api().get(f"/api/ideologies/{IDEOLOGY_UUID}/definitions/conditioner/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 0)


class DefinitionAdminApiTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        _, token = self.create_verified_user(is_superuser=True)
        self.headers = self.auth_headers(token)
        self.client = self.api()

    def test_public_definition_endpoints_require_admin(self) -> None:
        response = self.client.post(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/{AXIS_TWO_UUID}/",
            json={"value": 10},
        )

        self.assertEqual(response.status_code, 401)

    def test_upsert_and_delete_axis_definition(self) -> None:
        from app.db.client import table
        from app.db.keys import ideology_axis_definition_key

        table().update(
            **ideology_axis_definition_key(IDEOLOGY_UUID, AXIS_UUID),
            values={
                "justification_es": "Se conserva la explicación editorial.",
                "justification_en": "The editorial explanation is preserved.",
            },
        )
        preserved = self.client.post(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/{AXIS_UUID}/",
            headers=self.headers,
            json={"value": 81, "margin_left": 1, "margin_right": 2},
        )
        self.assertEqual(preserved.status_code, 201, preserved.text)
        self.assertEqual(
            preserved.json()["justification"],
            "Se conserva la explicación editorial.",
        )

        created = self.client.post(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/{AXIS_TWO_UUID}/",
            headers=self.headers,
            json={"value": 25, "margin_left": 1, "margin_right": 2},
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["value"], 25)

        listed = self.client.get(f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/")
        self.assertEqual(listed.json()["count"], 2)

        deleted = self.client.delete(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/{AXIS_TWO_UUID}/delete/",
            headers=self.headers,
        )
        self.assertEqual(deleted.status_code, 204)

        after = self.client.get(f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/")
        self.assertEqual(after.json()["count"], 1)

    def test_upsert_and_delete_conditioner_definition(self) -> None:
        created = self.client.post(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/conditioner/{CONDITIONER_UUID}/",
            headers=self.headers,
            json={"answer": "catolica"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["answer"], "catolica")

        deleted = self.client.delete(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/conditioner/{CONDITIONER_UUID}/delete/",
            headers=self.headers,
        )
        self.assertEqual(deleted.status_code, 204)

    def test_unknown_axis_returns_404(self) -> None:
        response = self.client.post(
            f"/api/ideologies/{IDEOLOGY_UUID}/definitions/axis/{'9' * 32}/",
            headers=self.headers,
            json={"value": 10},
        )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
