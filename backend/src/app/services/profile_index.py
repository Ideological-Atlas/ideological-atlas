"""Profiles reduced to what a ranking or a list needs.

A profile item carries hundreds of bilingual justifications. Ranking all of them
only takes the numeric positions and the context answers, which are about one
hundredth of the size.
"""

import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings
from app.db.client import table
from app.schemas.connected import Profile
from app.services import catalogue_snapshot
from app.services.content_cache import Content, is_settled, version_age

SUMMARY_FIELDS = (
    "uuid",
    "status",
    "entity_uuid",
    "name_es",
    "name_en",
    "period_start",
    "period_end",
    "editorial_version",
    "scope",
    "scope_axis_uuids",
    "scope_label_es",
    "scope_label_en",
    "media",
)
Position = tuple[int, int, int]

# In the catalogue, a value next to the centre often means "nothing is known". The two kinds of
# profile do not overlap: undocumented ones take a side in less than a third of the questions and
# real centrists in more than 60 %.
CENTRE_WIDTH = 10
MINIMUM_DEFINED_SHARE = 0.4
MINIMUM_POSITIONS_TO_JUDGE = 100


def takes_sides(values: Iterable[int]) -> bool:
    """False when a long profile is almost empty, whose affinity would mean nothing.

    Otherwise all of them would look alike, even if they belong to rival parties.
    """
    known = list(values)
    defined = sum(1 for value in known if value > CENTRE_WIDTH or value < -CENTRE_WIDTH)
    return len(known) < MINIMUM_POSITIONS_TO_JUDGE or defined / len(known) >= MINIMUM_DEFINED_SHARE


@dataclass(slots=True)
class IndexedProfile:
    """`positions` maps an axis to its value and margins; only numeric ones are kept."""

    data: dict[str, Any]
    positions: dict[str, Position] = field(default_factory=dict)
    context: dict[str, str] = field(default_factory=dict)
    valid: bool = True
    comparable: bool = field(init=False)

    def __post_init__(self) -> None:
        self.comparable = takes_sides(value for value, _, _ in self.positions.values())

    @property
    def uuid(self) -> str:
        return str(self.data["uuid"])

    @property
    def entity_uuid(self) -> str:
        return str(self.data.get("entity_uuid", ""))

    @property
    def is_thematic(self) -> bool:
        return bool(self.data.get("scope") == "thematic")


ProfileIndex = dict[str, IndexedProfile]


def context_answers(profile: Profile) -> dict[str, str]:
    """Decided context answers; a structured assessment always wins over the old field."""
    answers = {
        uuid: assessment.answer
        for uuid, assessment in profile.context_assessments.items()
        if assessment.status == "answered" and assessment.answer
    }
    for uuid, answer in profile.context_answers.items():
        if uuid not in profile.context_assessments and answer:
            answers[uuid] = answer
    return answers


def index_profile(item: Mapping[str, Any]) -> IndexedProfile:
    try:
        profile = Profile.model_validate(item)
    except ValueError:
        summary = {key: item.get(key) for key in SUMMARY_FIELDS}
        return IndexedProfile({**summary, "scope": summary["scope"] or "general"}, valid=False)
    return IndexedProfile(
        profile.model_dump(include=set(SUMMARY_FIELDS)),
        {
            row.axis_uuid: (row.value, row.margin_left, row.margin_right)
            for row in profile.positions
            if row.status == "numeric" and row.value is not None
        },
        context_answers(profile),
    )


def build_index(items: Iterable[Mapping[str, Any]]) -> ProfileIndex:
    return {item["uuid"]: index_profile(item) for item in items}


def published(index: ProfileIndex) -> ProfileIndex:
    return {uuid: item for uuid, item in index.items() if item.data.get("status") == "published"}


