"""Offline validation of the connected catalogue, media and recovery archives."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend/src"))
from app.schemas.connected import ConnectedCatalogue, Media  # noqa: E402


def load(path: Path):
    return json.loads(path.read_text())


def validate(fixtures: Path) -> list[str]:
    errors = []
    try:
        data = ConnectedCatalogue.model_validate(load(fixtures / "13_connected_catalogue.json"))
    except ValueError as error:
        return [str(error)]
    entities = {e.uuid: e for e in data.entities}
    manifest = load(fixtures / "media-manifest.json")
    if {row["entity_uuid"] for row in manifest} != entities.keys() or len(manifest) != len(
        entities
    ):
        errors.append("Media manifest must cover every connected entity exactly once")
    for row in manifest:
        entity = entities[row["entity_uuid"]]
        if entity.status != "retired" and not entity.media:
            errors.append(f"No reviewed media for {entity.name_es}")
        if (
            entity.entity_type in {"figura", "opinion"}
            and entity.status != "retired"
            and entity.media
            and entity.media.role != "portrait"
        ):
            errors.append(f"Figure lacks an identifiable portrait: {entity.name_es}")
        if entity.media:
            if Media.model_validate(row["media"]) != entity.media:
                errors.append(f"Stale media manifest for {entity.uuid}")
            for asset in {entity.media.path, entity.media.original_path} - {None}:
                path = fixtures / "connected-media" / Path(asset).name
                if not path.is_file():
                    errors.append(f"Missing asset {path.name}")
            path = fixtures / "connected-media" / Path(entity.media.path).name
            if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                errors.append(f"Asset checksum mismatch {path.name}")
        for language in ("es", "en"):
            description = getattr(entity, f"description_{language}")
            if entity.status != "retired" and (
                not description.strip()
                or "technical and detailed description" in description
                or "Político cabron" in description
            ):
                errors.append(f"Unreviewed or corrupt definition: {entity.name_es} {language}")
    axes = {
        row["fields"]["uuid"].replace("-", "")
        for row in load(fixtures / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
    }
    for profile in data.profiles:
        if not ({p.axis_uuid for p in profile.positions} | set(profile.scope_axis_uuids)) <= axes:
            errors.append(f"Unknown question in {profile.uuid}")
    resolutions = load(fixtures.parent / "editorial/legacy-resolutions.json")
    legacy = {
        row["fields"]["uuid"].replace("-", "")
        for row in load(fixtures / "05_ideologies.json")
        if row["model"] == "ideology.ideology"
    }
    if {row["legacy_uuid"] for row in resolutions} != legacy or len(resolutions) != len(legacy):
        errors.append("Legacy resolution ledger is incomplete or duplicated")
    for row in resolutions:
        if not set(row["destinations"]) <= entities.keys() or not row["reason"]:
            errors.append(f"Unresolved legacy identity {row['legacy_uuid']}")
    print(
        json.dumps(
            {
                "active_entities": Counter(
                    e.entity_type for e in data.entities if e.status != "retired"
                ),
                "published_profiles": Counter(
                    entities[p.entity_uuid].entity_type
                    for p in data.profiles
                    if p.status == "published"
                ),
                "verified_wikipedia": sum(
                    bool(e.wikipedia_urls) for e in data.entities if e.status != "retired"
                ),
                "media_entries": sum(bool(e.media) for e in data.entities if e.status != "retired"),
                "silhouettes": sum(
                    bool(e.media and e.media.style == "silhouette")
                    for e in data.entities
                    if e.status != "retired" and e.entity_type in {"figura", "opinion"}
                ),
                "numeric_positions": sum(
                    p.status == "numeric" for profile in data.profiles for p in profile.positions
                ),
                "resolved_legacy_entries": len(resolutions),
                "sources": len(data.sources),
                "relations": len(data.relations),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return errors


def validate_editorial(fixtures: Path) -> list[str]:
    path = fixtures.parent / "editorial/legacy-position-review.jsonl"
    if not path.exists():
        return ["Missing individual review ledger for 77,280 positions and 1,342 context answers"]
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    pending = sum(row.get("status") not in {"reviewed", "retired"} for row in rows)
    errors = (
        [f"Individual documentary review incomplete: {pending}/{len(rows)} pending"]
        if pending
        else []
    )
    originals = {}
    for filename in ("06_axis_definitions.json", "07_conditioner_definitions.json"):
        for row in load(fixtures / filename):
            originals[row["fields"]["uuid"].replace("-", "")] = row
    if len(rows) != len(originals) or {row["record_uuid"] for row in rows} != originals.keys():
        errors.append("Individual review ledger does not cover every original exactly once")
    for row in rows:
        original = originals.get(row["record_uuid"])
        if not original:
            continue
        digest = hashlib.sha256(
            json.dumps(original, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        if row["original_sha256"] != digest:
            errors.append(f"Stale original fingerprint: {row['record_uuid']}")
        if row.get("status") in {"reviewed", "retired"} and not row.get("review_note", "").strip():
            errors.append(f"Review decision without justification: {row['record_uuid']}")
    return errors


def validate_visual(fixtures: Path) -> list[str]:
    catalogue = load(fixtures / "13_connected_catalogue.json")
    decisions_path = fixtures.parent / "editorial/silhouette-review.json"
    decisions = (
        {r["entity_uuid"]: r for r in load(decisions_path)} if decisions_path.exists() else {}
    )
    errors = []
    for entity in catalogue["entities"]:
        if entity["entity_type"] not in {"figura", "opinion"} or entity["status"] == "retired":
            continue
        media, decision = entity.get("media") or {}, decisions.get(entity["uuid"], {})
        if (
            media.get("style") != "silhouette"
            or decision.get("status") != "reviewed"
            or decision.get("path") != media.get("path")
            or not decision.get("review_note")
        ):
            errors.append(f"Figure silhouette not visually approved: {entity['name_es']}")
        if decision.get("rights_status") == "pending":
            errors.append(f"Silhouette rights pending verification: {entity['name_es']}")
    from validate_entity_symbols import validate_entity_symbols
    from validate_entity_visuals import validate_entity_visuals
    from validate_figure_visuals import validate_figure_visuals

    errors.extend(validate_entity_symbols(fixtures))
    errors.extend(validate_entity_visuals(fixtures))
    errors.extend(validate_figure_visuals(fixtures))
    return errors


def check_archive(inventory_path: Path) -> None:
    inventory = load(inventory_path)
    archive = inventory_path.parent / inventory["archive"]
    with archive.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == inventory["sha256"], archive
    with tarfile.open(archive) as saved:
        assert len(saved.getmembers()) == len(inventory["files"])
        for row in inventory["files"]:
            with saved.extractfile(row["path"]) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == row["sha256"], row[
                    "path"
                ]
    print(f"Verified archive: {archive.name}, {len(inventory['files'])} files")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=ROOT / "content/fixtures")
    parser.add_argument("--archives", action="store_true")
    parser.add_argument("--editorial", action="store_true")
    parser.add_argument("--visual", action="store_true")
    parser.add_argument("--coverage", action="store_true")
    args = parser.parse_args()
    errors = validate(args.fixtures.resolve())
    if args.editorial:
        errors.extend(validate_editorial(args.fixtures.resolve()))
    if args.visual:
        errors.extend(validate_visual(args.fixtures.resolve()))
    if args.coverage:
        from audit_connected_coverage import fixture_content

        from app.services.editorial_coverage import coverage_matrix

        report = coverage_matrix(fixture_content(args.fixtures.resolve()))
        if not report["passed"]:
            errors.append(
                f"Coverage gate failed: {report['passed_cells']}/{report['total_cells']} cells passed"
            )
    if args.archives:
        for path in (
            ROOT / "content/archive/2026-09-14-original-inventory.json",
            ROOT / "content/archive/2026-09-14-recovery/inventory.json",
            ROOT / "content/archive/2026-09-14-full-review-start/inventory.json",
        ):
            check_archive(path)
    for error in errors:
        print(f"ERROR: {error}")
    if not errors:
        print("Connected catalogue integrity checks passed.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
