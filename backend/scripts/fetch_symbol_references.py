"""Download the documented Commons reference of every adapted symbol.

The reference is kept next to the derived card so the vectorisation stays auditable,
the same way portraits keep their credited original photograph.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "content/fixtures/connected-media"
SOURCES = ROOT / "content/editorial/symbol-sources.json"
UA = "IdeologicalAtlasEditorial/1.0 (local research; https://ideologicalatlas.com)"
WIDTH = 1400


def fetch(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": UA}), timeout=90) as response:
                return response.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 + attempt * 2)
    raise RuntimeError("unreachable")


def thumb_url(title: str, width: int = WIDTH) -> str:
    query = urlencode({"f": title, "w": str(width)})
    return f"https://commons.wikimedia.org/w/thumb.php?{query}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    rows = json.loads(SOURCES.read_text(encoding="utf-8"))
    MEDIA.mkdir(parents=True, exist_ok=True)
    downloaded, skipped, failed = 0, 0, []
    for row in rows:
        if not row.get("download_url"):
            continue
        target = MEDIA / f"{row['uuid']}-symbol-reference.png"
        row["reference_path"] = f"Connected/{target.name}"
        if target.is_file() and target.stat().st_size > 1000 and not args.force:
            skipped += 1
            continue
        try:
            target.write_bytes(fetch(thumb_url(row["title"])))
            downloaded += 1
            print(f"ok  {row['name_es'][:44]:46} {row['title'][:60]}")
        except Exception as error:
            row["download_error"] = str(error)
            failed.append((row["name_es"], str(error)))
        time.sleep(0.6)
    SOURCES.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"downloaded {downloaded}, already present {skipped}, failed {len(failed)}")
    for name, error in failed:
        print("FAIL", name, error)


if __name__ == "__main__":
    main()
