"""Audit the documented context answers before they reach the database.

Reads the staging fixture produced by ``generate_context_assessments.py`` (and,
optionally, the applied catalogue) and reports coverage by status, questions
answered with a public source, texts with digits and the answers of one entity,
so the wording can be read before importing.

Examples:
    python backend/scripts/review_context_assessments.py
    python backend/scripts/review_context_assessments.py --entity "Ada Colau" --show
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
DEFAULT_FIXTURE = FIXTURES / "14_context_assessments.json"
INTERNAL = {"legacy-fixture-positions", "legacy-fixture-context", "editorial-blend-positions"}

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_context_assessments import accepted_values, compact, conditioners  # noqa: E402


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--entity", default=None)
    parser.add_argument("--show", action="store_true", help="print the answers of that entity")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if not args.fixture.exists():
        raise SystemExit(f"fixture not found: {args.fixture}")
    fixture = load(args.fixture)
    catalogue = load(CATALOGUE)
    questions = {compact(item["uuid"]): item for item in conditioners()}
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    profiles = {profile["uuid"]: profile for profile in catalogue["profiles"]}
    sources = {source["uuid"]: source for source in fixture.get("sources", [])}

    counts = {"answered": 0, "not_applicable": 0, "no_evidence": 0}
    digits = 0
    missing_sources = 0
    unknown = 0
    rows: list[dict] = []
    for profile in fixture.get("profiles", []):
        entity = entities.get(profiles.get(profile["profile_uuid"], {}).get("entity_uuid", ""), {})
        name = entity.get("name_es") or profile["profile_uuid"]
        for uuid, assessment in (profile.get("context_assessments") or {}).items():
            status = assessment.get("status")
            counts[status] = counts.get(status, 0) + 1
            question = questions.get(uuid)
            if question is None:
                unknown += 1
                continue
            text = str(assessment.get("justification_es") or "") + str(
                assessment.get("justification_en") or ""
            )
            if status == "answered":
                if re.search(r"\d", text):
                    digits += 1
                if not [s for s in assessment.get("source_ids", []) if s not in INTERNAL]:
                    missing_sources += 1
                if assessment.get("answer") not in accepted_values(question):
                    unknown += 1
            rows.append(
                {
                    "entity": name,
                    "question": question.get("name_es") or uuid,
                    "status": status,
                    "answer": assessment.get("answer"),
                    "sources": [
                        sources.get(source_id, {}).get("title", source_id)
                        for source_id in assessment.get("source_ids", [])
                    ],
                    "justification": assessment.get("justification_es") or "",
                }
            )

    summary = {
        "profiles": len(fixture.get("profiles", [])),
        "questions_per_profile": fixture.get("question_count"),
        "complete": fixture.get("complete"),
        "counts": counts,
        "answered_without_public_source": missing_sources,
        "answered_with_digits": digits,
        "invalid_answers_or_unknown_questions": unknown,
    }
    if args.json:
        print(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2))
        return 0
    print(
        f"profiles={summary['profiles']} preguntas={summary['questions_per_profile']} "
        f"completo={summary['complete']}"
    )
    print(
        f"respondidas={counts['answered']} no_aplicables={counts['not_applicable']} "
        f"sin_evidencia={counts['no_evidence']}"
    )
    print(
        f"respondidas sin fuente pública={missing_sources} con cifras={digits} "
        f"respuestas inválidas={unknown}"
    )
    if args.entity:
        wanted = [row for row in rows if args.entity.lower() in str(row["entity"]).lower()]
        print(f"\n## {args.entity}: {len(wanted)} preguntas")
        for row in wanted:
            label = row["answer"] if row["status"] == "answered" else f"({row['status']})"
            print(f"- {row['question']}: {label}")
            if args.show and row["justification"]:
                print(f"  {row['justification']}")
                print(f"  Fuentes: {', '.join(row['sources']) or 'NINGUNA'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
