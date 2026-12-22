import inspect
import time
from collections.abc import Callable
from typing import Any

import boto3
from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response
from pydantic import BaseModel

from app.api.deps import get_language, require_admin
from app.core.config import settings
from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.i18n import Language
from app.core.pagination import DEFAULT_PAGE_SIZE, paginate
from app.db.client import table
from app.db.keys import (
    axis_key,
    complexity_key,
    conditioner_key,
    country_key,
    ideology_key,
    new_uuid,
    normalize_uuid,
    region_key,
    religion_key,
    section_key,
    tag_key,
)
from app.repositories import content as content_repo
from app.repositories import events as events_repo
from app.repositories import users as users_repo
from app.schemas.admin import (
    AdminStats,
    AdminUserModel,
    AdminUserPage,
    AdminUserUpdateRequest,
    AuditEntryModel,
    AuditPage,
    AxisDefinitionPayload,
    AxisPayload,
    ComplexityPayload,
    ConditionerDefinitionPayload,
    ConditionerPayload,
    ConditionerRulePayload,
    CountryPayload,
    IdeologyPayload,
    RegionPayload,
    ReligionPayload,
    SectionPayload,
    TagPayload,
    UploadUrlRequest,
    partial,
)
from app.services.catalogue import published_entities
from app.services.content_cache import get_content, invalidate_content
from app.services.media import media_url
from app.services.serializers import (
    serialize_axis,
    serialize_axis_definition,
    serialize_complexity,
    serialize_conditioner,
    serialize_conditioner_definition,
    serialize_country,
    serialize_ideology_detail,
    serialize_ideology_list,
    serialize_region,
    serialize_religion,
    serialize_rule,
    serialize_rule_row,
    serialize_section,
    serialize_tag,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _actor(request: Request, language: Language) -> dict[str, Any]:
    actor = require_admin(request, language)
    content_repo.track_changes()
    return actor


def _sent(payload: BaseModel) -> dict[str, Any]:
    """Only the fields present in the request: the others keep their stored value."""
    return payload.model_dump(exclude_unset=True)


def update_routes(
    path: str, model: type[BaseModel]
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register one handler as PUT, which needs the required fields, and as a partial PATCH.

    The handler declares `payload: BaseModel`; each route validates its own model.
    """

    def decorator(handler: Callable[..., Any]) -> Callable[..., Any]:
        signature = inspect.signature(handler)
        for method, body in (("PUT", model), ("PATCH", partial(model))):

            def endpoint(*args: Any, **kwargs: Any) -> Any:
                return handler(*args, **kwargs)

            parameters = [
                item.replace(annotation=body) if name == "payload" else item
                for name, item in signature.parameters.items()
            ]
            endpoint.__signature__ = signature.replace(  # type: ignore[attr-defined]
                parameters=parameters
            )
            name = f"{handler.__name__}_{method.lower()}"
            router.add_api_route(path, endpoint, methods=[method], name=name, operation_id=name)
        return handler

    return decorator


def _existing(request: Request, key: dict[str, str], language: Language) -> None:
    """A partial update has nothing to complete when the resource does not exist."""
    if request.method == "PATCH" and not table().get(**key):
        raise NotFoundError(language.text("not_found"))


def _stored(
    model: type[BaseModel],
    item: dict[str, Any],
    serialized: dict[str, Any],
    *,
    texts: bool = True,
) -> dict[str, Any]:
    """Public form of a record plus the values that its edition form needs.

    The added keys are the ones that the payload accepts, untranslated and with
    media paths as stored. `texts=False` leaves out the long descriptions, which
    only the detail brings.
    """
    stored = {**item, "abstraction_complexity_uuid": item.get("complexity_uuid")}
    for name, field in model.model_fields.items():
        # Both languages of the accepted values are edited through the shown one.
        if name in {"uuid", "id", "accepted_values"}:
            continue
        if not texts and name.startswith("description_"):
            continue
        serialized[name] = stored.get(name, None if field.is_required() else field.get_default())
    return serialized


def _page(
    request: Request,
    items: list[Any],
    limit: int | None,
    offset: int,
) -> dict[str, Any]:
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


def _sorted(items: list[dict[str, Any]], field: str = "name_es") -> list[dict[str, Any]]:
    return sorted(items, key=lambda item: str(item.get(field) or "").lower())


def _audit(actor: dict[str, Any], action: str, entity: str, entity_uuid: str) -> None:
    content_repo.record_audit(actor.get("username"), action, entity, entity_uuid)
    invalidate_content()


@router.get("/audit/", response_model=AuditPage)
def list_audit(
    request: Request,
    language: Language = Depends(get_language),
    entity: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    _actor(request, language)
    items = content_repo.list_audit(entity=entity, limit=limit)
    return {"count": len(items), "results": items}


@router.post("/audit/{id}/revert/", response_model=AuditEntryModel)
def revert_audit(
    id: str, request: Request, language: Language = Depends(get_language)
) -> dict[str, Any]:
    """Undo one change. Answers with the new entry, which can be undone as well."""
    actor = _actor(request, language)
    try:
        entry = content_repo.revert_audit(actor.get("username"), id)
    except content_repo.NotRevertibleError as exc:
        raise BadRequestError(language.text("audit_not_revertible")) from exc
    except content_repo.ChangedLaterError as exc:
        raise ConflictError(language.text("audit_changed_later")) from exc
    if entry is None:
        raise NotFoundError(language.text("not_found"))
    return entry


@router.get("/stats/", response_model=AdminStats)
def resource_stats(
    request: Request,
    language: Language = Depends(get_language),
    days: int = Query(default=30, ge=1, le=365),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    users = users_repo.list_all_users()
    verified = sum(bool(user.get("is_verified")) for user in users)
    since = events_repo.first_day(days)
    published = published_entities(content)
    return {
        "users": {"total": len(users), "verified": verified, "unverified": len(users) - verified},
        "content": {
            "entities": len(published),
            "profiles": sum(
                len(entity.get("published_profile_uuids") or []) for entity in published
            ),
        },
        "events": events_repo.counts_since(since),
        "signups": events_repo.daily(
            (user["created"][:10], 1) for user in users if (user.get("created") or "") >= since
        ),
        "complexities": len(content.complexities),
        "sections": len(content.sections),
        "axes": len(content.axes),
        "conditioners": len(content.conditioners),
        "ideologies": len(content.ideologies),
        "tags": len(content.tags),
        "religions": len(content.religions),
        "countries": len(content.countries),
        "regions": len(content.regions),
    }


@router.get("/users/", response_model=AdminUserPage)
def list_users(
    request: Request,
    language: Language = Depends(get_language),
    q: str = Query(default="", max_length=254),
    cursor: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    _actor(request, language)
    users, next_cursor = users_repo.list_users(q, limit, cursor)
    return {
        "results": [users_repo.to_admin_user(user) for user in users],
        "next_cursor": next_cursor,
    }


def _managed_user(uuid: str, language: Language) -> dict[str, Any]:
    """Account that the panel may change: never an administrator, so never oneself."""
    user = users_repo.get_by_uuid(normalize_uuid(uuid) or uuid)
    if not user:
        raise NotFoundError(language.text("not_found"))
    if user.get("is_superuser"):
        raise ForbiddenError(language.text("superuser_protected"))
    return user


@router.patch("/users/{uuid}/", response_model=AdminUserModel)
def update_user(
    uuid: str,
    payload: AdminUserUpdateRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    user = _managed_user(uuid, language)
    if payload.is_verified and not user.get("is_verified"):
        user = users_repo.verify_user(user["uuid"])
    elif payload.is_verified is False and user.get("is_verified"):
        user = users_repo.update_user(user["uuid"], {"is_verified": False})
    if payload.is_active is not None:
        user = users_repo.update_user(user["uuid"], {"is_active": payload.is_active})
    _audit(actor, "update", "user", user["uuid"])
    return users_repo.to_admin_user(user)


@router.delete("/users/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    uuid: str, request: Request, language: Language = Depends(get_language)
) -> Response:
    actor = _actor(request, language)
    user = _managed_user(uuid, language)
    users_repo.delete_user(user["uuid"])
    _audit(actor, "delete", "user", user["uuid"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/media/upload-url/")
def create_upload_url(
    payload: UploadUrlRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    _actor(request, language)
    extension = payload.filename.rsplit(".", 1)[-1].lower() if "." in payload.filename else "bin"
    key = f"uploads/{int(time.time())}-{new_uuid()}.{extension}"

    client = boto3.client("s3", region_name=settings.aws_region)
    post = client.generate_presigned_post(
        Bucket=settings.media_bucket,
        Key=key,
        Fields={"Content-Type": payload.content_type},
        Conditions=[{"Content-Type": payload.content_type}],
        ExpiresIn=600,
    )

    return {
        "url": post["url"],
        "fields": post["fields"],
        "key": key,
        "public_url": media_url(key),
    }


@router.get("/complexities/")
def list_complexities(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = [
        _stored(ComplexityPayload, item, serialize_complexity(item, language.code))
        for item in content.ordered_complexities
    ]
    return _page(request, items, limit, offset)


@router.post("/complexities/", status_code=status.HTTP_201_CREATED)
def create_complexity(
    payload: ComplexityPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    item = content_repo.put_complexity(payload.model_dump())
    _audit(actor, "create", "complexity", item["uuid"])
    return _stored(ComplexityPayload, item, serialize_complexity(item, language.code))


@update_routes("/complexities/{uuid}/", ComplexityPayload)
def update_complexity(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, complexity_key(identifier), language)
    item = content_repo.put_complexity(_sent(payload), identifier)
    _audit(actor, "update", "complexity", identifier)
    return _stored(ComplexityPayload, item, serialize_complexity(item, language.code))


@router.delete("/complexities/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_complexity(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_entity(complexity_key, identifier)
    _audit(actor, "delete", "complexity", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sections/")
def list_sections(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = [
        _stored(SectionPayload, item, serialize_section(item, language.code, content))
        for item in _sorted(list(content.sections.values()))
    ]
    return _page(request, items, limit, offset)


@router.post("/sections/", status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    item = content_repo.put_section(payload.model_dump())
    _audit(actor, "create", "section", item["uuid"])
    return _stored(
        SectionPayload, item, serialize_section(item, language.code, get_content(force_reload=True))
    )


@update_routes("/sections/{uuid}/", SectionPayload)
def update_section(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, section_key(identifier), language)
    item = content_repo.put_section(_sent(payload), identifier)
    _audit(actor, "update", "section", identifier)
    return _stored(
        SectionPayload, item, serialize_section(item, language.code, get_content(force_reload=True))
    )


@router.delete("/sections/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_entity(section_key, identifier)
    _audit(actor, "delete", "section", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/axes/")
def list_axes(
    request: Request,
    language: Language = Depends(get_language),
    section_uuid: str | None = None,
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = _sorted(list(content.axes.values()))
    if section_uuid:
        identifier = normalize_uuid(section_uuid) or section_uuid
        items = [item for item in items if item.get("section_uuid") == identifier]
    payload = [
        _stored(AxisPayload, item, serialize_axis(item, language.code, content)) for item in items
    ]
    return _page(request, payload, limit, offset)


@router.post("/axes/", status_code=status.HTTP_201_CREATED)
def create_axis(
    payload: AxisPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    data = payload.model_dump()
    data["section_uuid"] = normalize_uuid(data["section_uuid"]) or data["section_uuid"]
    item = content_repo.put_axis(data)
    _audit(actor, "create", "axis", item["uuid"])
    return _stored(
        AxisPayload, item, serialize_axis(item, language.code, get_content(force_reload=True))
    )


@update_routes("/axes/{uuid}/", AxisPayload)
def update_axis(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, axis_key(identifier), language)
    data = _sent(payload)
    if data.get("section_uuid"):
        data["section_uuid"] = normalize_uuid(data["section_uuid"]) or data["section_uuid"]
    item = content_repo.put_axis(data, identifier)
    _audit(actor, "update", "axis", identifier)
    return _stored(
        AxisPayload, item, serialize_axis(item, language.code, get_content(force_reload=True))
    )


@router.delete("/axes/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_axis(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_entity(axis_key, identifier)
    _audit(actor, "delete", "axis", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/conditioners/")
def list_conditioners(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    payload = [
        _stored(ConditionerPayload, item, serialize_conditioner(item, language.code, content))
        for item in _sorted(list(content.conditioners.values()))
    ]
    return _page(request, payload, limit, offset)


@router.post("/conditioners/", status_code=status.HTTP_201_CREATED)
def create_conditioner(
    payload: ConditionerPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    data = payload.model_dump()
    if data.get("source_axis_uuid"):
        data["source_axis_uuid"] = (
            normalize_uuid(data["source_axis_uuid"]) or data["source_axis_uuid"]
        )
    item = content_repo.put_conditioner(data)
    _audit(actor, "create", "conditioner", item["uuid"])
    return _stored(
        ConditionerPayload,
        item,
        serialize_conditioner(item, language.code, get_content(force_reload=True)),
    )


@update_routes("/conditioners/{uuid}/", ConditionerPayload)
def update_conditioner(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, conditioner_key(identifier), language)
    data = _sent(payload)
    if data.get("source_axis_uuid"):
        data["source_axis_uuid"] = (
            normalize_uuid(data["source_axis_uuid"]) or data["source_axis_uuid"]
        )
    item = content_repo.put_conditioner(data, identifier)
    _audit(actor, "update", "conditioner", identifier)
    return _stored(
        ConditionerPayload,
        item,
        serialize_conditioner(item, language.code, get_content(force_reload=True)),
    )


@router.delete("/conditioners/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_conditioner(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_entity(conditioner_key, identifier)
    _audit(actor, "delete", "conditioner", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _rule_values(payload: ConditionerRulePayload, conditioner_uuid: str) -> dict[str, list[str]]:
    """Condition values in both languages, whichever one the panel was using."""
    content = get_content()
    spanish, english = (
        [
            str(content.answer_in(conditioner_uuid, value, code))
            for value in payload.condition_values
        ]
        for code in ("es", "en")
    )
    return {"condition_values": spanish, "condition_values_en": english}


@router.post("/conditioners/{uuid}/rules/", status_code=status.HTTP_201_CREATED)
def create_conditioner_rule(
    uuid: str,
    payload: ConditionerRulePayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    conditioner_uuid = normalize_uuid(uuid) or uuid
    target_uuid = normalize_uuid(payload.conditioner_uuid) or payload.conditioner_uuid
    rule = content_repo.put_rule(
        "conditioner",
        target_uuid,
        conditioner_uuid,
        {
            "name": payload.name,
            "description": payload.description,
            **_rule_values(payload, conditioner_uuid),
        },
    )
    _audit(actor, "create", "conditioner_rule", rule["uuid"])
    return serialize_rule(rule, language.code, get_content(force_reload=True))


@router.post("/sections/{uuid}/rules/", status_code=status.HTTP_201_CREATED)
def create_section_rule(
    uuid: str,
    payload: ConditionerRulePayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    section_uuid = normalize_uuid(uuid) or uuid
    conditioner_uuid = normalize_uuid(payload.conditioner_uuid) or payload.conditioner_uuid
    rule = content_repo.put_rule(
        "section",
        section_uuid,
        conditioner_uuid,
        {
            "name": payload.name,
            "description": payload.description,
            **_rule_values(payload, conditioner_uuid),
        },
    )
    _audit(actor, "create", "section_rule", rule["uuid"])
    return serialize_rule(rule, language.code, get_content(force_reload=True))


@router.post("/axes/{uuid}/rules/", status_code=status.HTTP_201_CREATED)
def create_axis_rule(
    uuid: str,
    payload: ConditionerRulePayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    axis_uuid = normalize_uuid(uuid) or uuid
    conditioner_uuid = normalize_uuid(payload.conditioner_uuid) or payload.conditioner_uuid
    rule = content_repo.put_rule(
        "axis",
        axis_uuid,
        conditioner_uuid,
        {
            "name": payload.name,
            "description": payload.description,
            **_rule_values(payload, conditioner_uuid),
        },
    )
    _audit(actor, "create", "axis_rule", rule["uuid"])
    return serialize_rule(rule, language.code, get_content(force_reload=True))


@router.delete("/conditions/rules/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    kind: str = Query(default="conditioner"),
) -> Response:
    actor = _actor(request, language)
    content_repo.delete_rule(kind, normalize_uuid(uuid) or uuid)
    _audit(actor, "delete", f"{kind}_rule", uuid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/conditions/rules/")
def list_rules(
    request: Request,
    language: Language = Depends(get_language),
    kind: str | None = Query(default=None, pattern="^(axis|section|conditioner)$"),
    owner_uuid: str | None = None,
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = list(content.rules)
    if kind:
        items = [item for item in items if item.get("kind") == kind]
    if owner_uuid:
        identifier = normalize_uuid(owner_uuid) or owner_uuid
        items = [item for item in items if item.get("owner_uuid") == identifier]
    payload = [serialize_rule_row(item, language.code, content) for item in items]
    payload.sort(key=lambda row: (row["kind"] or "", row["owner_name"] or "", row["uuid"]))
    return _page(request, payload, limit, offset)


@router.get("/ideologies/")
def list_ideologies(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = _sorted(list(content.ideologies.values()))
    payload = [
        _stored(
            IdeologyPayload,
            item,
            serialize_ideology_list(item, language.code, content),
            texts=False,
        )
        for item in items
    ]
    return _page(request, payload, limit, offset)


@router.get("/ideologies/{uuid}/")
def get_ideology(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    identifier = normalize_uuid(uuid) or uuid
    ideology = content.ideologies.get(identifier)
    if not ideology:
        raise NotFoundError(language.text("ideology_not_found"))
    detail = serialize_ideology_detail(
        ideology,
        language.code,
        content,
        content_repo.list_axis_definitions(identifier),
        content_repo.list_conditioner_definitions(identifier),
    )
    return _stored(IdeologyPayload, ideology, detail)


@router.post("/ideologies/", status_code=status.HTTP_201_CREATED)
def create_ideology(
    payload: IdeologyPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    data = payload.model_dump()
    data["tag_uuids"] = [normalize_uuid(value) or value for value in data["tag_uuids"]]
    data["religion_uuids"] = [normalize_uuid(value) or value for value in data["religion_uuids"]]
    item = content_repo.put_ideology(data)
    _audit(actor, "create", "ideology", item["uuid"])
    return _stored(
        IdeologyPayload,
        item,
        serialize_ideology_list(item, language.code, get_content(force_reload=True)),
    )


@update_routes("/ideologies/{uuid}/", IdeologyPayload)
def update_ideology(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, ideology_key(identifier), language)
    data = _sent(payload)
    for field in ("tag_uuids", "religion_uuids"):
        if data.get(field):
            data[field] = [normalize_uuid(value) or value for value in data[field]]
    item = content_repo.put_ideology(data, identifier)
    _audit(actor, "update", "ideology", identifier)
    return _stored(
        IdeologyPayload,
        item,
        serialize_ideology_list(item, language.code, get_content(force_reload=True)),
    )


@router.delete("/ideologies/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_ideology(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_ideology(identifier)
    _audit(actor, "delete", "ideology", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/ideologies/{uuid}/definitions/axis/", status_code=status.HTTP_201_CREATED)
def put_axis_definition(
    uuid: str,
    payload: AxisDefinitionPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    ideology_uuid = normalize_uuid(uuid) or uuid
    axis_uuid = normalize_uuid(payload.axis_uuid) or payload.axis_uuid
    item = content_repo.put_axis_definition(ideology_uuid, axis_uuid, payload.model_dump())
    _audit(actor, "upsert", "ideology_axis_definition", item["uuid"])
    return serialize_axis_definition(item, language.code)


@router.delete(
    "/ideologies/{uuid}/definitions/axis/{axis_uuid}/", status_code=status.HTTP_204_NO_CONTENT
)
def delete_axis_definition(
    uuid: str,
    axis_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    ideology_uuid = normalize_uuid(uuid) or uuid
    axis_identifier = normalize_uuid(axis_uuid) or axis_uuid
    content_repo.delete_axis_definition(ideology_uuid, axis_identifier)
    _audit(actor, "delete", "ideology_axis_definition", axis_identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/ideologies/{uuid}/definitions/conditioner/", status_code=status.HTTP_201_CREATED)
def put_conditioner_definition(
    uuid: str,
    payload: ConditionerDefinitionPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    ideology_uuid = normalize_uuid(uuid) or uuid
    conditioner_uuid = normalize_uuid(payload.conditioner_uuid) or payload.conditioner_uuid
    item = content_repo.put_conditioner_definition(ideology_uuid, conditioner_uuid, payload.answer)
    _audit(actor, "upsert", "ideology_conditioner_definition", item["uuid"])
    return serialize_conditioner_definition(item, language.code)


@router.delete(
    "/ideologies/{uuid}/definitions/conditioner/{conditioner_uuid}/",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conditioner_definition(
    uuid: str,
    conditioner_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    ideology_uuid = normalize_uuid(uuid) or uuid
    conditioner_identifier = normalize_uuid(conditioner_uuid) or conditioner_uuid
    content_repo.delete_conditioner_definition(ideology_uuid, conditioner_identifier)
    _audit(actor, "delete", "ideology_conditioner_definition", conditioner_identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/tags/")
def list_tags(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = [
        _stored(TagPayload, item, serialize_tag(item, language.code))
        for item in _sorted(list(content.tags.values()))
    ]
    return _page(request, items, limit, offset)


@router.post("/tags/", status_code=status.HTTP_201_CREATED)
def create_tag(
    payload: TagPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    item = content_repo.put_tag(payload.model_dump())
    _audit(actor, "create", "tag", item["uuid"])
    return _stored(TagPayload, item, serialize_tag(item, language.code))


@update_routes("/tags/{uuid}/", TagPayload)
def update_tag(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, tag_key(identifier), language)
    item = content_repo.put_tag(_sent(payload), identifier)
    _audit(actor, "update", "tag", identifier)
    return _stored(TagPayload, item, serialize_tag(item, language.code))


@router.delete("/tags/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_entity(tag_key, identifier)
    _audit(actor, "delete", "tag", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/religions/")
def list_religions(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = [
        _stored(ReligionPayload, item, serialize_religion(item, language.code))
        for item in _sorted(list(content.religions.values()))
    ]
    return _page(request, items, limit, offset)


@router.post("/religions/", status_code=status.HTTP_201_CREATED)
def create_religion(
    payload: ReligionPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    item = content_repo.put_religion(payload.model_dump())
    _audit(actor, "create", "religion", item["uuid"])
    return _stored(ReligionPayload, item, serialize_religion(item, language.code))


@update_routes("/religions/{uuid}/", ReligionPayload)
def update_religion(
    uuid: str,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    _existing(request, religion_key(identifier), language)
    item = content_repo.put_religion(_sent(payload), identifier)
    _audit(actor, "update", "religion", identifier)
    return _stored(ReligionPayload, item, serialize_religion(item, language.code))


@router.delete("/religions/{uuid}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_religion(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    identifier = normalize_uuid(uuid) or uuid
    content_repo.delete_entity(religion_key, identifier)
    _audit(actor, "delete", "religion", identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/countries/")
def list_countries(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = [
        _stored(CountryPayload, item, serialize_country(item, language.code))
        for item in content.countries.values()
    ]
    items.sort(key=lambda item: item["id"])
    return _page(request, items, limit, offset)


@router.post("/countries/", status_code=status.HTTP_201_CREATED)
def create_country(
    payload: CountryPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    item = content_repo.put_country(payload.model_dump())
    _audit(actor, "create", "country", str(item["id"]))
    return _stored(CountryPayload, item, serialize_country(item, language.code))


@update_routes("/countries/{country_id}/", CountryPayload)
def update_country(
    country_id: int,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    _existing(request, country_key(country_id), language)
    item = content_repo.put_country(_sent(payload), country_id)
    _audit(actor, "update", "country", str(country_id))
    return _stored(CountryPayload, item, serialize_country(item, language.code))


@router.delete("/countries/{country_id}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_country(
    country_id: int,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    content_repo.delete_entity(country_key, country_id)
    _audit(actor, "delete", "country", str(country_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/regions/")
def list_regions(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _actor(request, language)
    content = get_content(force_reload=True)
    items = [
        _stored(RegionPayload, item, serialize_region(item, language.code))
        for item in content.regions.values()
    ]
    items.sort(key=lambda item: item["id"])
    return _page(request, items, limit, offset)


@router.post("/regions/", status_code=status.HTTP_201_CREATED)
def create_region(
    payload: RegionPayload,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    item = content_repo.put_region(payload.model_dump())
    _audit(actor, "create", "region", str(item["id"]))
    return _stored(RegionPayload, item, serialize_region(item, language.code))


@update_routes("/regions/{region_id}/", RegionPayload)
def update_region(
    region_id: int,
    payload: BaseModel,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    actor = _actor(request, language)
    _existing(request, region_key(region_id), language)
    item = content_repo.put_region(_sent(payload), region_id)
    _audit(actor, "update", "region", str(region_id))
    return _stored(RegionPayload, item, serialize_region(item, language.code))


@router.delete("/regions/{region_id}/", status_code=status.HTTP_204_NO_CONTENT)
def delete_region(
    region_id: int,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    actor = _actor(request, language)
    content_repo.delete_entity(region_key, region_id)
    _audit(actor, "delete", "region", str(region_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
