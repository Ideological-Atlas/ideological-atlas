from typing import Any

import jwt
from fastapi import Request

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.i18n import Language, resolve_language
from app.core.security import decode_token
from app.repositories import users as users_repo


def get_language(request: Request) -> Language:
    return resolve_language(request.headers.get("accept-language"))


def get_bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization") or ""
    if not header.lower().startswith("bearer "):
        return None
    token = header[7:].strip()
    return token or None


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("cf-connecting-ip")
    if forwarded:
        return forwarded.strip()

    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()

    return request.client.host if request.client else "unknown"


def optional_user(request: Request) -> dict[str, Any] | None:
    token = get_bearer_token(request)
    if not token:
        return None

    try:
        payload = decode_token(token, expected_type="access")
    except jwt.PyJWTError:
        return None

    user = users_repo.get_by_uuid(payload.get("sub", ""))
    if not user or not user.get("is_active", True):
        return None
    return user


def require_user(request: Request, language: Language) -> dict[str, Any]:
    user = optional_user(request)
    if not user:
        raise UnauthorizedError(language.text("not_authenticated"))
    return user


def require_verified(user: dict[str, Any], language: Language) -> dict[str, Any]:
    if not user.get("is_verified"):
        raise ForbiddenError(language.text("verify_required"))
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
