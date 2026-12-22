from typing import Any

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import Response

from app.api.deps import get_language, require_user
from app.api.routers.auth import session_tokens
from app.api.routing import route_methods
from app.core.errors import BadRequestError, ForbiddenError
from app.core.i18n import Language
from app.core.security import (
    clear_failed_attempts,
    is_locked_out,
    register_failed_attempt,
    validate_password_strength,
    verify_password,
)
from app.repositories import answers as answers_repo
from app.repositories import completed as completed_repo
from app.repositories import users as users_repo
from app.schemas.users import (
    AccountDeleteRequest,
    MeModel,
    MeUpdateRequest,
    PasswordChangeRequest,
    SessionTokensModel,
)

router = APIRouter(tags=["users"])


@router.get("/api/me/", response_model=MeModel)
def get_me(request: Request, language: Language = Depends(get_language)) -> dict[str, Any]:
    return users_repo.to_me(require_user(request, language))


@route_methods(router, "/api/me/", ["PUT", "PATCH"], response_model=MeModel)
def update_me(
    payload: MeUpdateRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    user = require_user(request, language)
    values = payload.model_dump(exclude_unset=True)

    new_username = (values.pop("username", None) or "").strip()
    if new_username and new_username != user.get("username"):
        if not users_repo.is_valid_username(new_username):
            message = language.text("username_invalid")
            raise BadRequestError(message, username=[message])
        try:
            users_repo.change_username(user["uuid"], new_username)
        except users_repo.UsernameTakenError as exc:
            message = language.text("username_taken")
            raise BadRequestError(message, username=[message]) from exc

    if values:
        users_repo.update_user(user["uuid"], values)

    return users_repo.to_me(users_repo.get_by_uuid(user["uuid"]) or user)


@router.delete("/api/me/", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    payload: AccountDeleteRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    user = require_user(request, language)
    if user.get("is_superuser"):
        raise ForbiddenError(language.text("superuser_protected"))
    if payload.confirm.strip().lower() != str(user.get("username") or "").lower():
        message = language.text("confirm_username")
        raise BadRequestError(message, confirm=[message])
    _check_password(user, payload.password, "password", language)

    users_repo.delete_user(user["uuid"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/me/export/")
def export_me(request: Request, language: Language = Depends(get_language)) -> dict[str, Any]:
    """Everything stored about the account, in one document."""
    user = require_user(request, language)
    return {
        "profile": {**users_repo.to_me(user), "last_modified": user.get("modified")},
        "answers": {
            "axis": [
                {
                    **answers_repo.serialize_axis_answer(item),
                    "created": item.get("created"),
                    "modified": item.get("modified"),
                }
                for item in answers_repo.list_axis_answers(user["uuid"])
            ],
            "conditioners": [
                {
                    **answers_repo.serialize_conditioner_answer(item),
                    "created": item.get("created"),
                    "modified": item.get("modified"),
                }
                for item in answers_repo.list_conditioner_answers(user["uuid"])
            ],
        },
        "shared_results": [
            completed_repo.serialize(item) for item in completed_repo.list_for_user(user["uuid"])
        ],
    }


def _check_password(
    user: dict[str, Any], password: str | None, field: str, language: Language
) -> None:
    """Ask for the password again before a change that a stolen session must not make."""
    if not user.get("password_hash"):
        return
    if not password:
        message = language.text("current_password_required")
        raise BadRequestError(message, **{field: [message]})

    attempts_id = f"password|{user['uuid']}"
    if is_locked_out(attempts_id):
        raise ForbiddenError(language.text("account_locked"))
    if not verify_password(password, user["password_hash"]):
        register_failed_attempt(attempts_id)
        message = language.text("current_password_wrong")
        raise BadRequestError(message, **{field: [message]})
    clear_failed_attempts(attempts_id)


@route_methods(router, "/api/me/password/", ["PUT", "PATCH"], response_model=SessionTokensModel)
def set_password(
    payload: PasswordChangeRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    user = require_user(request, language)
    _check_password(user, payload.current_password, "current_password", language)
    errors = validate_password_strength(payload.new_password, user)
    if errors:
        raise BadRequestError(errors[0], new_password=errors)

    # The change closes every open session, so this one gets fresh tokens.
    return session_tokens(users_repo.set_password(user["uuid"], payload.new_password))
