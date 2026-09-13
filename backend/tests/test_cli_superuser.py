import unittest

from tests.support import BaseTestCase


class CreateSuperuserTestCase(BaseTestCase):
    def test_creates_superuser(self) -> None:
        from app.cli.create_superuser import main
        from app.repositories import users as users_repo

        exit_code = main(
            [
                "--email",
                "admin@example.com",
                "--username",
                "admin",
                "--password",
                "Sup3rSecret!",
            ]
        )

        self.assertEqual(exit_code, 0)
        user = users_repo.get_by_email("admin@example.com")
        self.assertTrue(user["is_superuser"])
        self.assertTrue(user["is_verified"])
        self.assertEqual(user["username"], "admin")

    def test_updates_existing_user(self) -> None:
        from app.cli.create_superuser import main
        from app.repositories import users as users_repo

        users_repo.create_user(
            email="admin@example.com", password="OldPassword1!", is_verified=False
        )

        exit_code = main(
            [
                "--email",
                "admin@example.com",
                "--username",
                "admin",
                "--password",
                "Sup3rSecret!",
            ]
        )

        self.assertEqual(exit_code, 0)
        user = users_repo.get_by_email("admin@example.com")
        self.assertTrue(user["is_superuser"])
        self.assertTrue(user["is_verified"])

    def test_requires_credentials(self) -> None:
        from app.cli.create_superuser import main

        self.assertEqual(main(["--email", "", "--password", ""]), 1)


if __name__ == "__main__":
    unittest.main()
