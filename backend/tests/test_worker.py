import unittest
from datetime import date, timedelta

from tests.support import BaseTestCase, seed_content


class WorkerTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def _backdate_user(self, user: dict, days: int) -> None:
        from app.db.client import table
        from app.db.keys import unverified_status_key, user_key

        created = (date.today() - timedelta(days=days)).isoformat() + "T00:00:00+00:00"
        table().delete(**unverified_status_key(user["created"], user["uuid"]))
        table().update(**user_key(user["uuid"]), values={"created": created})
        table().put({**unverified_status_key(created, user["uuid"]), "user_uuid": user["uuid"]})

    def test_send_verification_reminders(self) -> None:
        from app.repositories import users as users_repo
        from app.worker.handler import handler

        user = users_repo.create_user(email="reminder@example.com", password="Sup3rSecret!")
        self._backdate_user(user, 3)

        result = handler({"action": "send_verification_reminders"})

        self.assertEqual(result["sent"], 1)

    def test_reminders_skip_users_outside_windows(self) -> None:
        from app.repositories import users as users_repo
        from app.worker.handler import handler

        user = users_repo.create_user(email="recent@example.com", password="Sup3rSecret!")
        self._backdate_user(user, 1)

        result = handler({"action": "send_verification_reminders"})

        self.assertEqual(result["sent"], 0)

    def test_delete_unverified_users(self) -> None:
        from app.repositories import users as users_repo
        from app.worker.handler import handler

        user = users_repo.create_user(email="old@example.com", password="Sup3rSecret!")
        self._backdate_user(user, 40)

        result = handler({"action": "delete_unverified_users"})

        self.assertEqual(result["deleted"], 1)
        self.assertIsNone(users_repo.get_by_email("old@example.com"))

    def test_delete_keeps_unverified_users_with_answers(self) -> None:
        from app.repositories import answers as answers_repo
        from app.repositories import users as users_repo
        from app.services.content_cache import get_content
        from app.worker.handler import handler

        user = users_repo.create_user(email="answers@example.com", password="Sup3rSecret!")
        self._backdate_user(user, 40)
        conditioner_uuid = next(iter(get_content().conditioners))
        answers_repo.upsert_conditioner_answer(user["uuid"], conditioner_uuid, "Sí")

        result = handler({"action": "delete_unverified_users"})

        self.assertEqual(result["deleted"], 0)
        self.assertIsNotNone(users_repo.get_by_email("answers@example.com"))

    def test_delete_keeps_recent_users(self) -> None:
        from app.repositories import users as users_repo
        from app.worker.handler import handler

        user = users_repo.create_user(email="fresh@example.com", password="Sup3rSecret!")
        self._backdate_user(user, 10)

        result = handler({"action": "delete_unverified_users"})

        self.assertEqual(result["deleted"], 0)
        self.assertIsNotNone(users_repo.get_by_email("fresh@example.com"))

    def test_delete_skips_verified_users(self) -> None:
        from app.repositories import users as users_repo
        from app.worker.handler import handler

        user = users_repo.create_user(email="verified@example.com", password="Sup3rSecret!")
        self._backdate_user(user, 40)
        users_repo.update_user(user["uuid"], {"is_verified": True})

        result = handler({"action": "delete_unverified_users"})

        self.assertEqual(result["deleted"], 0)

    def test_ses_feedback_suppresses_permanent_bounces(self) -> None:
        import json
        from unittest.mock import MagicMock, patch

        from app.worker.handler import handler

        event = {
            "action": "ses_feedback",
            "Records": [
                {
                    "Sns": {
                        "Message": json.dumps(
                            {
                                "eventType": "Bounce",
                                "bounce": {
                                    "bounceType": "Permanent",
                                    "bouncedRecipients": [{"emailAddress": "bounced@example.com"}],
                                },
                            }
                        )
                    }
                }
            ],
        }

        client = MagicMock()
        with patch("boto3.client", return_value=client):
            result = handler(event)

        self.assertEqual(result["suppressed"], 1)
        client.put_suppressed_destination.assert_called_once_with(
            EmailAddress="bounced@example.com", Reason="BOUNCE"
        )

    def test_complaints_are_suppressed_as_complaints(self) -> None:
        import json
        from unittest.mock import MagicMock, patch

        from app.worker.handler import handler

        message = {
            "eventType": "Complaint",
            "complaint": {"complainedRecipients": [{"emailAddress": "spam@example.com"}]},
        }
        client = MagicMock()
        with patch("boto3.client", return_value=client):
            handler({"Records": [{"Sns": {"Message": json.dumps(message)}}]})

        client.put_suppressed_destination.assert_called_once_with(
            EmailAddress="spam@example.com", Reason="COMPLAINT"
        )

    def test_unknown_action_raises(self) -> None:
        from app.worker.handler import handler

        with self.assertRaises(ValueError):
            handler({"action": "nope"})


if __name__ == "__main__":
    unittest.main()
