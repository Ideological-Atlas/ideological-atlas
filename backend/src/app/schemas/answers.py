from typing import Any

from pydantic import BaseModel, Field

from app.schemas.content import (
    SimpleAxisModel,
    SimpleComplexityModel,
    SimpleSectionModel,
    TargetIdeologyModel,
)
from app.schemas.users import PublicUserModel


class AxisAnswerUpsertRequest(BaseModel):
    value: int | None = Field(default=None, ge=-100, le=100)
    margin_left: int | None = Field(default=None, ge=0, le=200)
    margin_right: int | None = Field(default=None, ge=0, le=200)
    is_indifferent: bool = False


class AxisAnswerReadModel(BaseModel):
    uuid: str
    axis_uuid: str
    value: int | None = None
    margin_left: int | None = None
    margin_right: int | None = None
    is_indifferent: bool = False


class ConditionerAnswerUpsertRequest(BaseModel):
    answer: str = Field(max_length=255)


class ConditionerAnswerReadModel(BaseModel):
    uuid: str
    conditioner_uuid: str
    answer: str


class AxisAnswerInput(BaseModel):
    uuid: str
    value: int | None = None
    margin_left: int = 0
    margin_right: int = 0
    is_indifferent: bool = False


class ConditionerAnswerInput(BaseModel):
    uuid: str
    value: str


class CompletedAnswerRequest(BaseModel):
    axis: list[AxisAnswerInput] = Field(default_factory=list)
    conditioners: list[ConditionerAnswerInput] = Field(default_factory=list)


class CompletedAnswerModel(BaseModel):
    uuid: str
    created: str
    answers: dict[str, Any]
    completed_by: PublicUserModel | None = None


class AnswerDetailModel(BaseModel):
    value: int | None = None
    margin_left: int = 0
    margin_right: int = 0
    is_indifferent: bool = False


class AxisBreakdownModel(BaseModel):
    axis: SimpleAxisModel | None = None
    my_answer: AnswerDetailModel | None = None
    their_answer: AnswerDetailModel | None = None
    affinity: float | None = None


class SectionAffinityModel(BaseModel):
    section: SimpleSectionModel | None = None
    affinity: float | None = None
    axes: list[AxisBreakdownModel] = Field(default_factory=list)


class ComplexityAffinityModel(BaseModel):
    complexity: SimpleComplexityModel | None = None
    affinity: float | None = None
    sections: list[SectionAffinityModel] = Field(default_factory=list)


class IdeologyAffinityModel(BaseModel):
    target_ideology: TargetIdeologyModel | None = None
    total_affinity: float | None = None
    complexities: list[ComplexityAffinityModel] = Field(default_factory=list)


class AffinityModel(BaseModel):
    target_user: PublicUserModel | None = None
    total_affinity: float | None = None
    complexities: list[ComplexityAffinityModel] = Field(default_factory=list)
