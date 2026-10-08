"""Explicit second-language candidates, accepting only their own canonical identity."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from verify_wikipedia import verify

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = {
    "Laborismo": ("es", "Laborismo"),
    "Europeísmo": ("es", "Europeísmo"),
    "Foralismo": ("es", "Foralismo"),
    "Cantonalismo": ("es", "Cantonalismo"),
    "Ciberlibertarismo": ("es", "Ciberlibertarismo"),
    "Especifismo": ("es", "Especifismo"),
    "Postanarquismo": ("es", "Posanarquismo"),
    "Liberalismo igualitario": ("es", "Liberalismo igualitario"),
    "Salazarismo": ("pt", "Salazarismo"),
    "Iberoamericanismo": ("es", "Iberoamericanismo"),
    "Feminismo interseccional": ("es", "Feminismo interseccional"),
    "Comunismo de lujo": ("es", "Comunismo de lujo totalmente automatizado"),
    "Partido-movimiento": ("es", "Partido-movimiento"),
    "Islamismo moderado": ("en", "Moderate Islamism"),
    "Confucionismo político": ("en", "Political Confucianism"),
    "Nacionalpopulismo": ("es", "Nacionalpopulismo"),
    "Comunismo británico": ("es", "Comunismo británico"),
    "Antimilitarismo Insumisión": ("es", "Insumisión en España"),
    "Proudhonismo": ("fr", "Proudhonisme"),
    "Bakuninismo": ("fr", "Bakouninisme"),
    "Kropotkinismo": ("fr", "Kropotkinisme"),
}


def main():
    path = ROOT / "content/fixtures/13_connected_catalogue.json"
    data = json.loads(path.read_text())
    entities = {e["name_es"]: e for e in data["entities"]}
    work = [
        {
            "uuid": entities[name]["uuid"],
            "title": title,
            "language": language,
            "expected": entities[name]["entity_type"],
        }
        for name, (language, title) in CANDIDATES.items()
    ]
    ledger = []
    by_id = {e["uuid"]: e for e in data["entities"]}
    sources = {s["uuid"]: s for s in data["sources"]}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(verify, work):
            accepted = (
                result["status"] == "verified"
                and result["title"].casefold() == result.get("canonical_title", "").casefold()
            )
            if {"Q571", "Q7725634"} & set(result.get("classes", [])):
                accepted = False
                result["reason"] = "Book identity is not the political current"
                by_id[result["uuid"]].update(
                    wikipedia_urls={}, wikidata_id=None, wikipedia_checked=None
                )
                sid = "identity-" + result["uuid"]
                by_id[result["uuid"]]["source_ids"] = [
                    s for s in by_id[result["uuid"]].get("source_ids", []) if s != sid
                ]
                sources.pop(sid, None)
            ledger.append({**result, "accepted": accepted})
            if accepted:
                entity = by_id[result["uuid"]]
                # A sitelink can now redirect to a merged broader concept. Only the exact
                # article checked in this pass is added, not every automatic sitelink.
                entity.update(
                    wikidata_id=result["wikidata_id"],
                    wikipedia_checked=result["checked"],
                    wikipedia_urls={result["language"]: result["canonical_url"]},
                )
                sid = "identity-" + entity["uuid"]
                sources[sid] = {
                    "uuid": sid,
                    "title": "Identidad / Identity: " + entity["name_es"],
                    "url": result["canonical_url"],
                    "publisher": "Wikipedia / Wikidata",
                    "accessed": result["checked"],
                    "locator": "Identity only; not evidence for numerical positions.",
                }
                entity["source_ids"] = sorted(set(entity.get("source_ids", [])) | {sid})
            print(
                result["title"],
                "verified" if accepted else "not an exact independent article",
                flush=True,
            )
    data["sources"] = list(sources.values())
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/remaining-wikipedia-review.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
