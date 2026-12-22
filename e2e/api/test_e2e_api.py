import json
import os
import time
import unittest
import urllib.error
import urllib.request
import uuid
from typing import Any

API_BASE_URL = os.environ.get("E2E_API_BASE_URL", "http://localhost:3141").rstrip("/")
MAILPIT_URL = os.environ.get("E2E_MAILPIT_URL", "http://localhost:8025").rstrip("/")
ADMIN_EMAIL = os.environ.get("E2E_ADMIN_EMAIL", "admin@ideologicalatlas.com")
ADMIN_PASSWORD = os.environ.get("E2E_ADMIN_PASSWORD", "adminadmin")


def request(
    method: str,
    path: str,
    payload: Any = None,
    token: str | None = None,
    language: str = "es",
) -> tuple[int, Any]:
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json", "Accept-Language": language}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(f"{API_BASE_URL}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            body = response.read().decode()
            return response.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as error:
        body = error.read().decode()
        try:
            return error.code, json.loads(body) if body else {}
        except json.JSONDecodeError:
            return error.code, body


def mailpit_messages(recipient: str) -> list[dict[str, Any]]:
    with urllib.request.urlopen(f"{MAILPIT_URL}/api/v1/messages", timeout=10) as response:
        payload = json.loads(response.read().decode())

    messages = payload.get("messages", [])
    return [
        message
        for message in messages
        if recipient.lower() in json.dumps(message.get("To", [])).lower()
    ]


def mailpit_body(message_id: str) -> str:
    with urllib.request.urlopen(f"{MAILPIT_URL}/api/v1/message/{message_id}", timeout=10) as response:
        payload = json.loads(response.read().decode())
    return payload.get("HTML") or payload.get("Text") or ""


