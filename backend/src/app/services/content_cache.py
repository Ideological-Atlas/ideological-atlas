import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from app.core.config import settings
from app.core.i18n import DEFAULT_LANGUAGE
from app.db.client import table
from app.db.keys import content_version_key
from app.services import catalogue_snapshot
from app.services.calculation import ANSWER_SEPARATOR, INDIFFERENT, is_indifferent_answer


def localized(item: dict[str, Any] | None, field_name: str, language: str) -> Any:
    if not item:
        return None

    for candidate in (f"{field_name}_{language}", f"{field_name}_{DEFAULT_LANGUAGE}", field_name):
        value = item.get(candidate)
        if value not in (None, ""):
            return value
    return item.get(f"{field_name}_es")


STORAGE_FIELDS = {"pk", "sk", "gsi1pk", "gsi1sk"}
COLLECTIONS = {
    "complexities": "COMPLEXITY",
    "sections": "SECTION",
    "axes": "AXIS",
    "conditioners": "CONDITIONER",
    "tags": "TAG",
    "religions": "RELIGION",
    "countries": "COUNTRY",
    "regions": "REGION",
    "relations": "RELATION",
    "entities": "ENTITY",
    "sources": "SOURCE",
    "entity_relations": "ENTITYRELATION",
    "rules": "RULE",
}


