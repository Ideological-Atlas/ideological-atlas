"""Audit target-profile coverage, bilingual justifications, and source links."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
BATCHES = ROOT / "content" / "editorial" / "batches"
MANIFESTS = [BATCHES / f"justifications-366-{number}.json" for number in (1, 2, 3)]


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def public_axis_ids() -> set[str]:
    sections = {
        row["pk"]
        for row in read(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    return {
        row["fields"]["uuid"].replace("-", "")
        for row in read(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
        and row["fields"].get("visible", True)
        and "[TEST" not in (row["fields"].get("name_es") or "")
        and row["fields"].get("section") in sections
    }


def audit() -> dict:
    catalogue = read(FIXTURES / "13_connected_catalogue.json")
    justifications = read(FIXTURES / "14_position_justifications.json")
    expected_names: set[str] = set()
    manifest_overlap: set[str] = set()
    partition_sizes: list[int] = []
    for path in MANIFESTS:
        names = read(path)["entities"]
        partition_sizes.append(len(names))
        manifest_overlap.update(expected_names.intersection(names))
        expected_names.update(names)

    axes = public_axis_ids()
    entities = {row["uuid"]: row for row in catalogue["entities"]}
    entities_by_name = {row["name_es"]: row for row in catalogue["entities"]}
    profiles_by_entity: dict[str, list[dict]] = {}
    for profile in catalogue["profiles"]:
        if profile.get("scope", "general") == "general":
            profiles_by_entity.setdefault(profile["entity_uuid"], []).append(profile)

    catalogue_sources = {row["uuid"] for row in catalogue.get("sources", [])}
    justification_sources = {row["uuid"] for row in justifications.get("sources", [])}
    justification_profiles: dict[str, list[dict]] = {}
    for profile in justifications.get("profiles", []):
        justification_profiles.setdefault(profile["profile_uuid"], []).append(profile)

    target_profiles: list[dict] = []
    missing_entities: list[str] = []
    missing_profiles: list[str] = []
    profile_ambiguities: list[str] = []
    position_gaps: dict[str, int] = {}
    invalid_positions: list[str] = []
    missing_justification_axes: list[str] = []
    partial_justification_axes: list[str] = []
    invalid_justifications: list[str] = []
    target_justification_status = Counter()

    for name in sorted(expected_names):
        entity = entities_by_name.get(name)
        if entity is None or entity.get("status") != "published":
            missing_entities.append(name)
            continue
        profiles = profiles_by_entity.get(entity["uuid"], [])
        if not profiles:
            missing_profiles.append(name)
            continue
        if len(profiles) != 1:
            profile_ambiguities.append(name)
        profile = max(profiles, key=lambda row: len(row.get("positions", [])))
        target_profiles.append(profile)

        position_rows = profile.get("positions", [])
        position_ids = [row["axis_uuid"].replace("-", "") for row in position_rows]
        position_counts = Counter(position_ids)
        duplicates = [axis for axis, count in position_counts.items() if count > 1]
        unknown = set(position_ids) - axes
        position_gaps[name] = len(axes - set(position_ids))
        if duplicates or unknown:
            invalid_positions.append(
                f"{name}: duplicate_axes={len(duplicates)} unknown_axes={len(unknown)}"
            )
        for position in position_rows:
            if position.get("status") == "numeric":
                source_ids = position.get("source_ids") or []
                if not source_ids or any(
                    source_id not in catalogue_sources for source_id in source_ids
                ):
                    invalid_positions.append(f"{name}: numeric position has unresolved sources")
                    break

        sidecars = justification_profiles.get(profile["uuid"], [])
        sidecar_axes: dict[str, dict] = {}
        for sidecar in sidecars:
            for section in sidecar.get("sections", []):
                for axis_uuid, row in section.get("axes", {}).items():
                    axis_id = axis_uuid.replace("-", "")
                    if axis_id in sidecar_axes:
                        invalid_justifications.append(
                            f"{name}: duplicate justification axis {axis_id}"
                        )
                    sidecar_axes[axis_id] = row
        for axis_id in sorted(axes - set(sidecar_axes)):
            missing_justification_axes.append(f"{name}:{axis_id}")
        for axis_id, row in sidecar_axes.items():
            status = str(row.get("status") or "missing")
            target_justification_status[status] += 1
            if axis_id not in axes:
                invalid_justifications.append(f"{name}: unknown justification axis {axis_id}")
            if not str(row.get("es") or "").strip() or not str(row.get("en") or "").strip():
                invalid_justifications.append(f"{name}: empty bilingual justification {axis_id}")
            evidence_status = str(row.get("evidence_status") or "")
            evidence_quote = str(row.get("evidence_quote_es") or "").strip()
            if evidence_status not in {"direct", "no_direct_evidence"}:
                invalid_justifications.append(f"{name}: invalid evidence status {axis_id}")
            elif evidence_status == "direct" and not evidence_quote:
                invalid_justifications.append(f"{name}: direct evidence without quote {axis_id}")
            elif evidence_status == "no_direct_evidence" and evidence_quote:
                invalid_justifications.append(f"{name}: quote without direct evidence {axis_id}")
            if status != "ok":
                partial_justification_axes.append(f"{name}:{axis_id}:{status}")
            source_ids = row.get("source_ids") or []
            if not source_ids or any(
                source_id not in justification_sources for source_id in source_ids
            ):
                invalid_justifications.append(f"{name}: unresolved justification source {axis_id}")

    active_entities = [row for row in catalogue["entities"] if row.get("status") == "published"]
    active_without_general = [
        entity["name_es"]
        for entity in active_entities
        if not profiles_by_entity.get(entity["uuid"])
    ]
    active_duplicate_general = [
        entities[entity_uuid]["name_es"]
        for entity_uuid, profiles in profiles_by_entity.items()
        if entity_uuid in entities
        and entities[entity_uuid].get("status") == "published"
        and len(profiles) > 1
    ]
    return {
        "target_entities": len(expected_names),
        "manifest_partition_sizes": partition_sizes,
        "manifest_overlap": sorted(manifest_overlap),
        "public_axes": len(axes),
        "target_profiles_found": len(target_profiles),
        "target_positions_full": sum(gap == 0 for gap in position_gaps.values()),
        "target_positions_gap_histogram": dict(sorted(Counter(position_gaps.values()).items())),
        "target_justification_status": dict(sorted(target_justification_status.items())),
        "missing_entities": missing_entities,
        "missing_profiles": missing_profiles,
        "profile_ambiguities": profile_ambiguities,
        "invalid_positions": invalid_positions,
        "missing_justification_axes": len(missing_justification_axes),
        "partial_justification_axes": len(partial_justification_axes),
        "invalid_justifications_count": len(invalid_justifications),
        "invalid_justifications": invalid_justifications[:50],
        "active_entities": len(active_entities),
        "active_entities_without_general_profile": active_without_general,
        "active_entities_with_multiple_general_profiles": active_duplicate_general,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument(
        "--require-complete",
        action="store_true",
        help="exit non-zero until all target positions and justifications are complete",
    )
    args = parser.parse_args()
    report = audit()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"target entities={report['target_entities']} profiles={report['target_profiles_found']}"
        )
        print(
            f"public axes={report['public_axes']} fully covered={report['target_positions_full']}"
        )
        print(f"position gaps={report['target_positions_gap_histogram']}")
        print(f"justification statuses={report['target_justification_status']}")
        print(
            "missing justification axes="
            f"{report['missing_justification_axes']} partial={report['partial_justification_axes']}"
        )
        print(f"invalid justification rows={report['invalid_justifications_count']}")
        print(
            f"active entities={report['active_entities']} without general profile="
            f"{len(report['active_entities_without_general_profile'])}"
        )
    complete = (
        report["target_entities"] == 366
        and report["manifest_partition_sizes"] == [122, 122, 122]
        and not report["manifest_overlap"]
        and report["public_axes"] == 279
        and report["target_profiles_found"] == 366
        and report["target_positions_full"] == 366
        and not report["missing_entities"]
        and not report["missing_profiles"]
        and not report["profile_ambiguities"]
        and not report["invalid_positions"]
        and report["missing_justification_axes"] == 0
        and report["partial_justification_axes"] == 0
        and report["invalid_justifications_count"] == 0
        and report["active_entities"] == 721
        and not report["active_entities_without_general_profile"]
    )
    return 1 if args.require_complete and not complete else 0


if __name__ == "__main__":
    raise SystemExit(main())
