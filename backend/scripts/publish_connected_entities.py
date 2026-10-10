"""Preview or atomically publish selected, already approved connected entities.

The default preview is offline. Supplying --table also compares live records;
only --apply writes. Media paths are immutable and changed live sources are
rejected, so publishing two entities cannot silently alter another profile.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend/src"))

from app.db.client import normalize_numbers  # noqa: E402
from app.db.keys import content_gsi, content_version_key  # noqa: E402
from app.schemas.connected import (  # noqa: E402
    ConnectedCatalogue,
    Entity,
    Media,
    PositionJustification,
    Profile,
    Relation,
    Source,
)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_selection(fixtures: Path, entity_ids: set[str]) -> dict:
    catalogue = ConnectedCatalogue.model_validate(load(fixtures / "13_connected_catalogue.json"))
    entities = [row for row in catalogue.entities if row.uuid in entity_ids]
    if not entity_ids or {row.uuid for row in entities} != entity_ids:
        raise ValueError("Select known entity UUIDs explicitly")
    profiles = [row for row in catalogue.profiles if row.entity_uuid in entity_ids]
    relations = [
        row for row in catalogue.relations if {row.source_uuid, row.target_uuid} <= entity_ids
    ]
    errors = []
    for entity in entities:
        if entity.status != "published":
            errors.append(f"Entity {entity.name_es} is {entity.status}")
        own = [row for row in profiles if row.entity_uuid == entity.uuid]
        if not own or any(row.status != "published" for row in own):
            errors.append(f"Every selected profile must be published: {entity.name_es}")
    if any(row.status != "published" for row in relations):
        errors.append("Every selected relationship must be published")
    known_axes = {
        row["fields"]["uuid"].replace("-", "")
        for row in load(fixtures / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
    }
    for profile in profiles:
        if not {row.axis_uuid for row in profile.positions} <= known_axes:
            raise ValueError(f"Unknown axis in profile {profile.uuid}")
    evidenced: list[Entity | Profile | Relation] = [*entities, *profiles, *relations]
    source_ids = {uuid for record in evidenced for uuid in record.source_ids}
    for profile in profiles:
        source_ids.update(uuid for row in profile.positions for uuid in row.source_ids)
        source_ids.update(
            uuid for row in profile.context_assessments.values() for uuid in row.source_ids
        )
    items = []
    for kind, records in (
        ("ENTITY", entities),
        ("PROFILE", profiles),
        ("ENTITYRELATION", relations),
    ):
        for row in records:
            item = {
                "pk": f"{kind}#{row.uuid}",
                "sk": "META",
                **content_gsi(kind, row.uuid),
                **row.model_dump(),
            }
            if kind == "ENTITY":
                item["profile_uuids"] = sorted(
                    p.uuid for p in profiles if p.entity_uuid == row.uuid
                )
                item["published_profile_uuids"] = sorted(
                    p.uuid
                    for p in profiles
                    if p.entity_uuid == row.uuid and p.status == "published"
                )
            items.append(item)
    details_path = fixtures / "14_position_justifications.json"
    details = load(details_path) if details_path.exists() else {"sources": [], "profiles": []}
    selected_profiles = {row.uuid: row for row in profiles}
    for detail in details.get("profiles", []):
        detail_profile = selected_profiles.get(detail["profile_uuid"])
        if not detail_profile:
            continue
        if detail.get("entity_uuid") != detail_profile.entity_uuid:
            raise ValueError("Justification entity does not match its selected profile")
        positions = {row.axis_uuid: row for row in detail_profile.positions}
        for section in detail["sections"]:
            for axis, row in section["axes"].items():
                PositionJustification.model_validate(row)
                if axis not in positions:
                    raise ValueError("Justification does not belong to its profile")
                if set(row.get("source_ids", [])) != set(positions[axis].source_ids):
                    raise ValueError("Justification sources differ from the profile position")
            refs = sorted(
                {uuid for row in section["axes"].values() for uuid in row.get("source_ids", [])}
            )
            source_ids.update(refs)
            items.append(
                {
                    "pk": f"JUSTIFICATION#{detail_profile.uuid}",
                    "sk": f"SECTION#{section['section_uuid']}",
                    "profile_uuid": detail_profile.uuid,
                    "entity_uuid": detail_profile.entity_uuid,
                    "section_uuid": section["section_uuid"],
                    "axes": section["axes"],
                    "source_ids": refs,
                    "model": detail.get("model", details.get("model", "")),
                    "generated_at": detail.get("generated_at", details.get("generated_at", "")),
                }
            )
    sources = {row["uuid"]: row for row in details.get("sources", [])}
    sources.update({row.uuid: row.model_dump() for row in catalogue.sources})
    if not source_ids <= sources.keys():
        raise ValueError("Unknown documentary source")
    for uuid in sorted(source_ids):
        source = Source.model_validate(sources[uuid]).model_dump()
        items.append(
            {"pk": f"SOURCE#{uuid}", "sk": "META", **content_gsi("SOURCE", uuid), **source}
        )
    manifest = {row["entity_uuid"]: row for row in load(fixtures / "media-manifest.json")}
    media = {}
    for entity in entities:
        if not entity.media or entity.uuid not in manifest:
            raise ValueError(f"Missing reviewed media: {entity.name_es}")
        record = manifest[entity.uuid]
        if (
            record.get("review_status") != "reviewed"
            or Media.model_validate(record["media"]) != entity.media
        ):
            raise ValueError(f"Unreviewed or stale media: {entity.name_es}")
        for asset in [
            entity.media,
            *(p.media for p in profiles if p.entity_uuid == entity.uuid and p.media),
        ]:
            for key in dict.fromkeys((asset.path, asset.original_path)):
                if key is None:
                    continue
                path = fixtures / "connected-media" / Path(key).name
                if not path.is_file():
                    raise ValueError(f"Missing asset: {key}")
                media[key] = {
                    "path": str(path),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
        if media[entity.media.path]["sha256"] != record["sha256"]:
            raise ValueError(f"Asset checksum mismatch: {entity.name_es}")
    keys = [(row["pk"], row["sk"]) for row in items]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate selected record")
    return {
        "entity_uuids": sorted(entity_ids),
        "items": items,
        "media": media,
        "publication_errors": errors,
    }


def read_changes(selection: dict, table) -> list[dict]:
    changes = []
    for item in selection["items"]:
        key = {field: item[field] for field in ("pk", "sk")}
        before = normalize_numbers(table.get_item(Key=key, ConsistentRead=True).get("Item"))
        if before == item:
            continue
        if before and item["pk"].startswith("SOURCE#"):
            raise ValueError(f"Existing shared source differs; use a new source UUID: {item['pk']}")
        if (
            before
            and item["pk"].startswith("ENTITY#")
            and not set(before.get("profile_uuids", [])) <= set(item["profile_uuids"])
        ):
            raise ValueError("Live entity has profiles absent from the fixture")
        changes.append({"key": key, "before": before, "after": item})
    return changes


def transaction_operation(change: dict, table_name: str) -> dict:
    serializer = TypeSerializer()
    before = change["before"]
    condition = "attribute_not_exists(#pk)"
    names = {"#pk": "pk"}
    values = {}
    if before:
        names = {f"#f{n}": key for n, key in enumerate(before)}
        values = {f":v{n}": serializer.serialize(value) for n, value in enumerate(before.values())}
        condition = " AND ".join(f"#f{n} = :v{n}" for n in range(len(before)))
    after = change["after"]
    args = {
        "TableName": table_name,
        "ConditionExpression": condition,
        "ExpressionAttributeNames": names,
    }
    if values:
        args["ExpressionAttributeValues"] = values
    if after is None:
        return {
            "Delete": {
                **args,
                "Key": {key: serializer.serialize(value) for key, value in change["key"].items()},
            }
        }
    return {
        "Put": {**args, "Item": {key: serializer.serialize(value) for key, value in after.items()}}
    }


def validate_transaction(operations: list[dict]) -> None:
    for operation in operations:
        item = operation.get("Put", {}).get("Item")
        if item and len(json.dumps(item).encode()) > 390_000:
            raise ValueError("Selected record is too large; split long justifications by section")
    if len(operations) > 100 or len(json.dumps(operations).encode()) > 4_000_000:
        raise ValueError("Selection exceeds one atomic DynamoDB transaction; select fewer entities")


def upload_media(media: dict, s3, bucket: str, *, apply: bool) -> list[str]:
    missing = []
    for key, asset in media.items():
        try:
            remote = s3.get_object(Bucket=bucket, Key=key)
        except ClientError as error:
            if error.response["Error"]["Code"] not in {"NoSuchKey", "404"}:
                raise
            missing.append(key)
        else:
            with remote["Body"] as body:
                digest = hashlib.sha256(body.read()).hexdigest()
            if digest != asset["sha256"]:
                raise ValueError(f"Live media differs; use a versioned path: {key}")
    if apply:
        for key in missing:
            asset = media[key]
            raw = Path(asset["path"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != asset["sha256"]:
                raise ValueError(f"Local media changed since validation: {key}")
            try:
                s3.put_object(
                    Bucket=bucket,
                    Key=key,
                    Body=raw,
                    ContentType=mimetypes.guess_type(key)[0] or "application/octet-stream",
                    CacheControl="public, max-age=31536000, immutable",
                    Metadata={"sha256": asset["sha256"]},
                    IfNoneMatch="*",
                )
            except ClientError as error:
                if error.response["Error"]["Code"] not in {"PreconditionFailed", "412"}:
                    raise
                # Another publisher may have uploaded the same immutable asset.
                upload_media({key: asset}, s3, bucket, apply=False)
    return missing


def publish(
    selection: dict, session, *, table_name: str, bucket: str, backup: Path | None, apply: bool
) -> dict:
    if apply and selection["publication_errors"]:
        raise ValueError("Publication blocked: " + "; ".join(selection["publication_errors"]))
    table = session.resource("dynamodb").Table(table_name)
    changes = read_changes(selection, table)
    if changes:
        version_key = content_version_key()
        before = normalize_numbers(table.get_item(Key=version_key, ConsistentRead=True).get("Item"))
        version = datetime.now(UTC).strftime("%Y%m%d%H%M%S") + uuid4().hex[:6]
        changes.append(
            {"key": version_key, "before": before, "after": {**version_key, "version": version}}
        )
    operations = [transaction_operation(row, table_name) for row in changes]
    validate_transaction(operations)
    s3 = session.client("s3")
    missing = upload_media(selection["media"], s3, bucket, apply=False)
    report = {
        "table": table_name,
        "bucket": bucket,
        "entity_uuids": selection["entity_uuids"],
        "changes": changes,
        "new_media": missing,
    }
    if apply:
        if not backup:
            raise ValueError("--apply requires a backup path")
        backup.parent.mkdir(parents=True, exist_ok=True)
        with backup.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
        upload_media(selection["media"], s3, bucket, apply=True)
        if operations:
            session.client("dynamodb").transact_write_items(TransactItems=operations)
    return {
        "applied": apply,
        "changed_records": len(changes),
        "new_media": missing,
        "publication_errors": selection["publication_errors"],
    }


def restore(path: Path, session, *, table_name: str, apply: bool) -> dict:
    saved = load(path)
    if saved["table"] != table_name:
        raise ValueError("Backup belongs to a different table")
    changes = []
    table = session.resource("dynamodb").Table(table_name)
    version_key = content_version_key()
    for row in saved["changes"]:
        if row["key"] == version_key:
            continue
        if row["key"]["pk"].split("#")[0] not in {
            "ENTITY",
            "PROFILE",
            "SOURCE",
            "ENTITYRELATION",
            "JUSTIFICATION",
        }:
            raise ValueError("Backup contains a record outside the connected catalogue")
        for record in (row["before"], row["after"]):
            if record and {field: record[field] for field in ("pk", "sk")} != row["key"]:
                raise ValueError("Backup record key differs from the saved key")
        if row["key"]["pk"].startswith("SOURCE#") and row["before"] is None:
            # A later release may already cite it: retaining an unused source is safe.
            continue
        current = normalize_numbers(table.get_item(Key=row["key"], ConsistentRead=True).get("Item"))
        if current == row["before"]:
            continue
        if current != row["after"]:
            raise ValueError("Live record changed since publication; refusing to overwrite it")
        changes.append({"key": row["key"], "before": current, "after": row["before"]})
    if changes:
        current = normalize_numbers(
            table.get_item(Key=version_key, ConsistentRead=True).get("Item")
        )
        version = datetime.now(UTC).strftime("%Y%m%d%H%M%S") + uuid4().hex[:6]
        changes.append(
            {"key": version_key, "before": current, "after": {**version_key, "version": version}}
        )
    operations = [transaction_operation(row, table_name) for row in changes]
    validate_transaction(operations)
    if apply and operations:
        session.client("dynamodb").transact_write_items(TransactItems=operations)
    # Immutable uploads can stay unreferenced; shared media must never be deleted by rollback.
    return {"restored": apply, "changed_records": len(changes)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=ROOT / "content/fixtures")
    parser.add_argument("--entity-uuid", action="append", default=[])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--dry-run", action="store_true", help="Default; never writes")
    parser.add_argument("--aws-profile")
    parser.add_argument("--region", default="eu-west-3")
    parser.add_argument("--table")
    parser.add_argument("--bucket")
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--restore-backup", type=Path)
    args = parser.parse_args()
    try:
        if args.restore_backup:
            if not args.table or args.entity_uuid:
                raise ValueError("Rollback requires --table and no --entity-uuid")
            session = boto3.Session(profile_name=args.aws_profile, region_name=args.region)
            result = restore(args.restore_backup, session, table_name=args.table, apply=args.apply)
        else:
            selection = build_selection(args.fixtures, set(args.entity_uuid))
            result = {
                "entity_uuids": selection["entity_uuids"],
                "selected_records": len(selection["items"]),
                "media": sorted(selection["media"]),
                "publication_errors": selection["publication_errors"],
                "applied": False,
            }
            if args.apply and (not args.table or not args.bucket or not args.backup):
                raise ValueError("--apply requires --table, --bucket and --backup")
            if args.table:
                if not args.bucket:
                    raise ValueError("Live preview requires --bucket")
                session = boto3.Session(profile_name=args.aws_profile, region_name=args.region)
                result = publish(
                    selection,
                    session,
                    table_name=args.table,
                    bucket=args.bucket,
                    backup=args.backup,
                    apply=args.apply,
                )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, ClientError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
