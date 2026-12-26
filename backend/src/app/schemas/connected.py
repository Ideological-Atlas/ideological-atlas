"""Independent catalogue identities, editorial evidence and dated political profiles."""

import re
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, model_validator

from app.schemas.content import AxisMidpointModel, ConditionerModel

EntityType = Literal["pensamiento", "movimiento", "organizacion", "figura", "opinion", "regimen"]
ReviewStatus = Literal["draft", "reviewed", "published", "retired"]
ContextAssessmentStatus = Literal["answered", "not_applicable", "no_evidence"]


class Source(BaseModel):
    uuid: str
    title: str
    url: str
    publisher: str
    accessed: str
    locator: str = ""

    @model_validator(mode="after")
    def check_url(self):
        if urlparse(self.url).scheme not in {"https", "http"} or not urlparse(self.url).hostname:
            raise ValueError("Sources require an HTTP(S) reference URL")
        return self


class Media(BaseModel):
    path: str
    original_path: str | None = None
    role: Literal["portrait", "symbol", "editorial"]
    alt_es: str
    alt_en: str
    source_url: str
    author: str
    license: str
    license_url: str = ""
    modifications: str = ""
    framing: str = "50% 35%"
    fit: Literal["contain", "cover"] = "contain"
    style: (
        Literal["silhouette", "photograph", "symbol", "illustration", "adapted-symbol"] | None
    ) = None

    @model_validator(mode="after")
    def check_media(self):
        if not all(
            value.strip()
            for value in (self.alt_es, self.alt_en, self.source_url, self.author, self.license)
        ):
            raise ValueError(
                "Media require bilingual alternative text, provenance, author and licence"
            )
        for path in (self.path, self.original_path):
            if path and (not path.startswith("Connected/") or ".." in path or "\\" in path):
                raise ValueError("Media must use a local Connected/ asset path")
        for url in (self.source_url, self.license_url):
            if (
                url
                and not url.startswith("Connected/")
                and urlparse(url).scheme not in {"http", "https"}
            ):
                raise ValueError("Media reference links must use HTTP(S)")
        return self


class Entity(BaseModel):
    uuid: str
    entity_type: EntityType
    name_es: str
    name_en: str
    aliases: list[str] = Field(default_factory=list)
    description_es: str
    description_en: str
    description_neutral_es: str = ""
    description_neutral_en: str = ""
    description_supporter_es: str = ""
    description_supporter_en: str = ""
    description_detractor_es: str = ""
    description_detractor_en: str = ""
    perspectives_source_uuid: str | None = None
    traditions: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    places: list[str] = Field(default_factory=list)
    period_start: int | None = None
    period_end: int | None = None
    color: str = "#64748b"
    status: ReviewStatus = "draft"
    wikidata_id: str | None = None
    wikipedia_urls: dict[str, str] = Field(default_factory=dict)
    wikipedia_checked: str | None = None
    media: Media | None = None
    source_ids: list[str] = Field(default_factory=list)
    editorial_note: str = ""
    redirect_uuid: str | None = None
    # Slugs of previous names: links to them keep working after a rename.
    former_slugs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_identity_links(self):
        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_end < self.period_start
        ):
            raise ValueError("Entity period ends before it starts")
        if self.wikidata_id and not re.fullmatch(r"Q[1-9][0-9]*", self.wikidata_id):
            raise ValueError("Invalid Wikidata identifier")
        for language, url in self.wikipedia_urls.items():
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname != f"{language}.wikipedia.org":
                raise ValueError("Wikipedia URLs must match their language and HTTPS host")
            if not parsed.path.startswith("/wiki/") or parsed.username or parsed.password:
                raise ValueError("Wikipedia links must identify an article")
        if self.wikipedia_urls and not self.wikipedia_checked:
            raise ValueError("Wikipedia identity verification date is required")
        return self


class Position(BaseModel):
    axis_uuid: str
    status: Literal["numeric", "open", "not_applicable", "no_evidence"]
    value: int | None = Field(default=None, ge=-100, le=100)
    margin_left: int = Field(default=0, ge=0, le=200)
    margin_right: int = Field(default=0, ge=0, le=200)
    justification_es: str
    justification_en: str
    source_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_evidence(self):
        if self.status == "numeric" and (self.value is None or not self.source_ids):
            raise ValueError("Numeric positions require a value and documentary sources")
        if self.status == "numeric" and (
            not self.justification_es.strip() or not self.justification_en.strip()
        ):
            raise ValueError("Numeric estimates require an explanation in both languages")
        if self.status != "numeric" and self.value is not None:
            raise ValueError("Only numeric positions may carry a value")
        return self


class PublicPosition(BaseModel):
    """Position as returned by the public API.

    Storage keeps documentary sources on every numeric position, but the public
    response hides internal method references, which can leave a position
    without a source. Reading a value is not evidence and the interface says so.
    """

    axis_uuid: str
    status: Literal["numeric", "open", "not_applicable", "no_evidence"]
    value: int | None = Field(default=None, ge=-100, le=100)
    margin_left: int = Field(default=0, ge=0, le=200)
    margin_right: int = Field(default=0, ge=0, le=200)
    justification_es: str = ""
    justification_en: str = ""
    source_ids: list[str] = Field(default_factory=list)


