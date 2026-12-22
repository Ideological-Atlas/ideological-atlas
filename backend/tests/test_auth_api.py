import unittest

from tests.support import BaseTestCase


class RegisterTestCase(BaseTestCase):
    def test_register_returns_tokens_and_unverified_user(self) -> None:
        payload = self.register_user()

        self.assertIn("access", payload)
        self.assertIn("refresh", payload)
        self.assertEqual(payload["user"]["email"], "user@example.com")
        self.assertEqual(payload["user"]["username"], "user")
        self.assertFalse(payload["user"]["is_verified"])
        self.assertEqual(payload["user"]["auth_provider"], "internal")

    def test_register_derives_username_from_email_and_resolves_collisions(self) -> None:
        first = self.api().post(
            "/api/register/",
            json={"email": "Ada.Lovelace@example.com", "password": "Sup3rSecret!"},
        )
        second = self.api().post(
            "/api/register/",
            json={"email": "ada_lovelace@example.net", "password": "Sup3rSecret!"},
        )
        numeric = self.api().post(
            "/api/register/",
            json={"email": "user@another.example", "password": "Sup3rSecret!"},
        )
        numeric_collision = self.api().post(
            "/api/register/",
            json={"email": "user+second@another.example", "password": "Sup3rSecret!"},
        )

        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(numeric.status_code, 201, numeric.text)
        self.assertEqual(numeric_collision.status_code, 201, numeric_collision.text)
        self.assertEqual(first.json()["user"]["username"], "adalovelace")
        self.assertEqual(second.json()["user"]["username"], "alovelace")
        self.assertEqual(numeric.json()["user"]["username"], "user")
        self.assertEqual(numeric_collision.json()["user"]["username"], "user2")

    def test_register_duplicate_email_returns_400(self) -> None:
        self.register_user()
        response = self.api().post(
            "/api/register/",
            json={"email": "user@example.com", "password": "Sup3rSecret!"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())

    def test_register_weak_password_returns_400(self) -> None:
        response = self.api().post(
            "/api/register/", json={"email": "weak@example.com", "password": "1234567"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.json())

    def test_register_invalid_email_returns_400(self) -> None:
        response = self.api().post(
            "/api/register/", json={"email": "not-an-email", "password": "Sup3rSecret!"}
        )

        self.assertEqual(response.status_code, 400)


class LoginTestCase(BaseTestCase):
    def test_login_with_email(self) -> None:
        self.register_user()
        response = self.api().post(
            "/api/token/login/",
            json={"username": "user@example.com", "password": "Sup3rSecret!"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("access", response.json())
        self.assertEqual(response.json()["user"]["email"], "user@example.com")

    def test_login_with_username(self) -> None:
        payload = self.register_user()
        username = payload["user"]["username"]

        response = self.api().post(
            "/api/token/login/", json={"username": username, "password": "Sup3rSecret!"}
        )

        self.assertEqual(response.status_code, 200, response.text)

    def test_login_invalid_password_returns_401(self) -> None:
        self.register_user()
        response = self.api().post(
            "/api/token/login/",
            json={"username": "user@example.com", "password": "WrongPassword1!"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("message", response.json())

    def test_lockout_after_max_attempts(self) -> None:
        from app.core.config import settings

        self.register_user()
        client = self.api()

        for _ in range(settings.lockout_max_attempts):
            client.post(
                "/api/token/login/",
                json={"username": "user@example.com", "password": "WrongPassword1!"},
            )

        response = client.post(
            "/api/token/login/",
            json={"username": "user@example.com", "password": "Sup3rSecret!"},
        )

        self.assertEqual(response.status_code, 403)

    def test_refresh_token_returns_new_access(self) -> None:
        payload = self.register_user()
        response = self.api().post("/api/token/refresh/", json={"refresh": payload["refresh"]})

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())

    def test_refresh_with_invalid_token_returns_401(self) -> None:
        response = self.api().post("/api/token/refresh/", json={"refresh": "invalid"})
        self.assertEqual(response.status_code, 401)

    def test_verify_token_endpoint(self) -> None:
        payload = self.register_user()

        ok = self.api().post("/api/token/verify/", json={"token": payload["access"]})
        bad = self.api().post("/api/token/verify/", json={"token": "invalid"})

        self.assertEqual(ok.status_code, 200)
        self.assertEqual(bad.status_code, 401)


class VerifyUserTestCase(BaseTestCase):
    def test_verify_user_with_token(self) -> None:
        from app.repositories import users as users_repo

        self.register_user()
        user = users_repo.get_by_email("user@example.com")
        self.assertIsNotNone(user)

        response = self.api().patch(f"/api/users/verify/{user['verification_uuid']}/")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["is_verified"])

        refreshed = users_repo.get_by_email("user@example.com")
        self.assertTrue(refreshed["is_verified"])
        self.assertIsNone(refreshed["verification_uuid"])

    def test_verify_twice_answers_the_same(self) -> None:
        from app.repositories import users as users_repo

        self.register_user()
        user = users_repo.get_by_email("user@example.com")

        self.api().patch(f"/api/users/verify/{user['verification_uuid']}/")
        response = self.api().patch(f"/api/users/verify/{user['verification_uuid']}/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_verified"])

    def test_verify_unknown_token_returns_404(self) -> None:
        response = self.api().patch("/api/users/verify/unknown-token/")
        self.assertEqual(response.status_code, 404)


class PasswordResetTestCase(BaseTestCase):
    def test_full_reset_flow(self) -> None:
        from app.repositories import users as users_repo

        self.register_user()
        client = self.api()

        request_response = client.post(
            "/api/password/reset/request/", json={"email": "user@example.com"}
        )
        self.assertEqual(request_response.status_code, 200)

        user = users_repo.get_by_email("user@example.com")
        token = user["reset_password_uuid"]
        self.assertTrue(token)

        verify_response = client.get(f"/api/password/reset/verify/{token}/")
        self.assertEqual(verify_response.status_code, 200)

        confirm_response = client.post(
            f"/api/password/reset/confirm/{token}/", json={"new_password": "AnotherSecret9!"}
        )
        self.assertEqual(confirm_response.status_code, 200, confirm_response.text)

        login = client.post(
            "/api/token/login/",
            json={"username": "user@example.com", "password": "AnotherSecret9!"},
        )
        self.assertEqual(login.status_code, 200)

    def test_reset_request_for_unknown_email_is_silent(self) -> None:
        response = self.api().post(
            "/api/password/reset/request/", json={"email": "nobody@example.com"}
        )
        self.assertEqual(response.status_code, 200)

    def test_reset_verify_unknown_token_returns_404(self) -> None:
        response = self.api().get("/api/password/reset/verify/unknown/")
        self.assertEqual(response.status_code, 404)


class GoogleLoginTestCase(BaseTestCase):
    def test_google_login_creates_verified_user(self) -> None:
        from unittest.mock import patch

        with patch(
            "app.api.routers.auth._fetch_google_profile",
            return_value={
                "email": "google@example.com",
                "given_name": "Ada",
                "family_name": "Lovelace",
            },
        ):
            response = self.api().post("/api/login/google/", json={"token": "fake"})

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["user"]["is_verified"])
        self.assertEqual(body["user"]["auth_provider"], "google")
        self.assertEqual(body["user"]["first_name"], "Ada")
        self.assertEqual(body["user"]["username"], "adalovelace")

    def test_google_username_uses_short_variant_when_base_is_taken(self) -> None:
        self.register_user(email="ada.lovelace@example.com")

        from unittest.mock import patch

        with patch(
            "app.api.routers.auth._fetch_google_profile",
            return_value={
                "email": "google@example.com",
                "given_name": "Ada",
                "family_name": "Lovelace",
            },
        ):
            response = self.api().post("/api/login/google/", json={"token": "fake"})

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["username"], "alovelace")

    def test_google_username_falls_back_to_email(self) -> None:
        from unittest.mock import patch

        with patch(
            "app.api.routers.auth._fetch_google_profile",
            return_value={
                "email": "ada.lovelace@example.com",
                "given_name": "",
                "family_name": "",
            },
        ):
            response = self.api().post("/api/login/google/", json={"token": "fake"})

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["username"], "adalovelace")

    def test_google_username_removes_accents(self) -> None:
        from unittest.mock import patch

        with patch(
            "app.api.routers.auth._fetch_google_profile",
            return_value={
                "email": "accented@example.com",
                "given_name": "Áda",
                "family_name": "Lövelace",
            },
        ):
            response = self.api().post("/api/login/google/", json={"token": "fake"})

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["username"], "adalovelace")

    def test_google_login_returns_existing_user(self) -> None:
        from unittest.mock import patch

        with patch(
            "app.api.routers.auth._fetch_google_profile",
            return_value={"email": "google@example.com", "given_name": "Ada", "family_name": ""},
        ):
            first = self.api().post("/api/login/google/", json={"token": "fake"})
            second = self.api().post("/api/login/google/", json={"token": "fake"})

        self.assertEqual(first.json()["user"]["uuid"], second.json()["user"]["uuid"])

    def test_google_login_invalid_token_returns_400(self) -> None:
        from unittest.mock import patch

        with patch("app.api.routers.auth._fetch_google_profile", side_effect=ValueError("bad")):
            response = self.api().post("/api/login/google/", json={"token": "fake"})

        self.assertEqual(response.status_code, 400)

    def test_google_login_accepts_token_from_our_client(self) -> None:
        from unittest.mock import Mock, patch

        from app.api.routers import auth as auth_module
        from app.core.config import settings

        tokeninfo = Mock(status_code=200)
        tokeninfo.json.return_value = {
            "aud": settings.google_client_id,
            "email_verified": "true",
            "email": "google-audience@example.com",
        }
        userinfo = Mock(status_code=200)
        userinfo.json.return_value = {
            "email": "google-audience@example.com",
            "given_name": "Ada",
            "family_name": "Lovelace",
        }

        with patch.object(auth_module.httpx, "get", side_effect=[tokeninfo, userinfo]) as http_get:
            response = self.api().post("/api/login/google/", json={"token": "access-token"})

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["email"], "google-audience@example.com")
        self.assertEqual(
            http_get.call_args_list[0].kwargs["params"], {"access_token": "access-token"}
        )

    def test_google_login_rejects_token_from_another_client(self) -> None:
        from unittest.mock import Mock, patch

        from app.api.routers import auth as auth_module
        from app.core.config import settings

        tokeninfo = Mock(status_code=200)
        tokeninfo.json.return_value = {
            "aud": f"{settings.google_client_id}-another",
            "email_verified": "true",
            "email": "google-audience@example.com",
        }

        with patch.object(auth_module.httpx, "get", side_effect=[tokeninfo]):
            response = self.api().post("/api/login/google/", json={"token": "access-token"})

        self.assertEqual(response.status_code, 400, response.text)

    def test_google_login_rejects_unverified_email(self) -> None:
        from unittest.mock import Mock, patch

        from app.api.routers import auth as auth_module
        from app.core.config import settings

        tokeninfo = Mock(status_code=200)
        tokeninfo.json.return_value = {
            "aud": settings.google_client_id,
            "email_verified": "false",
            "email": "google-audience@example.com",
        }

        with patch.object(auth_module.httpx, "get", side_effect=[tokeninfo]):
            response = self.api().post("/api/login/google/", json={"token": "access-token"})

        self.assertEqual(response.status_code, 400, response.text)

    def test_google_login_rejects_expired_access_token(self) -> None:
        from unittest.mock import Mock, patch

        from app.api.routers import auth as auth_module

        tokeninfo = Mock(status_code=400)
        tokeninfo.json.return_value = {"error": "invalid_token"}

        with patch.object(auth_module.httpx, "get", side_effect=[tokeninfo]):
            response = self.api().post("/api/login/google/", json={"token": "expired"})

        self.assertEqual(response.status_code, 400, response.text)