def wait_for_email(recipient: str, timeout: float = 20.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        messages = mailpit_messages(recipient)
        if messages:
            return messages[0]
        time.sleep(0.5)
    raise AssertionError(f"No email arrived for {recipient}")


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


class E2EBaseTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        status, payload = request("GET", "/api/health/")
        if status != 200:
            raise unittest.SkipTest(
                f"The backend does not answer on {API_BASE_URL} (status {status}). "
                "Run 'make dev' before the E2E suite."
            )
        cls.health = payload

    def register_and_verify(self, prefix: str = "e2e") -> tuple[str, str, str]:
        email = unique_email(prefix)
        password = "Sup3rSecret!"

        status, payload = request(
            "POST", "/api/register/", {"email": email, "password": password}
        )
        self.assertEqual(status, 201, payload)
        token = payload["access"]

        message = wait_for_email(email)
        body = mailpit_body(message["ID"])
        verification_token = body.split("/verify/")[1].split('"')[0].split("<")[0].strip()

        status, _ = request("PATCH", f"/api/users/verify/{verification_token}/")
        self.assertEqual(status, 200)

        return email, password, token


class ContentE2ETestCase(E2EBaseTestCase):
    def test_health(self) -> None:
        self.assertEqual(self.health.get("status"), "ok")

    def test_structure_is_seeded(self) -> None:
        status, complexities = request("GET", "/api/structure/complexities/")
        self.assertEqual(status, 200)
        self.assertGreater(complexities["count"], 0)

        complexity_uuid = complexities["results"][0]["uuid"]
        status, sections = request("GET", f"/api/structure/sections/{complexity_uuid}/")
        self.assertEqual(status, 200)
        self.assertGreater(sections["count"], 0)

        section_uuid = sections["results"][0]["uuid"]
        status, axes = request("GET", f"/api/structure/sections/{section_uuid}/axes/")
        self.assertEqual(status, 200)
        self.assertGreater(axes["count"], 0)

        status, conditioners = request(
            "GET", f"/api/structure/conditioners/{complexity_uuid}/aggregated/"
        )
        self.assertEqual(status, 200)

    def test_ideology_catalog_and_detail(self) -> None:
        status, listing = request("GET", "/api/ideologies/")
        self.assertEqual(status, 200)
        self.assertGreater(listing["count"], 0)

        ideology_uuid = listing["results"][0]["uuid"]
        status, detail = request("GET", f"/api/ideologies/{ideology_uuid}/")
        self.assertEqual(status, 200)
        self.assertEqual(detail["uuid"], ideology_uuid)
        self.assertGreater(len(detail["axis_definitions"]), 0)

    def test_frontend_client_calls_resolve(self) -> None:
        endpoints = [
            "/api/geography/countries/",
            "/api/geography/regions/",
            "/api/ideologies/tags/",
            "/api/ideologies/religions/",
        ]
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                status, _ = request("GET", endpoint)
                self.assertEqual(status, 200)

    def test_english_localisation(self) -> None:
        status, spanish = request("GET", "/api/structure/complexities/", language="es")
        _, english = request("GET", "/api/structure/complexities/", language="en")

        self.assertEqual(status, 200)
        self.assertTrue(english["results"])
        self.assertNotEqual(spanish["results"][0]["name"], "")


class AuthE2ETestCase(E2EBaseTestCase):
    def test_register_verify_and_login(self) -> None:
        email, password, token = self.register_and_verify("auth")

        status, me = request("GET", "/api/me/", token=token)
        self.assertEqual(status, 200)
        self.assertTrue(me["is_verified"])

        status, payload = request(
            "POST", "/api/token/login/", {"username": email, "password": password}
        )
        self.assertEqual(status, 200)
        self.assertIn("access", payload)

    def test_wrong_password_returns_401(self) -> None:
        email, _, _ = self.register_and_verify("wrong")
        status, _ = request(
            "POST", "/api/token/login/", {"username": email, "password": "DefinitelyWrong1!"}
        )
        self.assertEqual(status, 401)

    def test_password_reset_flow(self) -> None:
        email, _, _ = self.register_and_verify("reset")

        status, _ = request("POST", "/api/password/reset/request/", {"email": email})
        self.assertEqual(status, 200)

        message = wait_for_email(email)
        body = mailpit_body(message["ID"])
        reset_token = body.split("/reset-password/")[1].split('"')[0].split("<")[0].strip()

        status, _ = request("GET", f"/api/password/reset/verify/{reset_token}/")
        self.assertEqual(status, 200)

        status, _ = request(
            "POST",
            f"/api/password/reset/confirm/{reset_token}/",
            {"new_password": "BrandNewPass9!"},
        )
        self.assertEqual(status, 200)

        status, _ = request(
            "POST", "/api/token/login/", {"username": email, "password": "BrandNewPass9!"}
        )
        self.assertEqual(status, 200)

    def test_refresh_and_verify_tokens(self) -> None:
        email, password, _ = self.register_and_verify("refresh")
        _, tokens = request(
            "POST", "/api/token/login/", {"username": email, "password": password}
        )

        status, refreshed = request(
            "POST", "/api/token/refresh/", {"refresh": tokens["refresh"]}
        )
        self.assertEqual(status, 200)
        self.assertIn("access", refreshed)

        status, _ = request("POST", "/api/token/verify/", {"token": refreshed["access"]})
        self.assertEqual(status, 200)

    def test_anonymous_cannot_read_profile(self) -> None:
        status, _ = request("GET", "/api/me/")
        self.assertEqual(status, 401)

    def test_unverified_user_cannot_answer(self) -> None:
        email = unique_email("unverified")
        status, payload = request(
            "POST", "/api/register/", {"email": email, "password": "Sup3rSecret!"}
        )
        self.assertEqual(status, 201)

        _, listing = request("GET", "/api/ideologies/")
        complexity = request("GET", "/api/structure/complexities/")[1]["results"][0]["uuid"]
        sections = request("GET", f"/api/structure/sections/{complexity}/")[1]["results"]
        axes = request("GET", f"/api/structure/sections/{sections[0]['uuid']}/axes/")[1]["results"]

        status, _ = request(
            "POST",
            f"/api/answers/axis/{axes[0]['uuid']}/",
            {"value": 10},
            token=payload["access"],
        )
        self.assertEqual(status, 403)


class AnswersAndAffinityE2ETestCase(E2EBaseTestCase):
    def _first_axis(self) -> tuple[str, str]:
        complexity = request("GET", "/api/structure/complexities/")[1]["results"][0]["uuid"]
        sections = request("GET", f"/api/structure/sections/{complexity}/")[1]["results"]
        axes = request("GET", f"/api/structure/sections/{sections[0]['uuid']}/axes/")[1]["results"]
        return sections[0]["uuid"], axes[0]["uuid"]

    def test_answer_lifecycle_and_snapshot(self) -> None:
        _, _, token = self.register_and_verify("answers")
        section_uuid, axis_uuid = self._first_axis()

        status, created = request(
            "POST",
            f"/api/answers/axis/{axis_uuid}/",
            {"value": 42, "margin_left": 5, "margin_right": 5},
            token=token,
        )
        self.assertEqual(status, 201, created)

        status, listed = request(
            "GET", f"/api/answers/axis/{section_uuid}/list/", token=token
        )
        self.assertEqual(status, 200)
        self.assertTrue(
            any(item["axis_uuid"] == axis_uuid for item in listed["results"]),
            listed,
        )

        status, snapshot = request("POST", "/api/answers/completed/generate/", token=token)
        self.assertEqual(status, 201, snapshot)
        self.assertGreaterEqual(len(snapshot["answers"]["axis"]), 1)

        status, latest = request("GET", "/api/answers/completed/latest/", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(latest["uuid"], snapshot["uuid"])

        status, retrieved = request("GET", f"/api/answers/completed/{snapshot['uuid']}/")
        self.assertEqual(status, 200)

        status, _ = request(
            "DELETE", f"/api/answers/axis/{axis_uuid}/delete/", token=token
        )
        self.assertEqual(status, 204)

    def test_conditioner_answers_and_affinity(self) -> None:
        _, _, token = self.register_and_verify("affinity")
        _, axis_uuid = self._first_axis()

        request(
            "POST",
            f"/api/answers/axis/{axis_uuid}/",
            {"value": 80, "margin_left": 0, "margin_right": 0},
            token=token,
        )

        listing = request("GET", "/api/ideologies/")[1]["results"]
        ideology_uuid = listing[0]["uuid"]

        status, affinity = request(
            "GET", f"/api/ideologies/{ideology_uuid}/affinity/", token=token
        )
        self.assertEqual(status, 200, affinity)
        self.assertIsNotNone(affinity["target_ideology"])
        self.assertIn("total_affinity", affinity)
        self.assertIn("complexities", affinity)

    def test_compare_two_snapshots_and_copy(self) -> None:
        _, _, first_token = self.register_and_verify("snapshot-a")
        _, _, second_token = self.register_and_verify("snapshot-b")
        _, axis_uuid = self._first_axis()

        request(
            "POST",
            f"/api/answers/axis/{axis_uuid}/",
            {"value": 60, "margin_left": 0, "margin_right": 0},
            token=first_token,
        )
        first = request("POST", "/api/answers/completed/generate/", token=first_token)[1]

        request(
            "POST",
            f"/api/answers/axis/{axis_uuid}/",
            {"value": 20, "margin_left": 0, "margin_right": 0},
            token=second_token,
        )
        second = request("POST", "/api/answers/completed/generate/", token=second_token)[1]

        status, comparison = request(
            "GET",
            f"/api/answers/completed/{second['uuid']}/affinity/?source_answer_uuid={first['uuid']}",
        )
        self.assertEqual(status, 200, comparison)
        self.assertIn("total_affinity", comparison)

        status, _ = request(
            "POST", f"/api/answers/completed/{first['uuid']}/copy/", token=second_token
        )
        self.assertEqual(status, 201)

    def test_anonymous_can_generate_and_read_snapshot(self) -> None:
        _, axis_uuid = self._first_axis()

        status, snapshot = request(
            "POST",
            "/api/answers/completed/generate/",
            {
                "axis": [
                    {"uuid": axis_uuid, "value": 30, "margin_left": 0, "margin_right": 0}
                ],
                "conditioners": [],
            },
        )
        self.assertEqual(status, 201, snapshot)
        self.assertIsNone(snapshot["completed_by"])

        status, retrieved = request("GET", f"/api/answers/completed/{snapshot['uuid']}/")
        self.assertEqual(status, 200)
        self.assertEqual(retrieved["uuid"], snapshot["uuid"])


class ProfileE2ETestCase(E2EBaseTestCase):
    def test_update_profile_and_password(self) -> None:
        email, password, token = self.register_and_verify("profile")

        status, updated = request(
            "PATCH",
            "/api/me/",
            {"bio": "Hola E2E", "appearance": "dark", "is_public": True},
            token=token,
        )
        self.assertEqual(status, 200, updated)
        self.assertEqual(updated["bio"], "Hola E2E")
        self.assertTrue(updated["is_public"])

        status, _ = request(
            "PUT",
            "/api/me/password/",
            {"current_password": password, "new_password": "AnotherSecret7!"},
            token=token,
        )
        self.assertEqual(status, 200)

        status, _ = request(
            "POST", "/api/token/login/", {"username": email, "password": "AnotherSecret7!"}
        )
        self.assertEqual(status, 200)


class AdminE2ETestCase(E2EBaseTestCase):
    def _admin_token(self) -> str:
        status, payload = request(
            "POST",
            "/api/token/login/",
            {"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        if status != 200:
            self.skipTest(
                "No superuser configured. Run 'make superuser' before the E2E suite."
            )
        return payload["access"]

    def test_admin_can_manage_content_and_audit(self) -> None:
        token = self._admin_token()
        name = f"E2E-{uuid.uuid4().hex[:8]}"

        status, created = request(
            "POST", "/api/admin/tags/", {"name_es": name, "name_en": name}, token=token
        )
        self.assertEqual(status, 201, created)
        tag_uuid = created["uuid"]

        status, listed = request("GET", "/api/admin/tags/?limit=500", token=token)
        self.assertEqual(status, 200)
        self.assertTrue(any(item["uuid"] == tag_uuid for item in listed["results"]))

        status, _ = request(
            "PUT",
            f"/api/admin/tags/{tag_uuid}/",
            {"name_es": f"{name}-editado", "name_en": name},
            token=token,
        )
        self.assertEqual(status, 200)

        status, audit = request("GET", "/api/admin/audit/?entity=tag", token=token)
        self.assertEqual(status, 200)
        self.assertTrue(any(entry["entity_uuid"] == tag_uuid for entry in audit["results"]))

        status, _ = request("DELETE", f"/api/admin/tags/{tag_uuid}/", token=token)
        self.assertEqual(status, 204)

    def test_admin_permissions_are_enforced(self) -> None:
        _, _, user_token = self.register_and_verify("not-admin")

        status, _ = request("GET", "/api/admin/tags/", token=user_token)
        self.assertEqual(status, 403)

        status, _ = request("GET", "/api/admin/tags/")
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
