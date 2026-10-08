"""Verify the Wikipedia/Wikidata identity of every curated entry once, offline.

The application never queries Wikipedia at runtime. This tool resolves the
candidate titles written in ``backend/scripts/curated/`` to canonical article
titles, records the Wikidata item and stores the result in
``content/editorial/curated-identity.json`` with the date of the check. Entries
whose candidate titles do not resolve are reported and keep no Wikipedia link.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import figures, movements, organizations, regimes  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402

OUTPUT = ROOT / "content/editorial/curated-identity.json"
CHECKED = "2026-09-15"
USER_AGENT = "IdeologicalAtlas/1.0 (content identity verification; contact: project maintainers)"


def all_entries() -> list[tuple[str, dict]]:
    entries: list[tuple[str, dict]] = []
    for kind, module in (
        ("movimiento", movements.MOVEMENTS),
        ("organizacion", organizations.ORGANIZATIONS),
        ("figura", figures.FIGURES),
        ("regimen", regimes.REGIMES),
    ):
        entries.extend((kind, item) for item in module)
    return entries


def api(language: str, titles: list[str]) -> dict:
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "redirects": "1",
            "prop": "pageprops",
            "ppprop": "wikibase_item",
            "titles": "|".join(titles),
        }
    )
    request = urllib.request.Request(
        f"https://{language}.wikipedia.org/w/api.php?{query}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def resolve(language: str, titles: list[str]) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for start in range(0, len(titles), 40):
        batch = titles[start : start + 40]
        payload = api(language, batch).get("query", {})
        redirects = {row["from"]: row["to"] for row in payload.get("redirects", []) if "to" in row}
        normalized = {
            row["from"]: row["to"] for row in payload.get("normalized", []) if "to" in row
        }
        for page in payload.get("pages", []):
            if page.get("missing"):
                continue
            item = page.get("pageprops", {}).get("wikibase_item")
            found[page["title"]] = {"title": page["title"], "wikidata": item}
        for original in batch:
            candidate = normalized.get(original, original)
            candidate = redirects.get(candidate, candidate)
            if candidate in found:
                found[original] = found[candidate]
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--strict", action="store_true", help="fail if any entry lacks Wikidata")
    args = parser.parse_args()

    entries = all_entries()
    by_language: dict[str, list[str]] = {"es": [], "en": []}
    for _kind, item in entries:
        es, en = item["wiki"]
        if es:
            by_language["es"].append(es)
        if en:
            by_language["en"].append(en)
    resolved = {
        language: resolve(language, sorted(set(titles)))
        for language, titles in by_language.items()
        if titles
    }

    report: dict[str, dict] = {}
    unresolved: list[str] = []
    for kind, item in entries:
        uuid = entity_uuid(item["name_en"])
        es, en = item["wiki"]
        es_page = resolved.get("es", {}).get(es or "")
        en_page = resolved.get("en", {}).get(en or "")
        wikidata = (es_page or en_page or {}).get("wikidata")
        if not wikidata:
            unresolved.append(f"{kind} {item['name_es']} (es={es!r}, en={en!r})")
        report[uuid] = {
            "kind": kind,
            "name_es": item["name_es"],
            "name_en": item["name_en"],
            "wiki_es": es_page["title"] if es_page else None,
            "wiki_en": en_page["title"] if en_page else None,
            "wikidata": wikidata,
            "checked": CHECKED,
        }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"verified {len(report) - len(unresolved)}/{len(report)} entries; output {args.output}")
    if unresolved:
        print(f"unresolved ({len(unresolved)}):")
        for line in unresolved:
            print(f"  - {line}")
    return 1 if unresolved and args.strict else 0


if __name__ == "__main__":
    raise SystemExit(main())