@dataclass
class Content:
    version: str = ""
    # Changes only with the profiles, so that editing a question keeps their index.
    profiles_version: str = ""
    complexities: dict[str, dict[str, Any]] = field(default_factory=dict)
    sections: dict[str, dict[str, Any]] = field(default_factory=dict)
    axes: dict[str, dict[str, Any]] = field(default_factory=dict)
    conditioners: dict[str, dict[str, Any]] = field(default_factory=dict)
    tags: dict[str, dict[str, Any]] = field(default_factory=dict)
    religions: dict[str, dict[str, Any]] = field(default_factory=dict)
    countries: dict[int, dict[str, Any]] = field(default_factory=dict)
    regions: dict[int, dict[str, Any]] = field(default_factory=dict)
    relations: list[dict[str, Any]] = field(default_factory=list)
    entities: dict[str, dict[str, Any]] = field(default_factory=dict)
    profiles: dict[str, dict[str, Any]] = field(default_factory=dict)
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)
    entity_relations: dict[str, dict[str, Any]] = field(default_factory=dict)
    rules: list[dict[str, Any]] = field(default_factory=list)
    section_rules: dict[str, list[dict[str, Any]]] = field(default_factory=dict, init=False)
    axis_rules: dict[str, list[dict[str, Any]]] = field(default_factory=dict, init=False)
    conditioner_rules: dict[str, list[dict[str, Any]]] = field(default_factory=dict, init=False)
    conditioner_target_rules: dict[str, list[dict[str, Any]]] = field(
        default_factory=dict, init=False
    )

    prepared_ideologies: OrderedDict[str, dict[str, Any]] = field(
        default_factory=OrderedDict, repr=False
    )
    prepared_lock: Any = field(default_factory=threading.Lock, repr=False)
    # The legacy ideology definitions are ~79k rows. Loading them on every cold
    # start made the connected catalogue wait minutes, so they are fetched the
    # first time the questionnaire or the panel actually asks for them.
    _ideologies: dict[str, dict[str, Any]] = field(default_factory=dict, repr=False)
    _ideologies_loaded: bool = field(default=False, repr=False)
    _ideologies_lock: Any = field(default_factory=threading.Lock, repr=False)
    recent_profiles: OrderedDict[str, dict[str, Any]] = field(
        default_factory=OrderedDict, repr=False
    )
    # Values computed from this version, such as cards, slugs and facets.
    derived: dict[Any, Any] = field(default_factory=dict, repr=False)
    settled: bool = True

    @property
    def ideologies(self) -> dict[str, dict[str, Any]]:
        if self._ideologies:
            self._ideologies_loaded = True
            return self._ideologies
        if not self._ideologies_loaded:
            with self._ideologies_lock:
                if not self._ideologies_loaded:
                    for item in _load_partition("CONTENT#IDEOLOGY"):
                        self._ideologies[item["uuid"]] = item
                    self._ideologies_loaded = True
        return self._ideologies

    def fill(self, collection: str, items: list[dict[str, Any]]) -> None:
        if collection in {"relations", "rules"}:
            setattr(self, collection, items)
        elif collection in {"countries", "regions"}:
            setattr(self, collection, {int(item["id"]): item for item in items})
        else:
            setattr(self, collection, {item["uuid"]: item for item in items})

    def to_document(self) -> dict[str, list[dict[str, Any]]]:
        def rows(collection: Any) -> list[dict[str, Any]]:
            values = collection.values() if isinstance(collection, dict) else collection
            return [
                {key: value for key, value in item.items() if key not in STORAGE_FIELDS}
                for item in values
            ]

        return {
            **{collection: rows(getattr(self, collection)) for collection in COLLECTIONS},
            "ideologies": rows(self.ideologies),
        }

    def remember(self, key: Any, build: Callable[[], Any]) -> Any:
        if key not in self.derived:
            self.derived[key] = build()
        return self.derived[key]

    def _answer_positions(self, conditioner_uuid: str) -> dict[str, int]:
        """Position of each accepted value in its list, whatever the language."""

        def build() -> dict[str, int]:
            conditioner = self.conditioners.get(conditioner_uuid, {})
            return {
                str(value).strip().lower(): index
                for name in ("accepted_values_en", "accepted_values_es")
                for index, value in enumerate(conditioner.get(name) or [])
            }

        positions: dict[str, int] = self.remember(("answers", conditioner_uuid), build)
        return positions

    def answer_in(self, conditioner_uuid: str, value: Any, language: str) -> Any:
        """Translate an accepted value, or several; anything else is returned as it came."""
        if ANSWER_SEPARATOR in str(value or ""):
            chosen = str(value).split(ANSWER_SEPARATOR)
            return ANSWER_SEPARATOR.join(
                str(self.answer_in(conditioner_uuid, item, language)) for item in chosen
            )
        position = self._answer_positions(conditioner_uuid).get(str(value or "").strip().lower())
        if position is None and is_indifferent_answer(value):
            return INDIFFERENT.get(language, value)
        values = self.conditioners.get(conditioner_uuid, {}).get(f"accepted_values_{language}")
        return (
            value if position is None or not values or position >= len(values) else values[position]
        )

    def canonical_answer(self, conditioner_uuid: str, value: Any) -> str:
        """Comparable form of an answer: the same for the Spanish and the English value.

        Several options are sorted, and one that stands for others is replaced by them.
        """
        answer = str(self.answer_in(conditioner_uuid, value, "es") or "").strip().lower()
        conditioner = self.conditioners.get(conditioner_uuid, {})
        if not conditioner.get("multiple"):
            return answer
        groups = {
            name.lower(): [member.lower() for member in members]
            for name, members in (conditioner.get("option_groups") or {}).items()
        }
        chosen = {item.strip() for item in answer.split(ANSWER_SEPARATOR)} - {""}
        return ANSWER_SEPARATOR.join(
            sorted({member for item in chosen for member in groups.get(item) or [item]})
        )

    def __post_init__(self) -> None:
        self.build_rule_indexes()

    def can_be_met(self, rule: dict[str, Any]) -> bool:
        """Whether somebody can still answer what the rule depends on.

        A rule on a retired question or context would hide its owner from everyone.
        """
        conditioner = self.conditioners.get(rule.get("conditioner_uuid", ""))
        if not conditioner or not conditioner.get("visible", True):
            return False
        if conditioner.get("type") != "axis_range":
            return True
        source = self.axes.get(conditioner.get("source_axis_uuid") or "")
        return bool(source and source.get("visible", True))

    def build_rule_indexes(self) -> None:
        self.section_rules = {}
        self.axis_rules = {}
        self.conditioner_rules = {}
        self.conditioner_target_rules = {}

        for rule in self.rules:
            if not rule.get("active", True) or not self.can_be_met(rule):
                continue
            kind = rule.get("kind")
            if kind == "section":
                self.section_rules.setdefault(rule["owner_uuid"], []).append(rule)
            elif kind == "axis":
                self.axis_rules.setdefault(rule["owner_uuid"], []).append(rule)
            elif kind == "conditioner":
                self.conditioner_rules.setdefault(rule["conditioner_uuid"], []).append(rule)
                self.conditioner_target_rules.setdefault(rule["owner_uuid"], []).append(rule)

    @property
    def ordered_complexities(self) -> list[dict[str, Any]]:
        return sorted(self.complexities.values(), key=lambda item: item.get("complexity", 0))

    def visible_complexities(self) -> list[dict[str, Any]]:
        return [item for item in self.ordered_complexities if item.get("visible", True)]

    def sections_of(self, complexity_uuid: str) -> list[dict[str, Any]]:
        items = [
            item
            for item in self.sections.values()
            if item.get("complexity_uuid") == complexity_uuid
        ]
        return sorted(items, key=lambda item: item.get("created", ""))

    def axes_of(self, section_uuid: str) -> list[dict[str, Any]]:
        items = [
            item
            for item in self.axes.values()
            if item.get("section_uuid") == section_uuid and item.get("visible", True)
        ]
        return sorted(items, key=lambda item: item.get("created", ""))

    def conditioners_of(self, complexity_uuid: str) -> list[dict[str, Any]]:
        relevant = {
            uuid
            for uuid, conditioner in self.conditioners.items()
            if complexity_uuid in conditioner.get("complexity_uuids", [])
        }

        pool = set(relevant)
        while pool:
            parents = {
                rule["conditioner_uuid"]
                for uuid in pool
                for rule in self.conditioner_target_rules.get(uuid, [])
            }
            children = {
                rule["owner_uuid"] for uuid in pool for rule in self.conditioner_rules.get(uuid, [])
            }
            new_ids = (parents | children) - relevant
            if not new_ids:
                break
            relevant.update(new_ids)
            pool = set(new_ids)

        conditioners = [
            self.conditioners[uuid]
            for uuid in relevant
            if uuid in self.conditioners and self.conditioners[uuid].get("visible", True)
        ]
        return sorted(conditioners, key=lambda item: item.get("created", ""))

    def axis_definition_complexity(self, axis_uuid: str) -> tuple[str | None, str | None]:
        axis = self.axes.get(axis_uuid)
        if not axis:
            return None, None
        section = self.sections.get(axis.get("section_uuid", ""))
        if not section:
            return axis.get("section_uuid"), None
        return axis.get("section_uuid"), section.get("complexity_uuid")

    def conditioner_inferred_complexity(self, conditioner_uuid: str) -> str | None:
        conditioner = self.conditioners.get(conditioner_uuid)
        if not conditioner:
            return None
        complexities = conditioner.get("complexity_uuids") or []
        return complexities[0] if complexities else None

    def compute_conditioner_complexities(
        self, conditioner_uuid: str, seen_uuids: frozenset[str] = frozenset()
    ) -> list[str]:
        section_complexities: list[str] = []
        axis_complexities: list[str] = []

        own = [entry for entry in self.rules if entry.get("conditioner_uuid") == conditioner_uuid]
        for entry in [entry for entry in own if entry.get("active", True)] or own:
            if entry.get("kind") == "section":
                section = self.sections.get(entry["owner_uuid"])
                if section and section.get("complexity_uuid"):
                    section_complexities.append(section["complexity_uuid"])
            elif entry.get("kind") == "axis":
                axis = self.axes.get(entry["owner_uuid"])
                if not axis:
                    continue
                section = self.sections.get(axis.get("section_uuid", ""))
                if section and section.get("complexity_uuid"):
                    axis_complexities.append(section["complexity_uuid"])

        conditioner = self.conditioners.get(conditioner_uuid) or {}
        source_axis_uuid = conditioner.get("source_axis_uuid")
        source_complexities: list[str] = []
        if source_axis_uuid:
            _, complexity_uuid = self.axis_definition_complexity(source_axis_uuid)
            if complexity_uuid:
                source_complexities.append(complexity_uuid)

        ordered = section_complexities or axis_complexities or source_complexities
        if not ordered:
            # A context question that gates nothing belongs with the ones it followed,
            # even when that rule is no longer active.
            seen_uuids = seen_uuids | {conditioner_uuid}
            for entry in self.rules:
                parent = entry.get("conditioner_uuid", "")
                if (
                    entry.get("kind") == "conditioner"
                    and entry.get("owner_uuid") == conditioner_uuid
                    and parent not in seen_uuids
                ):
                    ordered += self.compute_conditioner_complexities(parent, seen_uuids)
        seen: list[str] = []
        for value in ordered:
            if value not in seen:
                seen.append(value)
        return seen

    def rebuild_conditioner_complexities(self) -> None:
        for conditioner_uuid, conditioner in self.conditioners.items():
            conditioner["complexity_uuids"] = self.compute_conditioner_complexities(
                conditioner_uuid
            )

    def ideology_index(self) -> list[dict[str, Any]]:
        items = [
            ideology
            for ideology in self.ideologies.values()
            if ideology.get("visible", True) and ideology.get("axis_definition_count", 0) >= 15
        ]
        return sorted(items, key=lambda item: item.get("name_es", "").lower())


