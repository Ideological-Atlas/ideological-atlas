import io
import json
import logging
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from aws_cdk.assertions import Match, Template

from budget_guard import handler as guard
from components import budget
from components.nextjs_site import (
    IMAGE_MEMORY,
    REVALIDATION_MEMORY,
    SERVER_MEMORY,
    viewer_request_code,
)
from stacks.app_stack import API_MEMORY, WORKER_MEMORY
from tests.test_stacks import synthesize

NOW = datetime(2027, 1, 20, 12, 0, tzinfo=UTC)
CONFIG: dict[str, Any] = {
    "account": "123456789012",
    "budget": 10,
    "pause_at": 8.0,
    "offline_at": 9.25,
    "budget_name": "monthly",
    "state_parameter": "/x/budget/state",
    "bucket": "assets",
    "status_key": "_assets/budget/status.json",
    "topic": "arn:topic",
    "viewer_function": "viewer",
    "distributions": ["SITE", "MEDIA"],
    "functions": [{"name": "api", "memory": 2048, "concurrency": 20}],
    "apis": [
        {"id": "rest", "rate": 50, "burst": 100, "renders": False},
        {"id": "site", "rate": 50, "burst": 200, "renders": True},
    ],
    "tables": [{"name": "content", "index": "GSI1"}],
}


class FakeAws:
    """The few operations the guard uses, with memory of what it has changed."""

    class ParameterNotFound(Exception):
        pass

    def __init__(self, usage: dict[str, float] | None = None, bill: float = 0) -> None:
        self.usage = usage or {}
        self.window: dict[str, float] = {}
        self.bill = bill
        self.bill_updated = NOW
        self.state: str | None = None
        self.concurrency: dict[str, int] = {"api": 20}
        self.stages: dict[str, tuple[float, int]] = {"rest": (50, 100), "site": (50, 200)}
        self.code = viewer_request_code("example.com", [])
        self.enabled = {"SITE": True, "MEDIA": True}
        self.files: list[dict[str, Any]] = []
        self.messages: list[dict[str, Any]] = []
        self.broken: set[str] = set()

    def _check(self, name: str) -> None:
        if name in self.broken:
            raise RuntimeError(name)

    def get_metric_statistics(self, **request: Any) -> dict[str, Any]:
        self._check("metrics")
        source = self.window if request["Period"] == 60 else self.usage
        # Only one of the resources reports, so that the totals are easy to follow.
        names = {item["Value"] for item in request["Dimensions"]}
        if names & {"GSI1", "MEDIA"} or (request["MetricName"] == "Count" and "site" in names):
            return {"Datapoints": []}
        value = source.get(request["MetricName"], 0)
        return {"Datapoints": [{"Sum": value / 2}, {"Sum": value / 2}]}

    def describe_budget(self, **_: Any) -> dict[str, Any]:
        self._check("budgets")
        return {
            "Budget": {
                "LastUpdatedTime": self.bill_updated,
                "CalculatedSpend": {"ActualSpend": {"Amount": str(self.bill), "Unit": "USD"}},
            }
        }

    def get_function_concurrency(self, FunctionName: str) -> dict[str, Any]:  # noqa: N803
        self._check("lambda")
        return {"ReservedConcurrentExecutions": self.concurrency[FunctionName]}

    def put_function_concurrency(self, **request: Any) -> None:
        self.concurrency[request["FunctionName"]] = request["ReservedConcurrentExecutions"]

    def get_stage(self, ApiId: str, StageName: str) -> dict[str, Any]:  # noqa: N803
        rate, burst = self.stages[ApiId]
        return {
            "DefaultRouteSettings": {"ThrottlingRateLimit": rate, "ThrottlingBurstLimit": burst}
        }

    def update_stage(self, **request: Any) -> None:
        settings = request["DefaultRouteSettings"]
        self.stages[request["ApiId"]] = (
            settings["ThrottlingRateLimit"],
            settings["ThrottlingBurstLimit"],
        )

    def get_function(self, **_: Any) -> dict[str, Any]:
        return {"FunctionCode": io.BytesIO(self.code.encode())}

    def describe_function(self, **_: Any) -> dict[str, Any]:
        return {"ETag": "draft", "FunctionSummary": {"FunctionConfig": {"Runtime": "js-2.0"}}}

    def update_function(self, **request: Any) -> dict[str, Any]:
        assert request["IfMatch"] == "draft"
        self.draft = request["FunctionCode"].decode()
        return {"ETag": "updated"}

    def publish_function(self, **request: Any) -> None:
        assert request["IfMatch"] == "updated"
        self.code = self.draft

    def get_distribution_config(self, Id: str) -> dict[str, Any]:  # noqa: N803
        return {"ETag": "1", "DistributionConfig": {"Enabled": self.enabled[Id], "Comment": "x"}}

    def update_distribution(self, **request: Any) -> None:
        assert request["DistributionConfig"]["Comment"] == "x"
        self.enabled[request["Id"]] = request["DistributionConfig"]["Enabled"]

    @property
    def exceptions(self) -> Any:
        return self

    def get_parameter(self, **_: Any) -> dict[str, Any]:
        self._check("parameters")
        if self.state is None:
            raise self.ParameterNotFound
        return {"Parameter": {"Value": self.state}}

    def put_parameter(self, **request: Any) -> None:
        self.state = request["Value"]

    def put_object(self, **request: Any) -> None:
        self.files.append(json.loads(request["Body"]))

    def publish(self, **request: Any) -> None:
        self.messages.append(request)

    def run(self, now: datetime = NOW) -> dict[str, Any]:
        names = "metrics cdn_metrics budgets lambda apis cdn parameters files topics".split()
        return guard.run(dict.fromkeys(names, self), CONFIG, now)

    @property
    def level(self) -> str:
        """The level that the resources really have, whatever the guard says."""
        stopped = [
            self.concurrency["api"] == 0,
            all(stage == (0, 0) for stage in self.stages.values()),
            guard.PAUSED_FLAG in self.code,
        ]
        if not any(stopped):
            return guard.OPEN if all(self.enabled.values()) else "mixed"
        if not all(stopped):
            return "mixed"
        return guard.PAUSED if all(self.enabled.values()) else guard.OFFLINE


