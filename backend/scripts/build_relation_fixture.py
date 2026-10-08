"""Convert legacy parent_uuid values into explicit connected-atlas relations."""

from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, default=Path("content/fixtures"))
    args = parser.parse_args()
    source = json.loads((args.fixtures / "05_ideologies.json").read_text(encoding="utf-8"))
    rows = []
    for entry in source:
        if entry.get("model") != "ideology.ideology":
            continue
        fields = entry["fields"]
        parent = fields.get("parent_uuid")
        if not parent:
            continue
        relation_uuid = uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"ideological-atlas:member_of:{fields['uuid']}:{parent}",
        )
        rows.append(
            {
                "model": "ideology.entityrelation",
                "pk": len(rows) + 1,
                "fields": {
                    "uuid": str(relation_uuid),
                    "source": fields["uuid"],
                    "target": parent,
                    "relation_type": "member_of",
                    "evidence_status": "legacy",
                    "created": fields.get("created"),
                    "modified": fields.get("modified"),
                },
            }
        )
    output = args.fixtures / "12_entity_relations.json"
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} explicit relations to {output}")


if __name__ == "__main__":
    main()
