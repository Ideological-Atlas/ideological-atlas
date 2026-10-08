import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "scripts" / "audit_jev_positions.py"
spec = importlib.util.spec_from_file_location("audit_jev_positions", SCRIPT)
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)


def axis_task(
    axis_uuid: str = "axis-1",
    name: str = "Free market vs State planning",
    justification: dict | None = None,
    position: dict | None = None,
) -> dict:
    return {
        "axis_uuid": axis_uuid,
        "axis": {
            "name_es": name,
            "name_en": name,
            "left_es": "Free market",
            "left_en": "Free market",
            "right_es": "State planning",
            "right_en": "State planning",
            "description_es": "",
            "description_en": "",
            "block_en": "Economy",
        },
        "position": position,
        "justification": justification,
        "proposal": position is None,
    }


def context(*, include_justifications: bool = False) -> "audit.Context":
    return audit.Context(
        entities={"entity": {"name_es": "Entidad", "name_en": "Entity"}},
        sources={},
        profiles={},
        axes={},
        justifications={},
        positioning={},
        references={},
        include_justifications=include_justifications,
        with_passages=False,
    )


class ScoreMappingTests(unittest.TestCase):
    def test_margin_grows_with_the_spread_of_the_distribution(self):
        concentrated = {"0": 0.9, "1": 0.1, "2": 0.0, "3": 0.0, "4": 0.0}
        spread = {"0": 0.2, "1": 0.2, "2": 0.2, "3": 0.2, "4": 0.2}
        self.assertLess(
            audit.margin_from_distribution(concentrated)[0],
            audit.margin_from_distribution(spread)[0],
        )

    def test_margins_can_be_asymmetric(self):
        left, right = audit.margin_from_distribution(
            {"0": 0.9, "1": 0.1, "2": 0.0, "3": 0.0, "4": 0.0}
        )
        self.assertNotEqual(left, right)

    def test_verdicts_cover_the_report_bands(self):
        thresholds = audit.Thresholds()
        self.assertEqual(audit.classify_verdict(None, 50, 0.9, thresholds), "no_existing_value")
        self.assertEqual(audit.classify_verdict(50, 50, 0.1, thresholds), "insufficient_evidence")
        self.assertEqual(audit.classify_verdict(50, -50, 0.9, thresholds), "direction_conflict")
        self.assertEqual(audit.classify_verdict(50, 0, 0.9, thresholds), "magnitude_conflict")
        self.assertEqual(audit.classify_verdict(50, 55, 0.9, thresholds), "agree")
        self.assertEqual(audit.classify_verdict(50, 20, 0.5, thresholds), "review")


class QuestionTests(unittest.TestCase):
    def test_questions_include_text_checks_only_with_justifications(self):
        justification = {"es": "Texto", "en": "Text", "source_ids": []}
        tasks = [axis_task(justification=justification)]
        plain = audit.build_questions(tasks, include_justifications=False)
        self.assertEqual(set(plain), {"axis_0", "evidence_0"})
        checked = audit.build_questions(tasks, include_justifications=True)
        self.assertEqual(
            set(checked),
            {"axis_0", "evidence_0", "support_es_0", "support_en_0", "pole_0"},
        )

    def test_parse_result_maps_the_score_to_the_catalogue_scale(self):
        job = audit.BatchJob(
            scope="test",
            profile_uuid="profile",
            entity_uuid="entity",
            tasks=[
                axis_task(
                    position={
                        "status": "numeric",
                        "value": -80,
                        "margin_left": 5,
                        "margin_right": 5,
                    }
                )
            ],
        )
        stored = {
            "response": {
                "answers": {
                    "axis_0": {
                        "type": "score",
                        "score": 0.4,
                        "confidence": 0.8,
                        "probabilities": {"0": 0.6, "1": 0.4, "2": 0, "3": 0, "4": 0},
                    },
                    "evidence_0": {"type": "noul", "noul": 0.9},
                }
            }
        }
        rows = audit.parse_result(job, stored, context(), audit.Thresholds())
        self.assertEqual(rows[0]["jev"]["proposed_value"], -80)
        self.assertEqual(rows[0]["catalogue"]["value"], -80)
        self.assertEqual(rows[0]["verdict"], "agree")


class AuditSafetyTests(unittest.TestCase):
    def test_the_audit_writes_only_its_report_and_keeps_the_fixtures(self):
        fixtures = (audit.CATALOGUE, audit.JUSTIFICATIONS)
        before = {path: path.read_bytes() for path in fixtures}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report"
            args = audit.build_parser().parse_args(
                [
                    "--sample",
                    "1x1",
                    "--output",
                    str(output),
                    "--runs-dir",
                    str(Path(tmp) / "runs"),
                    "--api-key",
                    "test",
                    "--concurrency",
                    "1",
                ]
            )
            args.entities, args.axes = args.sample
            args.sample_label = "1x1"
            calls = []

            def fake_http_json(method, url, key, body=None, timeout=180, attempts=4):
                calls.append(body)
                answers = {}
                for question_id, question in (body.get("questions") or {}).items():
                    if question["type"] == "score":
                        answers[question_id] = {
                            "type": "score",
                            "score": 0.0,
                            "confidence": 0.9,
                            "probabilities": {
                                "0": 0.9,
                                "1": 0.1,
                                "2": 0,
                                "3": 0,
                                "4": 0,
                            },
                            "legend": {},
                        }
                    elif question["type"] == "noul":
                        answers[question_id] = {"type": "noul", "noul": 0.9}
                    else:
                        answers[question_id] = {
                            "type": "choice",
                            "choice": "supported",
                            "confidence": 0.9,
                            "probabilities": {"supported": 0.9},
                        }
                return {
                    "model": "jev-test",
                    "answers": answers,
                    "usage": {"input_tokens": 10, "output_tokens": 2},
                }

            original = audit.http_json
            audit.http_json = fake_http_json
            try:
                self.assertEqual(audit.run_audit(args), 0)
            finally:
                audit.http_json = original
            self.assertTrue(calls)
            rows = output.with_suffix(".rows.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(rows), 1)
        for path, payload in before.items():
            self.assertEqual(path.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