def to_document(index: ProfileIndex) -> dict[str, Any]:
    axes = sorted({axis for profile in index.values() for axis in profile.positions})
    number = {axis: position for position, axis in enumerate(axes)}
    return {
        "axes": axes,
        "profiles": [
            {
                "data": profile.data,
                "positions": [
                    value
                    for axis, numbers in profile.positions.items()
                    for value in (number[axis], *numbers)
                ],
                "context": profile.context,
                "valid": profile.valid,
            }
            for profile in index.values()
        ],
    }


def from_document(document: dict[str, Any]) -> ProfileIndex:
    axes = document["axes"]
    index: ProfileIndex = {}
    for row in document["profiles"]:
        flat = row["positions"]
        index[row["data"]["uuid"]] = IndexedProfile(
            row["data"],
            dict(
                zip(
                    map(axes.__getitem__, flat[::4]),
                    zip(flat[1::4], flat[2::4], flat[3::4], strict=True),
                    strict=True,
                )
            ),
            row["context"],
            row["valid"],
        )
    return index


_lock = threading.Lock()
# Version, every profile and the published ones.
_cached: tuple[str, ProfileIndex, ProfileIndex] | None = None

# Building the index reads more than 200 MB and takes about 25 seconds. After a publication the
# worker does it, and meanwhile visitors keep the previous index instead of waiting. If nobody has
# prepared the new one after this long, the instance that needs it builds it.
REBUILD_GRACE_SECONDS = 900
SNAPSHOT_RETRY_SECONDS = 20
# Version whose index is still being prepared, and when to look for it again.
_awaited: tuple[str, float] | None = None


def clear_profile_index() -> None:
    global _cached, _awaited
    _cached = _awaited = None


def profile_index(content: Content) -> ProfileIndex:
    """Published profiles for the catalogue version of `content`.

    For a few seconds after a publication they may still be the previous ones.
    """
    if content.profiles:
        # Fixtures and scripts hold the whole profiles in memory.
        return published(build_index(content.profiles.values()))
    return _load(content.profiles_version)[2]


def all_profiles(content: Content) -> ProfileIndex:
    """Every profile, drafts included. Only for the panel."""
    return _load(content.profiles_version, exact=True)[1]


def build_profile_index(content: Content) -> ProfileIndex:
    """Index of exactly this version, read from the table and stored when it is missing."""
    return _load(content.profiles_version, exact=True)[2]


def _load(version: str, *, exact: bool = False) -> tuple[str, ProfileIndex, ProfileIndex]:
    global _cached, _awaited
    cached = _cached
    if cached and cached[0] == version:
        return cached
    with _lock:
        if _cached and _cached[0] == version:
            return _cached
        may_wait = (
            not exact
            and bool(settings.catalogue_bucket)
            and version_age(version) < REBUILD_GRACE_SECONDS
        )
        if (
            may_wait
            and _cached
            and _awaited
            and _awaited[0] == version
            and time.monotonic() < _awaited[1]
        ):
            return _cached
        # An instance that already has an index only downloads the one it needs.
        wanted = None if may_wait and not _cached else version
        stored = catalogue_snapshot.read_stored("profiles", wanted)
        if stored and (stored[0] == version or may_wait):
            index = from_document(stored[1])
            _cached = (stored[0], index, published(index))
        if _cached and (_cached[0] == version or may_wait):
            _awaited = (version, time.monotonic() + SNAPSHOT_RETRY_SECONDS)
            return _cached
        index = build_index(table().iterate(pk="CONTENT#PROFILE", index_name="GSI1"))
        if is_settled(version):
            catalogue_snapshot.write("profiles", version, to_document(index))
        _cached = (version, index, published(index))
        return _cached


def replace_profile(previous_version: str, version: str, item: Mapping[str, Any]) -> None:
    """Carry one edited profile over to the next version without reading the other 725."""
    global _cached
    with _lock:
        if _cached and _cached[0] == previous_version:
            index = dict(_cached[1])
        else:
            document = catalogue_snapshot.read("profiles", previous_version)
            if not document:
                return
            index = from_document(document)
        index.update(build_index([item]))
        _cached = (version, index, published(index))
        catalogue_snapshot.write("profiles", version, to_document(index))
