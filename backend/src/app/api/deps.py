from typing import Any

import jwt
from fastapi import Request, Response

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.i18n import Language, resolve_language
from app.core.security import decode_token, is_current_session
from app.repositories import users as users_repo


def get_language(request: Request) -> Language:
    return resolve_language(request.headers.get("accept-language"))


def public_response(response: Response) -> None:
    """Let browsers and proxies share, for a short time, a reading that is the same for all."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=300"
    response.headers["Vary"] = "Accept-Language"


def get_bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization") or ""
    if not header.lower().startswith("bearer "):
        return None
    token = header[7:].strip()
    return token or None


def get_client_ip(request: Request) -> str:
    """Address that opened the connection, as reported by API Gateway.

    Mangum fills it from `requestContext.http.sourceIp`. Forwarding headers are
    ignored on purpose: the client writes them, and nothing in front of the API
    overwrites them.
    """
    return request.client.host if request.client else "unknown"


def user_from_token(token: str, expected_type: str | None = None) -> dict[str, Any] | None:
    """Owner of a token that is still valid for the current session version."""
    try:
        payload = decode_token(token, expected_type=expected_type)
    except jwt.PyJWTError:
        return None

    user = users_repo.get_by_uuid(payload.get("sub", ""))
    if not user or not user.get("is_active", True) or not is_current_session(payload, user):
        return None
    return user


def optional_user(request: Request) -> dict[str, Any] | None:
    token = get_bearer_token(request)
    return user_from_token(token, "access") if token else None


def require_user(request: Request, language: Language) -> dict[str, Any]:
    user = optional_user(request)
    if not user:
        raise UnauthorizedError(language.text("not_authenticated"))
    return user


def require_superuser(user: dict[str, Any], language: Language) -> dict[str, Any]:
    if not user.get("is_superuser"):
        raise ForbiddenError(language.text("forbidden"))
    return user


def require_admin(request: Request, language: Language) -> dict[str, Any]:
    user = require_user(request, language)
    if not user.get("is_superuser"):
        raise ForbiddenError(language.text("forbidden"))
    return user
