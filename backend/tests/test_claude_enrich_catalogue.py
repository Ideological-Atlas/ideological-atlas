import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "scripts" / "claude_enrich_catalogue.py"
spec = importlib.util.spec_from_file_location("claude_enrich_catalogue", SCRIPT)
enrich = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = enrich
spec.loader.exec_module(enrich)

TODAY = date(2026, 12, 22)
QUOTE = "El partido votó a favor de nacionalizar la banca en 1978"
TEXT = f"Historia del partido. {QUOTE}. " + "Otros datos de su trayectoria política. " * 60
AXES = {1: "axis-1", 2: "axis-2", 3: "axis-3"}
USAGE = {"input_tokens": 1000, "cache_creation_input_tokens": 0, "output_tokens": 2000}


def entity(**values) -> dict:
    return {
        "uuid": "e1",
        "name_es": "Partido",
        "name_en": "Party",
        "entity_type": "organizacion",
        "status": "published",
        **values,
    }


def make_task(phase: str = "positions", owner: str = "p1", chunk: int = 0, **values) -> enrich.Task:
    document = enrich.Document(
        "S1", "https://es.wikipedia.org/wiki/Partido", "Partido", "Wikipedia", TEXT
    )
    return enrich.Task(
        phase,
        entity(**values),
        [document],
        "sistema",
        f"usuario {owner} {chunk}",
        owner if phase == "positions" else None,
        AXES if phase == "positions" else {},
        chunk,
    )


def answer_row(**values) -> dict:
    return {
        "axis": 1,
        "side": "left",
        "value": -60,
        "margin_left": 10,
        "margin_right": 15,
        "basis": "explicit",
        "evidence": [{"source": "S1", "quote": QUOTE}],
        "justification_es": "En 1978 votó a favor de nacionalizar la banca: control público.",
        "justification_en": "In 1978 it voted to nationalise the banks: full public control.",
        **values,
    }


def answer(*rows: dict, no_evidence=(2, 3), not_applicable=()) -> dict:
    return {
        "positions": list(rows),
        "no_evidence": list(no_evidence),
        "not_applicable": list(not_applicable),
    }


def verdict(**values) -> dict:
    return {
        "axis": 1,
        "supported_side": "left",
        "problem": "none",
        "reason": "Las leyes citadas muestran esa política durante todo el periodo.",
        "verdict": "keep",
        "value": None,
        "margin_left": None,
        "margin_right": None,
        **values,
    }


