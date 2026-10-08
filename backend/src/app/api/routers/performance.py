from typing import Any

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_language, optional_user, require_user, require_verified
from app.core.errors import NotFoundError
from app.core.i18n import Language
from app.db.keys import normalize_uuid
from app.repositories import answers as answers_repo
from app.repositories import completed as completed_repo
from app.repositories import content as content_repo
from app.schemas.performance import (
    AffinityBatchRequest,
    AffinityBatchResponse,
    DiscoveryAffinityRequest,
    DiscoveryAffinityResponse,
    PersonalAnswers,
    StructureBootstrap,
)
from app.services.affinity import AffinityCalculator
from app.services.content_cache import Content, get_content
from app.services.serializers import (
    serialize_axis,
    serialize_complexity,
    serialize_conditioner,
    serialize_section,
)

router = APIRouter(tags=["performance"])


def private_response(response: Response) -> None:
    # Application caches have bounded freshness. HTTP intermediaries must not extend it.
    response.headers["Cache-Control"] = "private, no-store"


@router.get(
    "/api/structure/bootstrap/",
    response_model=StructureBootstrap,
    operation_id="structureBootstrap",
)
def structure_bootstrap(
    request: Request, response: Response, language: Language = Depends(get_language)
) -> dict[str, Any]:
    private_response(response)
    content = get_content()
    user = optional_user(request)
    complexities = (
        content.ordered_complexities
        if user and user.get("is_superuser")
        else content.visible_complexities()
    )
    sections = {item["uuid"]: content.sections_of(item["uuid"]) for item in complexities}
    return {
        "version": content.version,
        "complexities": [serialize_complexity(item, language.code) for item in complexities],
        "sections": {
            uuid: [serialize_section(item, language.code, content) for item in items]
            for uuid, items in sections.items()
        },
        "axes": {
            section["uuid"]: [
                serialize_axis(item, language.code, content)
                for item in content.axes_of(section["uuid"])
            ]
            for items in sections.values()
            for section in items
        },
        "conditioners": {
            item["uuid"]: [
                serialize_conditioner(cond, language.code, content)
                for cond in content.conditioners_of(item["uuid"])
            ]
            for item in complexities
        },
    }


@router.get("/api/answers/me/", response_model=PersonalAnswers, operation_id="personalAnswers")
def personal_answers(
    request: Request, response: Response, language: Language = Depends(get_language)
) -> dict[str, Any]:
    private_response(response)
    user = require_verified(require_user(request, language), language)
    return {
        "axis": [
            answers_repo.serialize_axis_answer(item)
            for item in answers_repo.list_axis_answers(user["uuid"])
        ],
        "conditioners": [
            answers_repo.serialize_conditioner_answer(item)
            for item in answers_repo.list_conditioner_answers(user["uuid"])
        ],
    }


def source_answers(
    payload: AffinityBatchRequest | DiscoveryAffinityRequest,
    request: Request,
    language: Language,
    content: Content,
) -> dict[str, Any]:
    if payload.answers is not None:
        return completed_repo.map_answers_for_calculation(
            {"answers": payload.answers.model_dump()}, content
        )
    if payload.source_answer_uuid:
        identifier = normalize_uuid(payload.source_answer_uuid) or payload.source_answer_uuid
        source = completed_repo.get_by_uuid(identifier)
        if source is None:
            raise NotFoundError(language.text("source_answer_not_found"))
        return completed_repo.map_answers_for_calculation(source, content)
    user = require_verified(require_user(request, language), language)
    return answers_repo.map_answers_for_calculation(user["uuid"], content)


@router.post(
    "/api/ideologies/affinities/",
    response_model=AffinityBatchResponse,
    operation_id="ideologyAffinities",
)
def ideology_affinities(
    payload: AffinityBatchRequest,
    request: Request,
    response: Response,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    private_response(response)
    content = get_content()
    source = source_answers(payload, request, language, content)
    results = []
    errors = {}
    visible = {item["uuid"] for item in content.ideology_index()}
    for raw_uuid in dict.fromkeys(payload.ideology_uuids):
        uuid = normalize_uuid(raw_uuid) or raw_uuid
        if uuid not in visible:
            errors[raw_uuid] = "not_found"
            continue
        target = content_repo.map_ideology_for_calculation(uuid, content)
        calculation = AffinityCalculator(source, target).calculate_detailed(include_axes=False)
        levels = sorted(
            [
                {
                    "uuid": level["complexity_uuid"],
                    "affinity": level["affinity"],
                    "complexity": content.complexities.get(level["complexity_uuid"], {}).get(
                        "complexity", 0
                    ),
                }
                for level in calculation["complexities"]
            ],
            key=lambda level: level["complexity"],
            reverse=True,
        )
        relevant = next(
            (level["affinity"] for level in levels if level["affinity"] is not None),
            calculation["total"],
        )
        results.append(
            {
                "ideology_uuid": uuid,
                "total_affinity": calculation["total"],
                "relevant_affinity": relevant,
                "complexities": levels,
            }
        )
    return {"version": content.version, "results": results, "errors": errors}


@router.post(
    "/api/affinities/discovery/",
    response_model=DiscoveryAffinityResponse,
    operation_id="discoveryAffinities",
)
def discovery_affinities(
    payload: DiscoveryAffinityRequest,
    request: Request,
    response: Response,
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    from app.services.discovery import discover

    private_response(response)
    content = get_content()
    source = source_answers(payload, request, language, content)
    requested = normalize_uuid(payload.complexity_uuid) if payload.complexity_uuid else None
    return discover(content, source, language.code, requested)
