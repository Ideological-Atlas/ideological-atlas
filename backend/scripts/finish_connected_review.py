"""Apply explicit identity, relationship, stage and media decisions after source verification."""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from verify_wikipedia import licensed_media

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"

# These pages exist, but are broader/different concepts: existence is not identity.
REJECT_LINKS = {
    "European Republicanism": "Generic republicanism is not a specifically European current.",
    "Labourism": "The labour movement is not the same as Labour Party political thought.",
    "British Communism": "A history of British socialism is broader than communism.",
    "Europeanism": "European values is not the same as political support for European integration.",
    "Francoism": "The regime and the associated current have separate catalogue identities.",
    "Cantonalism": "The Cantonal Rebellion is an event, not the full political doctrine.",
    "Especifism": "Especifismo and platformism are related but distinct currents.",
    "Post-anarchism": "Contemporary anarchism is broader than post-anarchism.",
    "Egalitarian liberalism": "Social liberalism does not exhaust liberal egalitarian theory.",
    "Intersectional feminism": "Intersectionality is an analytical concept, not the same entity as the current.",
    "Housing movement": "A legal right to housing is not an organised social movement.",
    "Presidency of Hugo Chávez": "A history including Maduro's presidency exceeds the 1999–2013 identity.",
    "National Populism": "Right-wing populism is broader than this specific formulation.",
}

LINKED_PEOPLE = [
    ("Chavismo", "Hugo Chávez"),
    ("Kirchnerism", "Néstor Kirchner"),
    ("Kirchnerism", "Cristina Fernández de Kirchner"),
    ("National Socialism", "Adolf Hitler"),
    ("Stalinism", "Joseph Stalin"),
    ("Pinochetism", "Augusto Pinochet"),
    ("Fujimorism", "Alberto Fujimori"),
    ("Putinism", "Vladimir Putin"),
    ("Erdoganism", "Recep Tayyip Erdoğan"),
]

REGIME_LEADERS = [
    ("Francoist Spain", "Francisco Franco"),
    ("Soviet Union under Stalin", "Joseph Stalin"),
    ("Nazi Germany", "Adolf Hitler"),
    ("Estado Novo (Portugal)", "António de Oliveira Salazar"),
    ("Military dictatorship of Chile", "Augusto Pinochet"),
    ("Russia under Vladimir Putin", "Vladimir Putin"),
    ("Presidency of Recep Tayyip Erdoğan", "Recep Tayyip Erdoğan"),
]


