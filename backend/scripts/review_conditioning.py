"""Restore the complete contextual questionnaire and its dependency graph.

Derived ``axis_range`` conditioners remain internal calculation inputs. Real, non-test
context questions are public and every existing dependency is active so the frontend
can reveal each question in sequence.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"


def main():
    ledger = []
    for filename in ("02_sections.json", "03_axes.json", "04_conditioners.json"):
        path = FIXTURES / filename
        rows = json.loads(path.read_text())
        for row in rows:
            fields = row["fields"]
            is_real_context = (
                row["model"] == "ideology.ideologyconditioner"
                and fields.get("type") != "axis_range"
                and "[TEST" not in fields.get("name_es", "")
            )
            if is_real_context:
                fields["visible"] = True
                fields["editorial_note"] = (
                    "Public contextual question. Its dependencies control applicability; "
                    "it does not award an affinity bonus."
                )
            if "conditioner" not in fields:
                continue
            fields.update(
                active=True,
                editorial_note=(
                    "Contextual applicability or an explicit institutional follow-up; "
                    "not a score bonus."
                ),
            )
            ledger.append(
                {
                    "model": row["model"],
                    "pk": row["pk"],
                    "uuid": fields["uuid"],
                    "active": True,
                    "reason": fields["editorial_note"],
                }
            )
        path.write_text(json.dumps(rows, ensure_ascii=True, indent=2) + "\n")
    review_path = ROOT / "content/editorial/conditioning-review.json"
    review_path.write_text(json.dumps(ledger, ensure_ascii=True, indent=2) + "\n")
    print(f"Restored {len(ledger)} conditioning rules and all real context questions")


if __name__ == "__main__":
    main()
