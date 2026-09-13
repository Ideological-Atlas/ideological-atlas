from typing import Any, Literal

from pydantic import BaseModel


class CalculationItem(BaseModel):
    type: Literal["axis", "conditioner"]
    value: Any = None
    is_indifferent: bool = False
    complexity_uuid: str | None = None
    section_uuid: str | None = None
    margin_left: int = 0
    margin_right: int = 0


def format_mapped_item(**kwargs: Any) -> CalculationItem:
    if "item_type" in kwargs:
        kwargs["type"] = kwargs.pop("item_type")
    return CalculationItem(**kwargs)
