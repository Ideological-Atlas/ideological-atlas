"""Keep personal labels as aliases unless a separate current has documentary identity."""

import json
from pathlib import Path

from build_connected_catalogue import PEOPLE

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "content/fixtures/13_connected_catalogue.json"


def main():
    data = json.loads(PATH.read_text())
    by_id = {e["uuid"]: e for e in data["entities"]}
    by_name = {e["name_en"]: e for e in data["entities"]}
    resolutions_path = ROOT / "content/editorial/legacy-resolutions.json"
    resolutions = json.loads(resolutions_path.read_text())
    count = 0
    for row in resolutions:
        person_name = PEOPLE.get(row["legacy_pk"])
        if not person_name:
            continue
        current = by_id[row["legacy_uuid"]]
        if current.get("wikipedia_urls"):
            continue
        person = by_name[person_name]
        current.update(
            status="retired",
            redirect_uuid=person["uuid"],
            editorial_note="Personal label consolidated into the documented figure; no independent current profile established.",
        )
        person["aliases"] = sorted(
            set(
                person.get("aliases", [])
                + current.get("aliases", [])
                + [current["name_es"], current["name_en"]]
            )
        )
        row.update(
            action="rename",
            destinations=[person["uuid"]],
            reason="The original figure label is resolved to the named political person. A separate current is not published without independent documentary identity; this does not claim that the colloquial term never exists.",
        )
        count += 1
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    resolutions_path.write_text(json.dumps(resolutions, ensure_ascii=False, indent=2) + "\n")
    print(f"Consolidated {count} personal labels; their URLs and aliases resolve to actual figures")


if __name__ == "__main__":
    main()