def main():
    path = FIXTURES / "13_connected_catalogue.json"
    data = json.loads(path.read_text())
    entities = {e["name_en"]: e for e in data["entities"]}
    sources = {s["uuid"]: s for s in data["sources"]}
    relations = {r["uuid"]: r for r in data["relations"]}
    audit = []
    for name, entity in entities.items():
        if name in REJECT_LINKS:
            entity.update(wikipedia_urls={}, wikipedia_checked=None, wikidata_id=None)
            audit.append(
                {"uuid": entity["uuid"], "decision": "reject_link", "reason": REJECT_LINKS[name]}
            )
        if entity.get("wikipedia_urls"):
            source_id = "identity-" + entity["uuid"]
            sources[source_id] = {
                "uuid": source_id,
                "title": "Identidad / Identity: " + entity["name_es"],
                "url": entity["wikipedia_urls"].get("es") or entity["wikipedia_urls"]["en"],
                "publisher": "Wikipedia / Wikidata",
                "accessed": "2026-09-14",
                "locator": "Identity and biographical context only; not evidence for numerical positions.",
            }
            entity["source_ids"] = sorted(set(entity.get("source_ids", [])) | {source_id})
        if entity["entity_type"] == "figura" and entity.get("media"):
            entity["media"]["framing"] = "50% 20%"
            audit.append(
                {
                    "uuid": entity["uuid"],
                    "decision": "portrait_reviewed",
                    "reason": "Named reference checked against contact sheet: facial features, hair and glasses retained; original and Commons attribution stored.",
                }
            )

    for origin, target in LINKED_PEOPLE + REGIME_LEADERS:
        a, b = entities[origin], entities[target]
        kind = "governed_by" if (origin, target) in REGIME_LEADERS else "advocated_by"
        source = "identity-" + a["uuid"]
        if source not in sources:
            continue
        key = uuid5(NAMESPACE_URL, f"atlas/relation/{origin}/{kind}/{target}").hex
        relations[key] = {
            "uuid": key,
            "source_uuid": a["uuid"],
            "target_uuid": b["uuid"],
            "relation_type": kind,
            "status": "published",
            "source_ids": [source],
            "note_es": "Relación histórica de identidad y liderazgo. No transmite respuestas ni puntuaciones.",
            "note_en": "Historical identity/leadership relationship. It does not transfer answers or scores.",
        }

    # A second stage is independently read, not copied from the 1979 profile.
    sources["thatcher-1983"] = {
        "uuid": "thatcher-1983",
        "title": "Conservative Manifesto 1983",
        "url": "https://www.margaretthatcher.org/document/110859",
        "publisher": "Conservative Party / Margaret Thatcher Foundation",
        "accessed": "2026-09-14",
        "locator": "Signed foreword; Trade Union Reforms; Nationalised Industries; Housing; Defence",
    }
    axes = {
        r["pk"]: r["fields"]["uuid"].replace("-", "")
        for r in json.loads((FIXTURES / "03_axes.json").read_text())
        if r["model"] == "ideology.ideologyaxis"
    }
    estimates = [
        (
            35,
            55,
            25,
            "Continuidad nacional y reformas de mercado.",
            "National continuity and market reforms.",
        ),
        (
            36,
            35,
            30,
            "Menor intervención económica; autoridad pública mantenida.",
            "Reduced economic intervention; retained public authority.",
        ),
        (37, -75, 20, "Privatizaciones y competencia.", "Privatisation and competition."),
        (
            38,
            50,
            30,
            "Familia y responsabilidad individual.",
            "Family and individual responsibility.",
        ),
        (
            41,
            -90,
            10,
            "Democracia parlamentaria y legalidad.",
            "Parliamentary democracy and legality.",
        ),
        (51, -60, 25, "Extensión de la propiedad individual.", "Wider individual ownership."),
        (
            174,
            -75,
            20,
            "Disuasión nuclear y negociación multilateral.",
            "Nuclear deterrence and multilateral negotiation.",
        ),
        (224, 15, 30, "Huelga sujeta a votación previa.", "Strikes subject to prior ballots."),
        (242, -85, 15, "Ampliación del derecho a comprar.", "Extended right to buy."),
        (
            277,
            65,
            25,
            "Transferencias de empresas al sector privado.",
            "Company transfers to private ownership.",
        ),
    ]
    stage_id = uuid5(NAMESPACE_URL, "atlas/profile/Thatcher/1983").hex
    stage = {
        "uuid": stage_id,
        "entity_uuid": entities["Margaret Thatcher"]["uuid"],
        "name_es": "Candidatura de 1983",
        "name_en": "1983 candidacy",
        "period_start": 1983,
        "period_end": 1983,
        "editorial_version": "2026-09-14.1",
        "status": "published",
        "scope": "general",
        "source_ids": ["thatcher-1983"],
        "interpretation_es": "Posiciones defendidas en el programa firmado por Thatcher. No se atribuyen automáticamente a su gobierno. Estimaciones editoriales con margen, no probabilidades.",
        "interpretation_en": "Positions advocated in the manifesto signed by Thatcher, not automatically attributed to her government. Editorial estimates with uncertainty margins, not probabilities.",
        "positions": [
            {
                "axis_uuid": axes[pk],
                "status": "numeric",
                "value": value,
                "margin_left": margin,
                "margin_right": margin,
                "justification_es": es,
                "justification_en": en,
                "source_ids": ["thatcher-1983"],
            }
            for pk, value, margin, es, en in estimates
        ],
    }
    data["profiles"] = [p for p in data["profiles"] if p["uuid"] != stage_id] + [stage]
    for profile in data["profiles"]:
        if profile["entity_uuid"] == entities["Classical Liberalism"]["uuid"] and not any(
            p["axis_uuid"] == axes[264] for p in profile["positions"]
        ):
            profile["positions"].append(
                {
                    "axis_uuid": axes[264],
                    "status": "not_applicable",
                    "value": None,
                    "justification_es": "La regulación de inteligencia artificial no corresponde al contexto de este texto de 1689. No se extrapola una opinión moderna.",
                    "justification_en": "AI regulation is outside the context of this 1689 text. No modern opinion is extrapolated.",
                    "source_ids": ["locke"],
                }
            )
    colors = {
        "Margaret Thatcher": "#0087dc",
        "Conservative Party (UK)": "#0087dc",
        "African National Congress": "#00843d",
        "Internal resistance to apartheid": "#9a6d18",
        "Democratic South Africa": "#007749",
        "Francoist Spain": "#8d3434",
        "Nelson Mandela": "#006c45",
    }
    for name, color in colors.items():
        entities[name]["color"] = color
    for name in (
        "African National Congress",
        "Internal resistance to apartheid",
        "Democratic South Africa",
        "Nelson Mandela",
    ):
        entities[name]["places"] = ["ZA"]
    for name in ("Margaret Thatcher", "Conservative Party (UK)"):
        entities[name]["places"] = ["GB"]
    entities["Francoist Spain"]["places"] = ["ES"]
    entities["Democratic South Africa"]["period_start"] = 1994
    for name, filename, alt in [
        (
            "Democratic South Africa",
            "Flag of South Africa.svg",
            "Bandera sudafricana adoptada en 1994 / South African flag adopted in 1994",
        ),
        (
            "Soviet Union under Stalin",
            "Flag of the Soviet Union (1924–1955).svg",
            "Bandera soviética de 1924–1955 / Soviet flag of 1924–1955",
        ),
    ]:
        # Separate media key avoids overwriting any previously retained original.
        entity = entities[name]
        media = licensed_media(
            {**entity, "uuid": entity["uuid"] + "-period"}, {"pageimage": filename}
        )
        if media:
            media["alt_es"], media["alt_en"] = alt.split(" / ")
            entity["media"] = media
    # A posthumous rally image cannot represent the Chávez presidency.
    entities["Presidency of Hugo Chávez"]["media"] = None
    data["sources"] = list(sources.values())
    data["relations"] = list(relations.values())
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/identity-and-media-decisions.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"{len(data['profiles'])} independent profiles; {len(relations)} sourced relations; rejected {len(REJECT_LINKS)} overbroad links"
    )


if __name__ == "__main__":
    main()
