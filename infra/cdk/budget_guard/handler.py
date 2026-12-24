"""Keeps the monthly AWS bill under the budget.

The bill arrives hours late, so it cannot stop a spike. Every two minutes this function adds up what
CloudWatch has counted since the first day of the month, turns it into money and leaves the site in
one of three levels:

- `open`: everything works.
- `paused`: no function runs and every page redirects to `/budget/`, which is a static file.
- `offline`: the CloudFront distributions are disabled too, because even the redirects cost money.

Each run compares the wanted level with the real one, so a deployment cannot reopen a paused site.
"""

import json
import logging
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

logger = logging.getLogger()
logger.setLevel(logging.INFO)

OPEN, PAUSED, OFFLINE = "open", "paused", "offline"

MILLION = 1_000_000
GIB = 1024**3

# Dollars, eu-west-3. A dollar is counted as a euro and VAT is added: both err on the safe side.
VAT = 1.21
LAMBDA_GB_SECOND = 0.0000133334
# The request to API Gateway plus the Lambda invocation behind it.
API_REQUEST = 1.37 / MILLION
# Requests to S3 that a render of the site makes. S3 does not count them for free.
RENDER_STORAGE = 5 / MILLION
DYNAMO_READ = 0.1487 / MILLION
DYNAMO_WRITE = 0.7423 / MILLION
CDN_REQUEST = 1.3 / MILLION
CDN_GIB = 0.085
API_GIB = 0.09
EMAIL = 0.0001
LOG_GIB = 0.6
# Backups and stored data, paid with or without visitors.
FIXED_PER_DAY = 0.01

# Always free, every month.
FREE_GB_SECONDS = 400_000
FREE_CDN_REQUESTS = 10 * MILLION
FREE_CDN_GIB = 1000
FREE_API_GIB = 100
FREE_LOG_GIB = 5

# Nothing but an attack reaches this in ten minutes, and it still fits in the free allowance.
CDN_WINDOW = timedelta(minutes=10)
CDN_WINDOW_REQUESTS = 1 * MILLION
CDN_WINDOW_GIB = 100
CDN_BLOCK = timedelta(hours=24)

# Without measurements for this long the cost is unknown, and the site is paused.
BLIND_LIMIT = timedelta(minutes=30)
# The bill of the previous month can still be there during the first hours.
BILL_GRACE = timedelta(hours=12)
PUBLISH_EVERY = timedelta(minutes=10)
# Failed runs in a row before the email. A single one is usually a passing error of AWS.
FAILURES_TO_WARN = 3

RUNNING_FLAG = "var PAUSED = false;"
PAUSED_FLAG = "var PAUSED = true;"

Metrics = Callable[..., float]


