from typing import Any
from urllib.parse import urlencode

from fastapi import Request

DEFAULT_PAGE_SIZE = 25


def paginate(
    request: Request, results: list[Any], count: int, limit: int | None, offset: int
) -> dict[str, Any]:
    page_size = limit if limit and limit > 0 else DEFAULT_PAGE_SIZE
    next_offset = offset + page_size
    previous_offset = max(offset - page_size, 0)

    next_url = None
    if next_offset < count:
        next_url = _build_url(request, page_size, next_offset)

    previous_url = None
    if offset > 0:
        previous_url = _build_url(request, page_size, previous_offset)

    return {
        "count": count,
        "next": next_url,
        "previous": previous_url,
        "results": results,
    }


def _build_url(request: Request, limit: int, offset: int) -> str:
    query = dict(request.query_params)
    query["limit"] = str(limit)
    query["offset"] = str(offset)
    return f"{request.url.replace(query=urlencode(query))}"
