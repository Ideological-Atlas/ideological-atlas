from typing import Any

import httpx
import jwt
from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.api.deps import get_client_ip, get_language
from app.api.routing import route_methods
from app.core.config import settings
from app.core.errors import BadRequestError, ForbiddenError, NotFoundError, UnauthorizedError
from app.core.i18n import Language
from app.core.logging import logger
from app.core.security import (
    clear_failed_attempts,
    create_access_token,
    create_refresh_token,
    decode_token,
    is_locked_out,
    register_failed_attempt,
    validate_password_strength,
    verify_password,
)
from app.repositories import users as users_repo
from app.schemas.users import (
    GoogleLoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
)
from app.services import email as email_service

router = APIRouter(tags=["auth"])


def _token_pair(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "access": create_access_token(user["uuid"]),
        "refresh": create_refresh_token(user["uuid"]),
        "user": users_repo.to_me(user),
    }


def _validate_new_password(password: str, user: dict[str, Any] | None, language: Language) -> None:
    errors = validate_password_strength(password, user)
    if errors:
        raise BadRequestError(errors[0], password=errors)


async def read_payload(request: Request) -> dict[str, Any]:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            payload = await request.json()
            return payload if isinstance(payload, dict) else {}
        except ValueError:
            return {}
    form = await request.form()
    return {str(key): str(value) for key, value in form.items()}


@router.post("/api/token/login/")
async def token_login(request: Request, language: Language = Depends(get_language)) -> JSONResponse:
    payload = await read_payload(request)
    identifier = str(payload.get("username") or payload.get("email") or "").strip()
    password = str(payload.get("password") or "")

    if not identifier or not password:
        raise UnauthorizedError(language.text("invalid_credentials"))

    user = users_repo.get_by_email(identifier) or users_repo.get_by_username(identifier)
    lockout_id = f"{identifier}|{get_client_ip(request)}"

    if is_locked_out(lockout_id):
        raise ForbiddenError(language.text("account_locked"))

    if not user or not verify_password(password, user.get("password_hash")):
        register_failed_attempt(lockout_id)
        raise UnauthorizedError(language.text("invalid_credentials"))

    if not user.get("is_active", True):
        raise ForbiddenError(language.text("account_disabled"))

    clear_failed_attempts(lockout_id)
    return JSONResponse(status_code=status.HTTP_200_OK, content=_token_pair(user))


@router.post("/api/token/refresh/")
async def token_refresh(
    request: Request, language: Language = Depends(get_language)
) -> JSONResponse:
    payload = await read_payload(request)
    token = str(payload.get("refresh") or "")

    try:
        decoded = decode_token(token, expected_type="refresh")
    except jwt.PyJWTError as exc:
        raise UnauthorizedError(language.text("token_not_valid")) from exc

    user = users_repo.get_by_uuid(decoded.get("sub", ""))
    if not user or not user.get("is_active", True):
        raise UnauthorizedError(language.text("token_not_valid"))

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"access": create_access_token(user["uuid"]), "refresh": token},
    )


@router.post("/api/token/verify/")
async def token_verify(
    request: Request, language: Language = Depends(get_language)
) -> JSONResponse:
    payload = await read_payload(request)
    token = str(payload.get("token") or "")

    try:
        decode_token(token)
    except jwt.PyJWTError as exc:
        raise UnauthorizedError(language.text("token_not_valid")) from exc

    return JSONResponse(status_code=status.HTTP_200_OK, content={})


@router.post("/api/register/", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest, language: Language = Depends(get_language)
) -> dict[str, Any]:
    email = str(payload.email).strip().lower()
    if users_repo.get_by_email(email):
        raise BadRequestError(language.text("email_exists"), email=[language.text("email_exists")])

    _validate_new_password(
        payload.password, {"email": email, "username": payload.username}, language
    )

    user = users_repo.create_user(
        email=email,
        password=payload.password,
        username=payload.username,
        preferred_language=language.code,
    )

    try:
        email_service.send_email(
            to_email=user["email"],
            template_name="register",
            language=user["preferred_language"],
            context={"verification_token": user["verification_uuid"]},
        )
    except Exception as exc:
        logger.error("Verification email failed for %s: %s", user["email"], exc)

    return _token_pair(user)


