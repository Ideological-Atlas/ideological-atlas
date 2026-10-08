"""Incrementally apply quality-checked rows from justification checkpoints."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
CHECKPOINTS = (
    ROOT
    / "content"
    / "editorial"
    / "justification-runs"
    / "codex-gpt-6-luna-medium-p2-chunks2-codex-luna-high-366"
)
MANIFESTS = [
    ROOT / "content" / "editorial" / "batches" / f"justifications-366-{number}.json"
    for number in (1, 2, 3)
]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def target_profiles(catalogue: dict) -> dict[str, str]:
    entities_by_name = {entity["name_es"]: entity for entity in catalogue["entities"]}
    profiles_by_entity: dict[str, list[dict]] = {}
    for profile in catalogue["profiles"]:
        if profile.get("scope", "general") == "general":
            profiles_by_entity.setdefault(profile["entity_uuid"], []).append(profile)

    target: dict[str, str] = {}
    names = {name for path in MANIFESTS for name in read_json(path)["entities"]}
    for name in names:
        entity = entities_by_name[name]
        matches = profiles_by_entity.get(entity["uuid"], [])
        if len(matches) != 1:
            raise ValueError(f"expected one general profile for {name}; found {len(matches)}")
        target[matches[0]["uuid"]] = entity["uuid"]
    return target


def public_axis_sections() -> dict[str, str]:
    sections = {
        row["pk"]: row["fields"]["uuid"].replace("-", "")
        for row in read_json(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    return {
        row["fields"]["uuid"].replace("-", ""): sections[row["fields"]["section"]]
        for row in read_json(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
        and row["fields"].get("visible", True)
        and "[TEST" not in (row["fields"].get("name_es") or "")
        and row["fields"].get("section") in sections
    }


def checkpoint_sources(row: dict, accessed: str) -> tuple[list[str], dict[str, dict]]:
    source_ids: list[str] = []
    sources: dict[str, dict] = {}
    for source in (row.get("sources") or [])[:3]:
        url = str(source.get("url") or "").strip()
        title = str(source.get("title") or "").strip()
        parsed = urllib.parse.urlparse(url)
        if not title or parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("complete checkpoint contains a source without a valid title or URL")
        source_id = "web-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
        source_ids.append(source_id)
        sources[source_id] = {
            "uuid": source_id,
            "title": title,
            "url": url,
            "publisher": str(source.get("publisher") or "").strip() or parsed.hostname or "",
            "accessed": accessed,
            "locator": "",
        }
    if not source_ids:
        raise ValueError("complete checkpoint contains a justification without a source")
    return source_ids, sources


def collect_updates(
    checkpoints: list[dict],
    target: dict[str, str],
    axes: dict[str, str],
    accessed: str,
) -> tuple[dict[str, dict], dict[str, dict], int]:
    updates: dict[str, dict] = {}
    sources: dict[str, dict] = {}
    complete_count = 0
    seen: set[tuple[str, str]] = set()

    for checkpoint in checkpoints:
        status = checkpoint.get("status")
        if status not in {"ok", "partial"}:
            continue
        rows = checkpoint.get("justifications") or []
        if status == "partial" and not rows:
            continue
        profile_id = checkpoint.get("profile_uuid")
        if profile_id not in target or target[profile_id] != checkpoint.get("entity_uuid"):
            raise ValueError(f"checkpoint profile is outside the target manifest: {profile_id}")
        if not rows:
            if status == "ok":
                raise ValueError(f"complete checkpoint has no rows: {profile_id}")
            continue

        # A partial 24-axis response can still contain individually valid rows.
        # Keep those rows only when the generator recorded no problem for that
        # axis (including advisory pole/alignment warnings), and never use an
        # axis listed as missing. This avoids discarding sound rows just because
        # one sibling axis in the chunk needs another pass.
        row_axis_ids = {str(row.get("axis_uuid") or "").replace("-", "") for row in rows}
        problems = [str(problem) for problem in checkpoint.get("problems") or []]
        global_problems = [
            problem
            for problem in problems
            if not any(problem.startswith(f"{axis_id}:") for axis_id in row_axis_ids)
        ]
        if global_problems:
            continue
        problem_axes = {
            axis_id
            for axis_id in row_axis_ids
            if any(problem.startswith(f"{axis_id}:") for problem in problems)
        }
        missing_axes = {
            str(axis_id).replace("-", "") for axis_id in checkpoint.get("missing") or []
        }
        accepted_rows = [
            row
            for row in rows
            if str(row.get("axis_uuid") or "").replace("-", "") not in (problem_axes | missing_axes)
        ]
        if status == "ok" and missing_axes:
            raise ValueError("checkpoint marked ok still lists missing axes")

        accepted_count = 0
        for row in accepted_rows:
            axis_id = str(row.get("axis_uuid") or "").replace("-", "")
            if axis_id not in axes:
                raise ValueError(f"checkpoint axis is not public: {axis_id}")
            key = (profile_id, axis_id)
            if key in seen:
                raise ValueError(f"duplicate completed checkpoint axis: {profile_id}/{axis_id}")
            seen.add(key)
            if not str(row.get("es") or "").strip() or not str(row.get("en") or "").strip():
                raise ValueError(f"checkpoint row lacks bilingual text: {profile_id}/{axis_id}")
            evidence = row.get("evidence_status")
            quote = str(row.get("evidence_quote_es") or "").strip()
            if evidence not in {"direct", "no_direct_evidence"}:
                raise ValueError(
                    f"checkpoint row has invalid evidence status: {profile_id}/{axis_id}"
                )
            if (evidence == "direct") != bool(quote):
                raise ValueError(
                    f"checkpoint row has inconsistent evidence quote: {profile_id}/{axis_id}"
                )

            source_ids, row_sources = checkpoint_sources(row, accessed)
            sources.update(row_sources)
            section_id = axes[axis_id]
            updates.setdefault(profile_id, {}).setdefault(section_id, {})[axis_id] = {
                "en": row["en"],
                "es": row["es"],
                "evidence_status": evidence,
                "evidence_quote_es": quote,
                "source_ids": source_ids,
                "status": "ok",
            }
            accepted_count += 1
        if status == "ok" and accepted_count == len(rows):
            complete_count += 1
    return updates, sources, complete_count


def merge_fixture(existing: dict, target: dict[str, str], updates: dict, sources: dict) -> dict:
    merged = dict(existing)
    source_rows = {row["uuid"]: row for row in existing.get("sources", [])}
    for source_id, source in sources.items():
        source_rows.setdefault(source_id, source)
    merged["sources"] = sorted(source_rows.values(), key=lambda row: row["uuid"])

    profile_rows = {row["profile_uuid"]: row for row in existing.get("profiles", [])}
    for profile_id, sections in updates.items():
        profile = profile_rows.setdefault(
            profile_id,
            {"profile_uuid": profile_id, "entity_uuid": target[profile_id], "sections": []},
        )
        section_rows = {
            str(row["section_uuid"]).replace("-", ""): row.get("axes", {})
            for row in profile.get("sections", [])
        }
        for section_id, axes in sections.items():
            section_rows.setdefault(section_id, {}).update(axes)
        profile["sections"] = [
            {"section_uuid": section_id, "axes": axes}
            for section_id, axes in sorted(section_rows.items())
        ]
    merged["profiles"] = sorted(profile_rows.values(), key=lambda row: row["profile_uuid"])
    return merged


def atomic_write(path: Path, value: dict) -> None:
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as temporary:
        json.dump(value, temporary, ensure_ascii=False, indent=2)
        temporary.write("\n")
        temporary_path = Path(temporary.name)
    os.replace(temporary_path, path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=CHECKPOINTS)
    parser.add_argument(
        "--apply", action="store_true", help="write complete checkpoints to the fixture"
    )
    args = parser.parse_args()

    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    fixture_path = FIXTURES / "14_position_justifications.json"
    catalogue = read_json(catalogue_path)
    fixture = read_json(fixture_path)
    checkpoints = [read_json(path) for path in sorted(args.run_dir.glob("*.json"))]
    target = target_profiles(catalogue)
    updates, sources, complete_count = collect_updates(
        checkpoints, target, public_axis_sections(), datetime.now(UTC).date().isoformat()
    )
    row_count = sum(len(axes) for sections in updates.values() for axes in sections.values())
    print(
        json.dumps(
            {
                "complete_checkpoints": complete_count,
                "profiles_touched": len(updates),
                "axes_written": row_count,
                "sources_written": len(sources),
                "applied": args.apply,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if args.apply and updates:
        atomic_write(fixture_path, merge_fixture(fixture, target, updates, sources))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
