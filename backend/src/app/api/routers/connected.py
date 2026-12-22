import base64
import binascii
from typing import Annotated, Any
from uuid import uuid4

import boto3
from fastapi import APIRouter, Body, Depends, Query, Request, Response

from app.api.deps import get_language, public_response, require_admin
from app.api.routers.performance import private_response, source_answers
from app.core.config import settings
from app.core.errors import BadRequestError, NotFoundError
from app.core.i18n import Language
from app.db.client import table
from app.db.keys import content_gsi, justification_key, normalize_uuid
from app.repositories import content as content_repo
from app.schemas.connected import (
    ConnectedCatalogue,
    Entity,
    EntityComparison,
    EntityDetail,
    EntityPage,
    EntitySitemapRow,
    Position,
    Profile,
    ProfileComparisonResponse,
    ProfileDetail,
    ProfileSummary,
    RelatedEntity,
    Relation,
    SectionJustifications,
    Source,
)
from app.schemas.performance import DiscoveryAffinityRequest
from app.services.applicability import active_axes
from app.services.catalogue import (
    compare_entities,
    entity_card,
    entity_slugs,
    entity_uuid_from_slug,
    facet_key,
    facet_labels,
    facet_values,
    facets,
    is_published,
    published_entities,
)
from app.services.content_cache import (
    STORAGE_FIELDS,
    Content,
    get_content,
    get_profile,
    localized,
)
from app.services.discovery import (
    INTERNAL_SOURCE_IDS,
    compare_profile,
    comparison_rows,
    context_comparison_rows,
    entity_view,
    includes_context_comparison,
    level_summaries,
    localized_levels,
    public_position,
)
from app.services.editorial_coverage import coverage_matrix
from app.services.facet_names import folded
from app.services.profile_index import profile_index, replace_profile

router = APIRouter(tags=["connected"])


def public_sources(content, source_ids) -> list[dict]:
    return [
        source
        for key, source in content.sources.items()
        if key in source_ids and key not in INTERNAL_SOURCE_IDS
    ]


@router.post("/api/admin/connected/media/upload/", operation_id="connectedMediaUpload")
async def upload_media(request: Request, language: Language = Depends(get_language)) -> dict:
    actor = require_admin(request, language)
    try:
        body = await request.json()
        encoded = body.get("content", "")
        if not isinstance(encoded, str) or len(encoded) > 7_000_000:
            raise ValueError("Maximum image size is 5 MB")
        data = base64.b64decode(encoded, validate=True)
        kind = body.get("content_type")
        signatures = {
            "image/png": (b"\x89PNG\r\n\x1a\n", "png"),
            "image/jpeg": (b"\xff\xd8\xff", "jpg"),
            "image/webp": (b"RIFF", "webp"),
        }
        if (
            kind not in signatures
            or not data.startswith(signatures[kind][0])
            or len(data) > 5_000_000
        ):
            raise ValueError("Upload a PNG, JPEG or WebP image up to 5 MB")
        if kind == "image/webp" and data[8:12] != b"WEBP":
            raise ValueError("Invalid WebP image")
    except (ValueError, AttributeError, binascii.Error) as error:
        raise BadRequestError(str(error)) from error
    key = f"Connected/{uuid4().hex}-original.{signatures[kind][1]}"
    boto3.client("s3", region_name=settings.aws_region).put_object(
        Bucket=settings.media_bucket, Key=key, Body=data, ContentType=kind
    )
    content_repo.track_changes()
    content_repo.record_audit(actor.get("username"), "upload", "media", key)
    return {"path": key, "original_path": key}


def identity(uuid: str) -> str:
    return normalize_uuid(uuid) or uuid


def public_entity(uuid: str) -> dict:
    """Published entity behind an identifier or a slug in either language."""
    content = get_content()
    item = content.entities.get(identity(uuid))
    if item is None:
        item = content.entities.get(entity_uuid_from_slug(content, uuid) or "")
    visited = set()
    while item and item.get("redirect_uuid"):
        if item["uuid"] in visited:
            raise NotFoundError("Circular entity redirect")
        visited.add(item["uuid"])
        item = content.entities.get(item["redirect_uuid"])
    if not item or item.get("status") != "published":
        raise NotFoundError("Entity not found")
    return item


def public_profile(uuid: str) -> Profile:
    item = get_profile(identity(uuid))
    if not item or item.get("status") != "published":
        raise NotFoundError("Published profile not found")
    if public_entity(item["entity_uuid"]).get("status") != "published":
        raise NotFoundError("Published entity not found")
    return Profile.model_validate(item)


