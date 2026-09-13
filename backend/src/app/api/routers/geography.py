from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import get_language
from app.core.i18n import Language
from app.core.pagination import DEFAULT_PAGE_SIZE, paginate
from app.services.content_cache import get_content
from app.services.serializers import serialize_country, serialize_region

router = APIRouter(tags=["geography"])


@router.get("/api/geography/countries/")
def list_countries(
    request: Request,
    language: Language = Depends(get_language),
    search: str | None = None,
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    items = [serialize_country(item, language.code) for item in content.countries.values()]

    if search:
        needle = search.strip().lower()
        items = [
            item
            for item in items
            if needle in (item["name"] or "").lower() or needle in (item.get("code2") or "").lower()
        ]

    items.sort(key=lambda item: (item["name"] or "").lower())
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)


@router.get("/api/geography/regions/")
def list_regions(
    request: Request,
    language: Language = Depends(get_language),
    country_id: int | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    content = get_content()
    items = [serialize_region(item, language.code) for item in content.regions.values()]

    if country_id:
        items = [item for item in items if item["country"] == country_id]

    if search:
        needle = search.strip().lower()
        items = [item for item in items if needle in (item["name"] or "").lower()]

    items.sort(key=lambda item: (item["name"] or "").lower())
    count = len(items)
    page_size = limit or DEFAULT_PAGE_SIZE
    return paginate(request, items[offset : offset + page_size], count, limit, offset)
