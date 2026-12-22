from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response

from app.api.deps import get_language, optional_user, public_response
from app.core.i18n import Language
from app.core.pagination import DEFAULT_PAGE_SIZE, paginate
from app.db.keys import normalize_uuid
from app.schemas.performance import QuickTest
from app.services.catalogue import quick_test
from app.services.content_cache import get_content
from app.services.serializers import (
    serialize_axis,
    serialize_complexity,
    serialize_conditioner,
    serialize_section,
)

router = APIRouter(tags=["structure"])


@router.get("/api/structure/quick-test/", response_model=QuickTest, operation_id="quickTest")
def get_quick_test(
    response: Response, language: Language = Depends(get_language)
) -> dict[str, Any]:
    public_response(response)
    return quick_test(get_content(), language.code)


@router.get("/api/structure/complexities/")
def list_complexities(
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    user = optional_user(request)

    items = content.ordered_complexities
    if not (user and user.get("is_superuser")):
        items = [item for item in items if item.get("visible", True)]

    payload = [serialize_complexity(item, language.code) for item in items]
    count = len(payload)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, payload[offset : offset + page_size], count, limit, offset)


@router.get("/api/structure/sections/{complexity_uuid}/")
def list_sections_by_complexity(
    complexity_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    identifier = normalize_uuid(complexity_uuid) or complexity_uuid
    items = [
        serialize_section(item, language.code, content) for item in content.sections_of(identifier)
    ]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.get("/api/structure/sections/{section_uuid}/axes/")
def list_axes_by_section(
    section_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    identifier = normalize_uuid(section_uuid) or section_uuid
    items = [serialize_axis(item, language.code, content) for item in content.axes_of(identifier)]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.get("/api/structure/conditioners/{complexity_uuid}/aggregated/")
def list_conditioners_by_complexity(
    complexity_uuid: str,
    request: Request,
    language: Language = Depends(get_language),
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    identifier = normalize_uuid(complexity_uuid) or complexity_uuid
    items = [
        serialize_conditioner(item, language.code, content)
        for item in content.conditioners_of(identifier)
    ]
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)
