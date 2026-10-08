"""Fetch the credited Wikidata portrait of every Spanish figure.

The atlas shows a black silhouette for figures, so the portrait is stored as a
credited reference until the silhouette derivative exists. Reuses the Wikimedia
helpers of the curated pipeline.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_curated_portraits import commons_metadata, fetch, wikidata_image  # noqa: E402
from curated import spain  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402

MEDIA = ROOT / "content/fixtures/connected-media"
IDENTITY = ROOT / "content/editorial/spain-identity.json"
OUTPUT = ROOT / "content/editorial/spain-portraits.json"
CHECKED = "2026-09-15"


def wikipedia_page_image(language: str, title: str) -> str | None:
    """Commons file name of the image the Wikipedia article uses, when P18 is absent."""
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "pageimages",
            "piprop": "name",
            "titles": title,
        }
    )
    request = urllib.request.Request(
        f"https://{language}.wikipedia.org/w/api.php?{query}",
        headers={"User-Agent": "IdeologicalAtlas/1.0 (Spanish expansion portraits)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return None
    pages = payload.get("query", {}).get("pages", [])
    if not pages:
        return None
    name = pages[0].get("pageimage")
    return f"{name}" if name else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append", default=[])
    args = parser.parse_args()

    identity = json.loads(IDENTITY.read_text(encoding="utf-8"))
    records = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    failures: list[str] = []
    for item in spain.FIGURES:
        if args.only and item["name_es"] not in set(args.only):
            continue
        uuid = entity_uuid(item["name_en"])
        cached = records.get(uuid, {})
        suffix = Path(cached.get("commons_file", "")).suffix.lower() or ".jpg"
        asset = MEDIA / f"{uuid}-reference{suffix}"
        if cached.get("commons_file") and asset.exists():
            continue
        wikidata = identity.get(uuid, {}).get("wikidata")
        if not wikidata:
            failures.append(f"{item['name_es']}: no Wikidata item")
            continue
        time.sleep(0.8)
        try:
            filename = wikidata_image(wikidata)
        except (Exception, SystemExit) as error:  # pragma: no cover - network diagnostics
            failures.append(f"{item['name_es']}: wikidata image lookup failed ({error})")
            continue
        if not filename:
            wiki_title = (identity.get(uuid) or {}).get("wiki_es") or (
                identity.get(uuid) or {}
            ).get("wiki_en")
            language = "es" if (identity.get(uuid) or {}).get("wiki_es") else "en"
            if wiki_title:
                candidate = wikipedia_page_image(language, wiki_title)
                if candidate:
                    filename = candidate
        if not filename:
            failures.append(f"{item['name_es']}: no Wikidata portrait (P18)")
            continue
        try:
            meta = commons_metadata(filename)
        except (Exception, SystemExit) as error:  # pragma: no cover - network diagnostics
            failures.append(f"{item['name_es']}: commons metadata failed ({error})")
            continue
        suffix = Path(filename).suffix.lower() or ".jpg"
        asset = MEDIA / f"{uuid}-reference{suffix}"
        url = (
            "https://commons.wikimedia.org/wiki/Special:FilePath/"
            + urllib.parse.quote(filename.replace(" ", "_"))
            + "?width=900"
        )
        if not asset.exists():
            try:
                asset.write_bytes(fetch(url, timeout=90))
            except (Exception, SystemExit) as error:  # pragma: no cover
                failures.append(f"{item['name_es']}: download failed ({error})")
                continue
        records[uuid] = {
            "entity_uuid": uuid,
            "name": item["name_es"],
            "path": f"Connected/{asset.name}",
            "commons_file": filename,
            "source_url": meta["description_url"],
            "author": meta["author"],
            "license": meta["license"],
            "license_url": meta["license_url"],
            "checked": CHECKED,
        }
        print(f"{item['name_es']}: {filename} ({meta['license']})", flush=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"portraits={len(records)} failures={len(failures)}")
    for line in failures:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
