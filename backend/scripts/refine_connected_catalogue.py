"""Final explicit classification and multilingual identity decisions."""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from verify_wikipedia import licensed_media, verify

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "content/fixtures/13_connected_catalogue.json"

TYPE_REVIEW = {
    "Falangism": ("pensamiento", "Political doctrine; a Falange party is a separate organisation."),
    "Hindutva": (
        "pensamiento",
        "Hindu nationalist doctrine; distinguish it from organisations advocating it.",
    ),
    "Ustaše ideology": (
        "pensamiento",
        "The legacy ficha describes ideas; the Ustaše organisation needs its own identity.",
    ),
    "New Left": (
        "movimiento",
        "Historical plurality of political and social movements, not one fixed doctrine.",
    ),
}

SPANISH_PAGES = {
    "Suarism-UCD": "Suarismo",
    "Felipism": "Felipismo",
    "Guerrism": "Guerrismo",
    "Anguitism": "Anguitismo",
    "Aznarism": "Aznarismo",
    "Zapaterism": "Zapaterismo",
    "Sanchism": "Sanchismo",
    "Errejonism": "Errejonismo",
    "Ayusism": "Ayusismo",
    "Pujolism": "Pujolismo",
    "Lerrouxism": "Lerrouxismo",
    "Foralism": "Fuerismo",
    "Mutualism": "Mutualismo (teoría económica)",
    "Internationalism": "Internacionalismo",
    "Agorism": "Agorismo",
    "Luxemburgism": "Luxemburguismo",
    "Saint-Simonism": "Sansimonismo",
    "Proudhonism": "Proudhonismo",
    "Bakuninism": "Bakuninismo",
    "Kropotkinism": "Kropotkinismo",
    "Regionalism": "Regionalismo",
    "Localism": "Localismo",
    "Social ecology": "Ecología social",
    "Presidency of Alberto Fujimori": "Gobierno de Alberto Fujimori",
    "Presidency of Hugo Chávez": "Presidencia de Hugo Chávez",
}

RELATIONS = [
    ("Marxism", "Socialism", "current_of"),
    ("Anarcho-syndicalism", "Anarchism", "current_of"),
    ("Social Liberalism", "Liberalism", "current_of"),
    ("Eco-socialism", "Socialism", "influenced_by"),
    ("Eco-socialism", "Environmentalism", "influenced_by"),
    ("Liberal conservatism", "Liberalism", "influenced_by"),
    ("Liberal conservatism", "Conservatism", "influenced_by"),
    ("Marxist feminism", "Marxism", "influenced_by"),
    ("Marxist feminism", "Feminism", "current_of"),
    ("Anarcha-feminism", "Anarchism", "influenced_by"),
    ("Anarcha-feminism", "Feminism", "current_of"),
    ("Trotskyism", "Marxism", "current_of"),
    ("Leninism", "Marxism", "current_of"),
    ("Anarcho-communism", "Anarchism", "current_of"),
    ("Liberal feminism", "Feminism", "current_of"),
    ("Radical feminism", "Feminism", "current_of"),
    ("Ecofeminism", "Feminism", "influenced_by"),
    ("Ecofeminism", "Environmentalism", "influenced_by"),
]


def main():
    data = json.loads(PATH.read_text())
    entities = {e["name_en"]: e for e in data["entities"]}
    sources = {s["uuid"]: s for s in data["sources"]}
    review = []
    for name, (kind, reason) in TYPE_REVIEW.items():
        entity = entities[name]
        review.append(
            {"uuid": entity["uuid"], "from": entity["entity_type"], "to": kind, "reason": reason}
        )
        entity["entity_type"] = kind
    for name, title in SPANISH_PAGES.items():
        entity = entities[name]
        if entity.get("wikipedia_urls"):
            continue
        result = verify(
            {
                "uuid": entity["uuid"],
                "title": title,
                "language": "es",
                "expected": entity["entity_type"],
            }
        )
        # Require the exact identity here. A redirect to a broader term/person is insufficient.
        accepted = (
            result["status"] == "verified"
            and result["canonical_title"].casefold() == title.casefold()
        )
        review.append(
            {
                "uuid": entity["uuid"],
                "candidate": title,
                "accepted": accepted,
                "canonical": result.get("canonical_title"),
                "reason": result.get("reason", "Exact title identity only"),
            }
        )
        if accepted:
            entity.update(
                wikipedia_urls=result["wikipedia_urls"],
                wikipedia_checked=result["checked"],
                wikidata_id=result["wikidata_id"],
            )
            sid = "identity-" + entity["uuid"]
            sources[sid] = {
                "uuid": sid,
                "title": "Identidad / Identity: " + entity["name_es"],
                "url": result["wikipedia_urls"]["es"],
                "publisher": "Wikipedia / Wikidata",
                "accessed": "2026-09-14",
                "locator": "Identity only; not evidence for numerical positions.",
            }
            entity["source_ids"] = sorted(set(entity.get("source_ids", [])) | {sid})
        print(name, "verified" if accepted else "no exact entry", flush=True)
    for name, file, es, en in [
        (
            "Presidency of Alberto Fujimori",
            "Flag of Peru (state).svg",
            "Bandera del Estado peruano durante el gobierno de Fujimori",
            "Peruvian state flag during Fujimori's government",
        ),
        (
            "Presidency of Hugo Chávez",
            "Flag of Venezuela (1954–2006).svg",
            "Bandera venezolana de siete estrellas, vigente al inicio de la presidencia de Chávez hasta 2006",
            "Seven-star Venezuelan flag, used at the start of Chávez's presidency until 2006",
        ),
    ]:
        entity = entities[name]
        media = licensed_media(
            {**entity, "uuid": entity["uuid"] + "-historical"}, {"pageimage": file}
        )
        if media:
            media.update(alt_es=es, alt_en=en)
            entity["media"] = media
    relations = {r["uuid"]: r for r in data["relations"]}
    for a, b, kind in RELATIONS:
        origin, target = entities[a], entities[b]
        sid = "identity-" + origin["uuid"]
        if sid not in sources:
            continue
        rid = uuid5(NAMESPACE_URL, f"atlas/relation/{a}/{kind}/{b}").hex
        relations[rid] = {
            "uuid": rid,
            "source_uuid": origin["uuid"],
            "target_uuid": target["uuid"],
            "relation_type": kind,
            "source_ids": [sid],
            "status": "published",
            "note_es": "Vínculo conceptual documentado. No hereda valores numéricos.",
            "note_en": "Documented conceptual link, no numeric inheritance.",
        }
    data["sources"] = list(sources.values())
    data["relations"] = list(relations.values())
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/classification-review.json").write_text(
        json.dumps(review, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
