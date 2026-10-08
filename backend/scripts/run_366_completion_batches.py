"""Run the three free-provider shards across daily quota windows until audited."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "backend" / "scripts"
MANIFESTS = [
    ROOT / "content" / "editorial" / "batches" / f"justifications-366-{number}.json"
    for number in (1, 2, 3)
]
POSITION_SCRIPT = SCRIPTS / "generate_documented_positions.py"
JUSTIFICATION_SCRIPT = SCRIPTS / "generate_position_justifications.py"
MERGE_SCRIPT = SCRIPTS / "merge_justification_batches.py"
AUDIT_SCRIPT = SCRIPTS / "audit_366_completion.py"
MODEL = "gpt-6-luna"
PROVIDER = "codex"
WORKERS_PER_BATCH = 4
OUTPUTS = [Path(f"/tmp/atlas-justifications-grounded-batch-{number}.json") for number in (1, 2, 3)]
# /var/tmp survives shell-session cleanup so quota and failure evidence remains
# available when a long-running batch is resumed in a later turn.
LOG_DIR = Path("/var/tmp/atlas-366-batch-logs")


async def wait_for_window() -> None:
    print("Usando la sesión Codex autenticada de ChatGPT.", flush=True)


async def run_shards(label: str, commands: list[list[str]]) -> list[int]:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    async def run_one(index: int, command: list[str]) -> int:
        log_path = LOG_DIR / f"{label}-batch-{index + 1}.log"
        with log_path.open("a", encoding="utf-8") as log:
            log.write(f"\n=== {datetime.now(UTC).isoformat()} ===\n")
            log.flush()
            process = await asyncio.create_subprocess_exec(
                *command,
                cwd=ROOT,
                stdout=log,
                stderr=asyncio.subprocess.STDOUT,
            )
            code = await process.wait()
        print(f"{label} lote {index + 1}: exit={code}; log={log_path}", flush=True)
        return code

    return await asyncio.gather(
        *(run_one(index, command) for index, command in enumerate(commands))
    )


def audit() -> dict:
    import subprocess

    result = subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT), "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def codex_quota_exhausted() -> bool:
    if not LOG_DIR.exists():
        return False
    return any(
        "Codex subscription quota exhausted" in path.read_text(encoding="utf-8", errors="replace")
        for path in LOG_DIR.glob("*.log")
    )


async def main() -> int:
    global LOG_DIR
    LOG_DIR = LOG_DIR / datetime.now(UTC).strftime("codex-%Y%m%dT%H%M%SZ")
    position_commands = [
        [
            sys.executable,
            str(POSITION_SCRIPT),
            "--manifest",
            str(manifest),
            "--provider",
            PROVIDER,
            "--model",
            MODEL,
            "--concurrency",
            "1",
            "--axes-per-call",
            "24",
            "--no-refine",
        ]
        for manifest in MANIFESTS
    ]
    justification_commands = [
        [
            sys.executable,
            str(JUSTIFICATION_SCRIPT),
            "--manifest",
            str(manifest),
            "--provider",
            PROVIDER,
            "--model",
            MODEL,
            "--chunk-size",
            "24",
            "--length",
            "medium",
            "--paragraphs",
            "2",
            "--no-vector",
            "--run-suffix",
            "codex-luna-high-366",
            "--concurrency",
            str(WORKERS_PER_BATCH),
            "--output",
            str(output),
        ]
        for manifest, output in zip(MANIFESTS, OUTPUTS, strict=True)
    ]
    while True:
        await wait_for_window()
        report = audit()
        if report["target_positions_full"] < 366:
            pending_axes = sum(
                int(gap) * int(count)
                for gap, count in report["target_positions_gap_histogram"].items()
            )
            print(
                f"Reanudando posiciones: completas={report['target_positions_full']}/366; "
                f"ejes pendientes={pending_axes}",
                flush=True,
            )
            await run_shards("positions", position_commands)
            if codex_quota_exhausted():
                print("Cuota incluida de Codex agotada durante las posiciones.", flush=True)
                return 0
            report = audit()
            print(
                f"Tras posiciones: {report['target_positions_full']}/366 completas; "
                f"huecos por perfil={report['target_positions_gap_histogram']}",
                flush=True,
            )
            if report["target_positions_full"] < 366:
                await asyncio.sleep(300)
                continue

        print(
            "Las 366 posiciones están completas; usando la cuota restante "
            "para justificaciones bilingües.",
            flush=True,
        )
        await run_shards("justifications", justification_commands)
        if codex_quota_exhausted():
            print("Cuota incluida de Codex agotada durante las justificaciones.", flush=True)
            return 0
        merge_command = [
            sys.executable,
            str(MERGE_SCRIPT),
            *(str(output) for output in OUTPUTS),
        ]
        import subprocess

        merge_result = subprocess.run(
            merge_command, cwd=ROOT, capture_output=True, text=True, check=False
        )
        print(merge_result.stdout, flush=True)
        if merge_result.returncode == 0:
            applied = subprocess.run([*merge_command, "--apply"], cwd=ROOT, check=False)
            if applied.returncode:
                return applied.returncode
            final_audit = subprocess.run(
                [sys.executable, str(AUDIT_SCRIPT), "--require-complete"],
                cwd=ROOT,
                check=False,
            )
            validation_script = ROOT / "backend" / "scripts" / "validate_connected_catalog.py"
            catalog_validation = subprocess.run(
                [
                    "uv",
                    "run",
                    "--project",
                    str(ROOT / "backend"),
                    "python",
                    str(validation_script),
                ],
                cwd=ROOT,
                check=False,
            )
            return final_audit.returncode or catalog_validation.returncode
        print(
            "Aún hay justificaciones pendientes o inválidas; "
            f"merge exit={merge_result.returncode}.",
            flush=True,
        )
        await asyncio.sleep(300)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
