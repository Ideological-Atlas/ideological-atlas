"""Rewrite a few cards with ``claude -p`` and the sign-in of a Claude plan.

Secondary engine for small samples. It shares prompts, validation, run state,
report and ``--apply`` with ``claude_enrich_catalogue.py``, whose Batch API is
the way to process the catalogue. Every request here uses up the same limit the
person has for their own work, so an execution handles a handful of requests
and stops at the first sign of a usage limit.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_enrich_catalogue as enrich

MAX_CONSECUTIVE_FAILURES = 3
TIMEOUT_SECONDS = 1200
# Anything that could move the call from the plan sign-in to a paid account.
BILLING_VARIABLES = re.compile(r"ANTHROPIC_|CLAUDECODE$|CLAUDE_CODE_|AWS_BEARER_TOKEN_BEDROCK$")
PLAN_STOP = re.compile(
    r"hit your .*limit|usage limit|rate.?limit|usage credits|spend limit|credit balance"
    r"|\blog ?in\b|authenticat|oauth|unauthorized",
    re.IGNORECASE,
)


class PlanStoppedError(RuntimeError):
    """The plan has no room left, or its sign-in stopped working."""


def plan_environment(source: Mapping[str, str] = os.environ) -> dict[str, str]:
    return {name: value for name, value in source.items() if not BILLING_VARIABLES.match(name)}


def check_sign_in(executable: str) -> None:
    """Accept only the plan sign-in. Its tokens are never read."""
    answer = subprocess.run(
        [executable, "auth", "status"],
        capture_output=True,
        text=True,
        timeout=60,
        env=plan_environment(),
        check=False,
    )
    try:
        status = json.loads(answer.stdout)
    except json.JSONDecodeError:
        status = {}
    if not status.get("loggedIn") or status.get("authMethod") != "claude.ai":
        raise SystemExit("Este motor necesita la sesión de un plan de claude.ai: usa /login.")


def build_command(executable: str, task: enrich.Task, effort: str, system_file: Path) -> list[str]:
    # ``--bare`` is not an option here: it ignores the plan sign-in.
    return [
        executable,
        "--print",
        *("--model", enrich.MODEL),
        *("--effort", effort),
        *("--output-format", "json"),
        *("--json-schema", json.dumps(enrich.output_schema(task.phase))),
        *("--system-prompt-file", str(system_file)),
        *("--tools", ""),
        "--safe-mode",
        "--restricted",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
    ]


def ask(executable: str, task: enrich.Task, effort: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="claude-enrich-") as folder:
        system_file = Path(folder) / "system.txt"
        system_file.write_text(task.system, encoding="utf-8")
        try:
            answer = subprocess.run(
                build_command(executable, task, effort, system_file),
                input=task.user,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
                cwd=folder,
                env=plan_environment(),
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"is_error": True, "result": "timeout"}
    try:
        payload = json.loads(answer.stdout)
    except json.JSONDecodeError:
        payload = {"is_error": True, "result": answer.stderr or answer.stdout}
    if payload.get("is_error") and PLAN_STOP.search(str(payload.get("result"))):
        raise PlanStoppedError(str(payload["result"])[:300])
    return payload


def as_message(payload: dict) -> dict:
    """Give the answer of the command the shape of an API message."""
    if payload.get("is_error"):
        reason = str(payload.get("result") or payload.get("subtype") or "error")[:200]
    elif payload.get("stop_reason") == "refusal":
        reason = "refusal"
    elif payload.get("structured_output") is None:
        reason = "no_structured_output"
    else:
        reason = "end_turn"
    text = json.dumps(payload.get("structured_output"), ensure_ascii=False)
    return {
        "stop_reason": reason,
        "content": [{"type": "text", "text": text}],
        "usage": payload.get("usage") or {},
    }


def record(run: enrich.Run, task: enrich.Task, payload: dict) -> str:
    message = as_message(payload)
    row = run.state["requests"].setdefault(task.key, {"attempts": 0})
    row["attempts"] += 1
    enrich.add_tokens(row, message["usage"])
    enrich.write_json(run.folder / "raw" / f"{task.key}-{row['attempts']}.json", message)
    if message["stop_reason"] == "refusal":
        row.update(status="refused", reason="refusal")
    else:
        enrich.store_answer(run, task.key, row, message)
    run.save()
    return row["status"]


def process(
    run: enrich.Run,
    tasks: list[enrich.Task],
    *,
    executable: str,
    effort: str,
    max_items: int,
    concurrency: int,
) -> str:
    """Handle a few pending requests and return why it stopped early, if it did."""
    check_sign_in(executable)
    queue = run.pending(tasks)[:max_items]
    failures, stopped = 0, ""
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        while queue and not stopped:
            group, queue = queue[:concurrency], queue[concurrency:]
            futures = {}
            for task in group:
                run.save_task(task)
                futures[pool.submit(ask, executable, task, effort)] = task
            for future, task in futures.items():
                try:
                    status = record(run, task, future.result())
                except PlanStoppedError as error:
                    # Not an attempt: the request stays pending for another day.
                    stopped = str(error)
                    continue
                failures = failures + 1 if status == "retry" else 0
            if failures >= MAX_CONSECUTIVE_FAILURES:
                stopped = stopped or f"{failures} fallos seguidos"
    return stopped


def main(argv: list[str] | None = None) -> int:
    cli: Any = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--submit", action="store_true", help="use the plan; otherwise only count")
    cli.add_argument("--run", default="suscripcion", help="run name")
    cli.add_argument("--phase", choices=(*enrich.PHASES, "all"), default="descriptions")
    cli.add_argument("--pilot", type=int, default=0, metavar="N")
    cli.add_argument("--entity", action="append", default=[], metavar="UUID")
    cli.add_argument("--effort", choices=enrich.EFFORTS, default="low")
    cli.add_argument("--max-items", type=int, default=4, help="requests in this execution")
    cli.add_argument("--concurrency", type=int, choices=(1, 2), default=1)
    cli.add_argument("--claude", default="claude", help="Claude Code executable")
    args = cli.parse_args(argv)
    tasks, _ = enrich.build_tasks(
        enrich.load_json(enrich.FIXTURES / enrich.CATALOGUE_NAME),
        enrich.load_axes(),
        enrich.PHASES if args.phase == "all" else (args.phase,),
        pilot=args.pilot,
        only=set(args.entity) or None,
    )
    run = enrich.Run(enrich.DATA / "runs" / args.run)
    if not args.submit:
        tokens = enrich.estimate(run.pending(tasks)[: args.max_items], enrich.SCENARIOS[1])
        print(f"{len(run.pending(tasks))} peticiones pendientes; esta tanda, {args.max_items}.")
        print(f"Tokens estimados: {tokens['input_tokens'] + tokens['output_tokens']:.0f}")
        return 0
    stopped = process(
        run,
        tasks,
        executable=args.claude,
        effort=args.effort,
        max_items=args.max_items,
        concurrency=args.concurrency,
    )
    print(f"Quedan {len(run.pending(tasks))} peticiones pendientes.")
    if stopped:
        print(f"Detenido: {stopped}")
    return 1 if stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
