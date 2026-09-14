from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response

from app.api.deps import get_language, optional_user, require_admin
from app.core.errors import BadRequestError, NotFoundError
from app.core.i18n import Language
from app.core.pagination import DEFAULT_PAGE_SIZE, paginate
from app.db.keys import normalize_uuid
from app.repositories import completed as completed_repo
from app.repositories import content as content_repo
from app.services.affinity import AffinityCalculator
from app.services.affinity_payload import build_affinity_payload
from app.services.content_cache import get_content, localized
from app.services.serializers import (
    serialize_axis_definition,
    serialize_conditioner_definition,
    serialize_ideology_detail,
    serialize_ideology_list,
    serialize_religion,
    serialize_tag,
    serialize_target_ideology,
)

router = APIRouter(tags=["ideologies"])


def _get_ideology(ideology_uuid: str) -> tuple[str, dict[str, Any]]:
    identifier = normalize_uuid(ideology_uuid)
    content = get_content()
    if not identifier or identifier not in content.ideologies:
        raise NotFoundError("Ideology not found.")
    return identifier, content.ideologies[identifier]


@router.get("/api/ideologies/")
def list_ideologies(
    request: Request,
    language: Language = Depends(get_language),
    search: str | None = None,
    country: int | None = None,
    region: int | None = None,
    religion: str | None = None,
    tag: str | None = None,
    tipo: str | None = None,
    alcance: str | None = None,
    epoca: str | None = None,
    parent: str | None = None,
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    items = content.ideology_index()

    if country is not None:
        items = [item for item in items if country in item.get("country_ids", [])]
    if region is not None:
        items = [item for item in items if region in item.get("region_ids", [])]
    if religion:
        religion_uuid = normalize_uuid(religion)
        items = [item for item in items if religion_uuid in item.get("religion_uuids", [])]
    if tag:
        tag_uuid = normalize_uuid(tag)
        items = [item for item in items if tag_uuid in item.get("tag_uuids", [])]
    for query, field in ((tipo, "tipo"), (alcance, "alcance"), (epoca, "epoca")):
        if not query:
            continue
        accepted = {value.strip().lower() for value in query.split(",") if value.strip()}
        if accepted:
            items = [item for item in items if str(item.get(field, "")).lower() in accepted]
    if parent:
        parent_uuid = normalize_uuid(parent)
        items = [item for item in items if item.get("parent_uuid") == parent_uuid]

    if search:
        needle = search.strip().lower()
        fields = (
            "name",
            "description_supporter",
            "description_detractor",
            "description_neutral",
        )

        def matches(item: dict[str, Any]) -> bool:
            return any(
                needle in str(localized(item, field, language.code) or "").lower()
                for field in fields
            )

        items = [item for item in items if matches(item)]

    payload = [serialize_ideology_list(item, language.code, content) for item in items]
    count = len(payload)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, payload[offset : offset + page_size], count, limit, offset)


