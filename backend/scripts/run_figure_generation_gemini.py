"""Render the queued figure silhouettes with the Gemini image model.

Same method as the built-in image tool: identity from the credited reference photograph,
style from an approved atlas silhouette, then the flat paper-cut normalisation. Writes
``/tmp/atlas-faces/<uuid>.png`` per figure and a results file for the ledger step.

Run it with the interpreter that has numpy and scipy, so candidates can be scored:

    /tmp/atlas-vectorize/bin/python backend/scripts/run_figure_generation_gemini.py --candidates 2
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from figure_silhouette_quality import measure  # noqa: E402
from generate_figure_silhouette import DEFAULT_MODEL, generate  # noqa: E402
from normalize_generated_silhouette import normalize  # noqa: E402
from PIL import Image  # noqa: E402

QUEUE = ROOT / "content/editorial/figure-generation-queue.json"
STYLE = Path(
    "generated_images/01a0a06f-5444-7da3-8bcd-9d6df18c4613/"
    "exec-7dd61be6-744f-4a69-a138-9b32f2f07bfe.png"
)
OUT_DIR = Path("/tmp/atlas-faces")
RESULTS = Path("/tmp/faces-results-gemini.json")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--uuid", default="", help="Comma separated subset")
    parser.add_argument("--force", action="store_true", help="Redo figures that already have a PNG")
    parser.add_argument(
        "--candidates", type=int, default=1, help="Renders per figure; best one wins"
    )
    parser.add_argument(
        "--variants",
        default="detail,base,soft,generic",
        help="Prompt variants tried in order (detail, base, soft, generic)",
    )
    args = parser.parse_args()

    rows = json.loads(QUEUE.read_text(encoding="utf-8"))
    only = {value.strip() for value in args.uuid.split(",") if value.strip()}
    pending = []
    for row in rows:
        if only and row["uuid"] not in only:
            continue
        if not only and row.get("status") != "pending":
            continue
        reference = ROOT / row["reference"] if row.get("reference") else None
        if not reference or not reference.is_file():
            print("skip, no reference:", row["name"])
            continue
        existing = OUT_DIR / f"{row['uuid']}.png"
        if existing.is_file() and existing.stat().st_size > 10_000 and not args.force:
            continue
        pending.append((row, reference))
    if args.limit:
        pending = pending[: args.limit]
    print(f"generating {len(pending)} silhouettes with {args.model}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    candidate_dir = OUT_DIR / "cand"
    candidate_dir.mkdir(parents=True, exist_ok=True)
    results, failures = [], []
    lock = threading.Lock()

    def render(row, reference, variant, suffix):
        raw = candidate_dir / f"{row['uuid']}{suffix}.png"
        record = generate(
            row["uuid"],
            row["name"],
            reference,
            STYLE,
            raw,
            model=args.model,
            variant=variant,
        )
        graded = candidate_dir / f"{row['uuid']}{suffix}-norm.png"
        normalize(Image.open(raw)).save(graded)
        score = measure(graded)
        return raw, score, record

    def work(item):
        row, reference = item
        variants = [value.strip() for value in args.variants.split(",") if value.strip()]
        variants = variants[: max(1, args.candidates)]
        best = None
        for index, variant in enumerate(variants):
            try:
                raw, score, record = render(row, reference, variant, f"-{index}")
            except Exception as error:
                print(
                    f"  candidate {index} failed for {row['name']}: {str(error)[:90]}", flush=True
                )
                continue
            record["variant"] = variant
            record["quality"] = score
            if best is None or score["score"] > best[1]["score"]:
                best = (raw, score, record)
        if best is None:
            raise RuntimeError("no candidate rendered")
        target = OUT_DIR / f"{row['uuid']}.png"
        target.write_bytes(best[0].read_bytes())
        return row, best[2]

    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = {pool.submit(work, item): item for item in pending}
        for future in as_completed(futures):
            row = futures[future][0]
            try:
                _, record = future.result()
                with lock:
                    results.append(record)
                print(f"ok   {row['name']}", flush=True)
            except Exception as error:
                with lock:
                    failures.append(
                        {"uuid": row["uuid"], "name": row["name"], "error": str(error)[:200]}
                    )
                print(f"FAIL {row['name']}: {str(error)[:160]}", flush=True)

    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if failures:
        Path("/tmp/faces-failures.json").write_text(
            json.dumps(failures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"done {len(results)} ok, {len(failures)} failed -> {RESULTS}")


if __name__ == "__main__":
    main()
