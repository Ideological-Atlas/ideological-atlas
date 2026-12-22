import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import claude_catalogue_diagnosis as diagnosis  # noqa: E402
import claude_enrich_catalogue as enrich  # noqa: E402
import claude_enrich_subscription as plan  # noqa: E402

FAKE_CLAUDE = """#!{python}
import json, os, pathlib, sys
folder = pathlib.Path({folder!r})
if sys.argv[1:] == ["auth", "status"]:
    print((folder / "auth.json").read_text())
    raise SystemExit
calls = folder / "calls.jsonl"
number = len(calls.read_text().splitlines()) if calls.exists() else 0
with calls.open("a") as handle:
    handle.write(json.dumps({{"args": sys.argv[1:], "env": sorted(os.environ),
                              "input": sys.stdin.read()}}) + "\\n")
answers = json.loads((folder / "answers.json").read_text())
print(json.dumps(answers[min(number, len(answers) - 1)]))
"""


def task(owner: str) -> enrich.Task:
    text = "La entidad defendió la república federal. " * 60
    document = enrich.Document("S1", "https://es.wikipedia.org/wiki/A", "A", "Wikipedia", text)
    entity = {"uuid": owner, "name_es": "A", "name_en": "A", "entity_type": "movimiento"}
    return enrich.Task(
        "positions", entity, [document], "sistema", f"usuario {owner}", owner, {1: "a"}
    )


GOOD = {
    "is_error": False,
    "subtype": "success",
    "structured_output": {"positions": [], "no_evidence": [1], "not_applicable": []},
    "usage": {"input_tokens": 10, "output_tokens": 5},
}
LIMIT = {
    "is_error": True,
    "subtype": "success",
    "result": "You've hit your session limit · resets 3:45pm",
}


class SubscriptionTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.executable = self.folder / "claude"
        self.executable.write_text(
            FAKE_CLAUDE.format(python=sys.executable, folder=str(self.folder)), encoding="utf-8"
        )
        self.executable.chmod(self.executable.stat().st_mode | stat.S_IXUSR)
        self.sign_in("claude.ai")
        self.run_state = enrich.Run(self.folder / "run")
        self.tasks = [task(f"p{number}") for number in range(6)]

    def sign_in(self, method: str) -> None:
        status = {"loggedIn": True, "authMethod": method}
        (self.folder / "auth.json").write_text(json.dumps(status), encoding="utf-8")

    def process(self, *answers: dict, **values) -> str:
        (self.folder / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
        options = {"effort": "low", "max_items": 4, "concurrency": 1, **values}
        return plan.process(self.run_state, self.tasks, executable=str(self.executable), **options)

    def calls(self) -> list[dict]:
        path = self.folder / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_execution_is_limited_and_resumes_where_it_stopped(self):
        self.assertEqual(self.process(GOOD), "")
        self.assertEqual(len(self.calls()), 4)
        self.process(GOOD, concurrency=2)
        self.assertEqual(len(self.calls()), 6)
        self.assertEqual(self.run_state.pending(self.tasks), [])
        self.assertEqual(len(self.run_state.results()), 6)

    def test_usage_limit_stops_at_once_and_keeps_the_progress(self):
        self.assertIn("session limit", self.process(GOOD, LIMIT))
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(len(enrich.Run(self.run_state.folder).pending(self.tasks)), 5)

    def test_repeated_failures_stop_the_execution(self):
        self.assertIn("3 fallos", self.process({"is_error": True, "result": "error"}))
        self.assertEqual(len(self.calls()), 3)

    def test_paid_credentials_never_reach_the_command(self):
        secrets = {
            "ANTHROPIC_API_KEY": "x",
            "ANTHROPIC_PROFILE": "x",
            "CLAUDE_CODE_USE_BEDROCK": "1",
        }
        with mock.patch.dict(os.environ, secrets):
            self.process(GOOD, max_items=1)
        call = self.calls()[0]
        self.assertFalse(set(secrets) & set(call["env"]))
        self.assertIn("HOME", call["env"])
        self.assertNotIn("--bare", call["args"])
        self.assertEqual(call["args"][call["args"].index("--tools") + 1], "")
        self.assertEqual(call["input"], "usuario p0")

    def test_only_the_plan_sign_in_is_accepted(self):
        self.sign_in("api_key")
        with self.assertRaises(SystemExit):
            self.process(GOOD)
        self.assertEqual(self.calls(), [])


class DiagnosisTests(unittest.TestCase):
    def test_eligibility_follows_the_rule_of_discovery(self):
        axes = [{"level": 1, "uuid": "a"}] + [{"level": 3, "uuid": f"b{n}"} for n in range(10)]
        supported = {
            "complete": {axis["uuid"] for axis in axes},
            "partial": {f"b{n}" for n in range(5)},
            "empty": set(),
        }
        self.assertEqual(diagnosis.eligible_profiles(supported, axes, 0.7), {1: 1, 3: 1})
        self.assertEqual(diagnosis.eligible_profiles(supported, axes, 0.5), {1: 1, 3: 2})

    def test_reasons_that_admit_missing_evidence_are_recognised(self):
        self.assertEqual(
            diagnosis.reason_state("No se documenta su postura."), "admite falta de evidencia"
        )
        self.assertEqual(diagnosis.reason_state("Nacionalizó la banca."), "redactada")


if __name__ == "__main__":
    unittest.main()
