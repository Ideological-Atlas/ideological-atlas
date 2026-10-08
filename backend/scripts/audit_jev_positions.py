"""Audit catalogue positions and position justifications with TypeSafe Jev.

The catalogue currently holds 138,846 position rows, 2,125 rows without a
numeric value, 226 profiles with no positions at all and 2,969 generated
justification entries. This script asks Jev, the TypeSafe System One model, for
a second opinion on each row:

* a Score over five descriptive levels, mapped in code to -100..+100;
* a Noul question that measures whether the supplied evidence actually
  addresses the axis, so code can separate a grounded judgment from a guess;
* for generated justifications, a Choice per language that checks whether the
  text is supported by the evidence and a Noul that checks the assigned pole.

Nothing in this script writes the catalogue or the reviewed justification
fixture. Reports are streamed to ``content/editorial/jev-audit/`` (gitignored)
as a JSONL file with one row per audit plus a JSON summary and a Markdown
digest.

Examples:
    uv run --directory backend python scripts/audit_jev_positions.py --check
    uv run --directory backend python scripts/audit_jev_positions.py --dry-run
    uv run --directory backend python scripts/audit_jev_positions.py \
        --sample 4x20 --include-justifications
    uv run --directory backend python scripts/audit_jev_positions.py \
        --full --include-missing --include-justifications --concurrency 8
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
EDITORIAL = ROOT / "content" / "editorial"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
JUSTIFICATIONS = FIXTURES / "14_position_justifications.json"
POSITIONING = EDITORIAL / "entity-positioning.json"
RUNS = EDITORIAL / "jev-audit"
EXTRACTS = EDITORIAL / "wikipedia-extracts"
EXTRACTS_FULL = EXTRACTS / "full"
EXTRACTS_FULLTEXT = EXTRACTS / "fulltext"
EXTRACTS_SECTIONS = EXTRACTS / "sections"
KEY_FILE = ROOT / "jev-api-key"
API_ROOT = "https://api.typesafe.ai/v1"
DEFAULT_MODEL = "jev-1.13.0"
PRICE_INPUT_PER_MTOK = 0.042
LEVEL_VALUES = (-100, -50, 0, 50, 100)
DEFAULT_SAMPLE_ENTITIES = (
    "António de Oliveira Salazar",
    "Social ecology",
    "Republican Party (United States)",
    "Occupy Wall Street",
)
STOPWORDS = {
    "about",
    "after",
    "against",
    "como",
    "con",
    "contra",
    "desde",
    "entre",
    "para",
    "porque",
    "sobre",
    "that",
    "their",
    "this",
    "through",
    "toward",
    "towards",
    "when",
    "where",
    "which",
    "with",
    "without",
}


@dataclass(frozen=True)
class Thresholds:
    """Decision bands used only to label the report; nothing is auto-applied."""

    evidence: float = 0.60
    review: float = 0.35
    agree_delta: int = 25
    conflict_delta: int = 40
    center_band: int = 10


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    requests: int = 0
    cached: int = 0
    failed: int = 0

    def add(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.requests += 1

    @property
    def estimated_cost_usd(self) -> float:
        return self.input_tokens / 1_000_000 * PRICE_INPUT_PER_MTOK


@dataclass
class BatchJob:
    scope: str
    profile_uuid: str
    entity_uuid: str
    tasks: list[dict[str, Any]]

    def signature(self) -> str:
        axis_ids = ",".join(str(task["axis_uuid"]) for task in self.tasks)
        digest = hashlib.sha1(f"{self.scope}:{self.profile_uuid}:{axis_ids}".encode()).hexdigest()[
            :12
        ]
        return f"{self.profile_uuid}__{digest}"

    def cache_path(self, runs_dir: Path, model: str) -> Path:
        return runs_dir / model / self.scope / f"{self.signature()}.json"


@dataclass
class Context:
    entities: dict[str, dict[str, Any]]
    sources: dict[str, dict[str, Any]]
    profiles: dict[str, dict[str, Any]]
    axes: dict[str, dict[str, Any]]
    justifications: dict[tuple[str, str], dict[str, Any]]
    positioning: dict[str, dict[str, Any]]
    references: dict[str, dict[str, Any]]
    include_justifications: bool
    with_passages: bool


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    path = ROOT / ".env"
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def clip(value: Any, limit: int) -> str:
    clean = " ".join(str(value or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rsplit(" ", 1)[0] + "..."


@lru_cache(maxsize=1)
def generator_module() -> Any:
    """Load the existing justification generator to reuse its evidence helpers."""
    path = Path(__file__).with_name("generate_position_justifications.py")
    spec = importlib.util.spec_from_file_location("generate_position_justifications", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load generator module at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def wiki_title(url: str) -> str:
    match = re.search(r"wikipedia\.org/wiki/(.+)$", url or "")
    return urllib.parse.unquote(match.group(1)) if match else ""


def cached_text(base: Path, key: str) -> str:
    path = base / f"{hashlib.sha1(key.encode()).hexdigest()}.txt"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def cached_reference(entity: dict[str, Any]) -> dict[str, Any]:
    """Read the Wikipedia cache without ever touching the network."""
    links = entity.get("wikipedia_urls") or {}
    extracts: dict[str, str] = {}
    records: dict[str, str] = {}
    for language in ("es", "en"):
        title = wiki_title(links.get(language, ""))
        if not title:
            continue
        extracts[language] = cached_text(EXTRACTS_FULL, f"{language}:{title}:True")
        extracts[language] = (
            cached_text(EXTRACTS_FULLTEXT, f"{language}:{title}:fulltext") or extracts[language]
        )
        if not extracts[language]:
            extracts[language] = cached_text(EXTRACTS, f"{language}:{title}:False")
        records[language] = cached_text(EXTRACTS_SECTIONS, f"{language}:{title}:sections")
    return {
        "extract_es": extracts.get("es", ""),
        "extract_en": extracts.get("en", ""),
        "record_es": records.get("es", ""),
        "record_en": records.get("en", ""),
    }


def load_reference(entity: dict[str, Any], sources: dict[str, Any], fetch: bool) -> dict[str, Any]:
    if not fetch:
        return cached_reference(entity)
    return generator_module().entity_reference(entity, sources)


def axis_catalog() -> dict[str, dict[str, Any]]:
    return generator_module().axis_view()


def justification_index(path: Path) -> dict[tuple[str, str], dict[str, Any]]:
    if not path.exists():
        return {}
    payload = load_json(path)
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for profile in payload.get("profiles", []):
        profile_uuid = str(profile.get("profile_uuid") or "")
        for section in profile.get("sections", []):
            section_uuid = str(section.get("section_uuid") or "")
            for axis_uuid, row in (section.get("axes") or {}).items():
                if not isinstance(row, dict):
                    continue
                index[(profile_uuid, str(axis_uuid))] = {**row, "section_uuid": section_uuid}
    return index


def positioning_index(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    payload = load_json(path)
    return {
        str(key): value
        for key, value in payload.items()
        if key != "_readme" and isinstance(value, dict)
    }


def resolve_key(args: argparse.Namespace, env: dict[str, str]) -> str:
    key = args.api_key or os.environ.get("TYPESAFE_API_KEY") or env.get("TYPESAFE_API_KEY")
    if key:
        return key.strip()
    if KEY_FILE.exists():
        return KEY_FILE.read_text(encoding="utf-8").strip()
    raise SystemExit("TYPESAFE_API_KEY is not configured and jev-api-key does not exist")


def resolve_model(args: argparse.Namespace, env: dict[str, str]) -> str:
    return (
        args.model or os.environ.get("TYPESAFE_MODEL") or env.get("TYPESAFE_MODEL") or DEFAULT_MODEL
    )


def http_json(
    method: str,
    url: str,
    key: str,
    body: dict[str, Any] | None = None,
    timeout: int = 180,
    attempts: int = 4,
) -> dict[str, Any]:
    last: Exception | None = None
    for attempt in range(attempts):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Authorization", f"Bearer {key}")
        request.add_header("Content-Type", "application/json")
        try:
            payload = generator_module().request_bytes(request, timeout)
            return json.loads(payload.decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            last = RuntimeError(f"HTTP {error.code}: {detail}")
            if error.code in {429, 500, 502, 503, 504, 520, 522, 524, 529}:
                retry_after = error.headers.get("Retry-After") if error.headers else None
                delay = (
                    float(retry_after)
                    if retry_after and retry_after.isdigit()
                    else 10 + 15 * attempt
                )
                threading.Event().wait(min(delay, 60))
                continue
            raise last from error
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            threading.Event().wait(5 + 10 * attempt)
    raise RuntimeError(f"TypeSafe call failed after {attempts} attempts: {last}")


def typesafe_call(
    key: str,
    model: str,
    state: Any,
    questions: dict[str, Any],
    timeout: int,
    attempts: int,
) -> dict[str, Any]:
    return http_json(
        "POST",
        f"{API_ROOT}/systemone",
        key,
        {"model": model, "state": state, "questions": questions},
        timeout,
        attempts,
    )


def select_profiles(
    profiles: list[dict[str, Any]],
    entities: dict[str, dict[str, Any]],
    only_entity: list[str],
    wanted: list[str],
    limit: int,
) -> list[dict[str, Any]]:
    if only_entity:
        needles = [name.lower() for name in only_entity]
        selected = [
            profile
            for profile in profiles
            if any(
                needle
                in " ".join(
                    str(entities.get(profile["entity_uuid"], {}).get(field) or "")
                    for field in ("name_es", "name_en")
                ).lower()
                for needle in needles
            )
        ]
        return selected
    selected = []
    for name in wanted:
        needle = name.lower()
        matches = [
            profile
            for profile in profiles
            if needle
            in " ".join(
                str(entities.get(profile["entity_uuid"], {}).get(field) or "")
                for field in ("name_es", "name_en")
            ).lower()
        ]
        if matches:
            matches.sort(key=lambda profile: len(profile.get("positions") or []), reverse=True)
            selected.append(matches[0])
    if not selected:
        ranked = sorted(
            profiles,
            key=lambda profile: len(profile.get("positions") or []),
            reverse=True,
        )
        selected = ranked[:limit]
    return selected[:limit]


def parse_sample(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)\s*[xX]\s*(\d+)", value.strip())
    if not match:
        raise argparse.ArgumentTypeError("sample must look like 4x20")
    entities, axes = int(match.group(1)), int(match.group(2))
    if entities < 1 or axes < 1:
        raise argparse.ArgumentTypeError("sample values must be positive")
    return entities, axes


def axis_matches(axis_uuid: str, axis: dict[str, Any], needles: list[str]) -> bool:
    haystack = " ".join(
        [
            axis_uuid,
            str(axis.get("name_es") or ""),
            str(axis.get("name_en") or ""),
            str(axis.get("block_es") or ""),
            str(axis.get("block_en") or ""),
        ]
    ).lower()
    return any(needle.lower() in haystack for needle in needles)


def even_sample(items: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    if len(items) <= size:
        return items
    if size == 1:
        return [items[len(items) // 2]]
    ordered = sorted(
        items,
        key=lambda task: (
            str(task["axis"].get("block_en") or task["axis"].get("block_es") or ""),
            int((task.get("position") or {}).get("value") or 0),
            str(task["axis_uuid"]),
        ),
    )
    step = (len(ordered) - 1) / (size - 1)
    return [ordered[round(index * step)] for index in range(size)]


def axis_tasks(
    profile: dict[str, Any],
    axes: dict[str, dict[str, Any]],
    justifications: dict[tuple[str, str], dict[str, Any]],
    only_axis: list[str],
    include_missing: bool,
    size: int | None,
) -> list[dict[str, Any]]:
    positions = {
        str(position.get("axis_uuid")): position
        for position in profile.get("positions") or []
        if position.get("axis_uuid")
    }
    tasks: list[dict[str, Any]] = []
    for axis_uuid, axis in axes.items():
        if only_axis and not axis_matches(axis_uuid, axis, only_axis):
            continue
        position = positions.get(axis_uuid)
        if position is not None:
            tasks.append(
                {
                    "axis_uuid": axis_uuid,
                    "axis": axis,
                    "position": position,
                    "justification": justifications.get((str(profile.get("uuid")), axis_uuid)),
                    "proposal": False,
                }
            )
        elif include_missing and profile.get("scope") == "general":
            tasks.append(
                {
                    "axis_uuid": axis_uuid,
                    "axis": axis,
                    "position": None,
                    "justification": None,
                    "proposal": True,
                }
            )
    return even_sample(tasks, size) if size else tasks


def chunked(items: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    ordered = sorted(items, key=lambda task: str(task["axis_uuid"]))
    return [ordered[index : index + size] for index in range(0, len(ordered), size)]


def build_references(
    entities: dict[str, dict[str, Any]],
    entity_uuids: set[str],
    sources: dict[str, dict[str, Any]],
    fetch: bool,
) -> dict[str, dict[str, Any]]:
    references: dict[str, dict[str, Any]] = {}
    for entity_uuid in entity_uuids:
        entity = entities.get(entity_uuid)
        if entity:
            references[entity_uuid] = load_reference(entity, sources, fetch)
    return references


def entity_positioning(
    entity: dict[str, Any], positioning: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    return (
        positioning.get(str(entity.get("name_es") or ""))
        or positioning.get(str(entity.get("name_en") or ""))
        or {}
    )


def batch_terms(tasks: list[dict[str, Any]]) -> set[str]:
    """Significant words of the axes in a batch, used to retrieve passages."""
    chunks: list[str] = []
    for task in tasks:
        axis = task["axis"]
        chunks += [
            str(axis.get("name_es") or ""),
            str(axis.get("name_en") or ""),
            str(axis.get("left_es") or ""),
            str(axis.get("left_en") or ""),
            str(axis.get("right_es") or ""),
            str(axis.get("right_en") or ""),
            str(axis.get("description_es") or ""),
            str(axis.get("description_en") or ""),
        ]
    accents = generator_module().ACCENTS
    clean = " ".join(chunks).lower().translate(accents)
    return {word for word in re.split(r"\W+", clean) if len(word) >= 4 and word not in STOPWORDS}


def relevant_passages(reference: dict[str, Any], tasks: list[dict[str, Any]]) -> tuple[str, str]:
    terms = batch_terms(tasks)
    if not terms:
        return "", ""
    retrieve = generator_module().relevant_passages
    text_es = reference.get("fulltext_es") or reference.get("extract_es") or ""
    text_en = reference.get("fulltext_en") or reference.get("extract_en") or ""
    return retrieve(text_es, terms), retrieve(text_en, terms)


def build_state(
    entity: dict[str, Any],
    reference: dict[str, Any],
    positioning: dict[str, Any],
    tasks: list[dict[str, Any]],
    include_justifications: bool,
    with_passages: bool,
) -> dict[str, Any]:
    passages_es, passages_en = relevant_passages(reference, tasks) if with_passages else ("", "")
    evidence = {
        "catalogue_description_es": clip(
            entity.get("description_neutral_es") or entity.get("description_es"), 700
        ),
        "catalogue_description_en": clip(
            entity.get("description_neutral_en") or entity.get("description_en"), 700
        ),
        "documented_positioning_es": clip(positioning.get("es"), 500),
        "documented_positioning_en": clip(positioning.get("en"), 500),
        "wikipedia_es": clip(reference.get("extract_es"), 2800),
        "wikipedia_en": clip(reference.get("extract_en"), 1600),
        "trajectory_es": clip(reference.get("record_es"), 3200),
        "record_en": clip(reference.get("record_en"), 1800),
        "axis_relevant_passages_es": clip(passages_es, 2400),
        "axis_relevant_passages_en": clip(passages_en, 2400),
        "supporter_es": clip(entity.get("description_supporter_es"), 500),
        "supporter_en": clip(entity.get("description_supporter_en"), 500),
        "detractor_es": clip(entity.get("description_detractor_es"), 500),
        "detractor_en": clip(entity.get("description_detractor_en"), 500),
    }
    state: dict[str, Any] = {
        "entity": {
            "name_es": entity.get("name_es"),
            "name_en": entity.get("name_en"),
            "entity_type": entity.get("entity_type"),
            "period_start": entity.get("period_start"),
            "period_end": entity.get("period_end"),
            "places": entity.get("places") or [],
            "traditions": entity.get("traditions") or [],
            "topics": entity.get("topics") or [],
        },
        "entity_evidence": evidence,
    }
    if include_justifications:
        justification_state = {}
        for task in tasks:
            row = task.get("justification")
            position = task.get("position") or {}
            text_es = (row or {}).get("es") or position.get("justification_es") or ""
            text_en = (row or {}).get("en") or position.get("justification_en") or ""
            if not text_es and not text_en:
                continue
            justification_state[str(task["axis_uuid"])] = {
                "es": clip(text_es, 1200),
                "en": clip(text_en, 1200),
                "catalogue_value": position.get("value"),
                "catalogue_status": position.get("status") or "missing",
            }
        state["justifications"] = justification_state
    return state


def build_questions(tasks: list[dict[str, Any]], include_justifications: bool) -> dict[str, Any]:
    questions: dict[str, Any] = {}
    for index, task in enumerate(tasks):
        axis = task["axis"]
        name = axis.get("name_en") or axis.get("name_es") or task["axis_uuid"]
        left = axis.get("left_en") or axis.get("left_es") or "the negative pole"
        right = axis.get("right_en") or axis.get("right_es") or "the positive pole"
        block = axis.get("block_en") or axis.get("block_es") or ""
        description = clip(axis.get("description_en") or axis.get("description_es"), 400)
        instructions = (
            f'Using only state.entity_evidence, rate where the entity falls on the axis "{name}"'
        )
        if block:
            instructions += f" (block: {block})"
        instructions += f". Left pole (negative side): {left}. Right pole (positive side): {right}."
        if description:
            instructions += f" Axis meaning: {description}"
        instructions += " Judge the entity's documented position, not the abstract axis label."
        questions[f"axis_{index}"] = {
            "type": "score",
            "instructions": instructions,
            "criteria": [
                f"Strongly on the negative side: {left}",
                f"Leans to the negative side: {left}",
                "Mixed, contradictory or unclear evidence",
                f"Leans to the positive side: {right}",
                f"Strongly on the positive side: {right}",
            ],
        }
        questions[f"evidence_{index}"] = {
            "type": "noul",
            "instructions": (
                "Does state.entity_evidence contain concrete documented facts about this entity "
                f'that address the axis "{name}" and support a judgment, rather than only generic '
                "framing?"
            ),
            "criteria": {
                "true": "Concrete facts in the evidence address this axis",
                "false": "Little or no concrete evidence about this axis",
            },
        }
        row = task.get("justification")
        position = task.get("position") or {}
        text_es = (row or {}).get("es") or position.get("justification_es") or ""
        text_en = (row or {}).get("en") or position.get("justification_en") or ""
        if not include_justifications or (not text_es and not text_en):
            continue
        questions[f"support_es_{index}"] = {
            "type": "choice",
            "instructions": (
                f'Read state.justifications["{task["axis_uuid"]}"].es, the Spanish justification. '
                "Do its factual claims follow from state.entity_evidence? Judge only what the "
                "text asserts; do not fill gaps with outside knowledge."
            ),
            "criteria": {
                "supported": "Every factual claim in the text is backed by the evidence",
                "partially_supported": (
                    "The gist is backed but at least one factual claim is missing or only "
                    "loosely implied"
                ),
                "unsupported": "The text asserts facts that the evidence does not support",
                "not_checkable": "The text is generic framing with no checkable factual claim",
            },
        }
        questions[f"support_en_{index}"] = {
            "type": "choice",
            "instructions": (
                f'Read state.justifications["{task["axis_uuid"]}"].en, the English justification. '
                "Do its factual claims follow from state.entity_evidence? Judge only what the "
                "text asserts; do not fill gaps with outside knowledge."
            ),
            "criteria": {
                "supported": "Every factual claim in the text is backed by the evidence",
                "partially_supported": (
                    "The gist is backed but at least one factual claim is missing or only "
                    "loosely implied"
                ),
                "unsupported": "The text asserts facts that the evidence does not support",
                "not_checkable": "The text is generic framing with no checkable factual claim",
            },
        }
        questions[f"pole_{index}"] = {
            "type": "noul",
            "instructions": (
                "Do both justification texts place the entity on the side of the axis that "
                f"the catalogue assigns, where negative values mean the left pole ({left}) and "
                f"positive values mean the right pole ({right}), without arguing for the "
                "opposite side?"
            ),
            "criteria": {
                "true": "Both texts are consistent with the assigned side",
                "false": "At least one text argues for the opposite side or contradicts it",
            },
        }
    return questions


def build_payload(job: BatchJob, context: Context) -> tuple[dict[str, Any], dict[str, Any]]:
    entity = context.entities.get(job.entity_uuid, {})
    reference = context.references.get(job.entity_uuid, {})
    positioning = entity_positioning(entity, context.positioning)
    state = build_state(
        entity,
        reference,
        positioning,
        job.tasks,
        context.include_justifications,
        context.with_passages,
    )
    questions = build_questions(job.tasks, context.include_justifications)
    return state, questions


def as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def choice_value(answer: Any) -> str | None:
    if not isinstance(answer, dict):
        return None
    choice = answer.get("choice")
    return str(choice) if choice is not None else None


def noul_value(answer: Any) -> float | None:
    if not isinstance(answer, dict):
        return None
    return as_float(answer.get("noul"))


def margin_from_distribution(probabilities: dict[str, float]) -> tuple[int, int]:
    """Approximate 80% central margins from each side of the Score distribution."""
    if not probabilities:
        return 0, 0
    total = sum(max(0.0, value) for value in probabilities.values())
    if total <= 0:
        return 0, 0
    levels = {int(key): max(0.0, value) / total for key, value in probabilities.items()}
    mean = sum(level * probability for level, probability in levels.items())
    below = sum(probability for level, probability in levels.items() if level < mean)
    above = sum(probability for level, probability in levels.items() if level > mean)
    left_variance = sum(
        probability * (mean - level) ** 2 for level, probability in levels.items() if level < mean
    )
    right_variance = sum(
        probability * (level - mean) ** 2 for level, probability in levels.items() if level > mean
    )
    left_scale = math.sqrt(left_variance / below) if below > 0 else 0.0
    right_scale = math.sqrt(right_variance / above) if above > 0 else 0.0
    left = min(100, round(1.2816 * left_scale * 50))
    right = min(100, round(1.2816 * right_scale * 50))
    return left, right


def evidence_band(evidence: float | None, thresholds: Thresholds) -> str:
    value = evidence if evidence is not None else 0.0
    if value >= thresholds.evidence:
        return "supported"
    if value >= thresholds.review:
        return "review"
    return "insufficient"


def same_direction(catalogue: int, proposed: int, center: int) -> bool:
    opposite = (catalogue > center and proposed < -center) or (
        catalogue < -center and proposed > center
    )
    return not opposite


def classify_verdict(
    catalogue_value: int | None,
    proposed: int,
    evidence: float | None,
    thresholds: Thresholds,
) -> str:
    if catalogue_value is None:
        return "no_existing_value"
    band = evidence_band(evidence, thresholds)
    if band == "insufficient":
        return "insufficient_evidence"
    if not same_direction(catalogue_value, proposed, thresholds.center_band):
        return "direction_conflict"
    delta = abs(proposed - catalogue_value)
    if band == "supported" and delta <= thresholds.agree_delta:
        return "agree"
    if delta >= thresholds.conflict_delta:
        return "magnitude_conflict"
    return "review"


def combined_text_verdict(
    support_es: str | None, support_en: str | None, pole_ok: float | None
) -> str | None:
    supports = [value for value in (support_es, support_en) if value]
    if not supports:
        return None
    if pole_ok is not None and pole_ok < 0.5:
        return "pole_conflict"
    if "unsupported" in supports:
        return "unsupported"
    if "partially_supported" in supports:
        return "partial"
    if all(value == "supported" for value in supports):
        return "supported"
    if all(value == "not_checkable" for value in supports):
        return "not_checkable"
    return "review"


def code_checks(
    text_es: str,
    text_en: str,
    source_ids: list[str],
    sources: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    return {
        "has_digits_es": bool(re.search(r"\d", text_es or "")),
        "has_digits_en": bool(re.search(r"\d", text_en or "")),
        "length_es": len(text_es or ""),
        "length_en": len(text_en or ""),
        "source_ids": list(source_ids or []),
        "sources_resolve": all(source_id in sources for source_id in (source_ids or [])),
    }


def parse_result(
    job: BatchJob,
    stored: dict[str, Any],
    context: Context,
    thresholds: Thresholds,
) -> list[dict[str, Any]]:
    response = stored.get("response") or {}
    answers = response.get("answers") or {}
    rows: list[dict[str, Any]] = []
    for index, task in enumerate(job.tasks):
        axis = task["axis"]
        position = task.get("position") or {}
        score_answer = answers.get(f"axis_{index}")
        score = as_float((score_answer or {}).get("score"))
        evidence = noul_value(answers.get(f"evidence_{index}"))
        if score is None:
            rows.append(
                {
                    "entity_uuid": job.entity_uuid,
                    "profile_uuid": job.profile_uuid,
                    "axis_uuid": task["axis_uuid"],
                    "axis_name_en": axis.get("name_en"),
                    "proposal": bool(task.get("proposal")),
                    "verdict": "error",
                    "error": f"missing score answer axis_{index}",
                }
            )
            continue
        proposed_raw = max(-100.0, min(100.0, -100 + score * 50))
        proposed = round(proposed_raw)
        probabilities = {
            str(key): float(value)
            for key, value in ((score_answer or {}).get("probabilities") or {}).items()
            if as_float(value) is not None
        }
        margin_left, margin_right = margin_from_distribution(probabilities)
        catalogue_value = None
        catalogue_status = "missing"
        if position:
            catalogue_status = str(position.get("status") or "unknown")
            if catalogue_status == "numeric" and position.get("value") is not None:
                catalogue_value = int(position["value"])
        verdict = classify_verdict(catalogue_value, proposed, evidence, thresholds)
        row: dict[str, Any] = {
            "entity_uuid": job.entity_uuid,
            "profile_uuid": job.profile_uuid,
            "entity_name_es": context.entities.get(job.entity_uuid, {}).get("name_es"),
            "entity_name_en": context.entities.get(job.entity_uuid, {}).get("name_en"),
            "axis_uuid": task["axis_uuid"],
            "axis_name_es": axis.get("name_es"),
            "axis_name_en": axis.get("name_en"),
            "block_en": axis.get("block_en"),
            "section_uuid": axis.get("section_uuid"),
            "proposal": bool(task.get("proposal")),
            "catalogue": {
                "status": catalogue_status,
                "value": catalogue_value,
                "margin_left": position.get("margin_left") if position else None,
                "margin_right": position.get("margin_right") if position else None,
            },
            "jev": {
                "proposed_value": proposed,
                "proposed_value_raw": round(proposed_raw, 2),
                "confidence": as_float((score_answer or {}).get("confidence")),
                "evidence": evidence,
                "margin_left": margin_left,
                "margin_right": margin_right,
                "probabilities": probabilities,
                "legend": (score_answer or {}).get("legend"),
            },
            "evidence_band": evidence_band(evidence, thresholds),
            "verdict": verdict,
            "delta": proposed - catalogue_value if catalogue_value is not None else None,
        }
        if context.include_justifications:
            row["justification"] = parse_justification(
                index, task, answers, position, context.sources
            )
        rows.append(row)
    return rows


def parse_justification(
    index: int,
    task: dict[str, Any],
    answers: dict[str, Any],
    position: dict[str, Any],
    sources: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    row = task.get("justification") or {}
    text_es = str(row.get("es") or position.get("justification_es") or "")
    text_en = str(row.get("en") or position.get("justification_en") or "")
    if not text_es and not text_en:
        return None
    support_es = choice_value(answers.get(f"support_es_{index}"))
    support_en = choice_value(answers.get(f"support_en_{index}"))
    pole_ok = noul_value(answers.get(f"pole_{index}"))
    source_ids = list(row.get("source_ids") or position.get("source_ids") or [])
    return {
        "present": True,
        "origin": "fixture" if task.get("justification") else "position",
        "status": row.get("status"),
        "support_es": support_es,
        "support_en": support_en,
        "pole_ok": pole_ok,
        "text_verdict": combined_text_verdict(support_es, support_en, pole_ok),
        **code_checks(text_es, text_en, source_ids, sources),
    }


def scope_label(args: argparse.Namespace) -> str:
    parts = ["full" if args.full else f"sample-{args.sample_label}"]
    if args.include_missing:
        parts.append("missing")
    if args.include_justifications:
        parts.append("justifications")
    return "+".join(parts)


def effective_batch_size(args: argparse.Namespace) -> int:
    size = max(1, args.batch_size)
    if args.include_justifications:
        size = min(size, 32)
    return size


def build_jobs(
    args: argparse.Namespace,
    context: Context,
    selected: list[dict[str, Any]],
    size: int | None,
) -> list[BatchJob]:
    jobs: list[BatchJob] = []
    scope = scope_label(args)
    for profile in selected:
        tasks = axis_tasks(
            profile,
            context.axes,
            context.justifications,
            args.only_axis,
            args.include_missing,
            size,
        )
        if not tasks:
            continue
        for chunk in chunked(tasks, effective_batch_size(args)):
            jobs.append(
                BatchJob(
                    scope=scope,
                    profile_uuid=str(profile.get("uuid") or ""),
                    entity_uuid=str(profile.get("entity_uuid") or ""),
                    tasks=chunk,
                )
            )
    return jobs


def run_job(
    job: BatchJob,
    context: Context,
    key: str,
    model: str,
    args: argparse.Namespace,
    usage: Usage,
    usage_lock: threading.Lock,
) -> dict[str, Any]:
    cache_path = job.cache_path(args.runs_dir, model)
    if cache_path.exists() and not args.force:
        cached = load_json(cache_path)
        with usage_lock:
            usage.cached += 1
        return cached
    state, questions = build_payload(job, context)
    response = typesafe_call(key, model, state, questions, args.timeout, args.attempts)
    stored = {
        "axis_uuids": [str(task["axis_uuid"]) for task in job.tasks],
        "response": response,
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(stored, ensure_ascii=False) + "\n", encoding="utf-8")
    metadata = response.get("usage") or {}
    with usage_lock:
        usage.add(
            int(metadata.get("input_tokens") or 0),
            int(metadata.get("output_tokens") or 0),
        )
    return stored


def append_rows(path: Path, rows: list[dict[str, Any]], lock: threading.Lock) -> None:
    if not rows:
        return
    payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    with lock, path.open("a", encoding="utf-8") as handle:
        handle.write(payload)


def update_top_conflicts(
    conflicts: list[dict[str, Any]], rows: list[dict[str, Any]], limit: int = 500
) -> None:
    for row in rows:
        delta = row.get("delta")
        if row.get("verdict") in {"direction_conflict", "magnitude_conflict"} and delta is not None:
            conflicts.append(
                {
                    "entity_name_es": row.get("entity_name_es"),
                    "entity_name_en": row.get("entity_name_en"),
                    "axis_name_en": row.get("axis_name_en"),
                    "catalogue_value": (row.get("catalogue") or {}).get("value"),
                    "proposed_value": (row.get("jev") or {}).get("proposed_value"),
                    "evidence": (row.get("jev") or {}).get("evidence"),
                    "verdict": row.get("verdict"),
                    "delta": delta,
                }
            )
    if len(conflicts) > limit:
        conflicts.sort(key=lambda item: abs(int(item["delta"])), reverse=True)
        del conflicts[limit:]


def render_markdown(summary: dict[str, Any]) -> str:
    counts = summary["counts"]
    lines = [
        "# TypeSafe/Jev audit",
        "",
        f"- Model: `{summary['model']}`",
        f"- Generated: {summary['generated_at']}",
        f"- Scope: `{summary['scope']}`",
        f"- Batches: {counts['batches']} ({counts['batches_cached']} cached, "
        f"{counts['batches_failed']} failed)",
        f"- Rows: {counts['rows']} ({counts['existing_values']} existing, "
        f"{counts['proposals']} proposals)",
        f"- Coverage: {counts['rows']}/{counts['rows_expected']} rows "
        f"({counts['coverage_fraction']:.1%})",
        f"- Estimated cost: {summary['usage']['estimated_cost_usd']:.4f} USD "
        f"({summary['usage']['input_tokens']} input tokens)",
        "",
        "## Verdicts",
        "",
        "| Verdict | Rows |",
        "| --- | ---: |",
    ]
    for verdict, value in sorted(counts["verdicts"].items()):
        lines.append(f"| {verdict} | {value} |")
    if counts.get("text_verdicts"):
        lines += ["", "## Text checks", "", "| Verdict | Rows |", "| --- | ---: |"]
        for verdict, value in sorted(counts["text_verdicts"].items()):
            lines.append(f"| {verdict} | {value} |")
    lines += [
        "",
        "## Top conflicts",
        "",
        "| Entity | Axis | Catalogue | Jev | Evidence | Verdict |",
    ]
    lines.append("| --- | --- | ---: | ---: | ---: | --- |")
    for conflict in summary.get("top_conflicts", [])[:50]:
        evidence = conflict.get("evidence")
        evidence_text = f"{float(evidence):.2f}" if evidence is not None else ""
        lines.append(
            f"| {conflict.get('entity_name_es')} | {conflict.get('axis_name_en')} | "
            f"{conflict.get('catalogue_value')} | {conflict.get('proposed_value')} | "
            f"{evidence_text} | {conflict.get('verdict')} |"
        )
    if summary.get("errors"):
        lines += ["", "## Errors", ""]
        lines += [f"- {error}" for error in summary["errors"][:20]]
    lines.append("")
    return "\n".join(lines)


def check_api(key: str, model: str, timeout: int, attempts: int) -> int:
    listing = http_json("GET", f"{API_ROOT}/models", key, timeout=timeout, attempts=attempts)
    names = [str(item.get("name")) for item in listing.get("models", [])]
    print(f"models: {', '.join(names)}")
    response = typesafe_call(
        key,
        model,
        "ping",
        {
            "ready": {
                "type": "noul",
                "instructions": "Does state contain the word ping?",
            }
        },
        timeout,
        attempts,
    )
    print(f"model: {response.get('model')} answer: {response.get('answers', {}).get('ready')}")
    return 0


def run_audit(args: argparse.Namespace) -> int:
    env = load_env()
    key = resolve_key(args, env)
    model = resolve_model(args, env)
    if args.check:
        return check_api(key, model, args.timeout, args.attempts)

    catalogue = load_json(args.catalogue)
    entities = {str(entity["uuid"]): entity for entity in catalogue.get("entities", [])}
    sources = {str(source["uuid"]): source for source in catalogue.get("sources", [])}
    profiles = list(catalogue.get("profiles", []))
    axes = axis_catalog()
    justifications = justification_index(args.justifications) if args.include_justifications else {}
    positioning = positioning_index(args.positioning)

    wanted = list(args.only_entity) if args.only_entity else list(DEFAULT_SAMPLE_ENTITIES)
    limit = len(profiles) if args.only_entity else args.entities
    selected = select_profiles(profiles, entities, args.only_entity, wanted, limit)
    if args.full:
        selected = profiles
        if args.only_entity:
            selected = select_profiles(profiles, entities, args.only_entity, wanted, len(profiles))
    if not selected:
        raise SystemExit("no profiles matched the requested scope")

    entity_uuids = {str(profile["entity_uuid"]) for profile in selected}
    references = build_references(entities, entity_uuids, sources, args.fetch_wikipedia)
    context = Context(
        entities=entities,
        sources=sources,
        profiles={str(profile["uuid"]): profile for profile in profiles},
        axes=axes,
        justifications=justifications,
        positioning=positioning,
        references=references,
        include_justifications=args.include_justifications,
        with_passages=not args.no_relevant_passages,
    )
    size = None if args.full else args.axes
    jobs = build_jobs(args, context, selected, size)
    if not jobs:
        raise SystemExit("no batches to audit for the requested scope")
    rows_total = sum(len(job.tasks) for job in jobs)
    print(
        f"scope={scope_label(args)} profiles={len(selected)} batches={len(jobs)} "
        f"rows={rows_total} model={model}",
        flush=True,
    )

    if args.dry_run:
        state, questions = build_payload(jobs[0], context)
        print(
            json.dumps(
                {"state": state, "questions": questions},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    base = args.output or (RUNS / f"{scope_label(args)}-{timestamp}")
    base.parent.mkdir(parents=True, exist_ok=True)
    rows_path = base.with_suffix(".rows.jsonl")
    summary_path = base.with_suffix(".json")
    markdown_path = base.with_suffix(".md")
    rows_path.write_text("", encoding="utf-8")

    thresholds = Thresholds(
        evidence=args.evidence_threshold,
        review=args.review_threshold,
        agree_delta=args.agree_delta,
        conflict_delta=args.conflict_delta,
        center_band=args.center_band,
    )
    usage = Usage()
    usage_lock = threading.Lock()
    rows_lock = threading.Lock()
    verdicts: Counter[str] = Counter()
    evidence_bands: Counter[str] = Counter()
    text_verdicts: Counter[str] = Counter()
    errors: list[str] = []
    conflicts: list[dict[str, Any]] = []
    existing_values = 0
    proposals = 0
    rows_done = 0
    finished = 0

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futures = {
            pool.submit(run_job, job, context, key, model, args, usage, usage_lock): job
            for job in jobs
        }
        for future in as_completed(futures):
            job = futures[future]
            finished += 1
            try:
                stored = future.result()
                rows = parse_result(job, stored, context, thresholds)
            except Exception as error:  # one bad batch must not kill the audit
                usage.failed += 1
                errors.append(f"{job.signature()}: {error}")
                if len(errors) > 100:
                    del errors[100:]
                continue
            append_rows(rows_path, rows, rows_lock)
            rows_done += len(rows)
            for row in rows:
                verdicts[str(row.get("verdict"))] += 1
                evidence_bands[str(row.get("evidence_band"))] += 1
                if row.get("catalogue", {}).get("value") is None:
                    proposals += 1
                else:
                    existing_values += 1
                justification = row.get("justification")
                if isinstance(justification, dict):
                    text_verdicts[str(justification.get("text_verdict") or "unknown")] += 1
            update_top_conflicts(conflicts, rows)
            if finished % 25 == 0 or finished == len(jobs):
                print(
                    f"batches={finished}/{len(jobs)} rows={rows_done} "
                    f"cached={usage.cached} errors={usage.failed}",
                    flush=True,
                )

    conflicts.sort(key=lambda item: abs(int(item["delta"])), reverse=True)
    summary = {
        "model": model,
        "generated_at": datetime.now(UTC).isoformat(),
        "scope": {
            "label": scope_label(args),
            "full": args.full,
            "profiles": len(selected),
            "entities": args.only_entity or list(DEFAULT_SAMPLE_ENTITIES),
            "include_missing": args.include_missing,
            "include_justifications": args.include_justifications,
            "rows_file": str(rows_path),
        },
        "thresholds": asdict(thresholds),
        "counts": {
            "batches": len(jobs),
            "batches_cached": usage.cached,
            "batches_failed": usage.failed,
            "rows": rows_done,
            "rows_expected": rows_total,
            "coverage_fraction": round(rows_done / rows_total, 4) if rows_total else 0,
            "existing_values": existing_values,
            "proposals": proposals,
            "verdicts": dict(verdicts),
            "evidence_bands": dict(evidence_bands),
            "text_verdicts": dict(text_verdicts),
        },
        "usage": {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "requests": usage.requests,
            "estimated_cost_usd": round(usage.estimated_cost_usd, 4),
        },
        "errors": errors,
        "top_conflicts": conflicts[:200],
    }
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")
    print(
        f"report={summary_path} rows={rows_path} markdown={markdown_path} "
        f"cost_usd={usage.estimated_cost_usd:.4f}",
        flush=True,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify key and model, then exit")
    parser.add_argument("--dry-run", action="store_true", help="print the first payload and exit")
    parser.add_argument(
        "--sample",
        type=parse_sample,
        default=(4, 20),
        help="sample scope as NxM entities by axes (default 4x20)",
    )
    parser.add_argument("--full", action="store_true", help="audit every profile and axis")
    parser.add_argument("--only-entity", action="append", default=[], help="restrict to an entity")
    parser.add_argument("--only-axis", action="append", default=[], help="restrict to an axis")
    parser.add_argument(
        "--include-missing",
        action="store_true",
        help="also propose values for axes absent from the profile",
    )
    parser.add_argument(
        "--include-justifications",
        action="store_true",
        help="verify the generated justification texts against the evidence",
    )
    parser.add_argument(
        "--no-relevant-passages",
        action="store_true",
        help="do not retrieve axis-specific Wikipedia passages for each batch",
    )
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument(
        "--batch-size",
        type=int,
        default=40,
        help="axes per request; with justifications it is capped at 32",
    )
    parser.add_argument("--output", type=Path, help="report base path without suffix")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--attempts", type=int, default=6)
    parser.add_argument("--evidence-threshold", type=float, default=0.60)
    parser.add_argument("--review-threshold", type=float, default=0.35)
    parser.add_argument("--agree-delta", type=int, default=25)
    parser.add_argument("--conflict-delta", type=int, default=40)
    parser.add_argument("--center-band", type=int, default=10)
    parser.add_argument("--force", action="store_true", help="ignore cached batches")
    parser.add_argument("--fetch-wikipedia", action="store_true", help="fetch missing extracts")
    parser.add_argument("--catalogue", type=Path, default=CATALOGUE)
    parser.add_argument("--justifications", type=Path, default=JUSTIFICATIONS)
    parser.add_argument("--positioning", type=Path, default=POSITIONING)
    parser.add_argument("--runs-dir", type=Path, default=RUNS)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    args.entities, args.axes = args.sample if not args.full else (0, 0)
    args.sample_label = f"{args.entities}x{args.axes}" if not args.full else "full"
    return run_audit(args)


if __name__ == "__main__":
    raise SystemExit(main())
