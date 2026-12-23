"""Collect and cache the factual material used to document Spanish positions.

For every entity the tool stores, under ``content/editorial/evidence-cache/``:

* the full plain-text Wikipedia article in Spanish and English;
* the Wikidata claims that describe the entity (official website, ideology,
  inception, dissolution, country and leadership);
* the readable text of the official website and of any extra URL that a
  generated row proposes and the verifier accepts.

Every stored fragment keeps its URL, title, publisher, retrieval date, HTTP
status and content hash, so a row can cite exactly what it was decided from.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "content/editorial/evidence-cache"
USER_AGENT = "IdeologicalAtlas/1.0 (documented positions evidence)"
ACCEPTED_STATUS = {200, 403, 405, 429}

_RATE_LOCK = threading.Lock()
_LAST_CALL = [0.0]
WIKIMEDIA_HOSTS = ("wikipedia.org", "wikidata.org", "commons.wikimedia.org")


def _throttle(min_interval: float = 0.6) -> None:
    """Keep a polite global pace for Wikimedia requests across worker threads."""
    with _RATE_LOCK:
        wait = _LAST_CALL[0] + min_interval - time.time()
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL[0] = time.time()


def cache_dir(entity_uuid: str) -> Path:
    return CACHE / entity_uuid


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _get(url: str, timeout: int = 45, attempts: int = 3) -> tuple[int, bytes]:
    last: Exception | None = None
    if any(host in url for host in WIKIMEDIA_HOSTS):
        _throttle()
    for attempt in range(attempts):
        time.sleep(0.2 + 0.3 * attempt)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            if error.code in ACCEPTED_STATUS:
                return error.code, error.read()
            last = error
            if error.code in {429, 500, 502, 503}:
                time.sleep(6 + 10 * attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            time.sleep(3 + 5 * attempt)
    raise RuntimeError(f"request failed: {url} ({last})")


def wikipedia_text(language: str, title: str) -> str:
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "extracts",
            "explaintext": 1,
            "exsectionformat": "plain",
            "redirects": 1,
            "titles": title,
        }
    )
    payload = _get_json(f"https://{language}.wikipedia.org/w/api.php?{query}")
    if not payload:
        return ""
    pages = payload.get("query", {}).get("pages", [])
    if not pages:
        return ""
    return " ".join((pages[0].get("extract") or "").split())


_INTRO_CACHE: dict[tuple[str, str], str] = {}


def batch_intros(language: str, titles: list[str]) -> None:
    """Fetch the intro extract of up to twenty titles per request."""
    missing = [title for title in titles if title and (language, title) not in _INTRO_CACHE]
    for start in range(0, len(missing), 20):
        batch = missing[start : start + 20]
        query = urllib.parse.urlencode(
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "redirects": 1,
                "titles": "|".join(batch),
            }
        )
        payload = _get_json(f"https://{language}.wikipedia.org/w/api.php?{query}")
        for page in payload.get("query", {}).get("pages", []) or []:
            title = page.get("title")
            text = " ".join((page.get("extract") or "").split())
            if title:
                _INTRO_CACHE[(language, title)] = text
        for title in batch:
            _INTRO_CACHE.setdefault((language, title), "")


def intro_text(language: str, title: str) -> str:
    if not title:
        return ""
    if (language, title) not in _INTRO_CACHE:
        batch_intros(language, [title])
    return _INTRO_CACHE.get((language, title), "")


def _get_json(url: str, attempts: int = 4) -> dict:
    """Parse a Wikimedia JSON response, backing off while the API rate-limits."""
    for attempt in range(attempts):
        try:
            status, body = _get(url)
        except Exception:
            time.sleep(5 + 10 * attempt)
            continue
        if status == 200:
            try:
                return json.loads(body.decode("utf-8", "replace"))
            except json.JSONDecodeError:
                time.sleep(3 + 6 * attempt)
                continue
        if status in {429, 403, 405, 500, 502, 503}:
            time.sleep(6 + 12 * attempt)
            continue
        return {}
    return {}


CLAIM_PROPS = {
    "P856": "official_website",
    "P1142": "ideology",
    "P571": "inception",
    "P576": "dissolved",
    "P17": "country",
    "P1037": "leader",
    "P159": "headquarters",
    "P31": "instance_of",
}


def wikidata_facts(qid: str) -> dict:
    query = urllib.parse.urlencode(
        {
            "action": "wbgetentities",
            "format": "json",
            "props": "claims|descriptions|labels|sitelinks",
            "languages": "es|en",
            "sitefilter": "eswiki|enwiki",
            "ids": qid,
        }
    )
    payload = _get_json(f"https://www.wikidata.org/w/api.php?{query}")
    if not payload:
        return {}
    entity = payload.get("entities", {}).get(qid, {})
    facts: dict = {
        "description_es": ((entity.get("descriptions") or {}).get("es") or {}).get("value", ""),
        "description_en": ((entity.get("descriptions") or {}).get("en") or {}).get("value", ""),
    }
    for prop, name in CLAIM_PROPS.items():
        values: list[str] = []
        for claim in (entity.get("claims") or {}).get(prop, []):
            value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
            if value is None:
                continue
            if isinstance(value, dict):
                if "id" in value:
                    values.append(value["id"])
                elif "time" in value:
                    values.append(value["time"])
                elif "text" in value:
                    values.append(value["text"])
                elif "amount" in value:
                    values.append(value["amount"])
            else:
                values.append(str(value))
        if values:
            facts[name] = values[:6]
    return facts


def strip_html(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?is)<br\s*/?>", " ", raw)
    text = re.sub(r"(?s)<[^>]+>", " ", raw)
    text = html.unescape(text)
    return " ".join(text.split())


def fetch_text(url: str) -> tuple[int, str, str]:
    """Return HTTP status, plain text and content type for a public URL."""
    try:
        status, body = _get(url)
    except Exception:
        return 0, "", ""
    content_type = ""
    try:
        raw = body.decode("utf-8", "replace")
    except Exception:
        return status, "", content_type
    if "<html" in raw[:2000].lower() or "<!doctype" in raw[:2000].lower():
        return status, strip_html(raw), "text/html"
    return status, " ".join(raw.split()), "text/plain"


def record_source(evidence: dict, url: str, title: str, publisher: str, text: str) -> None:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]
    folder = ROOT / evidence["cache_dir"] / "web"
    _write(folder / f"{digest}.txt", text)
    evidence["web"] = [row for row in evidence.get("web", []) if row.get("url") != url]
    evidence["web"].append(
        {
            "url": url,
            "title": title or url,
            "publisher": publisher or urllib.parse.urlparse(url).netloc,
            "path": str(Path("web") / f"{digest}.txt"),
            "sha256": digest,
            "retrieved_at": time.strftime("%Y-%m-%d"),
        }
    )


def collect(entity: dict, identity: dict, extra_urls: list[str] | None = None) -> dict:
    """Return the cached evidence bundle of an entity, fetching it if needed."""
    uuid = entity["uuid"]
    folder = cache_dir(uuid)
    folder.mkdir(parents=True, exist_ok=True)
    index_path = folder / "index.json"
    evidence = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}
    evidence.setdefault("entity_uuid", uuid)
    evidence.setdefault("name_es", entity.get("name_es"))
    evidence["cache_dir"] = str(folder.relative_to(ROOT))
    evidence.setdefault("web", [])

    es_title = identity.get("wiki_es")
    en_title = identity.get("wiki_en")
    if es_title and not (folder / "wikipedia_es.txt").exists():
        _write(folder / "wikipedia_es.txt", wikipedia_text("es", es_title))
        time.sleep(0.3)
    if en_title and not (folder / "wikipedia_en.txt").exists():
        _write(folder / "wikipedia_en.txt", wikipedia_text("en", en_title))
        time.sleep(0.3)
    if identity.get("wikidata") and not (folder / "wikidata.json").exists():
        _write(
            folder / "wikidata.json",
            json.dumps(wikidata_facts(identity["wikidata"]), ensure_ascii=False, indent=2) + "\n",
        )
        time.sleep(0.3)

    for name, language in (("wikipedia_es.txt", "es"), ("wikipedia_en.txt", "en")):
        path = folder / name
        evidence[f"wikipedia_{language}"] = (
            path.read_text(encoding="utf-8") if path.exists() else ""
        )
    wikidata_path = folder / "wikidata.json"
    evidence["wikidata"] = (
        json.loads(wikidata_path.read_text(encoding="utf-8")) if wikidata_path.exists() else {}
    )

    urls: list[str] = []
    official = (evidence["wikidata"].get("official_website") or [None])[0]
    if official:
        urls.append(official)
    urls.extend(extra_urls or [])
    known = {row["url"] for row in evidence["web"]}
    for url in urls:
        if not url or url in known:
            continue
        status, text, _kind = fetch_text(url)
        if status not in ACCEPTED_STATUS or len(text) < 200:
            continue
        record_source(evidence, url, url, urllib.parse.urlparse(url).netloc, text[:40000])
        known.add(url)

    index_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return evidence


def allowed_sources(entity: dict, identity: dict, evidence: dict) -> dict[str, dict]:
    """URLs a generated row may cite, with their display metadata."""
    allowed: dict[str, dict] = {}
    for language in ("es", "en"):
        title = identity.get(f"wiki_{language}")
        if title:
            allowed[f"https://{language}.wikipedia.org/wiki/{title.replace(' ', '_')}"] = {
                "title": f"Wikipedia ({language})",
                "publisher": "Wikipedia",
            }
    if identity.get("wikidata"):
        allowed[f"https://www.wikidata.org/wiki/{identity['wikidata']}"] = {
            "title": "Wikidata",
            "publisher": "Wikidata",
        }
    for row in evidence.get("web", []):
        allowed[row["url"]] = {"title": row["title"], "publisher": row["publisher"]}
    return allowed


def prompt_material(
    evidence: dict,
    limit_wiki_es: int = 6000,
    limit_wiki_en: int = 2500,
    limit_web: int = 1200,
    web_items: int = 4,
) -> str:
    parts = []
    facts = evidence.get("wikidata") or {}
    if facts:
        summary = "; ".join(
            f"{key}: {', '.join(value) if isinstance(value, list) else value}"
            for key, value in facts.items()
        )
        parts.append(f"DATOS ESTRUCTURADOS: {summary[:1500]}")
    es = evidence.get("wikipedia_es") or ""
    if es:
        parts.append(f"MATERIAL ES: {es[:limit_wiki_es]}")
    en = evidence.get("wikipedia_en") or ""
    if en:
        parts.append(f"MATERIAL EN: {en[:limit_wiki_en]}")
    for row in (evidence.get("web") or [])[:web_items]:
        folder = ROOT / evidence["cache_dir"]
        path = folder / row["path"]
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if text:
            parts.append(f"FUENTE {row['url']} ({row['publisher']}): {text[:limit_web]}")
    return "\n\n".join(parts)


def evidence_reference(entity: dict, identity: dict, catalogue_sources: dict) -> dict | None:
    """Same shape as ``generate_position_justifications.entity_reference``.

    Returns ``None`` when the entity has no cached evidence, so callers can fall
    back to the live Wikipedia lookup.
    """
    folder = cache_dir(entity["uuid"])
    index_path = folder / "index.json"
    if not index_path.exists():
        return None
    evidence = json.loads(index_path.read_text(encoding="utf-8"))
    allowed: list[tuple[str, str]] = []
    for language in ("es", "en"):
        title = identity.get(f"wiki_{language}")
        if title:
            allowed.append(
                (
                    f"Wikipedia ({language})",
                    f"https://{language}.wikipedia.org/wiki/{title.replace(' ', '_')}",
                )
            )
    if identity.get("wikidata"):
        allowed.append(("Wikidata", f"https://www.wikidata.org/wiki/{identity['wikidata']}"))
    internal = {
        "legacy-fixture-positions",
        "legacy-fixture-context",
        "editorial-blend-positions",
        "documented-axes-method",
    }
    for source_id in entity.get("source_ids", []):
        if source_id in internal or str(source_id).startswith("identity-"):
            continue
        source = catalogue_sources.get(source_id) or {}
        if source.get("url"):
            allowed.append((source.get("title") or source_id, source["url"]))
    for row in evidence.get("web", []):
        allowed.append((row.get("title") or row["url"], row["url"]))
    return {
        "extract_es": evidence.get("wikipedia_es") or "",
        "extract_en": evidence.get("wikipedia_en") or "",
        "record_es": "",
        "record_en": "",
        "allowed": allowed,
    }
