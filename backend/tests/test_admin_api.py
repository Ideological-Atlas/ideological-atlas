import base64
import unittest
from unittest.mock import patch

from tests.support import (
    AXIS_UUID,
    COMPLEXITY_UUID,
    IDEOLOGY_UUID,
    SECTION_UUID,
    BaseTestCase,
    seed_content,
)


class AdminPermissionsTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def test_requires_superuser(self) -> None:
        _, token = self.create_verified_user()

        response = self.api().get("/api/admin/tags/", headers=self.auth_headers(token))

        self.assertEqual(response.status_code, 403)

    def test_requires_authentication(self) -> None:
        self.assertEqual(self.api().get("/api/admin/tags/").status_code, 401)

    def test_connected_exports_and_coverage_require_admin(self) -> None:
        _, token = self.create_verified_user()
        for endpoint in ("coverage", "export"):
            path = f"/api/admin/connected/{endpoint}/"
            self.assertEqual(self.api().get(path).status_code, 401)
            self.assertEqual(
                self.api().get(path, headers=self.auth_headers(token)).status_code, 403
            )


class AdminCrudTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        self.user, token = self.create_verified_user(is_superuser=True)
        self.headers = self.auth_headers(token)
        self.client = self.api()

    def test_tag_lifecycle(self) -> None:
        created = self.client.post(
            "/api/admin/tags/",
            headers=self.headers,
            json={"name_es": "Nacionalista", "name_en": "Nationalist"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        tag_uuid = created.json()["uuid"]

        listed = self.client.get("/api/admin/tags/", headers=self.headers)
        self.assertEqual(listed.json()["count"], 1)

        updated = self.client.put(
            f"/api/admin/tags/{tag_uuid}/",
            headers=self.headers,
            json={"name_es": "Patriota", "name_en": "Patriot"},
        )
        self.assertEqual(updated.status_code, 200)

        public = self.client.get("/api/ideologies/tags/")
        self.assertEqual(public.json()["results"][0]["name"], "Patriota")

        deleted = self.client.delete(f"/api/admin/tags/{tag_uuid}/", headers=self.headers)
        self.assertEqual(deleted.status_code, 204)

        after = self.client.get("/api/ideologies/tags/")
        self.assertEqual(after.json()["count"], 0)

    def test_connected_export_contains_only_catalogue_resources(self) -> None:
        response = self.client.get("/api/admin/connected/export/", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(set(response.json()), {"entities", "profiles", "relations", "sources"})
        self.assertNotIn(self.user["username"], response.text)
        self.assertIn("no-store", response.headers["cache-control"])
        self.assertIn("attachment", response.headers["content-disposition"])

    def test_connected_media_upload_preserves_original_and_requires_admin(self) -> None:
        payload = {
            "content_type": "image/png",
            "content": base64.b64encode(b"\x89PNG\r\n\x1a\nimage-data").decode(),
        }
        endpoint = "/api/admin/connected/media/upload/"
        self.assertEqual(self.client.post(endpoint, json=payload).status_code, 401)
        with patch("app.api.routers.connected.boto3.client") as factory:
            response = self.client.post(endpoint, headers=self.headers, json=payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["path"], response.json()["original_path"])
            self.assertTrue(response.json()["path"].startswith("Connected/"))
            self.assertEqual(
                factory.return_value.put_object.call_args.kwargs["Body"],
                b"\x89PNG\r\n\x1a\nimage-data",
            )

    def test_connected_media_rejects_html_and_invalid_records(self) -> None:
        response = self.client.post(
            "/api/admin/connected/media/upload/",
            headers=self.headers,
            json={
                "content_type": "image/png",
                "content": base64.b64encode(b"<script>alert(1)</script>").decode(),
            },
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.put(
            "/api/admin/connected/sources/bad/",
            headers=self.headers,
            json={
                "uuid": "bad",
                "title": "Bad",
                "url": "javascript:alert(1)",
                "publisher": "Test",
                "accessed": "2026-09-14",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_complexity_requires_name_and_score(self) -> None:
        response = self.client.post(
            "/api/admin/complexities/", headers=self.headers, json={"name_es": "X"}
        )
        self.assertEqual(response.status_code, 400)

    def test_section_and_axis_lifecycle(self) -> None:
        section = self.client.post(
            "/api/admin/sections/",
            headers=self.headers,
            json={
                "name_es": "Nueva sección",
                "abstraction_complexity_uuid": COMPLEXITY_UUID,
            },
        )
        self.assertEqual(section.status_code, 201, section.text)
        section_uuid = section.json()["uuid"]

        axis = self.client.post(
            "/api/admin/axes/",
            headers=self.headers,
            json={
                "section_uuid": section_uuid,
                "name_es": "Nuevo eje",
                "left_label_es": "Izquierda",
                "right_label_es": "Derecha",
            },
        )
        self.assertEqual(axis.status_code, 201, axis.text)
        axis_uuid = axis.json()["uuid"]

        public_sections = self.client.get(f"/api/structure/sections/{COMPLEXITY_UUID}/")
        self.assertEqual(public_sections.json()["count"], 2)

        public_axes = self.client.get(f"/api/structure/sections/{section_uuid}/axes/")
        self.assertEqual(public_axes.json()["count"], 1)
        self.assertEqual(public_axes.json()["results"][0]["uuid"], axis_uuid)

    def test_ideology_lifecycle_and_definitions(self) -> None:
        created = self.client.post(
            "/api/admin/ideologies/",
            headers=self.headers,
            json={
                "name_es": "Socialismo",
                "name_en": "Socialism",
                "color": "#123456",
                "country_ids": [1],
                "tipo": "doctrina",
                "alcance": "universal",
                "epoca": "clásica",
                "estado": "vigente",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        ideology_uuid = created.json()["uuid"]

        definition = self.client.put(
            f"/api/admin/ideologies/{ideology_uuid}/definitions/axis/",
            headers=self.headers,
            json={"axis_uuid": AXIS_UUID, "value": 25, "margin_left": 2, "margin_right": 3},
        )
        self.assertEqual(definition.status_code, 201, definition.text)

        detail = self.client.get(f"/api/ideologies/{ideology_uuid}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["name"], "Socialismo")
        self.assertEqual(detail.json()["tipo"], "doctrina")
        self.assertEqual(detail.json()["alcance"], "universal")
        self.assertEqual(detail.json()["epoca"], "clásica")
        self.assertEqual(detail.json()["estado"], "vigente")
        self.assertIsNone(detail.json()["parent_uuid"])
        self.assertEqual(detail.json()["axis_definitions"][0]["axis_uuid"], AXIS_UUID)

        removed = self.client.delete(
            f"/api/admin/ideologies/{ideology_uuid}/definitions/axis/{AXIS_UUID}/",
            headers=self.headers,
        )
        self.assertEqual(removed.status_code, 204)

        after = self.client.get(f"/api/ideologies/{ideology_uuid}/")
        self.assertEqual(after.json()["axis_definitions"], [])

    def test_taxonomy_fields_and_filters(self) -> None:
        # El listado público solo muestra ideologías con definiciones, así que el filtro se
        # comprueba sobre la ideología sembrada y el linaje sobre el detalle.
        updated = self.client.put(
            f"/api/admin/ideologies/{IDEOLOGY_UUID}/",
            headers=self.headers,
            json={
                "name_es": "Liberalismo",
                "name_en": "Liberalism",
                "tipo": "doctrina",
                "alcance": "universal",
                "epoca": "clásica",
                "estado": "vigente",
            },
        )
        self.assertEqual(updated.status_code, 200, updated.text)

        by_tipo = self.client.get("/api/ideologies/?tipo=doctrina")
        self.assertIn("Liberalismo", [item["name"] for item in by_tipo.json()["results"]])
        by_epoca = self.client.get("/api/ideologies/?epoca=clásica")
        self.assertIn("Liberalismo", [item["name"] for item in by_epoca.json()["results"]])
        other_epoca = self.client.get("/api/ideologies/?epoca=contemporánea")
        self.assertNotIn("Liberalismo", [item["name"] for item in other_epoca.json()["results"]])

        parent = self.client.post(
            "/api/admin/ideologies/",
            headers=self.headers,
            json={"name_es": "Familia", "name_en": "Family", "tipo": "doctrina"},
        )
        self.assertEqual(parent.status_code, 201, parent.text)
        parent_uuid = parent.json()["uuid"]

        child = self.client.post(
            "/api/admin/ideologies/",
            headers=self.headers,
            json={
                "name_es": "Figura",
                "name_en": "Figure",
                "tipo": "figura",
                "alcance": "nacional",
                "epoca": "contemporánea",
                "estado": "vigente",
                "parent_uuid": parent_uuid,
            },
        )
        self.assertEqual(child.status_code, 201, child.text)
        child_uuid = child.json()["uuid"]

        detail = self.client.get(f"/api/ideologies/{child_uuid}/")
        self.assertEqual(detail.json()["tipo"], "figura")
        self.assertEqual(detail.json()["parent_uuid"], parent_uuid)
        self.assertEqual(detail.json()["parent_name"], "Familia")

    def test_visibility_toggles_public_listing(self) -> None:
        self.client.put(
            f"/api/admin/complexities/{COMPLEXITY_UUID}/",
            headers=self.headers,
            json={
                "name_es": "Concreto",
                "complexity": 1,
                "visible": False,
            },
        )

        public = self.client.get("/api/structure/complexities/")
        self.assertEqual(public.json()["count"], 0)

        admin = self.client.get("/api/admin/complexities/", headers=self.headers)
        self.assertEqual(admin.json()["count"], 1)

    def test_audit_log_records_changes(self) -> None:
        self.client.post("/api/admin/tags/", headers=self.headers, json={"name_es": "Auditado"})

        response = self.client.get("/api/admin/audit/", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        entries = response.json()["results"]
        self.assertTrue(any(entry["entity"] == "tag" for entry in entries))
        self.assertEqual(entries[0]["actor"], self.user["username"])

    def test_upload_url_returns_presigned_post(self) -> None:
        import boto3

        boto3.client("s3", region_name="eu-west-3").create_bucket(
            Bucket="media-test",
            CreateBucketConfiguration={"LocationConstraint": "eu-west-3"},
        )

        response = self.client.post(
            "/api/admin/media/upload-url/",
            headers=self.headers,
            json={"filename": "flag.png", "content_type": "image/png"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertIn("url", body)
        self.assertTrue(body["key"].endswith(".png"))


class AdminConditionerRuleTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        _, token = self.create_verified_user(is_superuser=True)
        self.headers = self.auth_headers(token)
        self.client = self.api()

    def test_conditioner_with_rule_is_exposed_in_structure(self) -> None:
        from app.services.content_cache import get_content

        conditioner = self.client.post(
            "/api/admin/conditioners/",
            headers=self.headers,
            json={
                "name_es": "Nuevo condicionador",
                "type": "categorical",
                "accepted_values": ["a", "b"],
            },
        )
        self.assertEqual(conditioner.status_code, 201, conditioner.text)
        conditioner_uuid = conditioner.json()["uuid"]

        rule = self.client.post(
            f"/api/admin/axes/{'a' * 32}/rules/",
            headers=self.headers,
            json={
                "conditioner_uuid": conditioner_uuid,
                "name": "Regla de prueba",
                "condition_values": ["a"],
            },
        )
        self.assertEqual(rule.status_code, 201, rule.text)

        listed = self.client.get(f"/api/structure/conditioners/{COMPLEXITY_UUID}/aggregated/")
        names = [item["name"] for item in listed.json()["results"]]
        self.assertIn("Nuevo condicionador", names)

        content = get_content(force_reload=True)
        self.assertIn(IDEOLOGY_UUID, content.ideologies)
        self.assertIn(SECTION_UUID, content.sections)

    def test_rules_can_be_listed_and_deleted(self) -> None:
        conditioner = self.client.post(
            "/api/admin/conditioners/",
            headers=self.headers,
            json={
                "name_es": "Condicionador de reglas",
                "type": "boolean",
                "accepted_values": ["true", "false"],
            },
        )
        self.assertEqual(conditioner.status_code, 201, conditioner.text)
        conditioner_uuid = conditioner.json()["uuid"]

        created = self.client.post(
            f"/api/admin/axes/{AXIS_UUID}/rules/",
            headers=self.headers,
            json={
                "conditioner_uuid": conditioner_uuid,
                "name": "Regla listada",
                "condition_values": ["true"],
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        rule_uuid = created.json()["uuid"]

        listed = self.client.get("/api/admin/conditions/rules/", headers=self.headers)
        self.assertEqual(listed.status_code, 200, listed.text)
        payload = listed.json()
        self.assertEqual(payload["count"], 2)
        row = next(item for item in payload["results"] if item["uuid"] == rule_uuid)
        self.assertEqual(row["uuid"], rule_uuid)
        self.assertEqual(row["kind"], "axis")
        self.assertEqual(row["owner_uuid"], AXIS_UUID)
        self.assertEqual(row["owner_name"], "Libertad")
        self.assertEqual(row["conditioner_name"], "Condicionador de reglas")
        self.assertEqual(row["condition_values"], ["true"])

        filtered = self.client.get(
            f"/api/admin/conditions/rules/?owner_uuid={AXIS_UUID}&kind=axis",
            headers=self.headers,
        )
        self.assertEqual(filtered.json()["count"], 2)

        deleted = self.client.delete(
            f"/api/admin/conditions/rules/{rule_uuid}/?kind=axis", headers=self.headers
        )
        self.assertEqual(deleted.status_code, 204)
        remaining = self.client.get("/api/admin/conditions/rules/", headers=self.headers)
        self.assertEqual(remaining.json()["count"], 1)


class AdminFullCrudTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()
        _, token = self.create_verified_user(is_superuser=True)
        self.headers = self.auth_headers(token)
        self.client = self.api()

    def test_complexity_lifecycle(self) -> None:
        created = self.client.post(
            "/api/admin/complexities/",
            headers=self.headers,
            json={"name_es": "Abstract", "name_en": "Abstract", "complexity": 5},
        )
        self.assertEqual(created.status_code, 201, created.text)
        complexity_uuid = created.json()["uuid"]

        listed = self.client.get("/api/admin/complexities/", headers=self.headers)
        self.assertEqual(listed.json()["count"], 2)

        updated = self.client.put(
            f"/api/admin/complexities/{complexity_uuid}/",
            headers=self.headers,
            json={"name_es": "Very abstract", "complexity": 6},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["complexity"], 6)

        deleted = self.client.delete(
            f"/api/admin/complexities/{complexity_uuid}/", headers=self.headers
        )
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(
            self.client.get("/api/admin/complexities/", headers=self.headers).json()["count"], 1
        )

    def test_conditioner_lifecycle(self) -> None:
        created = self.client.post(
            "/api/admin/conditioners/",
            headers=self.headers,
            json={
                "name_es": "Economía",
                "type": "categorical",
                "accepted_values": ["mercado", "planificada"],
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        conditioner_uuid = created.json()["uuid"]
        self.assertEqual(created.json()["accepted_values"], ["mercado", "planificada"])

        rule = self.client.post(
            f"/api/admin/conditioners/{conditioner_uuid}/rules/",
            headers=self.headers,
            json={
                "conditioner_uuid": conditioner_uuid,
                "name": "Autodependencia",
                "condition_values": ["mercado"],
            },
        )
        self.assertEqual(rule.status_code, 201, rule.text)
        rule_uuid = rule.json()["uuid"]

        removed_rule = self.client.delete(
            f"/api/admin/conditions/rules/{rule_uuid}/?kind=conditioner",
            headers=self.headers,
        )
        self.assertEqual(removed_rule.status_code, 204)

        deleted = self.client.delete(
            f"/api/admin/conditioners/{conditioner_uuid}/", headers=self.headers
        )
        self.assertEqual(deleted.status_code, 204)

    def test_axis_range_conditioner_forces_boolean_values(self) -> None:
        created = self.client.post(
            "/api/admin/conditioners/",
            headers=self.headers,
            json={
                "name_es": "Rango",
                "type": "axis_range",
                "source_axis_uuid": AXIS_UUID,
                "axis_min_value": 50,
            },
        )

        self.assertEqual(created.status_code, 201, created.text)
        self.assertNotIn("accepted_values", created.json())
        self.assertEqual(created.json()["source_axis_uuid"], AXIS_UUID)

        from app.services.content_cache import get_content

        content = get_content(force_reload=True)
        stored = content.conditioners[created.json()["uuid"]]
        self.assertEqual(stored["accepted_values_es"], ["true", "false"])
        self.assertEqual(stored["complexity_uuids"], ["c" * 32])

    def test_religion_lifecycle(self) -> None:
        created = self.client.post(
            "/api/admin/religions/",
            headers=self.headers,
            json={"name_es": "Islam", "name_en": "Islam"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        religion_uuid = created.json()["uuid"]

        updated = self.client.patch(
            f"/api/admin/religions/{religion_uuid}/",
            headers=self.headers,
            json={"name_es": "Islam"},
        )
        self.assertEqual(updated.status_code, 200)

        self.assertEqual(self.client.get("/api/ideologies/religions/").json()["count"], 1)

        deleted = self.client.delete(f"/api/admin/religions/{religion_uuid}/", headers=self.headers)
        self.assertEqual(deleted.status_code, 204)

    def test_country_and_region_lifecycle(self) -> None:
        country = self.client.post(
            "/api/admin/countries/",
            headers=self.headers,
            json={"name_es": "Francia", "name_en": "France", "code2": "FR"},
        )
        self.assertEqual(country.status_code, 201, country.text)
        country_id = country.json()["id"]
        self.assertGreater(country_id, 0)

        region = self.client.post(
            "/api/admin/regions/",
            headers=self.headers,
            json={"country_id": country_id, "name_es": "París", "name_en": "Paris"},
        )
        self.assertEqual(region.status_code, 201, region.text)
        region_id = region.json()["id"]

        listed_countries = self.client.get("/api/admin/countries/", headers=self.headers)
        self.assertEqual(listed_countries.json()["count"], 1)
        listed_regions = self.client.get("/api/admin/regions/", headers=self.headers)
        self.assertEqual(listed_regions.json()["count"], 1)

        updated = self.client.put(
            f"/api/admin/regions/{region_id}/",
            headers=self.headers,
            json={"country_id": country_id, "name_es": "Paris", "name_en": "Paris"},
        )
        self.assertEqual(updated.status_code, 200)

        self.assertEqual(
            self.client.delete(
                f"/api/admin/regions/{region_id}/", headers=self.headers
            ).status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/admin/countries/{country_id}/", headers=self.headers
            ).status_code,
            204,
        )

    def test_ideology_update_and_delete(self) -> None:
        created = self.client.post(
            "/api/admin/ideologies/",
            headers=self.headers,
            json={"name_es": "Comunismo", "name_en": "Communism", "country_ids": [1]},
        )
        self.assertEqual(created.status_code, 201, created.text)
        ideology_uuid = created.json()["uuid"]

        updated = self.client.put(
            f"/api/admin/ideologies/{ideology_uuid}/",
            headers=self.headers,
            json={
                "name_es": "Comunismo",
                "name_en": "Communism",
                "visible": False,
                "color": "#ff0000",
            },
        )
        self.assertEqual(updated.status_code, 200)

        admin_list = self.client.get("/api/admin/ideologies/", headers=self.headers)
        self.assertEqual(admin_list.json()["count"], 2)

        deleted = self.client.delete(
            f"/api/admin/ideologies/{ideology_uuid}/", headers=self.headers
        )
        self.assertEqual(deleted.status_code, 204)

    def test_admin_conditioner_definition(self) -> None:
        created = self.client.put(
            f"/api/admin/ideologies/{IDEOLOGY_UUID}/definitions/conditioner/",
            headers=self.headers,
            json={"conditioner_uuid": "d" * 32, "answer": "catolica"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["answer"], "catolica")

        detail = self.client.get(f"/api/ideologies/{IDEOLOGY_UUID}/")
        self.assertEqual(len(detail.json()["conditioner_definitions"]), 1)

        deleted = self.client.delete(
            f"/api/admin/ideologies/{IDEOLOGY_UUID}/definitions/conditioner/{'d' * 32}/",
            headers=self.headers,
        )
        self.assertEqual(deleted.status_code, 204)

    def test_section_and_axis_deletion(self) -> None:
        section = self.client.post(
            "/api/admin/sections/",
            headers=self.headers,
            json={"name_es": "Temporal", "abstraction_complexity_uuid": COMPLEXITY_UUID},
        )
        section_uuid = section.json()["uuid"]

        axis = self.client.post(
            "/api/admin/axes/",
            headers=self.headers,
            json={
                "section_uuid": section_uuid,
                "name_es": "Eje temporal",
                "left_label_es": "A",
                "right_label_es": "B",
            },
        )
        axis_uuid = axis.json()["uuid"]

        self.assertEqual(
            self.client.delete(f"/api/admin/axes/{axis_uuid}/", headers=self.headers).status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/admin/sections/{section_uuid}/", headers=self.headers
            ).status_code,
            204,
        )

    def test_audit_can_be_filtered_by_entity(self) -> None:
        self.client.post("/api/admin/tags/", headers=self.headers, json={"name_es": "Uno"})
        self.client.post("/api/admin/religions/", headers=self.headers, json={"name_es": "Dos"})

        response = self.client.get("/api/admin/audit/?entity=tag", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(entry["entity"] == "tag" for entry in response.json()["results"]))

    def test_admin_ideology_detail_unknown_returns_empty(self) -> None:
        response = self.client.get(f"/api/admin/ideologies/{'9' * 32}/", headers=self.headers)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {})


if __name__ == "__main__":
    unittest.main()
