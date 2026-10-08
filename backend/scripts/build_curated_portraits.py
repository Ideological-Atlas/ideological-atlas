"""Fetch and record the credited reference portrait of every curated figure.

The reference is the image the Wikimedia projects use to identify the person
(Wikidata property P18), so its Commons authorship and licence metadata are
recorded with the asset. The atlas shows a black silhouette for figures: these
portraits are kept as credited references and the silhouette stays pending in
``content/editorial/silhouette-review.json`` until a reviewed derivative exists.
Running the command again only re-reads what is already stored.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import figures  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402

MEDIA = ROOT / "content/fixtures/connected-media"
IDENTITY = ROOT / "content/editorial/curated-identity.json"
OUTPUT = ROOT / "content/editorial/curated-portraits.json"
CHECKED = "2026-09-15"
USER_AGENT = "IdeologicalAtlas/1.0 (reference portrait retrieval; contact: project maintainers)"


def fetch(url: str, timeout: int = 60, attempts: int = 4) -> bytes:
    """Polite fetch: Wikimedia rate-limits bursts, so back off and retry."""
    last: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            last = error
            if error.code not in {429, 500, 502, 503}:
                raise
            time.sleep(8 + 8 * attempt)
        except urllib.error.URLError as error:
            last = error
            time.sleep(8 + 8 * attempt)
    raise SystemExit(f"Request failed after {attempts} attempts: {url} ({last})")


def http_json(url: str) -> dict:
    time.sleep(1.2)
    return json.loads(fetch(url).decode("utf-8"))


def wikidata_image(wikidata_id: str) -> str | None:
    payload = http_json(
        "https://www.wikidata.org/w/api.php?action=wbgetentities&format=json"
        f"&props=claims&ids={wikidata_id}"
    )
    claims = payload.get("entities", {}).get(wikidata_id, {}).get("claims", {})
    for claim in claims.get("P18", []):
        value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(value, str):
            return value
    return None


def commons_metadata(filename: str) -> dict:
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "titles": f"File:{filename}",
        }
    )
    payload = http_json(f"https://commons.wikimedia.org/w/api.php?{query}")
    pages = payload.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        raise SystemExit(f"Commons file not found: {filename}")
    info = pages[0]["imageinfo"][0]
    meta = info.get("extmetadata", {})

    def field(name: str) -> str:
        raw = str(meta.get(name, {}).get("value", ""))
        text = re.sub(r"<[^>]+>", " ", html.unescape(raw))
        return " ".join(text.split())

    return {
        "description_url": info.get("descriptionurl", ""),
        "author": field("Artist") or field("Credit") or "Wikimedia Commons contributor",
        "license": field("LicenseShortName") or "See source",
        "license_url": field("LicenseUrl"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append", default=[])
    args = parser.parse_args()

    identity = json.loads(IDENTITY.read_text(encoding="utf-8"))
    records = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    failures: list[str] = []
    for item in figures.FIGURES:
        name = item["name_es"]
        if args.only and name not in args.only:
            continue
        uuid = entity_uuid(item["name_en"])
        cached = records.get(uuid, {})
        suffix = Path(cached.get("commons_file", "")).suffix.lower() or ".jpg"
        asset = MEDIA / f"{uuid}-reference{suffix}"
        if cached.get("commons_file") and asset.exists():
            continue
        wikidata = identity.get(uuid, {}).get("wikidata")
        if not wikidata:
            failures.append(f"{name}: no Wikidata item")
            continue
        filename = wikidata_image(wikidata)
        if not filename:
            failures.append(f"{name}: no Wikidata portrait (P18)")
            continue
        meta = commons_metadata(filename)
        suffix = Path(filename).suffix.lower() or ".jpg"
        asset = MEDIA / f"{uuid}-reference{suffix}"
        url = (
            "https://commons.wikimedia.org/wiki/Special:FilePath/"
            + urllib.parse.quote(filename.replace(" ", "_"))
            + "?width=900"
        )
        if not asset.exists():
            asset.write_bytes(fetch(url, timeout=90))
        records[uuid] = {
            "entity_uuid": uuid,
            "name": name,
            "path": f"Connected/{asset.name}",
            "commons_file": filename,
            "source_url": meta["description_url"],
            "author": meta["author"],
            "license": meta["license"],
            "license_url": meta["license_url"],
            "checked": CHECKED,
        }
        print(f"{name}: {filename} ({meta['license']})")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if failures:
        print("failures:")
        for failure in failures:
            print(f"  - {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
