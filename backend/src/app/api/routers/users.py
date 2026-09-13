from typing import Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_language, require_user
from app.api.routing import route_methods
from app.core.errors import BadRequestError
from app.core.i18n import Language
from app.core.security import validate_password_strength
from app.repositories import users as users_repo
from app.schemas.users import MeUpdateRequest, UserSetPasswordRequest

router = APIRouter(tags=["users"])


@router.get("/api/me/")
def get_me(request: Request, language: Language = Depends(get_language)) -> dict[str, Any]:
    return users_repo.to_me(require_user(request, language))


@route_methods(router, "/api/me/", ["PUT", "PATCH"])
def update_me(
    payload: MeUpdateRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    user = require_user(request, language)
    values = payload.model_dump(exclude_unset=True)

    new_username = values.pop("username", None)
    if new_username and new_username != user.get("username"):
        conflict = users_repo.get_by_username(new_username)
        if conflict and conflict["uuid"] != user["uuid"]:
            message = "That username is already taken."
            raise BadRequestError(message, username=[message])
        users_repo.change_username(user["uuid"], new_username)

    if values:
        users_repo.update_user(user["uuid"], values)

    return users_repo.to_me(users_repo.get_by_uuid(user["uuid"]) or user)


@route_methods(router, "/api/me/password/", ["PUT", "PATCH"])
def set_password(
    payload: UserSetPasswordRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    user = require_user(request, language)
    errors = validate_password_strength(payload.password, user)
    if errors:
        raise BadRequestError(errors[0], password=errors)

    users_repo.set_password(user["uuid"], payload.password)
    return users_repo.to_me(users_repo.get_by_uuid(user["uuid"]) or user)
