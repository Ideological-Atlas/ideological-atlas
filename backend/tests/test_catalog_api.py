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
        self.assertEqual(rule["conditioner"]["condition_rules"], [])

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

    def test_search_matches_description(self) -> None:
        self.assertEqual(self.api().get("/api/ideologies/?search=libertad").json()["count"], 1)
        self.assertEqual(self.api().get("/api/ideologies/?search=zzz").json()["count"], 0)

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
