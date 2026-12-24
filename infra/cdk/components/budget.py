"""Spending limits of the account: fixed speed limits plus the function that stops the site."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aws_cdk import (
    Duration,
    Stack,
)
from aws_cdk import (
    aws_budgets as budgets,
)
from aws_cdk import (
    aws_cloudfront as cloudfront,
)
from aws_cdk import (
    aws_iam as iam,
)
from aws_cdk import (
    aws_lambda as lambda_,
)
from aws_cdk import (
    aws_logs as logs,
)
from aws_cdk import (
    aws_s3 as s3,
)
from aws_cdk import (
    aws_scheduler as scheduler,
)
from aws_cdk import (
    aws_scheduler_targets as scheduler_targets,
)
from aws_cdk import (
    aws_sns as sns,
)
from aws_cdk import (
    aws_sns_subscriptions as sns_subscriptions,
)
from constructs import Construct

GUARD_PATH = Path(__file__).parents[1] / "budget_guard"
CHECK_EVERY = Duration.minutes(2)

# The site is paused before the budget is spent: the rest pays what happens until the guard notices
# and the few costs that go on without visitors. `test_budget.py` checks that it is enough.
PAUSE_SHARE = 0.8
OFFLINE_SHARE = 0.925

# Most copies of each function that can run at once, which is what limits the cost of a spike.
API_CONCURRENCY = 20
WORKER_CONCURRENCY = 2
SERVER_CONCURRENCY = 50
IMAGE_CONCURRENCY = 15
REVALIDATION_CONCURRENCY = 5

# Requests per second of each HTTP API.
API_RATE, API_BURST = 50, 100
SERVER_RATE, SERVER_BURST = 50, 200

# Units per second of each table and of each of its indexes.
TABLE_READS, TABLE_WRITES = 3000, 500
TAG_READS, TAG_WRITES = 500, 100


@dataclass(frozen=True)
class GuardedFunction:
    function: lambda_.Function
    memory: int
    concurrency: int


@dataclass(frozen=True)
class GuardedApi:
    api_id: str
    rate: int
    burst: int
    # Whether each request renders a page of the site.
    renders: bool = False


@dataclass(frozen=True)
class GuardedTable:
    name: str
    index: str


class BudgetGuard(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        stack_name: str,
        monthly_budget: float,
        alert_email: str,
        functions: list[GuardedFunction],
        apis: list[GuardedApi],
        tables: list[GuardedTable],
        distributions: list[cloudfront.Distribution],
        viewer_function: cloudfront.Function,
        status_bucket: s3.IBucket,
        status_key: str,
    ) -> None:
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        budget_name = f"{stack_name}-monthly"
        # Outside the prefix that the API loads when it starts.
        state_parameter = f"/{stack_name}/budget/state"

        self.topic = sns.Topic(self, "Alerts", display_name="Ideological Atlas budget")
        if alert_email:
            self.topic.add_subscription(sns_subscriptions.EmailSubscription(alert_email))
        self._create_budget(budget_name, monthly_budget, alert_email)

        config: dict[str, Any] = {
            "account": stack.account,
            "budget": monthly_budget,
            "pause_at": round(monthly_budget * PAUSE_SHARE, 2),
            "offline_at": round(monthly_budget * OFFLINE_SHARE, 2),
            "budget_name": budget_name,
            "state_parameter": state_parameter,
            "bucket": status_bucket.bucket_name,
            "status_key": status_key,
            "topic": self.topic.topic_arn,
            "viewer_function": viewer_function.function_name,
            "distributions": [item.distribution_id for item in distributions],
            "functions": [
                {
                    "name": item.function.function_name,
                    "memory": item.memory,
                    "concurrency": item.concurrency,
                }
                for item in functions
            ],
            "apis": [
                {
                    "id": item.api_id,
                    "rate": item.rate,
                    "burst": item.burst,
                    "renders": item.renders,
                }
                for item in apis
            ],
            "tables": [{"name": item.name, "index": item.index} for item in tables],
        }
        self.function = lambda_.Function(
            self,
            "Function",
            function_name=f"{stack_name}-budget-guard",
            runtime=lambda_.Runtime.PYTHON_3_13,
            architecture=lambda_.Architecture.ARM_64,
            handler="handler.handler",
            code=lambda_.Code.from_asset(str(GUARD_PATH), exclude=["__pycache__", "__init__.py"]),
            memory_size=256,
            timeout=Duration.seconds(90),
            reserved_concurrent_executions=1,
            retry_attempts=0,
            environment={"GUARD_CONFIG": stack.to_json_string(config)},
            log_retention=logs.RetentionDays.TWO_WEEKS,
        )
        status_bucket.grant_put(self.function, status_key)
        self.topic.grant_publish(self.function)
        self._grant(stack, budget_name, state_parameter, functions, apis, distributions)
        self.function.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "cloudfront:DescribeFunction",
                    "cloudfront:GetFunction",
                    "cloudfront:PublishFunction",
                    "cloudfront:UpdateFunction",
                ],
                resources=[viewer_function.function_arn],
            )
        )

        scheduler.Schedule(
            self,
            "Schedule",
            schedule=scheduler.ScheduleExpression.rate(CHECK_EVERY),
            time_window=scheduler.TimeWindow.off(),
            target=scheduler_targets.LambdaInvoke(self.function, retry_attempts=0),
            description="Checks the cost of the month and pauses the site when it is too high",
        )

    def _create_budget(self, name: str, amount: float, email: str) -> None:
        """Emails from AWS itself, which work even when the guard does not."""
        notifications = [
            budgets.CfnBudget.NotificationWithSubscribersProperty(
                notification=budgets.CfnBudget.NotificationProperty(
                    comparison_operator="GREATER_THAN",
                    notification_type="ACTUAL",
                    threshold=threshold,
                    threshold_type="PERCENTAGE",
                ),
                subscribers=[
                    budgets.CfnBudget.SubscriberProperty(address=email, subscription_type="EMAIL")
                ],
            )
            for threshold in (25, 50, 80, 100)
        ]
        budgets.CfnBudget(
            self,
            "Budget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name=name,
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=amount, unit="USD"),
            ),
            notifications_with_subscribers=notifications if email else None,
        )

    def _grant(
        self,
        stack: Stack,
        budget_name: str,
        state_parameter: str,
        functions: list[GuardedFunction],
        apis: list[GuardedApi],
        distributions: list[cloudfront.Distribution],
    ) -> None:
        for actions, resources in (
            (["cloudwatch:GetMetricStatistics"], ["*"]),
            (
                ["budgets:ViewBudget"],
                [f"arn:{stack.partition}:budgets::{stack.account}:budget/{budget_name}"],
            ),
            (
                ["ssm:GetParameter", "ssm:PutParameter"],
                [
                    f"arn:{stack.partition}:ssm:{stack.region}:{stack.account}"
                    f":parameter{state_parameter}"
                ],
            ),
            (
                ["lambda:GetFunctionConcurrency", "lambda:PutFunctionConcurrency"],
                [item.function.function_arn for item in functions],
            ),
            (
                ["apigateway:GET", "apigateway:PATCH"],
                [
                    f"arn:{stack.partition}:apigateway:{stack.region}::/apis/{item.api_id}/stages/*"
                    for item in apis
                ],
            ),
            (
                ["cloudfront:GetDistributionConfig", "cloudfront:UpdateDistribution"],
                [item.distribution_arn for item in distributions],
            ),
        ):
            self.function.add_to_role_policy(
                iam.PolicyStatement(actions=actions, resources=resources)
            )
