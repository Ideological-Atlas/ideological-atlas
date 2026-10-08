"""Index legacy evidence for individual review; never infer editorial approval."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
EDITORIAL = ROOT / "content/editorial"


def load(path):
    return json.loads(path.read_text())


def canonical_hash(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def main():
    destination = EDITORIAL / "legacy-position-review.jsonl"
    existing = {}
    if destination.exists():
        existing = {
            row["record_uuid"]: row
            for line in destination.read_text().splitlines()
            if (row := json.loads(line))
        }
    resolutions = {row["legacy_pk"]: row for row in load(EDITORIAL / "legacy-resolutions.json")}
    axes = {
        row["pk"]: row["fields"]["uuid"].replace("-", "")
        for row in load(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
    }
    conditioners = {
        row["pk"]: row["fields"]["uuid"].replace("-", "")
        for row in load(FIXTURES / "04_conditioners.json")
        if row["model"] == "ideology.ideologyconditioner"
    }
    reviewed = []
    for filename, kind, questions in (
        ("06_axis_definitions.json", "axis", axes),
        ("07_conditioner_definitions.json", "conditioner", conditioners),
    ):
        for original in load(FIXTURES / filename):
            fields = original["fields"]
            uuid = fields["uuid"].replace("-", "")
            resolution = resolutions[fields["ideology"]]
            fingerprint = canonical_hash(original)
            previous = existing.get(uuid)
            if previous and previous["original_sha256"] != fingerprint:
                raise ValueError(f"Original changed after indexing: {uuid}; review before updating")
            reviewed.append(
                previous
                or {
                    "record_uuid": uuid,
                    "kind": kind,
                    "original_file": filename,
                    "original_pk": original["pk"],
                    "original_sha256": fingerprint,
                    "legacy_uuid": resolution["legacy_uuid"],
                    "question_uuid": questions[fields[kind]],
                    "entity_destinations": resolution["destinations"],
                    "status": "pending",
                    "outcomes": [],
                    "source_ids": [],
                    "review_note": "",
                }
            )
    if existing.keys() - {row["record_uuid"] for row in reviewed}:
        raise ValueError(
            "Previously indexed originals are missing; refusing to discard review work"
        )
    destination.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in reviewed))
    print(
        f"Indexed {len(reviewed)} original records; {sum(r['status'] == 'pending' for r in reviewed)} pending."
    )


if __name__ == "__main__":
    main()
