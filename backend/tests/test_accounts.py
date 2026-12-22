"""Ownership of accounts: usernames, sessions, resets, lockouts, export and deletion."""

import time
import unittest
from unittest.mock import patch

from tests.support import AXIS_UUID, CONDITIONER_UUID, BaseTestCase, seed_content

PASSWORD = "Sup3rSecret!"


class AccountTestCase(BaseTestCase):
    def login(self, identifier: str, password: str = PASSWORD, **headers: str):
        return self.api().post(
            "/api/token/login/",
            json={"username": identifier, "password": password},
            headers=headers,
        )

    def me(self, token: str) -> int:
        return self.api().get("/api/me/", headers=self.auth_headers(token)).status_code


class UsernameOwnershipTestCase(AccountTestCase):
    def register(self, email: str, username: str | None = None):
        body = {"email": email, "password": PASSWORD, "username": username}
        return self.api().post("/api/register/", json=body)

    def test_register_cannot_take_an_existing_username(self) -> None:
        self.assertEqual(self.register("victim@example.com", "victim").status_code, 201)

        stolen = self.register("thief@example.com", "Victim")

        self.assertEqual(stolen.status_code, 400)
        self.assertIn("username", stolen.json())
        self.assertEqual(self.login("victim").json()["user"]["email"], "victim@example.com")
        # The rejected account leaves nothing behind.
        self.assertEqual(self.register("thief@example.com", "thief").status_code, 201)

    def test_simultaneous_registration_keeps_the_first_owner(self) -> None:
        from app.repositories import users as users_repo

        first = users_repo.create_user("one@example.com", PASSWORD, "shared")
        with (
            patch.object(users_repo, "username_available", return_value=True),
            self.assertRaises(users_repo.UsernameTakenError),
        ):
            users_repo.create_user("two@example.com", PASSWORD, "shared")

        self.assertEqual(users_repo.get_by_username("shared")["uuid"], first["uuid"])
        self.assertIsNone(users_repo.get_by_email("two@example.com"))

    def test_changing_username_is_atomic_and_frees_the_old_one(self) -> None:
        from app.repositories import users as users_repo

        user, token = self.create_verified_user("ada@example.com")
        self.create_verified_user("grace@example.com")
        headers = self.auth_headers(token)

        taken = self.api().patch("/api/me/", headers=headers, json={"username": "GRACE"})
        self.assertEqual(taken.status_code, 400)
        self.assertEqual(users_repo.get_by_username("grace")["email"], "grace@example.com")

        changed = self.api().patch("/api/me/", headers=headers, json={"username": "ada.l"})
        self.assertEqual(changed.json()["username"], "ada.l")
        self.assertEqual(users_repo.get_by_username("ada.l")["uuid"], user["uuid"])
        self.assertTrue(users_repo.username_available("ada"))

        recased = self.api().patch("/api/me/", headers=headers, json={"username": "Ada.L"})
        self.assertEqual(recased.json()["username"], "Ada.L")
        self.assertEqual(users_repo.get_by_username("ada.l")["uuid"], user["uuid"])

    def test_username_cannot_look_like_an_email(self) -> None:
        response = self.register("thief@example.com", "victim@example.com")

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.json())

    def test_profile_rejects_invalid_values(self) -> None:
        _, token = self.create_verified_user()
        for body in (
            {"appearance": "neon"},
            {"preferred_language": "xx"},
            {"bio": "x" * 1001},
            {"username": "con espacios"},
        ):
            with self.subTest(body=body):
                response = self.api().patch("/api/me/", headers=self.auth_headers(token), json=body)
                self.assertEqual(response.status_code, 400, response.text)
                self.assertIn(next(iter(body)), response.json())

    def test_bio_can_be_cleared(self) -> None:
        _, token = self.create_verified_user()
        headers = self.auth_headers(token)
        self.api().patch("/api/me/", headers=headers, json={"bio": "Hola"})
        cleared = self.api().patch("/api/me/", headers=headers, json={"bio": None})
        self.assertIsNone(cleared.json()["bio"])