def month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def parse_time(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def metric_reader(clients: dict[str, Any], start: datetime, end: datetime, period: int) -> Metrics:
    def total(namespace: str, name: str, **dimensions: str) -> float:
        client = clients["cdn_metrics" if namespace == "AWS/CloudFront" else "metrics"]
        points = client.get_metric_statistics(
            Namespace=namespace,
            MetricName=name,
            Dimensions=[{"Name": key, "Value": value} for key, value in dimensions.items()],
            StartTime=start,
            EndTime=end,
            Period=period,
            Statistics=["Sum"],
        )["Datapoints"]
        return sum(point["Sum"] for point in points)

    return total


def measure_usage(config: dict[str, Any], total: Metrics) -> dict[str, float]:
    """Usage of the month. Every figure is a free metric of CloudWatch."""
    jobs: list[tuple[str, float, tuple[str, str], dict[str, str]]] = []
    for function in config["functions"]:
        gib = function["memory"] / 1024
        jobs.append(
            (
                "gb_seconds",
                gib / 1000,
                ("AWS/Lambda", "Duration"),
                {"FunctionName": function["name"]},
            )
        )
    for api in config["apis"]:
        jobs.append(("api_requests", 1, ("AWS/ApiGateway", "Count"), {"ApiId": api["id"]}))
        if api["renders"]:
            jobs.append(("renders", 1, ("AWS/ApiGateway", "Count"), {"ApiId": api["id"]}))
        else:
            # What the site sends through CloudFront is counted there.
            jobs.append(
                ("api_gib", 1 / GIB, ("AWS/ApiGateway", "DataProcessed"), {"ApiId": api["id"]})
            )
    for table in config["tables"]:
        base = {"TableName": table["name"]}
        for dimensions in (base, {**base, "GlobalSecondaryIndexName": table["index"]}):
            for key, name in (
                ("reads", "ConsumedReadCapacityUnits"),
                ("writes", "ConsumedWriteCapacityUnits"),
            ):
                jobs.append((key, 1, ("AWS/DynamoDB", name), dimensions))
    jobs.extend(cdn_jobs(config))
    jobs.append(("emails", 1, ("AWS/SES", "Send"), {}))
    jobs.append(("log_gib", 1 / GIB, ("AWS/Logs", "IncomingBytes"), {}))
    return run_jobs(jobs, total)


def cdn_jobs(config: dict[str, Any]) -> list[tuple[str, float, tuple[str, str], dict[str, str]]]:
    jobs: list[tuple[str, float, tuple[str, str], dict[str, str]]] = []
    for distribution in config["distributions"]:
        dimensions = {"DistributionId": distribution, "Region": "Global"}
        jobs.append(("cdn_requests", 1, ("AWS/CloudFront", "Requests"), dimensions))
        jobs.append(("cdn_gib", 1 / GIB, ("AWS/CloudFront", "BytesDownloaded"), dimensions))
    return jobs


def run_jobs(
    jobs: list[tuple[str, float, tuple[str, str], dict[str, str]]], total: Metrics
) -> dict[str, float]:
    usage: dict[str, float] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        values = pool.map(lambda job: job[1] * total(*job[2], **job[3]), jobs)
        for (key, *_), value in zip(jobs, values, strict=True):
            usage[key] = usage.get(key, 0) + value
    return usage


def cost_of(usage: dict[str, float], days: float) -> dict[str, float]:
    """Money by concept, VAT included."""

    def beyond(key: str, free: float) -> float:
        return max(0.0, usage[key] - free)

    costs = {
        "compute": beyond("gb_seconds", FREE_GB_SECONDS) * LAMBDA_GB_SECOND
        + usage["api_requests"] * API_REQUEST
        + beyond("log_gib", FREE_LOG_GIB) * LOG_GIB,
        "database": usage["reads"] * DYNAMO_READ + usage["writes"] * DYNAMO_WRITE,
        "delivery": beyond("cdn_requests", FREE_CDN_REQUESTS) * CDN_REQUEST
        + beyond("cdn_gib", FREE_CDN_GIB) * CDN_GIB
        + beyond("api_gib", FREE_API_GIB) * API_GIB
        + usage["emails"] * EMAIL,
        "storage": usage["renders"] * RENDER_STORAGE + days * FIXED_PER_DAY,
    }
    return {key: value * VAT for key, value in costs.items()}


def read_bill(clients: dict[str, Any], config: dict[str, Any], now: datetime) -> float:
    """What AWS has billed this month. It is hours old and it includes the whole account."""
    budget = clients["budgets"].describe_budget(
        AccountId=config["account"], BudgetName=config["budget_name"]
    )["Budget"]
    updated = budget.get("LastUpdatedTime")
    if not updated or updated < month_start(now) + BILL_GRACE:
        return 0.0
    return float(budget.get("CalculatedSpend", {}).get("ActualSpend", {}).get("Amount", 0))


def is_flood(window: dict[str, float]) -> bool:
    return window["cdn_requests"] >= CDN_WINDOW_REQUESTS or window["cdn_gib"] >= CDN_WINDOW_GIB


def choose_level(spent: float, config: dict[str, Any], blocked: bool) -> str:
    if blocked or spent >= config["offline_at"]:
        return OFFLINE
    return PAUSED if spent >= config["pause_at"] else OPEN


def assess(
    clients: dict[str, Any], config: dict[str, Any], state: dict[str, Any], now: datetime
) -> dict[str, Any]:
    start = month_start(now)
    usage = measure_usage(config, metric_reader(clients, start, now, 86400))
    window = run_jobs(cdn_jobs(config), metric_reader(clients, now - CDN_WINDOW, now, 60))
    costs = cost_of(usage, (now - start).total_seconds() / 86400)
    measured = sum(costs.values())

    # The bill is older than the measure, so what it has above it is a cost that is not measured.
    known = state.get("other", 0.0) if state.get("month") == f"{now:%Y-%m}" else 0.0
    try:
        other = max(known, read_bill(clients, config, now) - measured)
    except Exception:
        logger.exception("The bill could not be read")
        other = known
    costs["other"] = other

    blocked_until = parse_time(state.get("blocked_until"))
    if is_flood(window):
        blocked_until = now + CDN_BLOCK
    blocked = blocked_until is not None and blocked_until > now
    spent = measured + other
    return {
        "month": f"{now:%Y-%m}",
        "level": choose_level(spent, config, blocked),
        "spent": round(spent, 4),
        "costs": {key: round(value, 4) for key, value in costs.items()},
        "other": other,
        "blocked_until": blocked_until.isoformat() if blocked_until and blocked else None,
        "measured_at": now.isoformat(),
    }


def assess_blind(state: dict[str, Any], now: datetime) -> dict[str, Any]:
    """The cost is unknown: keep the level for a while and then pause the site."""
    since = parse_time(state.get("measured_at") or state.get("blind_since")) or now
    state = {**state, "blind_since": since.isoformat()}
    if state.get("level") == OFFLINE or now - since < BLIND_LIMIT:
        return state
    return {**state, "level": PAUSED}


def apply_functions(clients: dict[str, Any], config: dict[str, Any], running: bool) -> None:
    client = clients["lambda"]
    for function in config["functions"]:
        wanted = function["concurrency"] if running else 0
        current = client.get_function_concurrency(FunctionName=function["name"])
        if current.get("ReservedConcurrentExecutions") != wanted:
            client.put_function_concurrency(
                FunctionName=function["name"], ReservedConcurrentExecutions=wanted
            )


def apply_apis(clients: dict[str, Any], config: dict[str, Any], running: bool) -> None:
    client = clients["apis"]
    for api in config["apis"]:
        rate, burst = (api["rate"], api["burst"]) if running else (0, 0)
        current = client.get_stage(ApiId=api["id"], StageName="$default")
        settings = current.get("DefaultRouteSettings", {})
        if (settings.get("ThrottlingRateLimit"), settings.get("ThrottlingBurstLimit")) != (
            rate,
            burst,
        ):
            client.update_stage(
                ApiId=api["id"],
                StageName="$default",
                DefaultRouteSettings={
                    "ThrottlingRateLimit": float(rate),
                    "ThrottlingBurstLimit": burst,
                },
            )


def apply_redirect(clients: dict[str, Any], config: dict[str, Any], running: bool) -> None:
    client, name = clients["cdn"], config["viewer_function"]
    code = client.get_function(Name=name, Stage="LIVE")["FunctionCode"].read().decode("utf-8")
    current, wanted = (PAUSED_FLAG, RUNNING_FLAG) if running else (RUNNING_FLAG, PAUSED_FLAG)
    if wanted in code:
        return
    if current not in code:
        raise ValueError("The function of CloudFront has no flag to pause the site")
    draft = client.describe_function(Name=name, Stage="DEVELOPMENT")
    updated = client.update_function(
        Name=name,
        IfMatch=draft["ETag"],
        FunctionConfig=draft["FunctionSummary"]["FunctionConfig"],
        FunctionCode=code.replace(current, wanted).encode("utf-8"),
    )
    client.publish_function(Name=name, IfMatch=updated["ETag"])


def apply_distributions(clients: dict[str, Any], config: dict[str, Any], enabled: bool) -> None:
    client = clients["cdn"]
    for distribution in config["distributions"]:
        current = client.get_distribution_config(Id=distribution)
        settings = current["DistributionConfig"]
        if settings["Enabled"] != enabled:
            client.update_distribution(
                Id=distribution,
                IfMatch=current["ETag"],
                DistributionConfig={**settings, "Enabled": enabled},
            )


def apply_level(clients: dict[str, Any], config: dict[str, Any], level: str) -> list[str]:
    """Leave the site in that level. A step that fails never prevents the others."""
    steps: list[tuple[Callable[..., None], bool]] = [
        (apply_functions, level == OPEN),
        (apply_apis, level == OPEN),
        (apply_redirect, level == OPEN),
        (apply_distributions, level != OFFLINE),
    ]
    failed = []
    for step, value in steps:
        try:
            step(clients, config, value)
        except Exception:
            logger.exception("%s failed", step.__name__)
            failed.append(step.__name__)
    return failed


def read_state(clients: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    client = clients["parameters"]
    try:
        value = client.get_parameter(Name=config["state_parameter"])["Parameter"]["Value"]
    except client.exceptions.ParameterNotFound:
        return {}
    return json.loads(value)


def publish(clients: dict[str, Any], config: dict[str, Any], result: dict[str, Any]) -> None:
    """File that the budget page reads."""
    document = {
        "month": result.get("month"),
        "level": result["level"],
        "spent": round(result.get("spent", 0), 2),
        "costs": {key: round(value, 2) for key, value in result.get("costs", {}).items()},
        "budget": config["budget"],
        "pause_at": config["pause_at"],
        "updated_at": result.get("measured_at"),
    }
    clients["files"].put_object(
        Bucket=config["bucket"],
        Key=config["status_key"],
        Body=json.dumps(document).encode("utf-8"),
        ContentType="application/json",
        CacheControl="public, max-age=60",
    )


def notify(
    clients: dict[str, Any], config: dict[str, Any], result: dict[str, Any], before: str
) -> None:
    clients["topics"].publish(
        TopicArn=config["topic"],
        Subject=f"Ideological Atlas: {before} -> {result['level']}",
        Message=(
            f"The site has gone from '{before}' to '{result['level']}'.\n"
            f"Spent this month: {result.get('spent', 0):.2f} of {config['budget']:.2f} EUR.\n"
            f"Detail: {json.dumps(result.get('costs', {}))}\n"
            f"Blocked because of a flood until: {result.get('blocked_until')}\n"
        ),
    )


def warn(clients: dict[str, Any], config: dict[str, Any], failed: list[str]) -> None:
    clients["topics"].publish(
        TopicArn=config["topic"],
        Subject="Ideological Atlas: the budget guard fails",
        Message=(
            f"These steps have failed {FAILURES_TO_WARN} times in a row: {', '.join(failed)}.\n"
            "The cost may not be under control. The logs of the function have the detail.\n"
        ),
    )


def run(clients: dict[str, Any], config: dict[str, Any], now: datetime) -> dict[str, Any]:
    failed: list[str] = []
    state: dict[str, Any] = {}
    try:
        state = read_state(clients, config)
    except Exception:
        logger.exception("The state could not be read")
        failed.append("read_state")
    try:
        result = assess(clients, config, state, now)
    except Exception:
        logger.exception("The cost could not be measured")
        failed.append("assess")
        result = assess_blind(state, now)

    # First of all, stop spending. Telling about it comes later.
    level = result.get("level", OPEN)
    failed += apply_level(clients, config, level)

    before = state.get("level", OPEN)
    published_at = parse_time(state.get("published_at"))
    due = published_at is None or now - published_at >= PUBLISH_EVERY
    result = {**result, "level": level, "published_at": state.get("published_at")}
    reports: list[tuple[str, Callable[[], None]]] = []
    if due or level != before:
        reports.append(("publish", lambda: publish(clients, config, result)))
    if level != before:
        reports.append(("notify", lambda: notify(clients, config, result, before)))
    for name, report in reports:
        try:
            report()
            if name == "publish":
                result["published_at"] = now.isoformat()
        except Exception:
            logger.exception("%s failed", name)
            failed.append(name)

    result["failures"] = state.get("failures", 0) + 1 if failed else 0
    if result["failures"] == FAILURES_TO_WARN:
        try:
            warn(clients, config, failed)
        except Exception:
            logger.exception("The warning could not be sent")

    # Never replace a state that is there and could not be read.
    if "read_state" not in failed:
        clients["parameters"].put_parameter(
            Name=config["state_parameter"], Value=json.dumps(result), Type="String", Overwrite=True
        )
    logger.info(json.dumps({"level": level, "spent": result.get("spent"), "failed": failed}))
    if failed:
        raise RuntimeError(f"The budget guard could not finish: {', '.join(failed)}")
    return result


def create_clients() -> dict[str, Any]:
    import boto3
    from botocore.config import Config

    options = Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 3})

    def client(name: str, region: str | None = None) -> Any:
        return boto3.client(name, region_name=region, config=options)

    return {
        "metrics": client("cloudwatch"),
        "cdn_metrics": client("cloudwatch", "us-east-1"),
        "budgets": client("budgets", "us-east-1"),
        "lambda": client("lambda"),
        "apis": client("apigatewayv2"),
        "cdn": client("cloudfront", "us-east-1"),
        "parameters": client("ssm"),
        "files": client("s3"),
        "topics": client("sns"),
    }


def handler(event: Any, context: Any = None) -> dict[str, Any]:
    return run(create_clients(), json.loads(os.environ["GUARD_CONFIG"]), datetime.now(UTC))
