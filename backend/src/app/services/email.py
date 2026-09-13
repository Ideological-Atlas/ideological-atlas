import json
import smtplib
import time
from email.message import EmailMessage
from functools import lru_cache
from pathlib import Path
from typing import Any

import boto3
from jinja2 import Environment, FileSystemLoader, TemplateNotFound

from app.core.config import settings
from app.core.logging import logger
from app.services.theme import theme

PACKAGE_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_TEMPLATES_DIR = PROJECT_DIR / "templates" / "emails"
LOCALES_DIR = PACKAGE_DIR / "locales"


@lru_cache
def get_environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(DEFAULT_TEMPLATES_DIR)),
        autoescape=True,
    )


@lru_cache
def get_locale(language: str) -> dict[str, Any]:
    candidates = [LOCALES_DIR / f"{language}.json", LOCALES_DIR / "es.json"]
    for path in candidates:
        if path.exists():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            return loaded if isinstance(loaded, dict) else {}
    return {}


def render_email(template_name: str, language: str, context: dict[str, Any]) -> tuple[str, str]:
    environment = get_environment()
    translations = get_locale(language)
    template_path = f"{template_name}/content.html"

    try:
        template = environment.get_template(template_path)
    except TemplateNotFound as exc:
        raise FileNotFoundError(f"Template not found: {template_path}") from exc

    final_context = {
        "site_url": settings.base_site_url.rstrip("/"),
        "project_name": settings.project_name,
        "t": translations,
        "year": time.gmtime().tm_year,
        "theme": theme,
        **context,
    }

    html = template.render(final_context)

    subject_block = getattr(template, "blocks", {}).get("subject")
    if subject_block is not None:
        subject = "".join(subject_block(template.new_context(final_context))).strip()
    else:
        subject = translations.get("base", {}).get("subject_prefix", "Notification")

    return subject, html


def _send_via_ses(to_email: str, subject: str, html: str) -> dict[str, Any]:
    client = boto3.client("sesv2", region_name=settings.aws_region)
    payload: dict[str, Any] = {
        "FromEmailAddress": f"{settings.ses_from_name} <{settings.ses_from_email}>",
        "Destination": {"ToAddresses": [to_email]},
        "Content": {
            "Simple": {
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {"Html": {"Data": html, "Charset": "UTF-8"}},
            }
        },
    }
    if settings.ses_configuration_set:
        payload["ConfigurationSetName"] = settings.ses_configuration_set

    response = client.send_email(**payload)
    return {"message_id": response.get("MessageId"), "provider": "ses"}


def _send_via_smtp(to_email: str, subject: str, html: str) -> dict[str, Any]:
    message = EmailMessage()
    message["From"] = f"{settings.ses_from_name} <{settings.ses_from_email}>"
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content("This email requires an HTML capable client.")
    message.add_alternative(html, subtype="html")

    with smtplib.SMTP(settings.local_smtp_host, settings.local_smtp_port, timeout=5) as smtp:
        smtp.send_message(message)
    return {"message_id": "local", "provider": "smtp"}


def send_email(
    to_email: str,
    template_name: str,
    language: str = "es",
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    subject, html = render_email(template_name, language, context or {})

    try:
        if settings.ses_use_local_smtp:
            result = _send_via_smtp(to_email, subject, html)
        else:
            result = _send_via_ses(to_email, subject, html)
        logger.info("Email '%s' sent to %s", template_name, to_email)
        return result
    except Exception as exc:
        logger.error("Failed to send email '%s' to %s: %s", template_name, to_email, exc)
        raise
