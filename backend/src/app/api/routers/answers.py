from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response

from app.api.deps import get_language, optional_user, require_user
from app.core.errors import BadRequestError, NotFoundError
from app.core.i18n import Language
from app.core.pagination import DEFAULT_PAGE_SIZE, paginate
from app.db.keys import normalize_uuid
from app.repositories import answers as answers_repo
from app.repositories import completed as completed_repo
from app.repositories import users as users_repo
from app.schemas.answers import (
    AxisAnswerUpsertRequest,
    BulkAnswersRequest,
    BulkAnswersResponse,
    CompletedAnswerRequest,
    ConditionerAnswerUpsertRequest,
)
from app.services.affinity import AffinityCalculator
from app.services.affinity_payload import build_affinity_payload
from app.services.calculation import CalculationItem
from app.services.content_cache import get_content

router = APIRouter(tags=["answers"])


@router.put("/api/answers/bulk/", response_model=BulkAnswersResponse)
def save_answers(
    payload: BulkAnswersRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, int]:
    user = require_user(request, language)
    return answers_repo.save_many(
        user["uuid"],
        payload.model_dump(exclude={"mode"}),
        get_content(),
        overwrite=payload.mode == "overwrite",
    )


@router.post("/api/answers/axis/{uuid}/", status_code=status.HTTP_201_CREATED)
def upsert_axis_answer(
    uuid: str,
    payload: AxisAnswerUpsertRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    user = require_user(request, language)
    content = get_content()

    axis_uuid = normalize_uuid(uuid)
    if not axis_uuid or axis_uuid not in content.axes:
        raise NotFoundError(language.text("axis_not_found"))

    section_uuid, complexity_uuid = content.axis_definition_complexity(axis_uuid)
    if not section_uuid or not complexity_uuid:
        raise NotFoundError(language.text("axis_not_found"))

    item = answers_repo.upsert_axis_answer(
        user["uuid"],
        axis_uuid,
        section_uuid,
        complexity_uuid,
        payload.model_dump(),
    )
    return answers_repo.serialize_axis_answer(item)


@router.delete("/api/answers/axis/{uuid}/delete/", status_code=status.HTTP_204_NO_CONTENT)
def delete_axis_answer(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    user = require_user(request, language)
    axis_uuid = normalize_uuid(uuid)
    if not axis_uuid:
        raise NotFoundError(language.text("axis_not_found"))

    if not answers_repo.get_axis_answer(user["uuid"], axis_uuid):
        raise NotFoundError(language.text("not_found"))

    answers_repo.delete_axis_answer(user["uuid"], axis_uuid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/answers/axis/{section_uuid}/list/")
def list_axis_answers(
    section_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    user = require_user(request, language)
    identifier = normalize_uuid(section_uuid) or section_uuid

    items = [
        answers_repo.serialize_axis_answer(item)
        for item in answers_repo.list_axis_answers_by_section(user["uuid"], identifier)
    ]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.post("/api/answers/conditioner/{uuid}/", status_code=status.HTTP_201_CREATED)
def upsert_conditioner_answer(
    uuid: str,
    payload: ConditionerAnswerUpsertRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    user = require_user(request, language)
    content = get_content()

    conditioner_uuid = normalize_uuid(uuid)
    if not conditioner_uuid or conditioner_uuid not in content.conditioners:
        raise NotFoundError(language.text("conditioner_not_found"))

    item = answers_repo.upsert_conditioner_answer(user["uuid"], conditioner_uuid, payload.answer)
    return answers_repo.serialize_conditioner_answer(item, language.code)


@router.delete("/api/answers/conditioner/{uuid}/delete/", status_code=status.HTTP_204_NO_CONTENT)
def delete_conditioner_answer(
    uuid: str,
    request: Request,
    language: Language = Depends(get_language),
) -> Response:
    user = require_user(request, language)
    conditioner_uuid = normalize_uuid(uuid)
    if not conditioner_uuid:
        raise NotFoundError(language.text("conditioner_not_found"))

    answers_repo.delete_conditioner_answer(user["uuid"], conditioner_uuid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/answers/conditioner/{complexity_uuid}/list/")
def list_conditioner_answers(
    complexity_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    user = require_user(request, language)
    content = get_content()
    identifier = normalize_uuid(complexity_uuid) or complexity_uuid

    items = [
        answers_repo.serialize_conditioner_answer(item, language.code)
        for item in answers_repo.list_conditioner_answers(user["uuid"])
        if identifier
        in (content.conditioners.get(item["conditioner_uuid"], {}) or {}).get(
            "complexity_uuids", []
        )
    ]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


def visible_author(item: dict[str, Any], reader: dict[str, Any] | None) -> dict[str, Any] | None:
    """Author of a shared result, unless the profile is private and somebody else reads it."""
    user_uuid = item.get("completed_by")
    author = users_repo.get_by_uuid(user_uuid) if user_uuid else None
    if not author:
        return None
    is_owner = reader is not None and reader["uuid"] == author["uuid"]
    return author if is_owner or author.get("is_public") else None


def _serialize_completed(
    item: dict[str, Any], reader: dict[str, Any] | None, language: Language
) -> dict[str, Any]:
    author = visible_author(item, reader)
    return {
        **completed_repo.serialize(item, language.code),
        "completed_by": users_repo.to_simple_user(author) if author else None,
    }


@router.get("/api/answers/completed/latest/")
def latest_completed_answer(
    request: Request, language: Language = Depends(get_language)
) -> dict[str, Any]:
    user = require_user(request, language)
    item = completed_repo.latest_for_user(user["uuid"])
    if not item:
        raise NotFoundError(language.text("completed_answer_not_found"))
    return _serialize_completed(item, user, language)


@router.post("/api/answers/completed/generate/", status_code=status.HTTP_201_CREATED)
def generate_completed_answer(
    request: Request,
    payload: CompletedAnswerRequest | None = None,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    """Freeze a result to share it. Signed-in readers share the answers in their account."""
    user = optional_user(request)
    item = completed_repo.generate_snapshot(
        user["uuid"] if user else None, payload.model_dump() if payload else None
    )
    if not item:
        raise BadRequestError(language.text("anonymous_answers_required"))
    return _serialize_completed(item, user, language)


@router.get("/api/answers/completed/{uuid}/")
def retrieve_completed_answer(
    uuid: str, request: Request, language: Language = Depends(get_language)
) -> dict[str, Any]:
    identifier = normalize_uuid(uuid) or uuid
    item = completed_repo.get_by_uuid(identifier)
    if not item:
        raise NotFoundError(language.text("completed_answer_not_found"))
    return _serialize_completed(item, optional_user(request), language)


def _shared_result(answer_uuid: str, language: Language) -> dict[str, Any]:
    target = completed_repo.get_by_uuid(normalize_uuid(answer_uuid) or answer_uuid)
    if not target:
        raise NotFoundError(language.text("completed_answer_not_found"))
    return target


def _affinity_with(
    target: dict[str, Any],
    source_data: dict[str, CalculationItem],
    user: dict[str, Any] | None,
    language: Language,
) -> dict[str, Any]:
    content = get_content()
    target_data = completed_repo.map_answers_for_calculation(target, content)
    calculation = AffinityCalculator(source_data, target_data).calculate_detailed()

    target_user = visible_author(target, user)

    return build_affinity_payload(
        calculation,
        content,
        language.code,
        "target_user",
        users_repo.to_public_user(target_user) if target_user else None,
    )


@router.get("/api/answers/completed/{target_answer_uuid}/affinity/")
def completed_answer_affinity(
    target_answer_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    source_answer_uuid: str | None = None,
) -> dict[str, Any]:
    content = get_content()
    target = _shared_result(target_answer_uuid, language)
    user = optional_user(request)
    if source_answer_uuid:
        source_identifier = normalize_uuid(source_answer_uuid) or source_answer_uuid
        source_snapshot = completed_repo.get_by_uuid(source_identifier)
        if not source_snapshot:
            raise NotFoundError(language.text("source_answer_not_found"))
        source_data = completed_repo.map_answers_for_calculation(source_snapshot, content)
    else:
        if not user:
            raise BadRequestError(language.text("anonymous_source_required"))
        source_data = answers_repo.map_answers_for_calculation(user["uuid"], content)

    return _affinity_with(target, source_data, user, language)


@router.post("/api/answers/completed/{target_answer_uuid}/affinity/")
def completed_answer_affinity_with_answers(
    target_answer_uuid: str,
    payload: CompletedAnswerRequest,
    request: Request,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    """Compare the answers in the request with a shared result, without storing them."""
    target = _shared_result(target_answer_uuid, language)
    source_data = completed_repo.map_input_for_calculation(payload.model_dump())
    return _affinity_with(target, source_data, optional_user(request), language)


@router.post("/api/answers/completed/{uuid}/copy/", status_code=status.HTTP_201_CREATED)
def copy_completed_answer(
    uuid: str, request: Request, language: Language = Depends(get_language)
) -> dict[str, Any]:
    user = require_user(request, language)
    identifier = normalize_uuid(uuid) or uuid
    item = completed_repo.copy_to_user(identifier, user["uuid"])
    if not item:
        raise NotFoundError(language.text("completed_answer_not_found"))
    return _serialize_completed(item, user, language)