def writes_for(euros: float) -> dict[str, float]:
    """Usage that costs that much, on top of the fixed part."""
    fixed = 19.5 * guard.FIXED_PER_DAY
    return {"ConsumedWriteCapacityUnits": (euros / guard.VAT - fixed) / guard.DYNAMO_WRITE}


class BudgetGuardTestCase(unittest.TestCase):
    def setUp(self) -> None:
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def test_a_normal_month_changes_nothing(self) -> None:
        aws = FakeAws(writes_for(3))
        result = aws.run()
        self.assertEqual((result["level"], aws.level), (guard.OPEN, guard.OPEN))
        self.assertAlmostEqual(result["spent"], 3, places=2)
        self.assertEqual(aws.messages, [])
        self.assertEqual(aws.files[0]["spent"], 3)
        self.assertEqual((aws.files[0]["budget"], aws.files[0]["level"]), (10, "open"))

    def test_the_site_is_paused_before_the_budget_and_says_so(self) -> None:
        aws = FakeAws(writes_for(7.99))
        aws.run()
        self.assertEqual(aws.level, guard.OPEN)
        aws.usage = writes_for(8.01)
        aws.run(NOW + timedelta(minutes=2))
        self.assertEqual(aws.level, guard.PAUSED)
        # The page is told at once, without waiting for the next publication.
        self.assertEqual([file["level"] for file in aws.files], ["open", "paused"])
        self.assertEqual(len(aws.messages), 1)

    def test_a_paused_site_that_goes_on_spending_goes_offline(self) -> None:
        aws = FakeAws(writes_for(9.3))
        aws.run()
        self.assertEqual(aws.level, guard.OFFLINE)

    def test_a_deployment_cannot_reopen_a_paused_site(self) -> None:
        aws = FakeAws(writes_for(8.5))
        aws.run()
        aws.concurrency["api"] = 20
        aws.stages["site"] = (50, 200)
        aws.code = viewer_request_code("example.com", [])
        aws.run(NOW + timedelta(minutes=2))
        self.assertEqual(aws.level, guard.PAUSED)

    def test_everything_reopens_with_the_new_month(self) -> None:
        aws = FakeAws(writes_for(9.3), bill=9.5)
        aws.run()
        self.assertEqual(aws.level, guard.OFFLINE)
        aws.usage = {}
        # During the first hours the bill can still be the one of the previous month.
        first = datetime(2027, 2, 1, 0, 2, tzinfo=UTC)
        aws.bill_updated = first
        aws.run(first)
        self.assertEqual(aws.level, guard.OPEN)
        self.assertEqual(aws.concurrency, {"api": 20})
        self.assertEqual(aws.stages, {"rest": (50, 100), "site": (50, 200)})
        self.assertEqual(aws.code, viewer_request_code("example.com", []))

    def test_the_bill_adds_what_is_not_measured_and_is_never_forgotten(self) -> None:
        aws = FakeAws(writes_for(3), bill=5)
        self.assertAlmostEqual(aws.run()["spent"], 5, places=2)
        # The measure grows before the bill does: both add up.
        aws.usage = writes_for(6.1)
        self.assertAlmostEqual(aws.run()["spent"], 8.1, places=2)
        self.assertEqual(aws.level, guard.PAUSED)

    def test_a_flood_disables_the_cdn_for_a_day(self) -> None:
        aws = FakeAws()
        aws.window = {"Requests": guard.CDN_WINDOW_REQUESTS}
        aws.run()
        self.assertEqual(aws.level, guard.OFFLINE)
        aws.window = {}
        aws.run(NOW + timedelta(hours=23))
        self.assertEqual(aws.level, guard.OFFLINE)
        aws.run(NOW + timedelta(hours=25))
        self.assertEqual(aws.level, guard.OPEN)

    def test_without_measurements_the_site_is_paused_after_a_while(self) -> None:
        for measured_before in (True, False):
            with self.subTest(measured_before=measured_before):
                aws = FakeAws()
                if measured_before:
                    aws.run()
                aws.broken = {"metrics"}
                for minutes, level in ((2, guard.OPEN), (28, guard.OPEN), (34, guard.PAUSED)):
                    with self.assertRaises(RuntimeError):
                        aws.run(NOW + timedelta(minutes=minutes))
                    self.assertEqual(aws.level, level, minutes)
                aws.broken = set()
                aws.run(NOW + timedelta(minutes=36))
                self.assertEqual(aws.level, guard.OPEN)

    def test_a_step_that_fails_does_not_prevent_the_others(self) -> None:
        aws = FakeAws(writes_for(8.5))
        aws.broken = {"lambda", "budgets"}
        with self.assertRaises(RuntimeError):
            aws.run()
        self.assertEqual(set(aws.stages.values()), {(0, 0)})
        self.assertIn(guard.PAUSED_FLAG, aws.code)

    def test_a_guard_that_keeps_failing_warns_once(self) -> None:
        aws = FakeAws()
        aws.broken = {"lambda"}
        for minutes in range(0, 20, 2):
            with self.assertRaises(RuntimeError):
                aws.run(NOW + timedelta(minutes=minutes))
            self.assertEqual(len(aws.messages), 0 if minutes < 4 else 1)
        self.assertIn("apply_functions", aws.messages[0]["Message"])
        aws.broken = set()
        aws.run(NOW + timedelta(minutes=20))
        aws.broken = {"lambda"}
        with self.assertRaises(RuntimeError):
            aws.run(NOW + timedelta(minutes=22))
        self.assertEqual(len(aws.messages), 1)

    def test_the_site_stops_even_when_the_state_cannot_be_read(self) -> None:
        aws = FakeAws(writes_for(8.5))
        aws.state = "{}"
        aws.broken = {"parameters"}
        with self.assertRaises(RuntimeError):
            aws.run()
        self.assertEqual(aws.level, guard.PAUSED)
        self.assertEqual(aws.state, "{}")

    def test_the_metrics_stay_in_the_free_million_of_requests(self) -> None:
        client = MagicMock()
        client.get_metric_statistics.return_value = {"Datapoints": []}
        config = {
            **CONFIG,
            "functions": CONFIG["functions"] * 5,
            "tables": CONFIG["tables"] * 2,
        }
        clients = dict.fromkeys(("metrics", "cdn_metrics", "budgets"), client)
        guard.assess(clients, config, {}, NOW)
        runs = 31 * 24 * 60 / budget.CHECK_EVERY.to_minutes()
        self.assertLess(client.get_metric_statistics.call_count * runs, 700_000)


