from typing import Any

from pydantic import BaseModel


class PaginatedResponse(BaseModel):
    count: int
    next: str | None = None
    previous: str | None = None
    results: list[Any]


class MessageResponse(BaseModel):
    message: str
