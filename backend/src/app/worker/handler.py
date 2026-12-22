import time
from datetime import date, timedelta
from typing import Any, Literal

from app.cli.catalogue import build
from app.core.config import settings
from app.core.logging import logger
from app.repositories import answers as answers_repo
from app.repositories import completed as completed_repo
from app.repositories import users as users_repo
from app.services import email as email_service

REMINDER_DAYS = {
    3: "registration_reminder_3_days",
    7: "registration_reminder_7_days",
    30: "registration_reminder_30_days",
}


def _today() -> date:
    return date.fromtimestamp(time.time())


def send_verification_reminders() -> dict[str, Any]:
    sent = 0
    for days_ago, template_name in REMINDER_DAYS.items():
        target_day = (_today() - timedelta(days=days_ago)).isoformat()
        for user in users_repo.list_unverified_created_on(target_day):
            if not user.get("verification_uuid"):
                continue
            try:
                email_service.send_email(
                    to_email=user["email"],
                    template_name=template_name,
                    language=user.get("preferred_language") or "es",
                    context={"verification_token": user["verification_uuid"]},
                )
                sent += 1
            except Exception as exc:
                logger.error("Reminder %s failed for %s: %s", template_name, user["uuid"], exc)
    return {"sent": sent}


def _has_answers(user_uuid: str) -> bool:
    return bool(
        answers_repo.list_axis_answers(user_uuid)
        or answers_repo.list_conditioner_answers(user_uuid)
        or completed_repo.latest_for_user(user_uuid)
    )


def delete_unverified_users() -> dict[str, Any]:
    """Remove the accounts that nobody confirmed nor used.

    Answers can be saved before verifying the email, and that email may never have
    arrived, so an account with answers is kept.
    """
    cutoff = (_today() - timedelta(days=31)).isoformat()
    deleted = 0
    for user in users_repo.list_unverified_before(cutoff):
        if _has_answers(user["uuid"]):
            continue
        email = user.get("email")
        language = user.get("preferred_language") or "es"
        username = user.get("username")
        users_repo.delete_user(user["uuid"])
        deleted += 1
        if not email:
            continue
        try:
            email_service.send_email(
                to_email=email,
                template_name="user_deleted_due_no_verification",
                language=language,
                context={"username": username},
            )
        except Exception as exc:
            logger.error("Deletion notice failed for user %s: %s", user["uuid"], exc)
    return {"deleted": deleted}


def handle_ses_feedback(event: dict[str, Any]) -> dict[str, Any]:
    import boto3

    suppressed = 0
    for record in event.get("Records", []):
        message = record.get("Sns", {}).get("Message")
        if not message:
            continue
        import json

        payload = json.loads(message)
        event_type = payload.get("eventType") or payload.get("notificationType")
        addresses: list[str] = []
        reason: Literal["BOUNCE", "COMPLAINT"] = (
            "COMPLAINT" if event_type == "Complaint" else "BOUNCE"
        )

        if event_type == "Bounce" and payload.get("bounce", {}).get("bounceType") == "Permanent":
            addresses = [
                entry["emailAddress"] for entry in payload["bounce"].get("bouncedRecipients", [])
            ]
        elif event_type == "Complaint":
            addresses = [
                entry["emailAddress"]
                for entry in payload["complaint"].get("complainedRecipients", [])
            ]

        if not addresses:
            continue

        client = boto3.client("sesv2", region_name=settings.aws_region)
        for address in addresses:
            client.put_suppressed_destination(EmailAddress=address, Reason=reason)
            suppressed += 1

    return {"suppressed": suppressed}


def handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    event = event or {}
    action = event.get("action")

    if not action and any("Sns" in record for record in event.get("Records", [])):
        action = "ses_feedback"
    if not action:
        action = "send_verification_reminders"

    if action == "send_verification_reminders":
        return send_verification_reminders()
    if action == "delete_unverified_users":
        return delete_unverified_users()
    if action == "build_catalogue":
        return {"status": build()}
    if action == "ses_feedback":
        return handle_ses_feedback(event)

    raise ValueError(f"Unknown action: {action}")
