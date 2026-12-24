from pydantic import BaseModel, Field, model_validator

from app.schemas.answers import (
    AxisAnswerReadModel,
    CompletedAnswerRequest,
    ConditionerAnswerReadModel,
)
from app.schemas.connected import CategoryAvailability, DiscoveryLevel, ProfileAffinity
from app.schemas.content import (
    AxisMidpointModel,
    AxisModel,
    ComplexityModel,
    ConditionerModel,
    SectionModel,
)


class StructureBootstrap(BaseModel):
    version: str
    complexities: list[ComplexityModel]
    sections: dict[str, list[SectionModel]]
    axes: dict[str, list[AxisModel]]
    conditioners: dict[str, list[ConditionerModel]]


class QuickTestAxis(BaseModel):
    uuid: str
    section_uuid: str
    name: str
    description: str
    left_label: str
    right_label: str
    midpoints: list[AxisMidpointModel] = Field(default_factory=list)


class QuickTest(BaseModel):
    complexity_uuid: str | None
    axes: list[QuickTestAxis]


class PersonalAnswers(BaseModel):
    axis: list[AxisAnswerReadModel]
    conditioners: list[ConditionerAnswerReadModel]


class AffinityBatchRequest(BaseModel):
    ideology_uuids: list[str] = Field(min_length=1, max_length=25)
    source_answer_uuid: str | None = None
    answers: CompletedAnswerRequest | None = None

    @model_validator(mode="after")
    def exclusive_source(self):
        if self.source_answer_uuid is not None and self.answers is not None:
            raise ValueError("Choose either a saved source or inline answers.")
        return self


class LevelAffinitySummary(BaseModel):
    uuid: str
    complexity: int
    affinity: float | None


class IdeologyAffinitySummary(BaseModel):
    ideology_uuid: str
    relevant_affinity: float | None
    total_affinity: float | None
    complexities: list[LevelAffinitySummary]


class AffinityBatchResponse(BaseModel):
    version: str
    results: list[IdeologyAffinitySummary]
    errors: dict[str, str]


class DiscoveryAffinityRequest(BaseModel):
    source_answer_uuid: str | None = None
    answers: CompletedAnswerRequest | None = None
    complexity_uuid: str | None = None

    @model_validator(mode="after")
    def exclusive_source(self):
        if self.source_answer_uuid is not None and self.answers is not None:
            raise ValueError("Choose either a saved source or inline answers.")
        return self


class DiscoveryAffinityResponse(BaseModel):
    version: str
    complexity: DiscoveryLevel | None
    levels: list[DiscoveryLevel]
    categories: dict[str, list[ProfileAffinity]]
    thematic: dict[str, list[ProfileAffinity]]
    category_states: dict[str, str]
    category_availability: dict[str, CategoryAvailability]
    errors: dict[str, str]
