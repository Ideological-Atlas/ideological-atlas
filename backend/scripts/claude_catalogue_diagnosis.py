"""Measure the texts, values and evidence of the connected catalogue.

Offline by default. ``--fetch-evidence`` downloads from Wikipedia the articles
of the cards that ``claude_enrich_catalogue.py`` skips for lack of documents.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_enrich_catalogue as enrich

# Wikimedia asks automated clients to identify themselves with a public address.
USER_AGENT = "IdeologicalAtlas/1.0 (https://ideologicalatlas.com)"
COVERAGES = (0.7, 0.5, 0.3)
ABSENCE = re.compile(
    r"\bno (?:se (?:documenta|conoce|ha(?:n)? (?:documentado|hallado|encontrado|localizado))"
    r"|consta|hay (?:evidencia|constancia|pronunciamiento)|abord[óa]|describe propuestas)",
    re.IGNORECASE,
)

Table = dict[str, Counter[str]]


def reason_state(text: str) -> str:
    if ABSENCE.search(text):
        return "admite falta de evidencia"
    mechanical = (
        "/100" in text
        or text.startswith("La lectura estructurada del perfil")
        or text.startswith("El material de referencia disponible para")
    )
    return "mecánica" if mechanical else "redactada"


def eligible_profiles(
    supported: dict[str, set[str]], axes: list[dict], coverage: float
) -> dict[int, int]:
    """Profiles discovery could rank at each level if the visitor answered every axis.

    Mirrors ``compare_profile``: three shared axes at least and enough coverage.
    """
    levels: dict[int, set[str]] = defaultdict(set)
    for axis in axes:
        levels[axis["level"]].add(axis["uuid"])
    return {
        level: sum(
            len(rows & uuids) >= max(min(3, len(uuids)), coverage * len(uuids))
            for rows in supported.values()
        )
        for level, uuids in sorted(levels.items())
    }


def diagnose(catalogue: dict, justifications: dict, axes: list[dict]) -> dict:
    entities = {row["uuid"]: row for row in enrich.published(catalogue["entities"])}
    profiles = [
        row for row in enrich.published(catalogue["profiles"]) if row["entity_uuid"] in entities
    ]
    detailed = {
        (profile["profile_uuid"], axis): row["es"]
        for profile in justifications["profiles"]
        for section in profile["sections"]
        for axis, row in section["axes"].items()
    }
    values: Table = defaultdict(Counter)
    reasons: Table = defaultdict(Counter)
    evidence: Table = defaultdict(Counter)
    texts: dict[str, Table] = {key: defaultdict(Counter) for key in enrich.PERSPECTIVES}
    supported: dict[str, set[str]] = defaultdict(set)
    for profile in profiles:
        kind = entities[profile["entity_uuid"]]["entity_type"]
        for row in profile["positions"]:
            origin = enrich.provenance(row)
            values[kind][origin] += 1
            if origin == "documentada":
                supported[profile["uuid"]].add(row["axis_uuid"])
            if row["status"] == "numeric":
                text = detailed.get((profile["uuid"], row["axis_uuid"]))
                reasons[kind][reason_state(text or row["justification_es"])] += 1
    for uuid, states in enrich.text_states(list(entities.values())).items():
        for key, state in states.items():
            texts[key][entities[uuid]["entity_type"]][state] += 1
    for entity in entities.values():
        if enrich.has_material(enrich.load_documents(entity)):
            state = "lista"
        else:
            state = "descargable" if entity.get("wikipedia_urls") else "sin enlace"
        evidence[entity["entity_type"]][state] += 1
    return {
        "entities": len(entities),
        "profiles": len(profiles),
        "texts": texts,
        "values": values,
        "reasons": reasons,
        "evidence": evidence,
        "eligible": {share: eligible_profiles(supported, axes, share) for share in COVERAGES},
    }


def print_table(title: str, table: Table) -> None:
    columns = sorted({name for row in table.values() for name in row})
    total = sum(table.values(), Counter())
    print(f"\n### {title}\n\n| Tipo | " + " | ".join(columns) + " |")
    print("| --- |" + " ---: |" * len(columns))
    for kind, row in [*sorted(table.items()), ("Total", total)]:
        print(f"| {kind} | " + " | ".join(str(row[name]) for name in columns) + " |")


def download_article(url: str) -> str:
    """Plain text of a Wikipedia article, or an empty string if it does not exist."""
    match = re.fullmatch(r"https://(es|en)\.wikipedia\.org/wiki/(.+)", url)
    if not match:
        return ""
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "extracts",
            "explaintext": 1,
            "redirects": 1,
            "titles": urllib.parse.unquote(match[2]),
        }
    )
    request = urllib.request.Request(
        f"https://{match[1]}.wikipedia.org/w/api.php?{query}", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        pages = json.load(response).get("query", {}).get("pages", [])
    return (pages[0].get("extract") or "") if pages else ""


def fetch_evidence(entities: list[dict], pause: float = 0.5) -> list[str]:
    """Store the missing articles and return the cards that still lack documents."""
    missing = []
    for entity in entities:
        if enrich.has_material(enrich.load_documents(entity)):
            continue
        for url in (entity.get("wikipedia_urls") or {}).values():
            path = enrich.downloaded_path(url or "")
            if not url or path.exists():
                continue
            try:
                text = download_article(url)
            except (urllib.error.URLError, TimeoutError) as error:
                print(f"{url}: {error}", file=sys.stderr)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            time.sleep(pause)
        if not enrich.has_material(enrich.load_documents(entity)):
            missing.append(entity["name_es"])
    return missing


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--fetch-evidence", action="store_true", help="download missing articles")
    args = cli.parse_args(argv)
    catalogue = enrich.load_json(enrich.FIXTURES / enrich.CATALOGUE_NAME)
    if args.fetch_evidence:
        missing = fetch_evidence(enrich.published(catalogue["entities"]))
        print(f"Siguen sin documentos {len(missing)} fichas: {', '.join(missing)}")
        return 0
    justifications = enrich.load_json(enrich.FIXTURES / enrich.JUSTIFICATIONS_NAME)
    axes = enrich.load_axes()
    report = diagnose(catalogue, justifications, axes)
    print(f"{report['entities']} fichas, {report['profiles']} perfiles, {len(axes)} ejes")
    for key, table in report["texts"].items():
        print_table(enrich.TEXT_LABELS[key], table)
    print_table("Procedencia de los valores", report["values"])
    print_table("Justificación que ve el visitante", report["reasons"])
    print_table("Documentos disponibles en local", report["evidence"])
    print("\n### Perfiles elegibles si solo quedaran los valores documentados\n")
    for share, levels in report["eligible"].items():
        print(f"- Cobertura {share}: {levels}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
