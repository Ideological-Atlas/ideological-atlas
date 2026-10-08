"""Resolve legacy identities without inheriting any of their unsupported positions."""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
EDITORIAL = ROOT / "content/editorial"

PEOPLE = {
    41: "Adolfo Suárez",
    42: "Felipe González",
    43: "Alfonso Guerra",
    44: "Julio Anguita",
    45: "José María Aznar",
    46: "José Luis Rodríguez Zapatero",
    47: "Mariano Rajoy",
    48: "Alfredo Pérez Rubalcaba",
    49: "Soraya Sáenz de Santamaría",
    50: "Pedro Sánchez",
    51: "Pablo Iglesias Turrión",
    52: "Íñigo Errejón",
    53: "Yolanda Díaz",
    54: "Isabel Díaz Ayuso",
    55: "Santiago Abascal",
    82: "Alberto Núñez Feijóo",
    83: "Albert Rivera",
    84: "Jordi Pujol",
    85: "Xabier Arzalluz",
    86: "Carles Puigdemont",
    87: "Oriol Junqueras",
    88: "Arnaldo Otegi",
    89: "Juan José Ibarretxe",
    92: "Manuel Azaña",
    93: "Alejandro Lerroux",
    94: "Santiago Carrillo",
    95: "Antonio García-Trevijano",
    96: "Miguel Ángel Revilla",
    97: "Esperanza Aguirre",
    98: "Susana Díaz",
    99: "Ada Colau",
}
ORGANISATIONS = {
    18: ("Partido Conservador (Reino Unido)", "Conservative Party (UK)"),
    19: ("Partido Laborista (Reino Unido)", "Labour Party (UK)"),
    22: ("Partido Comunista de Gran Bretaña", "Communist Party of Great Britain"),
    23: ("Unión Británica de Fascistas", "British Union of Fascists"),
}
REGIMES = {
    56: ("Dictadura franquista", "Francoist Spain", 1939, 1975, "Francisco Franco"),
    71: ("Unión Soviética bajo Stalin", "Soviet Union under Stalin", 1928, 1953, "Joseph Stalin"),
    157: ("Alemania nazi", "Nazi Germany", 1933, 1945, "Adolf Hitler"),
    160: (
        "Estado Novo (Portugal)",
        "Estado Novo (Portugal)",
        1933,
        1974,
        "António de Oliveira Salazar",
    ),
    164: (
        "Dictadura militar de Chile",
        "Military dictatorship of Chile",
        1973,
        1990,
        "Augusto Pinochet",
    ),
    165: (
        "Gobierno de Alberto Fujimori",
        "Presidency of Alberto Fujimori",
        1990,
        2000,
        "Alberto Fujimori",
    ),
    166: (
        "Rusia durante las presidencias de Putin",
        "Russia under Vladimir Putin",
        2000,
        None,
        "Vladimir Putin",
    ),
    167: (
        "Turquía durante la presidencia de Erdoğan",
        "Presidency of Recep Tayyip Erdoğan",
        2014,
        None,
        "Recep Tayyip Erdoğan",
    ),
    273: (
        "Venezuela durante la presidencia de Chávez",
        "Presidency of Hugo Chávez",
        1999,
        2013,
        "Hugo Chávez",
    ),
}
TITLES = {
    11: "Republicanism",
    18: "Tory",
    19: "Labour movement",
    20: "History of socialism in the United Kingdom",
    22: "Communism in the United Kingdom",
    23: "British fascism",
    25: "Uncodified constitution",
    34: "Insubordinate movement",
    35: "Alter-globalization",
    38: "Atlanticism",
    104: "Globalism",
    109: "Islamism",
    113: "Market socialism",
    123: "Libertarian municipalism",
    139: "Castroism",
    157: "Nazism",
    160: "Salazarism",
    165: "Fujimorism",
    167: "Erdoğanism",
    174: "Sedevacantism",
    180: "Muslim Brotherhood",
    210: "Abolitionism (animal rights)",
    211: "Animal welfare",
    212: "Longtermism",
    224: "Gender-critical feminism",
    225: "Abolitionism",
    226: "Women's suffrage",
    228: "Anti-vaccination activism",
    229: "Disability rights movement",
    230: "LGBTQ rights movement",
    231: "Squatting",
    232: "Right to housing",
    233: "Free-culture movement",
    242: "Supply-side economics",
    247: "Economy for the Common Good",
    251: "Public choice",
    267: "Movement party",
    268: "Cartel party theory",
    269: "Council communism",
    272: "Kirchnerism",
    276: "Prison abolition movement",
}