def _fetch_google_profile(token: str) -> dict[str, str]:
    try:
        info = google_id_token.verify_oauth2_token(
            token, google_requests.Request(), settings.google_client_id
        )
        return {
            "email": info.get("email", ""),
            "given_name": info.get("given_name", ""),
            "family_name": info.get("family_name", ""),
        }
    except ValueError:
        pass

    response = httpx.get(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5,
    )
    if response.status_code != 200:
        raise ValueError("Invalid Google Token.")

    info = response.json()
    return {
        "email": info.get("email", ""),
        "given_name": info.get("given_name", ""),
        "family_name": info.get("family_name", ""),
    }


@router.post("/api/login/google/")
def google_login(
    payload: GoogleLoginRequest, language: Language = Depends(get_language)
) -> dict[str, Any]:
    try:
        profile = _fetch_google_profile(payload.token)
    except Exception as exc:
        raise BadRequestError(language.text("invalid_google_token")) from exc

    email = (profile.get("email") or "").strip().lower()
    if not email:
        raise BadRequestError(language.text("invalid_google_token"))

    user = users_repo.get_by_email(email)
    if not user:
        user = users_repo.create_user(
            email=email,
            password=None,
            first_name=profile.get("given_name", ""),
            last_name=profile.get("family_name", ""),
            is_verified=True,
            auth_provider="google",
            preferred_language=language.code,
        )
        try:
            email_service.send_email(
                to_email=user["email"],
                template_name="register_google",
                language=user["preferred_language"],
                context={"name": user.get("first_name", "")},
            )
        except Exception as exc:
            logger.error("Google welcome email failed for %s: %s", user["email"], exc)

    if not user.get("is_active", True):
        raise ForbiddenError(language.text("account_disabled"))

    return _token_pair(user)


@route_methods(router, "/api/users/verify/{verification_uuid}/", ["GET", "PUT", "PATCH"])
def verify_user(
    verification_uuid: str, language: Language = Depends(get_language)
) -> dict[str, Any]:
    user = users_repo.get_by_verification_token(verification_uuid)
    if not user:
        raise NotFoundError(language.text("not_found"))

    if user.get("is_verified"):
        raise ForbiddenError(language.text("user_already_verified"))

    updated = users_repo.verify_user(user["uuid"])
    return users_repo.to_me(updated)


@router.post("/api/password/reset/request/")
def password_reset_request(
    payload: PasswordResetRequest, language: Language = Depends(get_language)
) -> dict[str, str]:
    user = users_repo.get_by_email(str(payload.email))
    if user and user.get("is_active", True):
        token = users_repo.initiate_password_reset(user["uuid"], settings.reset_token_ttl_seconds)
        try:
            email_service.send_email(
                to_email=user["email"],
                template_name="reset_password",
                language=user.get("preferred_language") or language.code,
                context={"reset_token": token},
            )
        except Exception as exc:
            logger.error("Reset password email failed for %s: %s", user["email"], exc)

    return {"message": language.text("verification_sent")}


@router.get("/api/password/reset/verify/{uuid}/")
def password_reset_verify(uuid: str, language: Language = Depends(get_language)) -> dict[str, Any]:
    user = users_repo.get_by_reset_token(uuid)
    if not user:
        raise NotFoundError(language.text("not_found"))
    return {"uuid": uuid}


@router.post("/api/password/reset/confirm/{uuid}/")
def password_reset_confirm(
    uuid: str,
    payload: PasswordResetConfirmRequest,
    language: Language = Depends(get_language),
) -> dict[str, str]:
    user = users_repo.get_by_reset_token(uuid)
    if not user:
        raise NotFoundError(language.text("not_found"))

    _validate_new_password(payload.new_password, user, language)
    users_repo.set_password(user["uuid"], payload.new_password)
    users_repo.clear_password_reset(user["uuid"], token=uuid)

    return {"message": language.text("password_reset_done")}
