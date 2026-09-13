import unittest

from app.services import email as email_service
from tests.support import BaseTestCase


class EmailRenderingTestCase(BaseTestCase):
    def test_renders_register_template_in_both_languages(self) -> None:
        subject_es, html_es = email_service.render_email(
            "register", "es", {"verification_token": "abc123"}
        )
        subject_en, html_en = email_service.render_email(
            "register", "en", {"verification_token": "abc123"}
        )

        self.assertIn("Verifica tu cuenta", subject_es)
        self.assertIn("Verify your Ideological Atlas account", subject_en)
        self.assertIn("/verify/abc123", html_es)
        self.assertIn("/verify/abc123", html_en)

    def test_renders_reset_password_template(self) -> None:
        subject, html = email_service.render_email(
            "reset_password", "es", {"reset_token": "token123"}
        )

        self.assertIn("Restablecimiento", subject)
        self.assertIn("/reset-password/token123", html)

    def test_unknown_language_falls_back_to_spanish(self) -> None:
        subject, _ = email_service.render_email("register", "de", {"verification_token": "abc"})
        self.assertIn("Verifica tu cuenta", subject)

    def test_missing_template_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            email_service.render_email("does_not_exist", "es", {})

    def test_send_email_uses_ses(self) -> None:
        result = email_service.send_email(
            to_email="someone@example.com",
            template_name="register_google",
            language="es",
            context={},
        )

        self.assertEqual(result["provider"], "ses")
        self.assertTrue(result["message_id"])


if __name__ == "__main__":
    unittest.main()
