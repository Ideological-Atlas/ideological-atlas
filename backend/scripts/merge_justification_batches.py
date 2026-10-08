"""Validate and atomically merge the three fresh 366-profile justification batches."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
OUTPUT = FIXTURES / "14_position_justifications.json"
MANIFESTS = [
    ROOT / "content" / "editorial" / "batches" / f"justifications-366-{number}.json"
    for number in (1, 2, 3)
]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def public_axes() -> set[str]:
    sections = {
        row["pk"]
        for row in load(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    return {
        row["fields"]["uuid"].replace("-", "")
        for row in load(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
        and row["fields"].get("visible", True)
        and "[TEST" not in (row["fields"].get("name_es") or "")
        and row["fields"].get("section") in sections
    }


def atomic_write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as temporary:
        json.dump(value, temporary, ensure_ascii=False, indent=2)
        temporary.write("\n")
        name = temporary.name
    os.replace(name, path)


def merge(inputs: list[Path], apply: bool) -> dict:
    if len(inputs) != 3:
        raise ValueError("exactly three batch files are required")
    catalogue = load(CATALOGUE)
    existing = load(OUTPUT)
    axes = public_axes()
    names: set[str] = set()
    entities_by_name = {row["name_es"]: row for row in catalogue["entities"]}
    target_profile_ids: set[str] = set()
    for manifest in MANIFESTS:
        batch_names = set(load(manifest)["entities"])
        if names & batch_names:
            raise ValueError("target manifests overlap")
        names |= batch_names
    for name in names:
        entity = entities_by_name.get(name)
        if not entity:
            raise ValueError(f"manifest entity is missing from catalogue: {name}")
        matching = [
            row
            for row in catalogue["profiles"]
            if row["entity_uuid"] == entity["uuid"] and row.get("scope", "general") == "general"
        ]
        if len(matching) != 1:
            raise ValueError(f"expected one general profile for {name}; found {len(matching)}")
        target_profile_ids.add(matching[0]["uuid"])

    new_profiles: dict[str, dict] = {}
    new_sources: dict[str, dict] = {}
    issues: list[str] = []
    row_count = 0
    for input_path in inputs:
        batch = load(input_path)
        new_sources.update({row["uuid"]: row for row in batch.get("sources", [])})
        for profile in batch.get("profiles", []):
            profile_id = profile["profile_uuid"]
            if profile_id not in target_profile_ids:
                issues.append(f"unexpected profile in {input_path.name}: {profile_id}")
                continue
            if profile_id in new_profiles:
                issues.append(f"duplicate profile across batch outputs: {profile_id}")
            new_profiles[profile_id] = profile

    if set(new_profiles) != target_profile_ids:
        issues.append(
            f"profile coverage: {len(new_profiles)}/{len(target_profile_ids)}; "
            f"missing={len(target_profile_ids - set(new_profiles))}"
        )
    source_ids = {row["uuid"] for row in existing.get("sources", [])} | set(new_sources)
    for profile_id, profile in new_profiles.items():
        axis_rows: dict[str, dict] = {}
        for section in profile.get("sections", []):
            for axis_id, row in section.get("axes", {}).items():
                axis_id = axis_id.replace("-", "")
                if axis_id in axis_rows:
                    issues.append(f"{profile_id}: duplicate axis {axis_id}")
                axis_rows[axis_id] = row
        if set(axis_rows) != axes:
            issues.append(
                f"{profile_id}: axes {len(axis_rows)}/{len(axes)} "
                f"missing={len(axes - set(axis_rows))} unknown={len(set(axis_rows) - axes)}"
            )
        for axis_id, row in axis_rows.items():
            row_count += 1
            if row.get("status") != "ok":
                issues.append(f"{profile_id}/{axis_id}: status={row.get('status')}")
            if not row.get("es", "").strip() or not row.get("en", "").strip():
                issues.append(f"{profile_id}/{axis_id}: missing bilingual text")
            evidence = row.get("evidence_status")
            quote = str(row.get("evidence_quote_es") or "").strip()
            if evidence not in {"direct", "no_direct_evidence"}:
                issues.append(f"{profile_id}/{axis_id}: invalid evidence status")
            elif evidence == "direct" and not quote:
                issues.append(f"{profile_id}/{axis_id}: direct evidence lacks quote")
            elif evidence == "no_direct_evidence" and quote:
                issues.append(f"{profile_id}/{axis_id}: unsupported quote present")
            if not row.get("source_ids") or any(
                source_id not in source_ids for source_id in row.get("source_ids", [])
            ):
                issues.append(f"{profile_id}/{axis_id}: unresolved citation")

    report = {
        "target_profiles": len(target_profile_ids),
        "profiles_received": len(new_profiles),
        "public_axes": len(axes),
        "expected_rows": len(target_profile_ids) * len(axes),
        "received_rows": row_count,
        "issues": issues,
    }
    if issues:
        return report
    if apply:
        replacement = {
            row["profile_uuid"]: row
            for row in existing.get("profiles", [])
            if row.get("profile_uuid") not in target_profile_ids
        }
        replacement.update(new_profiles)
        merged = dict(existing)
        sources = {row["uuid"]: row for row in existing.get("sources", [])}
        sources.update(new_sources)
        merged["sources"] = sorted(sources.values(), key=lambda row: row["uuid"])
        merged["profiles"] = sorted(replacement.values(), key=lambda row: row["profile_uuid"])
        atomic_write(OUTPUT, merged)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs=3, type=Path)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="replace target profiles after all checks pass",
    )
    args = parser.parse_args()
    report = merge(args.inputs, args.apply)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