def descriptions(**values) -> dict:
    data = {}
    for key, (low, high) in enrich.DESCRIPTION_LENGTHS.items():
        for language, word in (("es", "palabra "), ("en", "word ")):
            data[f"{key}_{language}"] = f"{key} " + word * (((low + high) // 2) // len(word))
    return {**data, "sources": ["S1"], **values}


def message(data=None, stop_reason: str = "end_turn", **values) -> dict:
    content = [{"type": "thinking", "thinking": ""}]
    if data is not None:
        content.append({"type": "text", "text": json.dumps(data)})
    return {"content": content, "stop_reason": stop_reason, "usage": USAGE, **values}


def succeeded(data=None, **values) -> dict:
    return {"type": "succeeded", "message": message(data, **values)}


class FakeBatches:
    def __init__(self) -> None:
        self.created: list[list[dict]] = []
        self.answers: dict[str, dict] = {}
        self.error: Exception | None = None
        self.ended = True

    def create(self, requests):
        if self.error:
            raise self.error
        self.created.append(requests)
        return SimpleNamespace(id=f"batch-{len(self.created)}")

    def retrieve(self, batch_id):
        requests = self.created[int(batch_id.rsplit("-", 1)[1]) - 1]
        counts = SimpleNamespace(
            processing=0, succeeded=len(requests), errored=0, canceled=0, expired=0
        )
        status = "ended" if self.ended else "in_progress"
        return SimpleNamespace(processing_status=status, request_counts=counts)

    def results(self, batch_id):
        requests = self.created[int(batch_id.rsplit("-", 1)[1]) - 1]
        # Results may arrive in any order.
        for request in reversed(requests):
            name = request["custom_id"]
            key = name.rsplit("-", 1)[0]
            yield {"custom_id": name, "result": self.answers[key]}


class WorkspaceCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.run_state = enrich.Run(self.folder / "runs" / "prueba")
        self.ledger = enrich.Ledger(self.folder / "ledger.json")
        self.batches = FakeBatches()
        self.client = SimpleNamespace(messages=SimpleNamespace(batches=self.batches))

    def reload(self) -> enrich.Run:
        self.run_state = enrich.Run(self.run_state.folder)
        return self.run_state

    def submit(self, tasks, **values) -> list[str]:
        options = {"max_usd": 50, "today": TODAY, **values}
        return enrich.submit(self.client, self.reload(), self.ledger, tasks, **options)

    def collect(self) -> dict:
        return enrich.collect(self.client, self.reload(), self.ledger)


class CostTests(unittest.TestCase):
    def test_usage_is_charged_at_batch_prices(self):
        usage = {
            "input_tokens": 1_000_000,
            "output_tokens": 1_000_000,
            "cache_read_input_tokens": 1_000_000,
            "cache_creation_input_tokens": 1_000_000,
            "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 10**6},
        }
        self.assertAlmostEqual(enrich.usage_cost(usage), (2 + 10 + 0.10 + 4) / 2)

    def test_estimates_grow_with_the_scenario_and_stay_under_the_reservation(self):
        for phase in enrich.PHASES:
            task = make_task(phase)
            costs = [enrich.estimate([task], row)["usd"] for row in enrich.SCENARIOS]
            self.assertEqual(costs, sorted(costs))
            limit = enrich.MAX_OUTPUT_TOKENS[phase]
            self.assertLess(costs[-1], enrich.worst_cost(task, "1h", limit))

    def test_batch_costs_half(self):
        task, central = make_task(), enrich.SCENARIOS[1]
        full = enrich.estimate([task], central, batch=False)["usd"]
        self.assertAlmostEqual(enrich.estimate([task], central)["usd"] * 2, full)

    def test_cycle_covers_a_whole_month_without_the_renewal_day(self):
        self.assertEqual(enrich.cycle_start(date(2026, 3, 31)), date(2026, 2, 27))

    def test_cycle_keeps_a_day_of_slack_around_the_renewal(self):
        start = enrich.cycle_start
        self.assertEqual(start(date(2026, 12, 22), 10), date(2026, 12, 9))
        self.assertEqual(start(date(2026, 12, 10), 10), date(2026, 11, 9))
        self.assertEqual(start(date(2026, 3, 15), 31), date(2026, 2, 27))
        self.assertEqual(start(date(2026, 4, 20), 31), date(2026, 3, 30))


class SubmitTests(WorkspaceCase):
    def test_nothing_is_sent_when_the_worst_cost_exceeds_the_tranche(self):
        with self.assertRaisesRegex(SystemExit, "No se ha enviado nada"):
            self.submit([make_task()], max_usd=0.01)
        self.assertEqual(self.batches.created, [])
        self.assertEqual(self.ledger.entries(), {})

    def test_every_run_shares_the_limit_of_the_cycle(self):
        self.ledger.update("otra", date="2026-12-01", reserved_usd=99.9, actual_usd=None)
        with self.assertRaises(SystemExit):
            self.submit([make_task()])
        self.ledger.update("otra", actual_usd=20.0)
        self.assertEqual(self.submit([make_task()]), ["batch-1"])

    def test_the_cycle_limit_cannot_be_raised(self):
        self.ledger.update("otra", date="2026-12-01", reserved_usd=99.9, actual_usd=99.9)
        with self.assertRaises(SystemExit):
            self.submit([make_task()], max_usd=500, cycle_budget=1000)

    def test_spending_of_an_older_cycle_does_not_count(self):
        self.ledger.update("otra", date="2026-11-01", reserved_usd=99.9, actual_usd=99.9)
        self.assertEqual(len(self.submit([make_task()])), 1)

    def test_fill_sends_only_whole_profiles(self):
        tasks = [make_task(owner=owner, chunk=chunk) for chunk in (0, 1) for owner in ("p1", "p2")]
        limit = enrich.MAX_OUTPUT_TOKENS["positions"]
        cost = enrich.worst_cost(tasks[0], "1h", limit)
        self.submit(tasks, max_usd=cost * 3.5, fill=True)
        sent = [request["custom_id"] for request in self.batches.created[0]]
        self.assertEqual(sorted(name[:5] for name in sent), ["p0-p1", "p1-p1"])

    def test_requests_are_not_sent_twice(self):
        tasks = [make_task()]
        self.submit(tasks)
        self.assertEqual(self.submit(tasks), [])
        self.assertEqual(len(self.batches.created), 1)

    def test_request_has_no_parameter_that_batches_reject(self):
        self.submit([make_task()])
        request = self.batches.created[0][0]
        self.assertRegex(request["custom_id"], r"^[a-zA-Z0-9_-]{1,64}$")
        params = request["params"]
        self.assertFalse({"stream", "fallbacks", "speed", "temperature"} & set(params))
        self.assertEqual(params["model"], "claude-sonnet-5-6")
        self.assertEqual(params["output_config"]["effort"], "low")

    def test_interrupted_submission_keeps_the_money_reserved(self):
        self.batches.error = ConnectionError("sin respuesta")
        with self.assertRaises(ConnectionError):
            self.submit([make_task()])
        self.assertGreater(self.ledger.committed(date(2026, 12, 1)), 0)
        self.batches.error = None
        with self.assertRaisesRegex(SystemExit, "adopt-batch"):
            self.submit([make_task()])
        # The batch did exist: adopt it and collect it as usual.
        task = make_task()
        self.batches.created.append([{"custom_id": f"{task.key}-1"}])
        enrich.adopt_batch(self.client, self.reload(), self.ledger, "batch-1")
        self.batches.answers[task.key] = succeeded(answer(answer_row()))
        self.collect()
        self.assertEqual(self.reload().state["requests"][task.key]["status"], "ok")

    def test_adopting_a_batch_of_another_size_is_refused(self):
        self.batches.error = ConnectionError()
        with self.assertRaises(ConnectionError):
            self.submit([make_task()])
        self.batches.created.append([{"custom_id": "a-1"}, {"custom_id": "b-1"}])
        with self.assertRaises(SystemExit):
            enrich.adopt_batch(self.client, self.reload(), self.ledger, "batch-1")

    def test_rejected_submission_frees_the_reservation(self):
        error = RuntimeError("petición no válida")
        error.status_code = 400
        self.batches.error = error
        with self.assertRaises(RuntimeError):
            self.submit([make_task()])
        self.assertEqual(self.ledger.entries(), {})
        self.assertIsNone(self.reload().state["submitting"])


class CollectTests(WorkspaceCase):
    def collect_one(self, result: dict) -> dict:
        task = make_task()
        self.submit([task])
        self.batches.answers[task.key] = result
        self.collect()
        return self.reload().state["requests"][task.key]

    def test_result_is_stored_with_its_real_cost(self):
        row = self.collect_one(succeeded(answer(answer_row())))
        cost = enrich.usage_cost(USAGE)
        self.assertEqual(row["status"], "ok")
        self.assertAlmostEqual(row["usd"], cost)
        self.assertAlmostEqual(self.ledger.committed(date(2026, 12, 1)), cost)
        self.assertEqual(self.reload().results()[0]["axes"]["axis-1"]["value"], -60)

    def test_collecting_again_changes_nothing(self):
        self.collect_one(succeeded(answer(answer_row())))
        before = self.run_state.path.read_text(), self.ledger.path.read_text()
        self.assertEqual(self.collect(), {})
        self.assertEqual((self.run_state.path.read_text(), self.ledger.path.read_text()), before)

    def test_collection_cut_before_closing_the_batch_does_not_charge_twice(self):
        row = self.collect_one(succeeded(answer(answer_row())))
        state = self.reload()
        state.state["batches"]["batch-1"]["collected"] = False
        state.save()
        self.collect()
        self.assertEqual(self.reload().state["requests"], {make_task().key: row})
        self.assertAlmostEqual(self.ledger.committed(date(2026, 12, 1)), row["usd"])

    def test_unfinished_batch_keeps_its_reservation(self):
        self.submit([make_task()])
        self.batches.ended = False
        before = self.ledger.committed(date(2026, 12, 1))
        self.assertEqual(self.collect(), {"batch-1": "in_progress"})
        self.assertEqual(self.ledger.committed(date(2026, 12, 1)), before)

    def test_refusal_is_billed_and_not_repeated(self):
        details = {"category": "bio"}
        row = self.collect_one(succeeded(stop_reason="refusal", stop_details=details))
        self.assertEqual((row["status"], row["reason"]), ("refused", "bio"))
        self.assertGreater(row["usd"], 0)
        self.assertEqual(self.submit([make_task()]), [])

    def test_cut_answer_is_retried_with_more_room(self):
        self.assertEqual(
            self.collect_one(succeeded({}, stop_reason="max_tokens"))["status"], "retry"
        )
        self.submit([make_task()])
        request = self.batches.created[1][0]
        self.assertTrue(request["custom_id"].endswith("-2"))
        self.assertEqual(request["params"]["max_tokens"], 96_000)

    def test_temporary_failures_are_retried_up_to_the_limit(self):
        failures = (
            {"type": "expired"},
            {"type": "errored", "error": {"error": {"type": "api_error"}}},
            succeeded({}, stop_reason="schema_enforcement_failed"),
        )
        for result in failures:
            row = self.collect_one(result)
            self.assertEqual(row["status"], "retry")
        self.assertEqual(row["reason"], "schema_enforcement_failed")
        self.assertEqual(self.submit([make_task()]), [])

    def test_invalid_request_is_not_repeated(self):
        error = {"type": "errored", "error": {"error": {"type": "invalid_request_error"}}}
        self.assertEqual(self.collect_one(error)["status"], "failed")


class PositionValidationTests(unittest.TestCase):
    def reason(self, **values) -> str | None:
        result = enrich.validate_answer(make_task(), answer(answer_row(**values)))
        return result["demoted"].get("axis-1")

    def test_sound_row_is_kept_and_the_rest_is_left_empty(self):
        data = answer(answer_row(), no_evidence=[2], not_applicable=[3])
        rows = enrich.validate_answer(make_task(), data)["axes"]
        self.assertEqual(
            [rows[uuid]["status"] for uuid in AXES.values()],
            ["numeric", "no_evidence", "not_applicable"],
        )

    def test_unsound_rows_become_no_evidence(self):
        cases = {
            "pole_mismatch": {"side": "right"},
            "value_range": {"value": -140},
            "margin_range": {"margin_left": 90},
            "evidence_count": {"evidence": []},
            "unknown_source": {"evidence": [{"source": "S9", "quote": QUOTE}]},
            "quote_not_found": {"evidence": [{"source": "S1", "quote": "Una cita inventada"}]},
            "quote_length": {"evidence": [{"source": "S1", "quote": "partido"}]},
            "justification_es": {"justification_es": "Breve."},
            "untranslated": {"justification_en": answer_row()["justification_es"]},
        }
        for reason, values in cases.items():
            with self.subTest(reason):
                self.assertEqual(self.reason(**values), reason)

    def test_quotes_may_differ_only_in_typography(self):
        quote = QUOTE.replace(" ", "  ").upper()
        self.assertIsNone(self.reason(evidence=[{"source": "S1", "quote": quote}]))

    def test_living_people_need_explicit_evidence(self):
        data = answer(answer_row(basis="inferred"))
        living = make_task(entity_type="figura")
        self.assertEqual(
            enrich.validate_answer(living, data)["demoted"], {"axis-1": "inferred_living_person"}
        )
        dead = make_task(entity_type="figura", period_end=1980)
        self.assertEqual(enrich.validate_answer(dead, data)["demoted"], {})

    def test_answers_that_ignore_the_questionnaire_are_rejected(self):
        for data in (
            answer(answer_row(axis=99)),
            answer(no_evidence=[]),
            {"positions": [{"axis": 1}], "no_evidence": [2, 3], "not_applicable": []},
            {},
        ):
            with self.subTest(data=data), self.assertRaises(enrich.InvalidAnswerError):
                enrich.validate_answer(make_task(), data)

    def test_axis_in_two_groups_is_left_empty(self):
        result = enrich.validate_answer(make_task(), answer(answer_row(), no_evidence=[1, 2, 3]))
        self.assertEqual(result["axes"]["axis-1"], {"status": "no_evidence"})


class ReviewTests(unittest.TestCase):
    def judge(self, proposed: int = -60, **values) -> dict:
        task = make_task("review")
        task.profile_uuid, task.axes = "p1", {1: "axis-1"}
        task.proposals = {"axis-1": {"value": proposed, "fingerprint": "f"}}
        data = {"reviews": [verdict(**values)]}
        return enrich.validate_answer(task, data)["reviews"]["axis-1"]

    def test_only_risky_values_are_reviewed(self):
        def reasons(new: int, old: int | None, living: bool = False, basis: str = "explicit"):
            row = {**answer_row(value=new, basis=basis), "status": "numeric"}
            return enrich.review.review_reasons(row, {"value": old}, living)

        self.assertEqual(reasons(-60, -20), [])
        self.assertEqual(reasons(-60, 10), [])
        self.assertEqual(reasons(-60, None), [])
        self.assertEqual(reasons(-60, 11), ["cambio de lado"])
        self.assertEqual(reasons(-60, -20, living=True), ["persona viva"])
        self.assertEqual(reasons(-60, -20, basis="inferred"), ["deducción"])

    def test_answers_that_contradict_themselves_are_rejected(self):
        inverted = self.judge(supported_side="right")
        self.assertEqual((inverted["verdict"], inverted["problem"]), ("reject", "inverted_poles"))
        self.assertEqual(self.judge(supported_side="none")["verdict"], "reject")
        flipped = {"verdict": "adjust", "value": 40, "margin_left": 5, "margin_right": 5}
        self.assertEqual(self.judge(**flipped)["verdict"], "reject")

    def test_central_values_have_no_opposite_side(self):
        self.assertEqual(self.judge(proposed=5, supported_side="left")["verdict"], "keep")

    def test_incomplete_answers_are_repeated(self):
        for values in (
            {"axis": 2},
            {"reason": "Sí."},
            {"verdict": "adjust"},
            {"verdict": "adjust", "value": -30, "margin_left": 90, "margin_right": 5},
        ):
            with self.subTest(values), self.assertRaises(enrich.InvalidAnswerError):
                self.judge(**values)

    def test_verdict_does_not_survive_a_change_of_the_proposal(self):
        row = {**answer_row(), "status": "numeric"}
        judged = {"verdict": "keep", "fingerprint": enrich.review.fingerprint(row)}
        self.assertEqual(enrich.review.verdict_for(row, judged), judged)
        self.assertIsNone(enrich.review.verdict_for({**row, "value": -61}, judged))


class DescriptionValidationTests(unittest.TestCase):
    def validate(self, **values) -> dict:
        return enrich.validate_answer(make_task("descriptions"), descriptions(**values))

    def test_complete_answer_is_accepted(self):
        result = self.validate()
        self.assertEqual(set(result["texts"]), set(enrich.PERSPECTIVES))
        self.assertEqual(result["demoted"], {})

    def test_defence_is_never_accepted_without_criticism(self):
        result = self.validate(description_detractor_es=None, description_detractor_en=None)
        self.assertEqual(set(result["texts"]), {"description", "description_neutral"})
        self.assertEqual(result["demoted"]["description_supporter"], "unbalanced")

    def test_markup_and_missing_translation_are_discarded(self):
        text = "Texto con **formato** " * 8
        self.assertEqual(self.validate(description_es=text)["demoted"]["description"], "markup")
        self.assertEqual(self.validate(description_en=None)["demoted"]["description"], "length")

    def test_unknown_source_rejects_the_answer(self):
        with self.assertRaises(enrich.InvalidAnswerError):
            self.validate(sources=["S7"])


class LivingPersonTests(unittest.TestCase):
    def living(self, opening: str) -> bool:
        url = "https://es.wikipedia.org/wiki/Nombre"
        document = enrich.Document("S1", url, "Nombre", "Wikipedia", opening)
        return enrich.is_living(entity(entity_type="figura"), [document])

    def test_death_date_comes_from_the_opening_of_the_article(self):
        self.assertFalse(
            self.living("Nombre (Lugo, 25 de mayo de 1932-Madrid, 23 de mayo de 2014)")
        )
        self.assertTrue(self.living("Nombre (Lugo, 25 de mayo de 1932) gobernó en 1960-1995"))
        self.assertTrue(self.living("Nombre es un político."))

    def test_invisible_characters_do_not_hide_the_death_date(self):
        opening = "Nombre \u200b (Lima, 26 de julio de 1938 \u200b-Lima, 11 de septiembre de 2024)"
        self.assertFalse(self.living(opening))


class ApplyTests(WorkspaceCase):
    """Uses one real profile, copied to a small set of fixtures."""

    @classmethod
    def setUpClass(cls) -> None:
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.fixtures = Path(folder.name)
        cls.catalogue_path = cls.fixtures / enrich.CATALOGUE_NAME
        for name in ("01_complexities.json", "02_sections.json", "03_axes.json"):
            shutil.copy2(enrich.FIXTURES / name, cls.fixtures / name)
        cls.axes = enrich.load_axes(cls.fixtures)
        catalogue = enrich.load_json(enrich.FIXTURES / enrich.CATALOGUE_NAME)
        cls.profile = next(
            row for row in enrich.published(catalogue["profiles"]) if len(row["positions"]) > 200
        )
        cls.entity = next(
            row for row in catalogue["entities"] if row["uuid"] == cls.profile["entity_uuid"]
        )
        small = {key: [] if isinstance(value, list) else value for key, value in catalogue.items()}
        small.update(entities=[cls.entity], profiles=[cls.profile], sources=catalogue["sources"])
        enrich.write_json(cls.catalogue_path, small)
        enrich.write_json(cls.fixtures / enrich.JUSTIFICATIONS_NAME, {"profiles": []})

    def store(self, *phases: str, axes: list[dict] | None = None, **row) -> None:
        for phase in phases:
            task = make_task(phase, owner=self.profile["uuid"])
            task.entity = self.entity
            if phase == "positions":
                task.axes = {axis["number"]: axis["uuid"] for axis in axes or self.axes}
                numbers = list(task.axes)
                data = answer(answer_row(axis=numbers[0], **row), no_evidence=numbers[1:])
            else:
                data = descriptions()
            self.submit([task])
            self.batches.answers[task.key] = succeeded(data)
            self.collect()
        self.reload()

    def apply(self, **values) -> tuple[dict, dict]:
        output = self.folder / "salida"
        enrich.apply_run(self.run_state, self.fixtures, output, **values)
        return (
            enrich.load_json(output / enrich.CATALOGUE_NAME),
            enrich.load_json(output / enrich.JUSTIFICATIONS_NAME),
        )

    def positions(self, catalogue: dict) -> dict[str, dict]:
        rows = {row["uuid"]: row for row in catalogue["profiles"]}
        return {row["axis_uuid"]: row for row in rows[self.profile["uuid"]]["positions"]}

    def replace_position(self, position: dict) -> None:
        self.addCleanup(self.catalogue_path.write_bytes, self.catalogue_path.read_bytes())
        catalogue = enrich.load_json(self.catalogue_path)
        rows = catalogue["profiles"][0]["positions"]
        rows[:] = [position if row["axis_uuid"] == position["axis_uuid"] else row for row in rows]
        enrich.write_json(self.catalogue_path, catalogue)

    def test_copy_replaces_values_and_reasons_and_leaves_the_fixtures_alone(self):
        before = self.catalogue_path.read_bytes()
        self.store("descriptions", "positions")
        catalogue, justifications = self.apply(unsupported="no_evidence")
        self.assertEqual(self.catalogue_path.read_bytes(), before)
        rows = self.positions(catalogue)
        first, second = (axis["uuid"] for axis in self.axes[:2])
        self.assertEqual(rows[first]["value"], -60)
        self.assertEqual((rows[second]["status"], rows[second]["value"]), ("no_evidence", None))
        detailed = next(
            row for row in justifications["profiles"] if row["profile_uuid"] == self.profile["uuid"]
        )
        shown = [uuid for section in detailed["sections"] for uuid in section["axes"]]
        self.assertEqual(shown, [first])
        card = next(row for row in catalogue["entities"] if row["uuid"] == self.entity["uuid"])
        self.assertTrue(card["description_neutral_es"].startswith("description_neutral"))
        log = next(self.run_state.folder.glob("changes-*.jsonl")).read_text().splitlines()
        self.assertGreater(len(log), 8)

    def test_estimate_mode_keeps_the_old_value_with_an_honest_label(self):
        self.store("positions")
        old = self.positions(enrich.load_json(self.catalogue_path))
        rows = self.positions(self.apply(unsupported="estimate")[0])
        uuid = next(
            axis["uuid"]
            for axis in self.axes[1:]
            if old.get(axis["uuid"], {}).get("status") == "numeric"
        )
        self.assertEqual(rows[uuid]["value"], old[uuid]["value"])
        self.assertIn("sin evidencia", rows[uuid]["justification_es"])

    def test_additional_run_only_fills_what_had_no_explanation(self):
        self.store("positions")
        catalogue = enrich.load_json(self.catalogue_path)
        before = self.positions(catalogue)
        source = next(row["uuid"] for row in catalogue["sources"] if row["uuid"][:4] == "web-")
        uuid = self.axes[0]["uuid"]
        self.run_state.state["additional"] = True
        for explained in (False, True):
            old = {**before[uuid], "status": "numeric", "value": 7, "source_ids": [source]}
            old["justification_es"] = "Motivo." if explained else enrich.NOTES["estimate"][0]
            self.replace_position(old)
            rows = self.positions(self.apply(unsupported="estimate")[0])
            self.assertEqual(rows[uuid]["value"] == 7, explained)
            others = {key: row for key, row in rows.items() if key != uuid}
            self.assertEqual(others, {key: before[key] for key in others})

    def test_incomplete_profile_is_left_untouched(self):
        self.store("positions", axes=self.axes[:140])
        old = self.positions(enrich.load_json(self.catalogue_path))
        self.assertEqual(self.positions(self.apply(unsupported="no_evidence")[0]), old)

    def test_positions_need_an_explicit_choice(self):
        self.store("positions")
        with self.assertRaisesRegex(SystemExit, "--unsupported"):
            self.apply(unsupported=None)

    def test_writing_in_place_keeps_a_backup(self):
        fixtures = self.folder / "fixtures"
        shutil.copytree(self.fixtures, fixtures)
        self.store("descriptions")
        enrich.apply_run(self.run_state, fixtures, fixtures, unsupported=None, in_place=True)
        backup = next(self.run_state.folder.glob("backup-*")) / enrich.CATALOGUE_NAME
        self.assertEqual(backup.read_bytes(), self.catalogue_path.read_bytes())
        self.assertNotEqual((fixtures / enrich.CATALOGUE_NAME).read_bytes(), backup.read_bytes())

    def review(self, **values) -> None:
        """Judge the only value of the stored profile, marked as a deduction."""
        catalogue = enrich.load_json(self.catalogue_path)
        tasks = enrich.build_review_tasks(self.reload(), catalogue, self.axes)
        self.submit(tasks)
        for task in tasks:
            rows = [verdict(axis=number, **values) for number in task.axes]
            self.batches.answers[task.key] = succeeded({"reviews": rows})
        self.collect()
        self.reload()

    def test_values_that_need_a_review_block_the_application(self):
        self.store("positions", basis="inferred")
        with self.assertRaisesRegex(SystemExit, "Faltan 1 verificaciones"):
            self.apply(unsupported="no_evidence")
        rows = self.positions(self.apply(unsupported="no_evidence", allow_unreviewed=True)[0])
        self.assertEqual(rows[self.axes[0]["uuid"]]["value"], -60)
        rows = self.positions(self.apply(unsupported="no_evidence", drop_unreviewed=True)[0])
        self.assertEqual(rows[self.axes[0]["uuid"]]["status"], "no_evidence")

    def test_verdicts_reach_the_applied_copy_and_the_report(self):
        adjusted = {"verdict": "adjust", "value": -30, "margin_left": 20, "margin_right": 25}
        rejected = {"verdict": "reject", "problem": "isolated_episode"}
        for values, expected in (({}, -60), (adjusted, -30), (rejected, None)):
            with self.subTest(values):
                self.run_state = enrich.Run(self.folder / "runs" / f"caso{expected}")
                self.store("positions", basis="inferred")
                self.review(**values)
                rows = self.positions(self.apply(unsupported="no_evidence")[0])
                self.assertEqual(rows[self.axes[0]["uuid"]]["value"], expected)
                report = enrich.build_report(
                    self.run_state, enrich.load_json(self.catalogue_path), self.axes
                )
                self.assertIn(verdict()["reason"], report)
                self.assertEqual("### Rechazos" in report, expected is None)

    def test_reviewer_is_not_told_about_the_old_value(self):
        self.store("positions", basis="inferred")
        catalogue = enrich.load_json(self.catalogue_path)
        old = self.positions(catalogue)[self.axes[0]["uuid"]]
        task = enrich.build_review_tasks(self.run_state, catalogue, self.axes)[0]
        prompt = f"{task.system}\n{task.user}"
        self.assertIn(QUOTE, prompt)
        self.assertIn(TEXT[:200], prompt)
        self.assertNotIn(old["justification_es"], prompt)
        for word in ("anterior", "antiguo", "deducción", "inferred", "cambio de lado"):
            self.assertNotIn(word, prompt)

    def test_report_shows_both_versions_and_the_real_cost(self):
        self.store("descriptions", "positions")
        report = enrich.build_report(
            self.run_state, enrich.load_json(self.catalogue_path), self.axes
        )
        self.assertIn(self.entity["name_es"], report)
        self.assertIn(QUOTE, report)
        self.assertIn(f"{enrich.usage_cost(USAGE) * 2:.4f} USD", report)
        self.assertIn(" ".join(self.entity["description_es"].split())[:60], report)


class PilotTests(unittest.TestCase):
    """The article cache is not in the repository, so every card gets a stand-in text."""

    @classmethod
    def setUpClass(cls) -> None:
        def documents(card: dict, editorial: Path) -> list[enrich.Document]:
            url = "https://es.wikipedia.org/wiki/Nombre"
            return [enrich.Document("S1", url, card["name_es"], "Wikipedia", TEXT)]

        cls.catalogue = enrich.load_json(enrich.FIXTURES / enrich.CATALOGUE_NAME)
        cls.axes = enrich.load_axes()
        with mock.patch.object(enrich, "load_documents", side_effect=documents):
            cls.tasks, _ = enrich.build_tasks(cls.catalogue, cls.axes, enrich.PHASES, pilot=10)

    def test_pilot_covers_every_kind_of_card(self):
        cards = {task.entity["uuid"]: task for task in self.tasks}
        self.assertEqual(len(cards), 10)
        kinds = [task.entity["entity_type"] for task in cards.values()]
        self.assertEqual(
            set(kinds), {"figura", "movimiento", "organizacion", "regimen", "pensamiento"}
        )
        states = enrich.text_states(enrich.published(self.catalogue["entities"]))
        self.assertGreaterEqual(sum("plantilla" in states[uuid].values() for uuid in cards), 2)

    def test_every_axis_is_asked_once_per_profile(self):
        asked: dict[str, list[str]] = {}
        for task in self.tasks:
            if task.phase == "positions":
                asked.setdefault(task.profile_uuid, []).extend(task.axes.values())
        expected = sorted(axis["uuid"] for axis in self.axes)
        for uuids in asked.values():
            self.assertEqual(sorted(uuids), expected)


class LanguageOrderTests(unittest.TestCase):
    def test_english_goes_right_before_spanish(self):
        row = {"uuid": "x", "name_es": "Uno", "status": "ok", "name_en": "One"}
        ordered = enrich.english_first({"axes": [{"es": "a", "en": "b"}, row]})
        self.assertEqual(list(ordered["axes"][0]), ["en", "es"])
        self.assertEqual(list(ordered["axes"][1]), ["uuid", "name_en", "name_es", "status"])
        self.assertEqual(ordered["axes"][1], row)


class CommandLineTests(unittest.TestCase):
    def rejected(self, *arguments: str) -> str:
        output = io.StringIO()
        with (
            mock.patch.object(enrich, "make_client", side_effect=AssertionError("network")),
            redirect_stderr(output),
            self.assertRaises(SystemExit),
        ):
            enrich.main(list(arguments))
        return output.getvalue()

    def test_sending_requires_a_ceiling(self):
        self.assertIn("--max-usd", self.rejected("--submit"))
        self.assertIn("--max-usd", self.rejected("--submit", "--max-usd", "0"))

    def test_ledger_cannot_live_in_a_temporary_folder(self):
        with mock.patch.object(enrich, "DATA", Path(tempfile.gettempdir()) / "atlas"):
            self.assertIn("temporal", self.rejected("--submit", "--max-usd", "5"))

    def test_replacing_the_fixtures_requires_the_name_of_the_run(self):
        self.assertIn("--confirm", self.rejected("--apply", "--in-place"))
        output = str(enrich.FIXTURES)
        self.assertIn("--in-place", self.rejected("--apply", "--output", output))


if __name__ == "__main__":
    unittest.main()
