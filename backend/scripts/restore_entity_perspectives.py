"""Recover original editorial perspectives only for retained, identical identities."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def restore(catalogue, legacy, resolutions):
    originals = {
        row["fields"]["uuid"].replace("-", ""): row["fields"]
        for row in legacy
        if row["model"] == "ideology.ideology"
    }
    retained = {
        row["legacy_uuid"]
        for row in resolutions
        if row["action"] == "keep" and row["destinations"] == [row["legacy_uuid"]]
    }
    count = 0
    for entity in catalogue["entities"]:
        if entity["uuid"] not in retained or entity["status"] == "retired":
            continue
        original = originals[entity["uuid"]]
        changed = False
        for perspective in ("neutral", "supporter", "detractor"):
            for language in ("es", "en"):
                key = f"description_{perspective}_{language}"
                if not entity.get(key) and original.get(key):
                    entity[key] = original[key]
                    changed = True
        if changed:
            entity["perspectives_source_uuid"] = entity["uuid"]
            count += 1
    return count


def main():
    fixtures = ROOT / "content/fixtures"
    path = fixtures / "13_connected_catalogue.json"
    catalogue = json.loads(path.read_text())
    count = restore(
        catalogue,
        json.loads((fixtures / "05_ideologies.json").read_text()),
        json.loads((ROOT / "content/editorial/legacy-resolutions.json").read_text()),
    )
    path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n")
    print(
        f"Restored perspectives for {count} retained entities; no scores or review statuses changed."
    )


if __name__ == "__main__":
    main()