class MeTestCase(BaseTestCase):
    def test_me_requires_authentication(self) -> None:
        self.assertEqual(self.api().get("/api/me/").status_code, 401)

    def test_me_returns_profile(self) -> None:
        user, token = self.create_verified_user()
        response = self.api().get("/api/me/", headers=self.auth_headers(token))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["uuid"], user["uuid"])
        self.assertEqual(response.json()["is_verified"], True)

    def test_update_me(self) -> None:
        _, token = self.create_verified_user()
        response = self.api().patch(
            "/api/me/",
            headers=self.auth_headers(token),
            json={"bio": "Hola", "appearance": "dark", "is_public": True},
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["bio"], "Hola")
        self.assertTrue(response.json()["is_public"])

    def test_update_me_username_conflict(self) -> None:
        _, token = self.create_verified_user(email="first@example.com")
        second, _ = self.create_verified_user(email="second@example.com")

        response = self.api().patch(
            "/api/me/",
            headers=self.auth_headers(token),
            json={"username": second["username"]},
        )

        self.assertEqual(response.status_code, 400)

    def test_set_password(self) -> None:
        _, token = self.create_verified_user(email="setpass@example.com")
        response = self.api().put(
            "/api/me/password/",
            headers=self.auth_headers(token),
            json={"current_password": "Sup3rSecret!", "new_password": "BrandNewPass5!"},
        )

        self.assertEqual(response.status_code, 200, response.text)

        login = self.api().post(
            "/api/token/login/",
            json={"username": "setpass@example.com", "password": "BrandNewPass5!"},
        )
        self.assertEqual(login.status_code, 200)


if __name__ == "__main__":
    unittest.main()
