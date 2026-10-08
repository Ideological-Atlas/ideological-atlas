"""Stable identifiers shared by the curated-content tools."""

from __future__ import annotations

import re
import unicodedata
from uuid import NAMESPACE_URL, uuid5

BASE = "https://ideologicalatlas.com"


def slug(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def entity_uuid(name_en: str) -> str:
    return uuid5(NAMESPACE_URL, f"{BASE}/entity/{slug(name_en)}").hex


def profile_uuid(entity: str, suffix: str = "complete") -> str:
    return uuid5(NAMESPACE_URL, f"{BASE}/profile/{entity}/{suffix}").hex


def identity_source_uuid(entity: str) -> str:
    return f"identity-{entity}"


BLEND_SOURCE_UUID = "editorial-blend-positions"
