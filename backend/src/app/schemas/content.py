from __future__ import annotations

from pydantic import BaseModel, Field


class CountryModel(BaseModel):
    id: int
    name: str
    code2: str | None = None


class RegionModel(BaseModel):
    id: int
    name: str
    country: int


class SimpleComplexityModel(BaseModel):
    uuid: str
    name: str
    complexity: int


class ComplexityModel(SimpleComplexityModel):
    description: str | None = None


class SimpleSectionModel(BaseModel):
    uuid: str
    name: str
    icon: str | None = None


class SimpleAxisModel(BaseModel):
    uuid: str
    name: str
    left_label: str
    right_label: str


class ConditionerRuleModel(BaseModel):
    uuid: str
    name: str
    description: str | None = None
    condition_values: list[str] | None = None
    conditioner: ConditionerModel | None = None


class ConditionerModel(BaseModel):
    uuid: str
    name: str
    description: str | None = None
    type: str
    accepted_values: list[str] | None = None
    accepted_values_translated: list[str] | None = Field(
        default=None,
        description="The accepted values in the other language, in the same order.",
    )
    multiple: bool | None = Field(
        default=None, description="Whether several options can be chosen, joined by '|'."
    )
    option_groups: dict[str, list[str]] | None = Field(
        default=None,
        description="Options that stand for others. Without any, it excludes all the rest.",
    )
    condition_rules: list[ConditionerRuleModel] = Field(default_factory=list)
    source_axis_uuid: str | None = None
    axis_min_value: int | None = Field(
        default=None,
        description="Derived context is active when the source axis answer is greater than this.",
    )
    axis_max_value: int | None = Field(
        default=None,
        description=(
            "Derived context is active when the source axis answer is lower than or equal to this."
        ),
    )


class SectionModel(BaseModel):
    uuid: str
    name: str
    description: str | None = None
    icon: str | None = None
    condition_rules: list[ConditionerRuleModel] = Field(default_factory=list)


class AxisMidpointModel(BaseModel):
    value: int = Field(description="Where the stance sits between -100 and 100.")
    label: str


class AxisModel(BaseModel):
    uuid: str
    name: str
    description: str | None = None
    left_label: str
    right_label: str
    midpoints: list[AxisMidpointModel] = Field(
        default_factory=list, description="Named stances between both ends, when there are any."
    )
    condition_rules: list[ConditionerRuleModel] = Field(default_factory=list)


class TagModel(BaseModel):
    uuid: str
    name: str
    description: str | None = None


class ReligionModel(BaseModel):
    uuid: str
    name: str
    description: str | None = None


class TargetIdeologyModel(BaseModel):
    uuid: str
    name: str
    description_supporter: str | None = None
    description_detractor: str | None = None
    description_neutral: str | None = None
    flag: str | None = None
    background: str | None = None
    color: str | None = None


class AxisDefinitionModel(BaseModel):
    uuid: str
    axis_uuid: str
    value: int | None = None
    margin_left: int | None = None
    margin_right: int | None = None
    is_indifferent: bool = False
    justification: str | None = None


class ConditionerDefinitionModel(BaseModel):
    uuid: str
    conditioner_uuid: str
    answer: str
    justification: str | None = None


class IdeologyListModel(BaseModel):
    uuid: str
    name: str
    description_supporter: str | None = None
    description_detractor: str | None = None
    description_neutral: str | None = None
    flag: str | None = None
    background: str | None = None
    color: str | None = None
    entity_type: str = "pensamiento"
    stage_label: str | None = None
    period_start: int | None = None
    period_end: int | None = None
    profile_status: str = "borrador"
    wikidata_id: str | None = None
    wikipedia_urls: dict[str, str] = Field(default_factory=dict)
    image_alt: str | None = None
    image_source: str | None = None
    image_credit: str | None = None
    image_license: str | None = None
    image_is_editorial: bool = True
    tipo: str = "doctrina"
    alcance: str = "universal"
    epoca: str = "moderna"
    estado: str = "vigente"
    parent_uuid: str | None = None
    parent_name: str | None = None
    tags: list[TagModel] = Field(default_factory=list)
    associated_countries: list[CountryModel] = Field(default_factory=list)
    associated_regions: list[RegionModel] = Field(default_factory=list)
    associated_religions: list[ReligionModel] = Field(default_factory=list)


class IdeologyDetailModel(IdeologyListModel):
    axis_definitions: list[AxisDefinitionModel] = Field(default_factory=list)
    conditioner_definitions: list[ConditionerDefinitionModel] = Field(default_factory=list)


class VisibleUpdateRequest(BaseModel):
    visible: bool


ConditionerRuleModel.model_rebuild()
ConditionerModel.model_rebuild()