_cache_lock = threading.Lock()
_cached_content: Content | None = None
_version_checked_at = float("-inf")
VERSION_CHECK_SECONDS = 30
SETTLE_SECONDS = 15
MAX_RECENT_PROFILES = 64


def _load_partition(pk: str) -> list[dict[str, Any]]:
    return table().query_all(pk=pk, index_name="GSI1")


def _load_from_database(version: str, profiles_version: str) -> Content:
    content = Content(version=version, profiles_version=profiles_version)
    for collection, kind in COLLECTIONS.items():
        content.fill(collection, _load_partition(f"CONTENT#{kind}"))
    return content


def _load_content(version: str, profiles_version: str) -> Content:
    document = catalogue_snapshot.read("content", version)
    if document:
        content = Content(version=version, profiles_version=profiles_version)
        for collection in COLLECTIONS:
            content.fill(collection, document[collection])
        content._ideologies = {item["uuid"]: item for item in document["ideologies"]}
        content._ideologies_loaded = True
    else:
        content = _load_from_database(version, profiles_version)

    content.build_rule_indexes()
    content.rebuild_conditioner_complexities()
    content.settled = is_settled(version)
    if not document and content.settled and settings.catalogue_bucket:
        catalogue_snapshot.write("content", version, content.to_document())
    return content