class ContextAssessment(BaseModel):
    """Editorial decision for a non-axis context question.

    Context questions are deliberately separate from ``context_answers``.  The
    latter is retained as a compatibility field for old catalogue snapshots;
    new editorial work must record why a question is answered or unresolved.
    """

    status: ContextAssessmentStatus
    answer: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    justification_es: str = ""
    justification_en: str = ""
    model: str = ""
    generated_at: str = ""

    @model_validator(mode="after")
    def check_answer(self):
        if self.status == "answered" and (not self.answer or not self.source_ids):
            raise ValueError("Answered context questions require a value and documentary sources")
        if self.status != "answered" and self.answer is not None:
            raise ValueError("Unresolved context questions cannot carry an answer")
        return self


class Profile(BaseModel):
    uuid: str
    entity_uuid: str
    name_es: str
    name_en: str
    period_start: int | None = None
    period_end: int | None = None
    editorial_version: str
    status: ReviewStatus = "draft"
    scope: Literal["general", "thematic"] = "general"
    scope_axis_uuids: list[str] = Field(default_factory=list)
    scope_label_es: str = ""
    scope_label_en: str = ""
    interpretation_es: str
    interpretation_en: str
    source_ids: list[str] = Field(default_factory=list)
    media: Media | None = None
    positions: list[Position] = Field(default_factory=list)
    context_answers: dict[str, str] = Field(default_factory=dict)
    context_assessments: dict[str, ContextAssessment] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_profile(self):
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("The end of a stage cannot precede its start")
        axes = [position.axis_uuid for position in self.positions]
        if len(axes) != len(set(axes)):
            raise ValueError("A profile may only answer each axis once")
        if self.scope == "thematic" and not self.scope_axis_uuids:
            raise ValueError("Thematic profiles require an explicit comparison scope")
        if self.status == "published" and not self.source_ids:
            raise ValueError("Publication requires sources")
        return self


class Relation(BaseModel):
    uuid: str
    source_uuid: str
    target_uuid: str
    relation_type: Literal[
        "current_of", "influenced_by", "led_by", "advocated_by", "member_of", "governed_by"
    ]
    source_ids: list[str] = Field(min_length=1)
    note_es: str = ""
    note_en: str = ""
    status: ReviewStatus = "draft"


class ConnectedCatalogue(BaseModel):
    entities: list[Entity]
    profiles: list[Profile]
    relations: list[Relation]
    sources: list[Source]

    @model_validator(mode="after")
    def check_references(self):
        entities = {entity.uuid for entity in self.entities}
        sources = {source.uuid for source in self.sources}
        for collection in (self.entities, self.profiles, self.relations, self.sources):
            if len(collection) != len({item.uuid for item in collection}):
                raise ValueError("Duplicate catalogue identifier")
        for entity in self.entities:
            if entity.redirect_uuid and (
                entity.redirect_uuid not in entities or entity.redirect_uuid == entity.uuid
            ):
                raise ValueError("Invalid entity redirect")
        evidenced: list[Entity | Profile | Relation] = [
            *self.entities,
            *self.profiles,
            *self.relations,
        ]
        for item in evidenced:
            if not set(item.source_ids) <= sources:
                raise ValueError(f"Unknown source in {item.uuid}")
        for profile in self.profiles:
            if profile.entity_uuid not in entities:
                raise ValueError("Unknown profile entity")
            for position in profile.positions:
                if not set(position.source_ids) <= sources:
                    raise ValueError("Unknown position source")
            for assessment in profile.context_assessments.values():
                if not set(assessment.source_ids) <= sources:
                    raise ValueError("Unknown context assessment source")
        for relation in self.relations:
            if relation.source_uuid not in entities or relation.target_uuid not in entities:
                raise ValueError("Unknown related entity")
        return self


class EntitySlugs(BaseModel):
    es: str
    en: str


class CardMedia(BaseModel):
    """What a card needs to frame the image. Credits belong to the entity page."""

    role: str | None = None
    style: str | None = None
    fit: str | None = None
    framing: str | None = None


class EntityCard(BaseModel):
    uuid: str
    slug: str
    name: str
    description: str
    entity_type: EntityType
    image_url: str | None = None
    image_alt: str | None = None
    color: str | None = None
    period_start: int | None = None
    period_end: int | None = None
    media: CardMedia | None = None
    # Published stages of the entity. ``None`` means the entity item predates the
    # pointer and the client has to ask the profile endpoint.
    published_profile_uuids: list[str] | None = None


class EntitySitemapRow(BaseModel):
    uuid: str
    slug_es: str
    slug_en: str
    entity_type: EntityType


class EntityView(Entity):
    slug: str
    slugs: EntitySlugs
    name: str
    description: str
    image_url: str | None = None
    image_alt: str | None = None
    # Published stages of the entity. ``None`` means the entity item predates the
    # pointer and the client has to ask the profile endpoint.
    published_profile_uuids: list[str] | None = None