class SpendingLimitsTestCase(unittest.TestCase):
    def test_the_reserve_pays_for_what_happens_until_the_guard_reacts(self) -> None:
        """Every limit reached at once, without free allowance. The CDN has no speed limit."""
        gib = (
            API_MEMORY * budget.API_CONCURRENCY
            + WORKER_MEMORY * budget.WORKER_CONCURRENCY
            + SERVER_MEMORY * budget.SERVER_CONCURRENCY
            + IMAGE_MEMORY * budget.IMAGE_CONCURRENCY
            + REVALIDATION_MEMORY * budget.REVALIDATION_CONCURRENCY
        ) / 1024
        per_second = (
            gib * guard.LAMBDA_GB_SECOND
            + (budget.API_RATE + budget.SERVER_RATE) * guard.API_REQUEST
            + budget.SERVER_RATE * guard.RENDER_STORAGE
            # The table and its index have a limit each.
            + 2 * (budget.TABLE_READS + budget.TAG_READS) * guard.DYNAMO_READ
            + 2 * (budget.TABLE_WRITES + budget.TAG_WRITES) * guard.DYNAMO_WRITE
            # SES accepts 14 messages per second in this account.
            + 14 * guard.EMAIL
        )
        # One wait of the schedule plus the delay of the metrics.
        minutes = budget.CHECK_EVERY.to_minutes() + 2
        reserve = 10 * (1 - budget.PAUSE_SHARE)
        self.assertLess(per_second * 60 * minutes * guard.VAT, reserve)


