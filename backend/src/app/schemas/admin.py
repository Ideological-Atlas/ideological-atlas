from typing import Any

from pydantic import BaseModel, Field


class ComplexityPayload(BaseModel):
    uuid: str | None = None
    name_es: str
    name_en: str | None = None
    description_es: str | None = None
    description_en: str | None = None
    complexity: int
    visible: bool = True


class SectionPayload(BaseModel):
    uuid: str | None = None
    name_es: str
    name_en: str | None = None
    description_es: str | None = None
    description_en: str | None = None
    abstraction_complexity_uuid: str
    icon: str | None = None


class AxisPayload(BaseModel):
    uuid: str | None = None
    section_uuid: str
    name_es: str
    name_en: str | None = None
    description_es: str | None = None
    description_en: str | None = None
    left_label_es: str
    left_label_en: str | None = None
    right_label_es: str
    right_label_en: str | None = None


class ConditionerPayload(BaseModel):
    uuid: str | None = None
    name_es: str
    name_en: str | None = None
    description_es: str | None = None
    description_en: str | None = None
    type: str
    accepted_values: list[str] = Field(default_factory=list)
    source_axis_uuid: str | None = None
    axis_min_value: int | None = None
    axis_max_value: int | None = None


class ConditionerRulePayload(BaseModel):
    uuid: str | None = None
    conditioner_uuid: str
    name: str
    description: str | None = None
    condition_values: list[str] = Field(default_factory=list)


class IdeologyPayload(BaseModel):
    uuid: str | None = None
    name_es: str
    name_en: str | None = None
    description_supporter_es: str | None = None
    description_supporter_en: str | None = None
    description_detractor_es: str | None = None
    description_detractor_en: str | None = None
    description_neutral_es: str | None = None
    description_neutral_en: str | None = None
    color: str | None = None
    entity_type: str = "pensamiento"
    stage_label_es: str | None = None
    stage_label_en: str | None = None
    period_start: int | None = None
    period_end: int | None = None
    profile_status: str = "borrador"
    wikidata_id: str | None = None
    wikipedia_urls: dict[str, str] = Field(default_factory=dict)
    image_alt_es: str | None = None
    image_alt_en: str | None = None
    image_source: str | None = None
    image_credit: str | None = None
    image_license: str | None = None
    image_is_editorial: bool = True
    flag: str | None = None
    background: str | None = None
    visible: bool = True
    tipo: str = "doctrina"
    alcance: str = "universal"
    epoca: str = "moderna"
    estado: str = "vigente"
    parent_uuid: str | None = None
    tag_uuids: list[str] = Field(default_factory=list)
    country_ids: list[int] = Field(default_factory=list)
    region_ids: list[int] = Field(default_factory=list)
    religion_uuids: list[str] = Field(default_factory=list)


class AxisDefinitionPayload(BaseModel):
    axis_uuid: str
    value: int | None = None
    margin_left: int | None = None
    margin_right: int | None = None
    is_indifferent: bool = False


class ConditionerDefinitionPayload(BaseModel):
    conditioner_uuid: str
    answer: str


class TagPayload(BaseModel):
    uuid: str | None = None
    name_es: str
    name_en: str | None = None
    description_es: str | None = None
    description_en: str | None = None


class ReligionPayload(TagPayload):
    pass


class CountryPayload(BaseModel):
    id: int | None = None
    name_es: str
    name_en: str | None = None
    code2: str | None = None
    flag: str | None = None


class RegionPayload(BaseModel):
    id: int | None = None
    country_id: int
    name_es: str
    name_en: str | None = None
    flag: str | None = None


class UploadUrlRequest(BaseModel):
    filename: str
    content_type: str


class UploadUrlResponse(BaseModel):
    url: str
    fields: dict[str, Any] = Field(default_factory=dict)
    key: str
    public_url: str


class AuditEntryModel(BaseModel):
    timestamp: str
    actor: str | None = None
    action: str
    entity: str
    entity_uuid: str