class EntityPage(BaseModel):
    count: int
    results: list[EntityCard]


class RelatedEntity(BaseModel):
    relation: Relation
    direction: Literal["incoming", "outgoing"]
    entity: EntityCard


class ProfileSummary(BaseModel):
    """Stage of an entity without its positions, which `/api/profiles/{uuid}/` returns."""

    uuid: str
    entity_uuid: str
    name_es: str
    name_en: str
    period_start: int | None = None
    period_end: int | None = None
    editorial_version: str = ""
    scope: Literal["general", "thematic"] = "general"
    scope_label_es: str = ""
    scope_label_en: str = ""
    interpretation_es: str = ""
    interpretation_en: str = ""


class ComparedEntityAxis(BaseModel):
    uuid: str
    name: str
    left_label: str
    right_label: str


class EntityComparisonRow(BaseModel):
    axis: ComparedEntityAxis
    value_a: int
    value_b: int


class EntityComparison(BaseModel):
    a: EntityCard
    b: EntityCard
    affinity: float | None
    agreements: list[EntityComparisonRow]
    differences: list[EntityComparisonRow]


class EntityDetail(BaseModel):
    entity: EntityView
    profiles: list[ProfileSummary]
    relations: list[RelatedEntity]
    sources: list[Source]


class ProfileDetail(BaseModel):
    profile: Profile
    entity: EntityView
    sources: list[Source]


class PositionJustification(BaseModel):
    """One detailed justification for a single axis, in both languages."""

    es: str = ""
    en: str = ""
    source_ids: list[str] = Field(default_factory=list)
    status: Literal["ok", "partial", "fallback"] = "fallback"


class SectionJustifications(BaseModel):
    """Justifications of one profile section, loaded on demand by the interface."""

    profile_uuid: str
    section_uuid: str
    model: str = ""
    generated_at: str = ""
    items: dict[str, PositionJustification] = Field(default_factory=dict)
    sources: list[Source] = Field(default_factory=list)


class DiscoveryLevel(BaseModel):
    uuid: str
    name: str
    complexity: int
    active_axes: int
    answered_axes: int
    minimum_axes: int
    eligible: bool


class CategoryAvailability(BaseModel):
    published_general_profiles: int
    eligible_general_profiles: int
    eligible_general_entities: int
    published_thematic_profiles: int
    eligible_thematic_profiles: int


class ComparisonLevel(DiscoveryLevel):
    description: str = ""
    profile_axes: int
    public_axes: int
    affinity: float | None
    coverage: float


class ProfileAffinity(BaseModel):
    profile_uuid: str
    entity: EntityCard
    stage_label: str
    period_start: int | None
    period_end: int | None
    editorial_version: str
    scope: Literal["general", "thematic"]
    scope_label: str
    affinity: float | None
    context_modifier: float = 0.0
    comparable_axes: int
    user_axes: int
    minimum_axes: int
    coverage: float
    eligible: bool
    reason: str | None
    rank: int = 1
    tied: bool = False


class DocumentedPosition(BaseModel):
    axis_uuid: str
    name: str
    left_label: str
    right_label: str
    position: "PublicPosition"
    justification: str


class ComparedPosition(DocumentedPosition):
    affinity: float
    my_answer: dict


class ExcludedPosition(BaseModel):
    axis_uuid: str
    name: str
    reason: str


class DetailedAffinity(ProfileAffinity):
    axes: list[ComparedPosition]
    exclusions: list[ExcludedPosition]


class ComparisonAnswer(BaseModel):
    value: float | None
    margin_left: int = 0
    margin_right: int = 0
    is_indifferent: bool = False


class ComparisonRow(BaseModel):
    axis_uuid: str
    name: str
    description: str = ""
    left_label: str
    right_label: str
    midpoints: list[AxisMidpointModel] = Field(default_factory=list)
    section_uuid: str
    section_name: str
    section_description: str = ""
    complexity_uuid: str
    position: PublicPosition | None
    justification: str
    my_answer: ComparisonAnswer | None
    affinity: float | None
    # What the question adds to the affinity, from -100 to 100, and how much it counts.
    score: float | None = None
    weight: float | None = None
    reason: (
        Literal[
            "unanswered",
            "indifferent",
            "open",
            "not_applicable",
            "no_evidence",
            "inactive",
            "outside_scope",
        ]
        | None
    )


class ContextComparisonRow(BaseModel):
    conditioner: ConditionerModel
    target_answer: str
    target_status: ContextAssessmentStatus = "answered"
    target_source_ids: list[str] = Field(default_factory=list)
    target_justification: str = ""
    my_answer: str | None = None
    match: bool | None = None
    affinity: float | None = None


class ProfileComparisonResponse(ProfileDetail):
    complexity_uuid: str | None
    levels: list[ComparisonLevel]
    comparison: DetailedAffinity | None
    comparison_rows: list[ComparisonRow]
    context_rows: list[ContextComparisonRow]
    documented_positions: list[DocumentedPosition]
