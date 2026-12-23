from typing import Any, Literal

from pydantic import BaseModel

# Joins the options chosen in a question that takes several.
ANSWER_SEPARATOR = "|"
INDIFFERENT = {"es": "Indiferente", "en": "Indifferent"}
INDIFFERENT_TERMS = {"indifferent", "indiferente", "indifférent"}


def is_indifferent_answer(answer: Any) -> bool:
    """Every context question takes this answer, whether or not it lists it as an option."""
    return str(answer or "").strip().lower() in INDIFFERENT_TERMS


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