@router.get("/api/ideologies/tags/")
def list_tags(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    items = [serialize_tag(item, language.code) for item in content.tags.values()]
    items.sort(key=lambda item: (item["name"] or "").lower())
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.get("/api/ideologies/religions/")
def list_religions(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    items = [serialize_religion(item, language.code) for item in content.religions.values()]
    items.sort(key=lambda item: (item["name"] or "").lower())
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


def _source_data(
    request: Request, language: Language, source_answer_uuid: str | None
) -> dict[str, Any]:
    content = get_content()

    if source_answer_uuid:
        identifier = normalize_uuid(source_answer_uuid) or source_answer_uuid
        snapshot = completed_repo.get_by_uuid(identifier)
        if not snapshot:
            raise NotFoundError(language.text("source_answer_not_found"))
        return completed_repo.map_answers_for_calculation(snapshot, content)

    user = optional_user(request)
    if user:
        from app.repositories import answers as answers_repo

        return answers_repo.map_answers_for_calculation(user["uuid"], content)

    raise BadRequestError(language.text("anonymous_source_required"))


@router.get("/api/ideologies/{ideology_uuid}/affinity/")
def ideology_affinity(
    ideology_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    source_answer_uuid: str | None = None,
) -> dict[str, Any]:
    identifier, ideology = _get_ideology(ideology_uuid)
    content = get_content()

    source_data = _source_data(request, language, source_answer_uuid)
    target_data = content_repo.map_ideology_for_calculation(identifier, content)

    calculation = AffinityCalculator(source_data, target_data).calculate_detailed()
    return build_affinity_payload(
        calculation,
        content,
        language.code,
        "target_ideology",
        serialize_target_ideology(ideology, language.code),
    )


@router.get("/api/ideologies/{ideology_uuid}/definitions/axis/")
def list_axis_definitions(
    ideology_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    identifier, _ = _get_ideology(ideology_uuid)
    definitions = content_repo.list_axis_definitions(identifier)
    items = [serialize_axis_definition(item) for item in definitions]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.post(
    "/api/ideologies/{ideology_uuid}/definitions/axis/{axis_uuid}/",
    status_code=status.HTTP_201_CREATED,
)
async def upsert_axis_definition_with_body(
    ideology_uuid: str,
    axis_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    from app.schemas.answers import AxisAnswerUpsertRequest

    require_admin(request, language)
    identifier, _ = _get_ideology(ideology_uuid)
    content = get_content()

    axis_identifier = normalize_uuid(axis_uuid)
    if not axis_identifier or axis_identifier not in content.axes:
        raise NotFoundError(language.text("axis_not_found"))

    body = await request.json()
    payload = AxisAnswerUpsertRequest(**body).model_dump()
    return serialize_axis_definition(
        content_repo.put_axis_definition(identifier, axis_identifier, payload)
    )


@router.delete(
    "/api/ideologies/{ideology_uuid}/definitions/axis/{axis_uuid}/delete/",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_axis_definition(
    ideology_uuid: str,
    axis_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    require_admin(request, language)
    identifier, _ = _get_ideology(ideology_uuid)
    axis_identifier = normalize_uuid(axis_uuid)
    if axis_identifier:
        content_repo.delete_axis_definition(identifier, axis_identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/ideologies/{ideology_uuid}/definitions/conditioner/")
def list_conditioner_definitions(
    ideology_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    identifier, _ = _get_ideology(ideology_uuid)
    definitions = content_repo.list_conditioner_definitions(identifier)
    items = [serialize_conditioner_definition(item) for item in definitions]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.post(
    "/api/ideologies/{ideology_uuid}/definitions/conditioner/{conditioner_uuid}/",
    status_code=status.HTTP_201_CREATED,
)
async def upsert_conditioner_definition(
    ideology_uuid: str,
    conditioner_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    require_admin(request, language)
    identifier, _ = _get_ideology(ideology_uuid)
    content = get_content()

    conditioner_identifier = normalize_uuid(conditioner_uuid)
    if not conditioner_identifier or conditioner_identifier not in content.conditioners:
        raise NotFoundError(language.text("conditioner_not_found"))

    body = await request.json()
    answer = str(body.get("answer") or "")
    return serialize_conditioner_definition(
        content_repo.put_conditioner_definition(identifier, conditioner_identifier, answer)
    )


@router.delete(
    "/api/ideologies/{ideology_uuid}/definitions/conditioner/{conditioner_uuid}/delete/",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conditioner_definition(
    ideology_uuid: str,
    conditioner_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    require_admin(request, language)
    identifier, _ = _get_ideology(ideology_uuid)
    conditioner_identifier = normalize_uuid(conditioner_uuid)
    if conditioner_identifier:
        content_repo.delete_conditioner_definition(identifier, conditioner_identifier)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/ideologies/{uuid}/")
def ideology_detail(uuid: str, language: Language = Depends(get_language)) -> dict[str, Any]:
    identifier, ideology = _get_ideology(uuid)
    content = get_content()

    axis_definitions = content_repo.list_axis_definitions(identifier)
    conditioner_definitions = content_repo.list_conditioner_definitions(identifier)

    return serialize_ideology_detail(
        ideology,
        language.code,
        content,
        axis_definitions,
        conditioner_definitions,
    )