class SessionTestCase(AccountTestCase):
    def test_changing_the_password_closes_the_other_sessions(self) -> None:
        session = self.register_user()
        response = self.api().put(
            "/api/me/password/",
            headers=self.auth_headers(session["access"]),
            json={"current_password": PASSWORD, "new_password": "BrandNewPass5!"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(set(response.json()), {"access", "refresh"})
        self.assertEqual(self.me(session["access"]), 401)
        self.assertEqual(self.me(response.json()["access"]), 200)
        for path, body in (
            ("/api/token/refresh/", {"refresh": session["refresh"]}),
            ("/api/token/verify/", {"token": session["access"]}),
        ):
            self.assertEqual(self.api().post(path, json=body).status_code, 401)

    def test_current_password_is_required_and_checked(self) -> None:
        session = self.register_user()
        headers = self.auth_headers(session["access"])
        for current in (None, "WrongPassword1!"):
            response = self.api().put(
                "/api/me/password/",
                headers=headers,
                json={"current_password": current, "new_password": "BrandNewPass5!"},
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("current_password", response.json())
        self.assertEqual(self.me(session["access"]), 200)

    def test_account_without_password_can_set_one(self) -> None:
        from app.core.security import create_access_token
        from app.repositories import users as users_repo

        user = users_repo.create_user(
            "google@example.com", None, is_verified=True, auth_provider="google"
        )
        headers = self.auth_headers(create_access_token(user["uuid"]))
        self.assertFalse(self.api().get("/api/me/", headers=headers).json()["has_password"])

        response = self.api().put(
            "/api/me/password/", headers=headers, json={"new_password": "BrandNewPass5!"}
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(self.login("google@example.com", "BrandNewPass5!").json()["user"])

    def test_tokens_issued_before_session_versions_still_work(self) -> None:
        import jwt

        from app.core.config import settings

        user, _ = self.create_verified_user()
        old = jwt.encode(
            {"sub": user["uuid"], "token_type": "access", "exp": int(time.time()) + 60},
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        self.assertEqual(self.me(old), 200)


class PasswordResetTestCase(AccountTestCase):
    def reset_token(self) -> str:
        from app.repositories import users as users_repo

        self.api().post("/api/password/reset/request/", json={"email": "user@example.com"})
        return users_repo.get_by_email("user@example.com")["reset_password_uuid"]

    def confirm(self, token: str):
        return self.api().post(
            f"/api/password/reset/confirm/{token}/", json={"new_password": "AnotherSecret9!"}
        )

    def test_expired_token_is_rejected_even_if_the_item_still_exists(self) -> None:
        self.register_user()
        token = self.reset_token()
        with patch("app.repositories.users.time.time", return_value=time.time() + 3600):
            verify = self.api().get(f"/api/password/reset/verify/{token}/")
            confirm = self.confirm(token)
        self.assertEqual((verify.status_code, confirm.status_code), (404, 404))
        self.assertEqual(self.login("user@example.com").status_code, 200)

    def test_a_new_request_replaces_the_previous_token(self) -> None:
        self.register_user()
        first, second = self.reset_token(), self.reset_token()

        self.assertEqual(self.confirm(first).status_code, 404)
        self.assertEqual(self.confirm(second).status_code, 200)
        self.assertEqual(self.confirm(second).status_code, 404)

    def test_reset_closes_open_sessions(self) -> None:
        session = self.register_user()
        self.assertEqual(self.confirm(self.reset_token()).status_code, 200)
        self.assertEqual(self.me(session["access"]), 401)


class GoogleAdoptionTestCase(AccountTestCase):
    def google(self, email: str):
        profile = {"email": email, "given_name": "Ada", "family_name": ""}
        with patch("app.api.routers.auth._fetch_google_profile", return_value=profile):
            return self.api().post("/api/login/google/", json={"token": "fake"})

    def test_unverified_account_loses_the_password_of_whoever_created_it(self) -> None:
        intruder = self.register_user("owner@example.com")

        owner = self.google("owner@example.com")

        self.assertTrue(owner.json()["user"]["is_verified"])
        self.assertFalse(owner.json()["user"]["has_password"])
        self.assertEqual(self.me(owner.json()["access"]), 200)
        self.assertEqual(self.me(intruder["access"]), 401)
        self.assertEqual(self.login("owner@example.com").status_code, 401)

    def test_verified_account_keeps_its_password(self) -> None:
        self.create_verified_user("owner@example.com")
        self.assertEqual(self.google("owner@example.com").status_code, 200)
        self.assertEqual(self.login("owner@example.com").status_code, 200)


class LockoutTestCase(AccountTestCase):
    def test_client_headers_do_not_reset_the_lockout(self) -> None:
        self.register_user()
        for index in range(5):
            address = f"203.0.113.{index}"
            self.login(
                "user@example.com",
                "WrongPassword1!",
                **{"cf-connecting-ip": address, "x-forwarded-for": address},
            )
        response = self.login("user@example.com", **{"cf-connecting-ip": "203.0.113.99"})
        self.assertEqual(response.status_code, 403)

    def test_account_limit_covers_attempts_from_many_addresses(self) -> None:
        from app.core.config import settings

        self.register_user()
        with (
            patch.object(settings, "lockout_max_attempts_per_account", 6),
            patch("app.api.routers.auth.get_client_ip") as client_ip,
        ):
            for index in range(6):
                client_ip.return_value = f"203.0.113.{index}"
                self.login("user@example.com", "WrongPassword1!")
            client_ip.return_value = "198.51.100.1"
            self.assertEqual(self.login("user@example.com").status_code, 403)

    def test_an_expired_window_starts_again(self) -> None:
        from app.core import security

        for _ in range(5):
            security.register_failed_attempt("someone")
        self.assertTrue(security.is_locked_out("someone"))

        later = time.time() + 3600
        with patch("app.core.security.time.time", return_value=later):
            self.assertFalse(security.is_locked_out("someone"))
            self.assertEqual(security.register_failed_attempt("someone"), 1)
            self.assertFalse(security.is_locked_out("someone"))

    def test_source_address_comes_from_api_gateway(self) -> None:
        from mangum import Mangum
        from starlette.requests import Request

        from app.api.deps import get_client_ip

        seen = []

        async def app(scope, receive, send):
            seen.append(get_client_ip(Request(scope)))
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        event = {
            "version": "2.0",
            "routeKey": "$default",
            "rawPath": "/",
            "rawQueryString": "",
            "headers": {"x-forwarded-for": "203.0.113.9", "cf-connecting-ip": "203.0.113.9"},
            "requestContext": {
                "http": {"method": "GET", "path": "/", "sourceIp": "198.51.100.7"},
            },
            "isBase64Encoded": False,
        }
        Mangum(app, lifespan="off")(event, None)
        self.assertEqual(seen, ["198.51.100.7"])


class OwnDataTestCase(AccountTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def prepare(self) -> tuple[dict, str]:
        session = self.register_user()
        headers = self.auth_headers(session["access"])
        self.api().put(
            "/api/answers/bulk/",
            headers=headers,
            json={
                "axis": [{"uuid": AXIS_UUID, "value": 40, "margin_left": 5, "margin_right": 5}],
                "conditioners": [{"uuid": CONDITIONER_UUID, "value": "laica"}],
            },
        )
        shared = self.api().post("/api/answers/completed/generate/", headers=headers)
        self.assertEqual(shared.status_code, 201, shared.text)
        return session, shared.json()["uuid"]

    def test_export_contains_profile_answers_and_shared_results(self) -> None:
        session, shared = self.prepare()
        response = self.api().get("/api/me/export/", headers=self.auth_headers(session["access"]))
        body = response.json()

        self.assertEqual(body["profile"]["email"], "user@example.com")
        self.assertNotIn("password_hash", response.text)
        self.assertEqual(body["answers"]["axis"][0]["value"], 40)
        self.assertEqual(body["answers"]["conditioners"][0]["answer"], "laica")
        self.assertEqual([row["uuid"] for row in body["shared_results"]], [shared])

    def test_delete_removes_every_trace(self) -> None:
        from app.db.client import table

        session, shared = self.prepare()
        response = self.api().request(
            "DELETE",
            "/api/me/",
            headers=self.auth_headers(session["access"]),
            json={"password": PASSWORD, "confirm": session["user"]["username"]},
        )

        self.assertEqual(response.status_code, 204, response.text)
        self.assertEqual(self.api().get(f"/api/answers/completed/{shared}/").status_code, 404)
        self.assertEqual(self.me(session["access"]), 401)
        left = [
            item["pk"]
            for item in table().table.scan()["Items"]
            if session["user"]["uuid"] in str(item)
        ]
        self.assertEqual(left, [])

    def test_delete_asks_for_the_password_and_the_username(self) -> None:
        session, _ = self.prepare()
        headers = self.auth_headers(session["access"])
        name = session["user"]["username"]
        for body, field in (
            ({"password": PASSWORD, "confirm": "otro"}, "confirm"),
            ({"confirm": name}, "password"),
            ({"password": "WrongPassword1!", "confirm": name}, "password"),
        ):
            response = self.api().request("DELETE", "/api/me/", headers=headers, json=body)
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.json())
        self.assertEqual(self.me(session["access"]), 200)

    def test_superuser_cannot_delete_itself(self) -> None:
        user, token = self.create_verified_user(is_superuser=True)
        response = self.api().request(
            "DELETE",
            "/api/me/",
            headers=self.auth_headers(token),
            json={"password": PASSWORD, "confirm": user["username"]},
        )
        self.assertEqual(response.status_code, 403)


class UnexpectedErrorTestCase(BaseTestCase):
    def test_unexpected_errors_are_logged_with_their_traceback(self) -> None:
        with (
            patch("app.api.routers.users.require_user", side_effect=RuntimeError("boom")),
            self.assertLogs("ideological_atlas", level="ERROR") as logs,
        ):
            response = self.api().get("/api/me/?secret=value")
        self.assertEqual(response.status_code, 500)
        self.assertIn("GET /api/me/", logs.output[0])
        self.assertIn("RuntimeError: boom", logs.output[0])
        self.assertNotIn("secret", logs.records[0].getMessage())


if __name__ == "__main__":
    unittest.main()
