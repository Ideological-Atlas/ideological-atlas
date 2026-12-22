"""Anonymous daily counters. Nothing about the visitor is stored, not even the address."""

from collections import Counter
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from app.db.client import table
from app.db.keys import event_key


def today() -> date:
    return datetime.now(UTC).date()


def first_day(days: int) -> str:
    return (today() - timedelta(days=days - 1)).isoformat()


def record(name: str) -> None:
    table().increment(**event_key(today().isoformat(), name), attribute="total")


def daily(name_and_day: Iterable[tuple[str, int]]) -> list[dict[str, Any]]:
    totals: Counter[str] = Counter()
    for day, count in name_and_day:
        totals[day] += count
    return [{"date": day, "count": totals[day]} for day in sorted(totals)]


def counts_since(day: str) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[tuple[str, int]]] = {}
    for item in table().query_all(pk="EVENTS", sk_from=day):
        date_text, _, name = item["sk"].partition("#")
        rows.setdefault(name, []).append((date_text, int(item.get("total", 0))))
    return {name: daily(values) for name, values in sorted(rows.items())}
