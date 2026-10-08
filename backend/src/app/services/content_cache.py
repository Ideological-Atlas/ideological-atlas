import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from app.core.i18n import DEFAULT_LANGUAGE
from app.db.client import table
from app.db.keys import content_version_key


def localized(item: dict[str, Any] | None, field_name: str, language: str) -> Any:
    if not item:
        return None

    for candidate in (f"{field_name}_{language}", f"{field_name}_{DEFAULT_LANGUAGE}", field_name):
        value = item.get(candidate)
        if value not in (None, ""):
            return value
    return item.get(f"{field_name}_es")


@dataclass
class Content:
    version: str = ""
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
    _profiles_loaded: bool = field(default=False, repr=False)
    _profiles_lock: Any = field(default_factory=threading.Lock, repr=False)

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

    def __post_init__(self) -> None:
        self.build_rule_indexes()

    def build_rule_indexes(self) -> None:
        self.section_rules = {}
        self.axis_rules = {}
        self.conditioner_rules = {}
        self.conditioner_target_rules = {}

        for rule in self.rules:
            if not rule.get("active", True):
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

    def compute_conditioner_complexities(self, conditioner_uuid: str) -> list[str]:
        section_complexities: list[str] = []
        axis_complexities: list[str] = []

        for entry in self.rules:
            if entry.get("conditioner_uuid") != conditioner_uuid:
                continue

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


def _load_partition(pk: str) -> list[dict[str, Any]]:
    return table().query_all(pk=pk, index_name="GSI1")


def _load_content(version: str) -> Content:
    content = Content(version=version)

    for item in _load_partition("CONTENT#COMPLEXITY"):
        content.complexities[item["uuid"]] = item
    for item in _load_partition("CONTENT#SECTION"):
        content.sections[item["uuid"]] = item
    for item in _load_partition("CONTENT#AXIS"):
        content.axes[item["uuid"]] = item
    for item in _load_partition("CONTENT#CONDITIONER"):
        content.conditioners[item["uuid"]] = item
    for item in _load_partition("CONTENT#TAG"):
        content.tags[item["uuid"]] = item
    for item in _load_partition("CONTENT#RELIGION"):
        content.religions[item["uuid"]] = item
    for item in _load_partition("CONTENT#COUNTRY"):
        content.countries[int(item["id"])] = item
    for item in _load_partition("CONTENT#REGION"):
        content.regions[int(item["id"])] = item
    content.relations = _load_partition("CONTENT#RELATION")
    for kind, collection in (
        ("ENTITY", content.entities),
        ("SOURCE", content.sources),
        ("ENTITYRELATION", content.entity_relations),
    ):
        for item in _load_partition(f"CONTENT#{kind}"):
            collection[item["uuid"]] = item

    content.rules = _load_partition("CONTENT#RULE")
    content.build_rule_indexes()
    content.rebuild_conditioner_complexities()
    return content


def ensure_profiles(content: Content) -> dict[str, dict[str, Any]]:
    """Load the profile partition on first use.

    A published profile carries every documented axis, so the partition is the
    heaviest read of the catalogue. The encyclopedia only needs entities, and
    the comparison loads profiles when it actually compares them.
    """
    if not content._profiles_loaded:
        if content.profiles:
            content._profiles_loaded = True
            return content.profiles
        with content._profiles_lock:
            if not content._profiles_loaded:
                for item in _load_partition("CONTENT#PROFILE"):
                    content.profiles[item["uuid"]] = item
                content._profiles_loaded = True
    return content.profiles


_profile_items: dict[str, dict[str, Any] | None] = {}


def get_profile(profile_uuid: str) -> dict[str, Any] | None:
    """Read one profile directly; the entity item keeps the pointer.

    The entity detail and the single-profile comparison only need the requested
    profile, so they must not pay for the whole profile partition.
    """
    if profile_uuid not in _profile_items:
        _profile_items[profile_uuid] = table().get(pk=f"PROFILE#{profile_uuid}", sk="META")
    return _profile_items[profile_uuid]


def get_content(force_reload: bool = False) -> Content:
    global _cached_content, _version_checked_at

    with _cache_lock:
        now = time.monotonic()
        if (
            not force_reload
            and _cached_content is not None
            and now - _version_checked_at < VERSION_CHECK_SECONDS
        ):
            return _cached_content

        version_item = table().get(**content_version_key()) or {}
        version = str(version_item.get("version", "0"))
        if force_reload or _cached_content is None or _cached_content.version != version:
            _cached_content = _load_content(version)
        # Start the freshness window before loading, so slow reads do not extend it.
        _version_checked_at = now
        return _cached_content


def invalidate_content() -> None:
    global _cached_content, _version_checked_at
    with _cache_lock:
        _cached_content = None
        _version_checked_at = float("-inf")
        _profile_items.clear()


@lru_cache
def empty_content() -> Content:
    return Content()
