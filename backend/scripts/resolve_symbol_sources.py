"""Resolve real Commons references for organisation and regime symbols.

The adapted-symbol cards are vectorisations of the real mark, so every card needs a
documented reference file. Wikidata carries the mark of most parties and states
(P154 logo image, P94 coat of arms image, P158 seal image, P41 flag image); when the
item has none of them the file is looked up in Commons by name. Fuzzy Commons
results are only accepted during review, never published silently.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
SYMBOL_DECISIONS = ROOT / "content/editorial/symbol-decisions.json"
OUTPUT = ROOT / "content/editorial/symbol-sources.json"
OVERRIDES = ROOT / "content/editorial/symbol-source-overrides.json"
UA = "IdeologicalAtlasEditorial/1.0 (local research; https://ideologicalatlas.com)"

# Wikidata properties that carry an image of the mark, in reading order per type.
CLAIMS = {
    "organizacion": ("P154", "P158", "P94", "P41"),
    "regimen": ("P94", "P158", "P41", "P154"),
}
CLAIM_KIND = {
    "P154": "logo",
    "P94": "coat",
    "P158": "seal",
    "P41": "flag",
}

# Entries produced as monograms or by hand instead of from a real reference.
WEAK_SOURCES = {"Identidad documentada en Wikipedia/Wikidata", "Recreación editorial propia"}


def fetch_json(url: str) -> dict:
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": UA})
            with urlopen(request, timeout=35) as response:
                return json.load(response)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    raise RuntimeError("unreachable")


def commons_url(filename: str) -> str:
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + quote(
        filename.replace(" ", "_")
    )


def commons_page(filename: str) -> str:
    return "https://commons.wikimedia.org/wiki/File:" + quote(
        filename.replace(" ", "_"), safe="()_,-–"
    )


def wikidata_marks(qids: list[str]) -> dict[str, dict[str, str]]:
    """Return ``{qid: {filename: property}}`` for the requested items."""
    marks: dict[str, dict[str, str]] = {}
    for start in range(0, len(qids), 45):
        chunk = qids[start : start + 45]
        url = "https://www.wikidata.org/w/api.php?" + urlencode(
            {
                "action": "wbgetentities",
                "ids": "|".join(chunk),
                "props": "claims",
                "format": "json",
            }
        )
        entities = fetch_json(url).get("entities", {})
        for qid, entity in entities.items():
            found: dict[str, str] = {}
            for prop in ("P154", "P94", "P158", "P41"):
                for claim in entity.get("claims", {}).get(prop, []):
                    value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
                    if isinstance(value, str) and value:
                        found.setdefault(value, prop)
                        break
            if found:
                marks[qid] = found
    return marks


def commons_candidates(term: str, kind: str) -> list[str]:
    suffix = {
        "logo": "logo",
        "coat": "coat of arms",
        "seal": "seal emblem",
        "flag": "flag",
    }[kind]
    url = "https://commons.wikimedia.org/w/api.php?" + urlencode(
        {
            "action": "query",
            "list": "search",
            "srsearch": f"{term} {suffix}",
            "srnamespace": 6,
            "srlimit": 12,
            "format": "json",
        }
    )
    try:
        hits = fetch_json(url).get("query", {}).get("search", [])
    except Exception:
        return []
    return [
        hit["title"].split("File:", 1)[-1]
        for hit in hits
        if hit["title"].lower().endswith((".svg", ".png", ".jpg", ".jpeg"))
    ]


STOPWORDS = {
    "de",
    "del",
    "la",
    "las",
    "el",
    "los",
    "y",
    "en",
    "partido",
    "partit",
    "party",
    "organización",
    "organization",
    "fundación",
    "foundation",
    "asociación",
}


def tokens(text: str) -> set[str]:
    stripped = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9]{3,}", stripped.lower())
    return {word for word in words if word not in STOPWORDS}


def plausible(title: str, row: dict) -> bool:
    """A fuzzy hit is only kept when the file name names the entity itself."""
    name_tokens = tokens(row["name_en"]) | tokens(row["name_es"])
    return bool(tokens(title) & name_tokens)


def build_targets() -> list[dict]:
    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    decisions = json.loads(SYMBOL_DECISIONS.read_text(encoding="utf-8"))
    targets = []
    for decision in decisions:
        if decision.get("source_title") not in WEAK_SOURCES:
            continue
        entity = entities[decision["entity_uuid"]]
        if entity.get("status") == "retired":
            continue
        targets.append(
            {
                "uuid": entity["uuid"],
                "name_es": entity["name_es"],
                "name_en": entity.get("name_en") or entity["name_es"],
                "entity_type": entity["entity_type"],
                "wikidata_id": entity.get("wikidata_id") or "",
                "previous_source": decision.get("source_title"),
                "previous_selection": decision.get("selection"),
            }
        )
    return targets


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--search-fallback", action="store_true", help="Ask Commons for missing items"
    )
    args = parser.parse_args()

    targets = build_targets()
    qids = sorted({row["wikidata_id"] for row in targets if row["wikidata_id"]})
    marks = wikidata_marks(qids)
    print(
        f"{len(targets)} target entities, {len(qids)} with a Wikidata item, {len(marks)} carrying a mark"
    )

    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8")) if OVERRIDES.is_file() else {}
    resolved, fallback, unresolved = 0, 0, 0
    for row in targets:
        override = overrides.get(row["uuid"])
        if override:
            row.update(
                kind=override["kind"],
                property="override",
                title=override["title"],
                source_url=override["source_url"],
                download_url=override["download_url"],
                resolution="override",
            )
            resolved += 1
            continue
        marks_for_item = marks.get(row["wikidata_id"], {})
        for prop in CLAIMS.get(row["entity_type"], CLAIMS["organizacion"]):
            filename = next(
                (name for name, source in marks_for_item.items() if source == prop), None
            )
            if filename:
                row.update(
                    kind=CLAIM_KIND[prop],
                    property=prop,
                    title=filename,
                    source_url=commons_page(filename),
                    download_url=commons_url(filename),
                    resolution="wikidata",
                )
                resolved += 1
                break
        else:
            row.update(
                kind="logo" if row["entity_type"] == "organizacion" else "coat",
                property="",
                title="",
                source_url="",
                download_url="",
                resolution="unresolved",
            )
            if args.search_fallback:
                terms = [row["name_en"], row["name_es"]]
                for term in terms:
                    hits = commons_candidates(term, row["kind"])
                    accepted = [hit for hit in hits if plausible(hit, row)]
                    if accepted:
                        row.update(
                            title=accepted[0],
                            source_url=commons_page(accepted[0]),
                            download_url=commons_url(accepted[0]),
                            resolution="commons-search",
                            candidates=hits[:8],
                        )
                        fallback += 1
                        break
            if row["resolution"] == "unresolved":
                unresolved += 1
    OUTPUT.write_text(json.dumps(targets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"resolved from Wikidata: {resolved}; from Commons search: {fallback}; unresolved: {unresolved}"
    )
    print(f"wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