class BudgetStackTestCase(unittest.TestCase):
    template: Template

    @classmethod
    def setUpClass(cls) -> None:
        with tempfile.TemporaryDirectory() as directory:
            _, cls.template = synthesize(Path(directory))

    def _guard(self) -> dict[str, Any]:
        functions = self.template.find_resources("AWS::Lambda::Function").values()
        return next(
            item["Properties"]
            for item in functions
            if item["Properties"].get("FunctionName") == "ideological-atlas-budget-guard"
        )

    def test_every_function_that_visitors_reach_has_a_limit(self) -> None:
        limits = {
            item["Properties"]["MemorySize"]: item["Properties"].get("ReservedConcurrentExecutions")
            for item in self.template.find_resources("AWS::Lambda::Function").values()
            if item["Properties"].get("Runtime", "").startswith("python")
            and item["Properties"].get("FunctionName", "").startswith("ideological-atlas-")
        }
        self.assertEqual(
            limits,
            {2048: budget.API_CONCURRENCY, 1024: budget.WORKER_CONCURRENCY, 256: 1},
        )
        node = [
            item["Properties"].get("ReservedConcurrentExecutions")
            for item in self.template.find_resources("AWS::Lambda::Function").values()
            if item["Properties"].get("Environment", {}).get("Variables", {}).get("NODE_ENV")
            and "CACHE_DYNAMO_TABLE" in item["Properties"]["Environment"]["Variables"]
        ]
        self.assertIn(budget.SERVER_CONCURRENCY, node)
        self.assertIn(budget.REVALIDATION_CONCURRENCY, node)

    def test_apis_and_tables_have_a_speed_limit(self) -> None:
        for stage in self.template.find_resources("AWS::ApiGatewayV2::Stage").values():
            settings = stage["Properties"]["DefaultRouteSettings"]
            self.assertLessEqual(settings["ThrottlingRateLimit"], 50)
        for table in self.template.find_resources("AWS::DynamoDB::Table").values():
            for item in (
                table["Properties"],
                *table["Properties"]["GlobalSecondaryIndexes"],
            ):
                self.assertIn("MaxWriteRequestUnits", item["OnDemandThroughput"])
                self.assertIn("MaxReadRequestUnits", item["OnDemandThroughput"])

    def test_the_guard_knows_every_resource_it_has_to_stop(self) -> None:
        text = json.dumps(self._guard()["Environment"]["Variables"]["GUARD_CONFIG"])
        self.assertEqual(text.count('\\"concurrency\\"'), 5)
        self.assertEqual(text.count('\\"renders\\"'), 2)
        self.assertEqual(text.count('\\"index\\"'), 2)
        self.assertRegex(text, r'pause_at\\*":8')
        self.assertRegex(text, r'offline_at\\*":9.25')
        self.assertIn("_assets/budget/status.json", text)

    def test_emails_do_not_depend_on_the_guard_and_no_alarm_is_paid(self) -> None:
        self.template.resource_count_is("AWS::CloudWatch::Alarm", 0)
        self.template.has_resource_properties(
            "AWS::Budgets::Budget",
            {"Budget": Match.object_like({"BudgetLimit": {"Amount": 10, "Unit": "USD"}})},
        )
        self.template.has_resource_properties(
            "AWS::SNS::Subscription",
            {"Protocol": "email", "Endpoint": "alerts@ideologicalatlas.com"},
        )

    def test_the_paused_site_only_serves_the_budget_page(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is not available")
        running = viewer_request_code("example.com", ["www.example.com"])
        self.assertEqual(len(re.findall(re.escape(guard.RUNNING_FLAG), running)), 1)
        script = f"""{running.replace(guard.RUNNING_FLAG, guard.PAUSED_FLAG)}
        const run = (uri, host) => handler({{request: {{
            uri, querystring: {{}}, headers: {{host: {{value: host}}}},
        }}}});
        console.log(JSON.stringify([
            run('/es/atlas', 'example.com'), run('/en/entities/x', 'example.com'),
            run('/en', 'www.example.com'), run('/', 'example.com'), run('/entrance', 'example.com'),
        ].map(row => [row.statusCode, row.headers.location.value])));"""
        output = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
        self.assertEqual(
            json.loads(output.stdout),
            [[302, f"/budget/{name}.html"] for name in ("es", "en", "en", "es", "es")],
        )


if __name__ == "__main__":
    unittest.main()