def identifier(name: str) -> str:
    return uuid5(NAMESPACE_URL, "https://ideologicalatlas.com/entity/" + name).hex


def make_entity(
    name_es: str, name_en: str, kind: str, description_es: str, description_en: str
) -> dict:
    return {
        "uuid": identifier(name_en),
        "entity_type": kind,
        "name_es": name_es,
        "name_en": name_en,
        "aliases": [],
        "description_es": description_es,
        "description_en": description_en,
        "traditions": [],
        "topics": [],
        "places": [],
        "status": "draft",
        "source_ids": [],
        "color": "#64748b",
        "wikipedia_urls": {},
        "wikidata_id": None,
        "media": None,
    }


def build() -> None:
    if (FIXTURES / "13_connected_catalogue.json").exists():
        raise SystemExit(
            "One-off migration already performed; refusing to replace the reviewed catalogue"
        )
    EDITORIAL.mkdir(exist_ok=True)
    records = json.loads((FIXTURES / "05_ideologies.json").read_text())
    entities, resolutions, candidates = [], [], []
    type_map = {
        "doctrina": "pensamiento",
        "escuela": "pensamiento",
        "corriente": "pensamiento",
        "partido": "pensamiento",
        "movimiento": "movimiento",
        "figura": "pensamiento",
        "régimen": "pensamiento",
    }
    legacy = {entry["pk"]: entry["fields"]["uuid"].replace("-", "") for entry in records}
    for entry in records:
        pk, fields = entry["pk"], entry["fields"]
        name_es = fields["name_es"].replace(" (ES)", "").replace(" (UK)", "")
        name_en = fields["name_en"].replace(" (ES)", "").replace(" (UK)", "")
        entity = make_entity(
            name_es,
            name_en,
            type_map[fields["tipo"]],
            fields["description_neutral_es"].split("\n")[0],
            fields["description_neutral_en"].split("\n")[0],
        )
        entity.update(
            uuid=legacy[pk],
            color=fields.get("color") or "#64748b",
            aliases=[fields["name_es"], fields["name_en"]],
            editorial_note="Legacy descriptive text; unsupported numerical positions are excluded. Identity checked separately.",
        )
        parent = fields.get("parent_uuid", "")
        if parent:
            parent_record = next((r for r in records if r["fields"]["uuid"] == parent), None)
            if parent_record:
                entity["traditions"] = [parent_record["fields"]["name_es"]]
        if fields.get("alcance") == "sectorial":
            entity["topics"] = [name_es]
        if "(ES)" in fields["name_es"]:
            entity["places"] = ["España"]
        if "(UK)" in fields["name_es"]:
            entity["places"] = ["Reino Unido"]
        action, reason, targets = (
            "keep",
            "Identity retained; scores require independent documentary evidence.",
            [entity["uuid"]],
        )
        if pk == 180:
            entity["entity_type"] = "organizacion"
            action, reason = (
                "rename",
                "The Muslim Brotherhood is a concrete organisation, not a generic current.",
            )
        if pk in (140, 141, 272, 273):
            entity["entity_type"] = "movimiento"
        if pk == 270:
            entity["status"] = "retired"
            action, reason, targets = (
                "retire",
                "Morenismo is ambiguous and its supplied Peronist definition does not establish an identifiable referent. Do not equate it with Nahuel Moreno or Guillermo Moreno.",
                [],
            )
        if pk == 269:
            entity["status"] = "retired"
            action, reason, targets = (
                "merge",
                "Duplicate of Council communism; historical stages belong to profiles of the same thought.",
                [legacy[134]],
            )
        if pk in PEOPLE:
            name = PEOPLE[pk]
            person = make_entity(
                name,
                name,
                "figura",
                f"Figura política española: {name}. Sus posiciones se documentan por etapa y no se deducen de la corriente asociada.",
                f"Spanish political figure: {name}. Positions are documented by stage, independently of associated currents.",
            )
            person["places"] = ["España"]
            entities.append(person)
            candidates.append(
                {"uuid": person["uuid"], "language": "es", "title": name, "expected": "person"}
            )
            entity["description_es"] = (
                f"Etiqueta utilizada para describir la corriente o el estilo político asociado a {name}. Se distingue de la persona y de las organizaciones en las que participa. No presupone un programa estable ni compartido por todos sus seguidores."
            )
            entity["description_en"] = (
                f"A label for the political current or style associated with {name}. It is distinct from the person and their organisations and does not imply a stable programme shared by all supporters."
            )
            action, reason = (
                "split",
                "Separate the named current from the actual person. No positions copied to the person.",
            )
            targets.append(person["uuid"])
        if pk in ORGANISATIONS:
            es, en = ORGANISATIONS[pk]
            organisation = make_entity(
                es,
                en,
                "organizacion",
                f"Organización política británica: {es}. Sus programas y etapas se comparan mediante perfiles propios.",
                f"British political organisation: {en}. Its programmes and stages have independent profiles.",
            )
            organisation["places"] = ["Reino Unido"]
            entities.append(organisation)
            candidates.append({"uuid": organisation["uuid"], "language": "en", "title": en})
            action, reason = (
                "split",
                "Separate the political tradition from the party organisation.",
            )
            targets.append(organisation["uuid"])
        if pk in REGIMES:
            es, en, start, end, name = REGIMES[pk]
            regime = make_entity(
                es,
                en,
                "regimen",
                f"Configuración institucional de {es}, desde {start}"
                + (f" hasta {end}." if end else ". Debe distinguirse entre sus distintas etapas."),
                f"Institutional configuration of {en}, from {start}"
                + (f" to {end}." if end else ". Its stages must be distinguished."),
            )
            regime.update(period_start=start, period_end=end)
            person = make_entity(
                name,
                name,
                "figura",
                f"Figura política: {name}. Se distingue de su corriente y del régimen que dirigió.",
                f"Political figure: {name}, distinct from the associated current and the regime they led.",
            )
            entities.extend([regime, person])
            for item in [regime, person]:
                candidates.append(
                    {
                        "uuid": item["uuid"],
                        "language": "en",
                        "title": item["name_en"],
                        "expected": "person" if item == person else "regime",
                    }
                )
            entity["description_es"] = (
                f"Corriente política asociada a {name}. Se distingue de la persona y de las instituciones del régimen; una afinidad doctrinal no implica compartir todas las actuaciones de sus gobiernos."
            )
            entity["description_en"] = (
                f"Political current associated with {name}, distinct from the person and the regime's institutions. Doctrinal affinity does not imply agreement with every act of their governments."
            )
            action, reason = (
                "split",
                "Separate current/movement, person and effective historical institutions. No position inheritance.",
            )
            targets.extend([regime["uuid"], person["uuid"]])
        if pk == 272:
            for name in ("Néstor Kirchner", "Cristina Fernández de Kirchner"):
                person = make_entity(
                    name,
                    name,
                    "figura",
                    f"Figura política argentina: {name}.",
                    f"Argentine political figure: {name}.",
                )
                entities.append(person)
                candidates.append(
                    {"uuid": person["uuid"], "language": "es", "title": name, "expected": "person"}
                )
                targets.append(person["uuid"])
            action, reason = (
                "split",
                "Kirchnerism is a Peronist movement; Néstor and Cristina have separate identities and stages.",
            )
        entities.append(entity)
        if entity["status"] != "retired":
            candidates.append(
                {
                    "uuid": entity["uuid"],
                    "language": "es" if pk in PEOPLE else "en",
                    "title": name_es if pk in PEOPLE else TITLES.get(pk, name_en),
                }
            )
        resolutions.append(
            {
                "legacy_uuid": legacy[pk],
                "legacy_pk": pk,
                "legacy_name": fields["name_es"],
                "action": action,
                "reason": reason,
                "destinations": targets,
                "positions": {
                    "decision": "quarantine",
                    "reason": "No source citations in the legacy positions; circular generated justifications cannot establish evidence.",
                },
            }
        )
    (FIXTURES / "13_connected_catalogue.json").write_text(
        json.dumps(
            {"entities": entities, "profiles": [], "relations": [], "sources": []},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    (EDITORIAL / "legacy-resolutions.json").write_text(
        json.dumps(resolutions, ensure_ascii=False, indent=2) + "\n"
    )
    (EDITORIAL / "wikipedia-candidates.json").write_text(
        json.dumps(candidates, ensure_ascii=False, indent=2) + "\n"
    )
    print(f"Resolved {len(resolutions)} originals into {len(entities)} independent entities")


if __name__ == "__main__":
    build()
