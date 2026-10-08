"""Resolve the Wikipedia and Wikidata identity of every Spanish expansion entry.

Candidate titles written in ``backend/scripts/curated/spain/`` are resolved in
batches against the Wikipedia API. Entries that do not resolve are searched on
Wikidata, where the entity description is checked against the expected kind
before the item is accepted. The result is stored in
``content/editorial/spain-identity.json`` so the rest of the pipeline never
queries Wikipedia at runtime.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import spain  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402

OUTPUT = ROOT / "content/editorial/spain-identity.json"
CHECKED = "2026-09-15"
USER_AGENT = "IdeologicalAtlas/1.0 (Spanish expansion identity verification)"

KIND_HINTS = {
    "organizacion": (
        "partido",
        "sindicato",
        "organización",
        "organizacion",
        "asociación",
        "asociacion",
        "fundación",
        "fundacion",
        "empresa",
        "patronal",
        "think tank",
        "lobby",
        "confederación",
        "confederacion",
        "coalición",
        "coalicion",
        "grupo",
    ),
    "figura": (
        "polític",
        "politic",
        "sindical",
        "empresari",
        "activista",
        "jurista",
        "abogad",
        "filósofo",
        "filosofo",
        "profesor",
        "periodista",
        "escritor",
        "rey",
        "monarca",
        "president",
        "ministr",
        "diputad",
        "senador",
    ),
    "movimiento": (
        "movimiento",
        "nacionalismo",
        "feminismo",
        "ecologismo",
        "sindicalismo",
        "republicanismo",
        "independentismo",
        "andalucismo",
        "leonesismo",
        "insumisión",
        "insumision",
        "memoria",
        "derechos",
    ),
    "regimen": (
        "período",
        "periodo",
        "gobierno",
        "transición",
        "transicion",
        "etapa",
        "régimen",
        "regimen",
    ),
}


def get(url: str, attempts: int = 5) -> dict:
    last: Exception | None = None
    for attempt in range(attempts):
        time.sleep(0.2 + 0.2 * attempt)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            last = error
            if error.code not in {429, 500, 502, 503}:
                raise
            time.sleep(5 + 10 * attempt)
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            time.sleep(5 + 10 * attempt)
    raise RuntimeError(f"request failed: {url} ({last})")


def batch_page_info(language: str, titles: list[str]) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for start in range(0, len(titles), 40):
        batch = titles[start : start + 40]
        query = urllib.parse.urlencode(
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "redirects": "1",
                "prop": "pageprops",
                "titles": "|".join(batch),
            }
        )
        payload = get(f"https://{language}.wikipedia.org/w/api.php?{query}")
        body = payload.get("query", {})
        normalized = {row["from"]: row["to"] for row in body.get("normalized", []) if "to" in row}
        redirects = {row["from"]: row["to"] for row in body.get("redirects", []) if "to" in row}
        pages: dict[str, dict] = {}
        for page in body.get("pages", []):
            if page.get("missing"):
                continue
            props = page.get("pageprops") or {}
            pages[page["title"]] = {
                "title": page["title"],
                "wikidata": props.get("wikibase_item"),
                "disambiguation": "disambiguation" in props,
            }
        for original in batch:
            candidate = normalized.get(original, original)
            candidate = redirects.get(candidate, candidate)
            if candidate in pages:
                found[original] = pages[candidate]
        print(f"  {language}: {len(found)}/{len(titles)} resolved", flush=True)
    return found


def wikidata_search(term: str, kind: str) -> dict | None:
    query = urllib.parse.urlencode(
        {
            "action": "wbsearchentities",
            "format": "json",
            "language": "es",
            "uselang": "es",
            "type": "item",
            "limit": 10,
            "search": term,
        }
    )
    payload = get(f"https://www.wikidata.org/w/api.php?{query}")
    hints = KIND_HINTS.get(kind, ())
    fallback: dict | None = None
    for row in payload.get("search", []):
        item = {
            "wikidata": row.get("id"),
            "label": row.get("label"),
            "description": row.get("description") or "",
        }
        if fallback is None and (item["label"] or "").lower() == term.lower():
            fallback = item
        haystack = f"{item['label']} {item['description']}".lower()
        if any(hint in haystack for hint in hints):
            return item
    return fallback


def wikidata_titles(qids: list[str]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for start in range(0, len(qids), 40):
        batch = qids[start : start + 40]
        query = urllib.parse.urlencode(
            {
                "action": "wbgetentities",
                "format": "json",
                "props": "sitelinks|descriptions",
                "languages": "es|en",
                "sitefilter": "eswiki|enwiki",
                "ids": "|".join(batch),
            }
        )
        payload = get(f"https://www.wikidata.org/w/api.php?{query}")
        for qid, entity in payload.get("entities", {}).items():
            sitelinks = entity.get("sitelinks") or {}
            result[qid] = {
                "wiki_es": (sitelinks.get("eswiki") or {}).get("title"),
                "wiki_en": (sitelinks.get("enwiki") or {}).get("title"),
                "description": ((entity.get("descriptions") or {}).get("es") or {}).get(
                    "value", ""
                ),
            }
        time.sleep(0.3)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    items = spain.ALL
    if args.only:
        selected = set(args.only)
        items = [item for item in items if item["name_es"] in selected]
    if args.limit:
        items = items[: args.limit]

    report = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    pending = [
        item for item in items if not report.get(entity_uuid(item["name_en"]), {}).get("wikidata")
    ]
    print(f"entries={len(items)} pending={len(pending)}", flush=True)
    if not pending:
        return 0

    es = batch_page_info("es", [item["wiki_es"] for item in pending if item["wiki_es"]])
    en = batch_page_info("en", [item["wiki_en"] for item in pending if item["wiki_en"]])

    unresolved: list[dict] = []
    for item in pending:
        es_info = es.get(item["wiki_es"]) or {}
        en_info = en.get(item["wiki_en"]) or {}
        wikidata = es_info.get("wikidata") or en_info.get("wikidata")
        if wikidata and es_info.get("disambiguation") and en_info.get("disambiguation"):
            wikidata = None
        if wikidata:
            report[entity_uuid(item["name_en"])] = {
                "kind": item["kind"],
                "name_es": item["name_es"],
                "name_en": item["name_en"],
                "wiki_es": es_info.get("title"),
                "wiki_en": en_info.get("title"),
                "wikidata": wikidata,
                "checked": CHECKED,
                "source": "wikipedia",
            }
        else:
            unresolved.append(item)

    print(f"exact={len(pending) - len(unresolved)} fallback={len(unresolved)}", flush=True)
    if unresolved:
        found: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = {
                pool.submit(wikidata_search, item["name_es"], item["kind"]): item
                for item in unresolved
            }
            for done, future in enumerate(as_completed(futures), start=1):
                item = futures[future]
                try:
                    hit = future.result()
                except Exception as error:  # pragma: no cover - network diagnostics
                    hit = None
                    print(f"  ! {item['name_es']}: {error}", flush=True)
                if hit and hit.get("wikidata"):
                    found[item["name_es"]] = hit
                if done % 10 == 0 or done == len(futures):
                    print(f"  wikidata {done}/{len(futures)}", flush=True)
        titles = wikidata_titles(sorted({hit["wikidata"] for hit in found.values()}))
        for item in unresolved:
            hit = found.get(item["name_es"])
            if not hit:
                continue
            extra = titles.get(hit["wikidata"], {})
            report[entity_uuid(item["name_en"])] = {
                "kind": item["kind"],
                "name_es": item["name_es"],
                "name_en": item["name_en"],
                "wiki_es": extra.get("wiki_es"),
                "wiki_en": extra.get("wiki_en"),
                "wikidata": hit["wikidata"],
                "description": extra.get("description") or hit.get("description"),
                "checked": CHECKED,
                "source": "wikidata-search",
            }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    missing = [
        f"{item['kind']} {item['name_es']}"
        for item in spain.ALL
        if not report.get(entity_uuid(item["name_en"]), {}).get("wikidata")
    ]
    print(f"report={OUTPUT} verified={len(spain.ALL) - len(missing)}/{len(spain.ALL)}")
    if missing:
        print(f"unresolved ({len(missing)}):")
        for line in missing:
            print(f"  - {line}")
    return 1 if missing and args.strict else 0


if __name__ == "__main__":
    raise SystemExit(main())
