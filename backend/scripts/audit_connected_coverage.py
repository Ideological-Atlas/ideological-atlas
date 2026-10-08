"""Read-only fixture coverage audit. Exits non-zero until the 20-cell gate passes."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend/src"))

from app.cli.import_content import Importer, load_fixture  # noqa: E402
from app.services.content_cache import Content  # noqa: E402
from app.services.editorial_coverage import coverage_matrix  # noqa: E402


class OfflineImporter(Importer):
    def add(self, item):
        self.items.append(item)

    def flush(self):
        raise RuntimeError("The coverage audit must never write to a database")


def fixture_content(directory: Path) -> Content:
    importer = OfflineImporter(directory, directory, None, True)
    levels = importer._import_complexities(load_fixture(directory, "complexities"))
    sections = importer._import_sections(load_fixture(directory, "sections"), levels)
    importer._import_axes(load_fixture(directory, "axes"), sections)
    groups = {}
    for kind in ("COMPLEXITY", "SECTION", "AXIS"):
        groups[kind] = {r["uuid"]: r for r in importer.items if r["gsi1pk"] == f"CONTENT#{kind}"}
    catalogue = json.loads((directory / "13_connected_catalogue.json").read_text())
    return Content(
        complexities=groups["COMPLEXITY"],
        sections=groups["SECTION"],
        axes=groups["AXIS"],
        entities={r["uuid"]: r for r in catalogue["entities"]},
        profiles={r["uuid"]: r for r in catalogue["profiles"]},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=ROOT / "content/fixtures")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = coverage_matrix(fixture_content(args.fixtures))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for cell in report["cells"]:
            print(
                f"{cell['level']} | {cell['category']}: "
                f"{cell['eligible_entities']}/2 entities; {cell['public_axes']} axes; "
                f"{'PASS' if cell['passed'] else 'FAIL'}"
            )
        print(
            f"{report['passed_cells']}/{report['total_cells']} cells passed. "
            "This is a coverage gate, not documentary or visual approval."
        )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