def is_settled(version: str) -> bool:
    """Tell whether an edit is old enough to have reached the index.

    Partitions are read through an eventually consistent index. What is read just
    after an edit may miss it, so it is neither stored nor kept for long.
    """
    return version_age(version) > SETTLE_SECONDS


def version_age(version: str) -> float:
    """Seconds since that version was announced; infinite when it carries no date."""
    try:
        edited = datetime.strptime(version[:14], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
    except ValueError:
        return float("inf")
    return (datetime.now(UTC) - edited).total_seconds()


def get_profile(profile_uuid: str) -> dict[str, Any] | None:
    """Read one whole profile directly; the entity item keeps the pointer.

    The cache hangs from the content, so an edit drops it in every instance. A
    missing profile is not remembered: it may be published at any moment.
    """
    content = get_content()
    if profile_uuid in content.profiles:
        return content.profiles[profile_uuid]
    with content.prepared_lock:
        cached = content.recent_profiles.get(profile_uuid)
        if cached is not None:
            content.recent_profiles.move_to_end(profile_uuid)
            return cached
    item = table().get(pk=f"PROFILE#{profile_uuid}", sk="META")
    if item is not None:
        with content.prepared_lock:
            content.recent_profiles[profile_uuid] = item
            if len(content.recent_profiles) > MAX_RECENT_PROFILES:
                content.recent_profiles.popitem(last=False)
    return item


def get_content(force_reload: bool = False) -> Content:
    """Catalogue of the current version. `force_reload` checks that version right now."""
    global _cached_content, _version_checked_at

    with _cache_lock:
        now = time.monotonic()
        cached = _cached_content
        if (
            not force_reload
            and cached is not None
            and now - _version_checked_at < VERSION_CHECK_SECONDS
        ):
            return cached

        version_item = table().get(**content_version_key()) or {}
        version = str(version_item.get("version", "0"))
        profiles_version = str(version_item.get("profiles_version") or version)
        if (
            cached is None
            or cached.version != version
            or (not cached.settled and (force_reload or is_settled(version)))
        ):
            cached = _load_content(version, profiles_version)
            _cached_content = cached
        # Start the freshness window before loading, so slow reads do not extend it.
        _version_checked_at = now
        return cached


def invalidate_content() -> None:
    global _cached_content, _version_checked_at
    with _cache_lock:
        _cached_content = None
        _version_checked_at = float("-inf")


@lru_cache
def empty_content() -> Content:
    return Content()