def published_profiles(content: Content, entity: dict) -> list[dict]:
    """Published stages of an entity, read one by one through its pointers."""
    pointers = entity.get("profile_uuids")
    if not isinstance(pointers, list):
        pointers = [
            item.uuid
            for item in profile_index(content).values()
            if item.entity_uuid == entity["uuid"]
        ]
    return [
        item
        for pointer in pointers
        if (item := get_profile(pointer)) and item.get("status") == "published"
    ]


@router.get("/api/entities/", response_model=EntityPage, operation_id="entitiesList")
def entities_list(
    response: Response,
    language: Language = Depends(get_language),
    search: str = "",
    entity_type: str | None = None,
    tradition: str | None = None,
    topic: str | None = None,
    place: str | None = None,
    period_start: int | None = None,
    period_end: int | None = None,
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    public_response(response)
    content = get_content()
    items = published_entities(content)
    if period_start is not None or period_end is not None:
        if period_start is not None and period_end is not None and period_start > period_end:
            raise BadRequestError("Period start cannot be later than period end")
        items = [
            entity
            for entity in items
            if entity.get("period_start") is not None or entity.get("period_end") is not None
        ]
    if search:
        items = [
            entity
            for entity in items
            if folded(search)
            in folded(
                " ".join(
                    [
                        entity["name_es"],
                        entity["name_en"],
                        *entity.get("aliases", []),
                        entity[f"description_{language.code}"],
                    ]
                )
            )
        ]
    if entity_type:
        items = [entity for entity in items if entity["entity_type"] in entity_type.split(",")]
    for value, field in ((tradition, "traditions"), (topic, "topics"), (place, "places")):
        if value:
            wanted = facet_key(field, value)
            items = [entity for entity in items if wanted in facet_values(entity, field)]
    if period_start is not None:
        items = [
            entity
            for entity in items
            if entity.get("period_end") is None or entity["period_end"] >= period_start
        ]
    if period_end is not None:
        items = [
            entity
            for entity in items
            if entity.get("period_start") is None or entity["period_start"] <= period_end
        ]
    items = sorted(items, key=lambda entity: folded(entity[f"name_{language.code}"]))
    return {
        "count": len(items),
        "results": [
            entity_card(content, entity, language.code) for entity in items[offset : offset + limit]
        ],
    }


@router.get("/api/entities/facets/", operation_id="entityFacets")
def entity_facets(response: Response) -> dict[str, list[str]]:
    public_response(response)
    return facets(get_content())


@router.get("/api/entities/facet-labels/", operation_id="entityFacetLabels")
def entity_facet_labels(
    response: Response, language: Language = Depends(get_language)
) -> dict[str, str]:
    public_response(response)
    return facet_labels(get_content(), language.code)


@router.get(
    "/api/entities/sitemap/",
    response_model=list[EntitySitemapRow],
    operation_id="entitySitemap",
)
def entity_sitemap(response: Response) -> list[dict[str, str]]:
    public_response(response)
    content = get_content()
    slugs = entity_slugs(content)
    return [
        {
            "uuid": entity["uuid"],
            "slug_es": slugs[entity["uuid"]]["es"],
            "slug_en": slugs[entity["uuid"]]["en"],
            "entity_type": entity["entity_type"],
        }
        for entity in published_entities(content)
        if not entity.get("redirect_uuid")
    ]


@router.get(
    "/api/entities/compare/{a}/{b}/",
    response_model=EntityComparison,
    operation_id="entityComparison",
)
def entity_comparison(
    a: str, b: str, response: Response, language: Language = Depends(get_language)
) -> dict[str, Any]:
    public_response(response)
    return compare_entities(get_content(), public_entity(a), public_entity(b), language.code)


@router.get(
    "/api/entities/{uuid}/relationships/",
    response_model=list[RelatedEntity],
    operation_id="entityRelationships",
)
def relationships(
    uuid: str, response: Response, language: Language = Depends(get_language)
) -> list[dict]:
    public_response(response)
    return entity_relationships(get_content(), public_entity(uuid), language)


def entity_relationships(content: Content, entity: dict, language: Language) -> list[dict]:
    result = []
    for relation in content.entity_relations.values():
        if relation.get("status") != "published":
            continue
        outgoing = relation["source_uuid"] == entity["uuid"]
        if not outgoing and relation["target_uuid"] != entity["uuid"]:
            continue
        other = content.entities.get(
            relation["target_uuid"] if outgoing else relation["source_uuid"]
        )
        if other and other.get("status") == "published":
            result.append(
                {
                    "relation": relation,
                    "direction": "outgoing" if outgoing else "incoming",
                    "entity": entity_card(content, other, language.code),
                }
            )
    return result


@router.get("/api/entities/{uuid}/", response_model=EntityDetail, operation_id="entityDetail")
def entity_detail(
    uuid: str, response: Response, language: Language = Depends(get_language)
) -> dict:
    public_response(response)
    entity = public_entity(uuid)
    content = get_content()
    relations = entity_relationships(content, entity, language)
    source_ids = set(entity.get("source_ids", []))
    for relation in relations:
        source_ids.update(relation["relation"]["source_ids"])
    return {
        "entity": entity_view(entity, language.code, content=content),
        "profiles": published_profiles(content, entity),
        "relations": relations,
        "sources": public_sources(content, source_ids),
    }


@router.get("/api/profiles/", response_model=list[ProfileSummary], operation_id="profilesList")
def profiles_list(response: Response, entity_uuid: str | None = None) -> list[dict]:
    """Stages of one entity, or a summary of every published stage."""
    public_response(response)
    content = get_content()
    if entity_uuid:
        entity = content.entities.get(identity(entity_uuid))
        return published_profiles(content, entity) if entity and is_published(entity) else []
    return [
        item.data
        for item in profile_index(content).values()
        if item.valid and is_published(content.entities.get(item.entity_uuid))
    ]


@router.get("/api/profiles/{uuid}/", response_model=ProfileDetail, operation_id="profileDetail")
def profile_detail(
    uuid: str, response: Response, language: Language = Depends(get_language)
) -> dict:
    public_response(response)
    return profile_payload(public_profile(uuid), language)


def profile_payload(profile: Profile, language: Language) -> dict:
    content = get_content()
    source_ids = set(profile.source_ids) | {s for p in profile.positions for s in p.source_ids}
    source_ids |= {
        source_id
        for assessment in profile.context_assessments.values()
        for source_id in assessment.source_ids
    }
    return {
        "profile": profile.model_dump(),
        "entity": entity_view(public_entity(profile.entity_uuid), language.code, profile, content),
        "sources": public_sources(content, source_ids),
    }


@router.get(
    "/api/profiles/{uuid}/justifications/",
    response_model=SectionJustifications,
    operation_id="profileSectionJustifications",
)
def profile_section_justifications(
    uuid: str,
    section: str,
    response: Response,
    language: Language = Depends(get_language),
) -> dict:
    """Detailed justifications of one section, read on demand.

    Long bilingual texts do not fit in the profile item, so they live in their
    own items. When a section has not been generated yet the endpoint returns
    the texts already stored in the profile with ``status: fallback`` so the
    interface never shows an empty explanation.
    """
    public_response(response)
    profile = public_profile(uuid)
    content = get_content()
    section_uuid = identity(section)
    axes = content.axes_of(section_uuid)
    if not axes:
        raise NotFoundError("Public section not found")
    stored = table().get(**justification_key(profile.uuid, section_uuid))
    if stored and stored.get("axes"):
        items: dict[str, dict] = {}
        source_ids: set[str] = set()
        for axis in axes:
            row = stored["axes"].get(axis["uuid"])
            if not row:
                continue
            kept = [sid for sid in row.get("source_ids", []) if sid not in INTERNAL_SOURCE_IDS]
            items[axis["uuid"]] = {
                "es": row.get("es", ""),
                "en": row.get("en", ""),
                "source_ids": kept,
                "status": row.get("status", "ok"),
            }
            source_ids.update(kept)
        return {
            "profile_uuid": profile.uuid,
            "section_uuid": section_uuid,
            "model": stored.get("model", ""),
            "generated_at": stored.get("generated_at", ""),
            "items": items,
            "sources": public_sources(content, source_ids),
        }
    positions = {position.axis_uuid: position for position in profile.positions}
    fallback: dict[str, dict] = {}
    for axis in axes:
        position = positions.get(axis["uuid"])
        if not position:
            continue
        fallback[axis["uuid"]] = {
            "es": position.justification_es,
            "en": position.justification_en,
            "source_ids": [],
            "status": "fallback",
        }
    return {
        "profile_uuid": profile.uuid,
        "section_uuid": section_uuid,
        "model": "",
        "generated_at": "",
        "items": fallback,
        "sources": [],
    }


@router.get(
    "/api/profiles/{uuid}/axes/", response_model=list[Position], operation_id="profilePositions"
)
def profile_positions(uuid: str, response: Response) -> list[Position]:
    public_response(response)
    return public_profile(uuid).positions


@router.post(
    "/api/profiles/{uuid}/comparison/",
    response_model=ProfileComparisonResponse,
    operation_id="profileComparison",
)
def profile_comparison(
    uuid: str,
    payload: DiscoveryAffinityRequest,
    request: Request,
    response: Response,
    language: Language = Depends(get_language),
) -> dict:
    private_response(response)
    profile = public_profile(uuid)
    content = get_content()
    source = source_answers(payload, request, language, content)
    active = active_axes(content, source)
    levels = level_summaries(content, source, active)
    requested = identity(payload.complexity_uuid) if payload.complexity_uuid else None
    level = (
        next((row for row in levels if row["uuid"] == requested), None)
        if requested
        else next((row for row in reversed(levels) if row["eligible"]), None)
    )
    if requested and level is None:
        raise NotFoundError("Public level not found")
    if level is None and levels:
        level = levels[0]
    comparisons = {
        item["uuid"]: compare_profile(content, source, profile, item, language.code, active)
        for item in levels
    }
    comparison = comparisons[level["uuid"]] if level else None
    numeric_positions = {p.axis_uuid for p in profile.positions if p.status == "numeric"}
    comparison_levels = []
    for item, local in zip(levels, localized_levels(levels, language.code), strict=True):
        public_axes = {
            axis["uuid"]
            for section in content.sections_of(item["uuid"])
            for axis in content.axes_of(section["uuid"])
        }
        comparison_levels.append(
            {
                **local,
                "description": localized(item, "description", language.code) or "",
                "profile_axes": len(numeric_positions & public_axes),
                "public_axes": len(public_axes),
                "affinity": comparisons[item["uuid"]]["affinity"],
                "coverage": comparisons[item["uuid"]]["coverage"],
            }
        )
    public_levels = {row["uuid"] for row in levels}
    return {
        "comparison": comparison,
        "levels": comparison_levels,
        "comparison_rows": comparison_rows(
            content, source, profile, level, comparison, language.code, active
        )
        if level and comparison
        else [],
        "context_rows": (
            context_comparison_rows(content, source, profile, language.code)
            if includes_context_comparison(level)
            else []
        ),
        "complexity_uuid": level["uuid"] if level else None,
        "documented_positions": [
            {
                "axis_uuid": position.axis_uuid,
                "name": localized(content.axes[position.axis_uuid], "name", language.code),
                "left_label": localized(
                    content.axes[position.axis_uuid], "left_label", language.code
                ),
                "right_label": localized(
                    content.axes[position.axis_uuid], "right_label", language.code
                ),
                "position": public_position(position),
                "justification": getattr(position, f"justification_{language.code}"),
            }
            for position in profile.positions
            if position.axis_uuid in content.axes
            and content.axes[position.axis_uuid].get("visible", True)
            and content.axis_definition_complexity(position.axis_uuid)[1] in public_levels
        ],
        **profile_payload(profile, language),
    }


HEAVY_PROFILE_FIELDS = {"positions", "context_answers", "context_assessments"}
EDITORIAL: dict[str, tuple[str, type[Entity] | type[Profile] | type[Relation] | type[Source]]] = {
    "entities": ("ENTITY", Entity),
    "profiles": ("PROFILE", Profile),
    "relations": ("ENTITYRELATION", Relation),
    "sources": ("SOURCE", Source),
}


@router.get("/api/admin/connected/coverage/", operation_id="connectedCoverageAudit")
def editorial_coverage(request: Request, language: Language = Depends(get_language)) -> dict:
    require_admin(request, language)
    return coverage_matrix(get_content(), language.code)


@router.get(
    "/api/admin/connected/export/",
    response_model=ConnectedCatalogue,
    operation_id="connectedCatalogueExport",
)
def editorial_export(
    request: Request,
    response: Response,
    language: Language = Depends(get_language),
) -> dict:
    require_admin(request, language)
    private_response(response)
    response.headers["Content-Disposition"] = 'attachment; filename="13_connected_catalogue.json"'
    # Explicit content-only allowlist: never export users, answers, sessions or audit actors.
    return {
        resource: [
            model.model_validate(row).model_dump()
            for row in table().query_all(
                pk=f"CONTENT#{kind}",
                index_name="GSI1",
            )
        ]
        for resource, (kind, model) in EDITORIAL.items()
    }


def stored_record(item: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in item.items() if key not in STORAGE_FIELDS}


def editorial_resource(resource: str) -> tuple[str, Any]:
    if resource not in EDITORIAL:
        raise NotFoundError("Editorial resource not found")
    return EDITORIAL[resource]


@router.get("/api/admin/connected/{resource}/", operation_id="connectedEditorialList")
def editorial_list(
    resource: str, request: Request, language: Language = Depends(get_language)
) -> dict:
    """Records of a kind. Profiles come without positions or context answers.

    All of them together weigh over 100 MB and Lambda answers at most 6 MB. Read
    the single record before editing a profile.
    """
    require_admin(request, language)
    kind, _ = editorial_resource(resource)
    if resource == "profiles":
        items = [
            {
                **{key: value for key, value in item.items() if key not in HEAVY_PROFILE_FIELDS},
                "positions_count": len(item.get("positions") or []),
            }
            for item in table().iterate(pk=f"CONTENT#{kind}", index_name="GSI1")
        ]
    else:
        items = table().query_all(pk=f"CONTENT#{kind}", index_name="GSI1")
    return {"count": len(items), "results": [stored_record(item) for item in items]}


@router.get("/api/admin/connected/{resource}/{uuid}/", operation_id="connectedEditorialDetail")
def editorial_detail(
    resource: str, uuid: str, request: Request, language: Language = Depends(get_language)
) -> dict[str, Any]:
    require_admin(request, language)
    kind, _ = editorial_resource(resource)
    item = table().get(pk=f"{kind}#{identity(uuid)}", sk="META")
    if not item:
        raise NotFoundError("Editorial record not found")
    return stored_record(item)


def check_editorial_references(record: Entity | Profile | Relation | Source) -> None:
    content = get_content()
    for source_uuid in getattr(record, "source_ids", []):
        if source_uuid not in content.sources:
            raise ValueError("Unknown source")
    if isinstance(record, Profile):
        if record.entity_uuid not in content.entities:
            raise ValueError("Unknown profile entity")
        if not set(record.scope_axis_uuids) <= content.axes.keys():
            raise ValueError("Unknown scope axis")
        for position in record.positions:
            if (
                position.axis_uuid not in content.axes
                or not set(position.source_ids) <= content.sources.keys()
            ):
                raise ValueError("Unknown axis or position source")
    if isinstance(record, Entity) and record.redirect_uuid:
        seen = {record.uuid}
        destination: str | None = record.redirect_uuid
        while destination:
            if destination in seen or destination not in content.entities:
                raise ValueError("Invalid or circular entity redirect")
            seen.add(destination)
            destination = content.entities[destination].get("redirect_uuid")
    if (
        isinstance(record, Relation)
        and {record.source_uuid, record.target_uuid} - content.entities.keys()
    ):
        raise ValueError("Unknown relation entity")


def former_slugs(stored: dict[str, Any], record: Entity) -> list[str]:
    """Slugs that stop being current with this edit, so that their links survive it."""
    current = entity_slugs(get_content()).get(record.uuid, {})
    renamed = [
        slug
        for code, slug in current.items()
        if stored.get(f"name_{code}") != getattr(record, f"name_{code}")
    ]
    return sorted({*record.former_slugs, *(stored.get("former_slugs") or []), *renamed})


@router.put("/api/admin/connected/{resource}/{uuid}/", operation_id="connectedEditorialSave")
@router.patch("/api/admin/connected/{resource}/{uuid}/", operation_id="connectedEditorialPatch")
def editorial_save(
    resource: str,
    uuid: str,
    request: Request,
    payload: Annotated[dict[str, Any], Body()],
    language: Language = Depends(get_language),
) -> dict[str, Any]:
    """Create or edit a record. Whatever the request does not mention keeps its value."""
    actor = require_admin(request, language)
    kind, model = editorial_resource(resource)
    identifier = identity(uuid)
    key = {"pk": f"{kind}#{identifier}", "sk": "META"}
    stored = table().get(**key) or {}
    if request.method == "PATCH" and not stored:
        raise NotFoundError("Editorial record not found")
    try:
        record = model.model_validate({**stored, **payload, "uuid": identifier})
        check_editorial_references(record)
    except ValueError as error:
        raise BadRequestError(str(error)) from error

    values: dict[str, Any] = record.model_dump()
    if isinstance(record, Entity):
        values["former_slugs"] = former_slugs(stored, record)
    content_repo.track_changes()
    # Fields outside the editorial model, such as the pointers to the stages, survive.
    item = content_repo.write_item({**stored, **values, **key, **content_gsi(kind, identifier)})
    if resource == "profiles":
        content_repo.sync_profile_pointers(values)
    content_repo.record_audit(
        actor.get("username"), "update" if stored else "create", resource, identifier
    )
    previous = content_repo.profiles_version()
    version = content_repo.bump_version(profiles=resource == "profiles")
    if resource == "profiles":
        replace_profile(previous, version, item)
    return values
