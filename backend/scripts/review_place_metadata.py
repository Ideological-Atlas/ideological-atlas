"""Use explicit, non-exclusive political contexts and stable place codes."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "content/fixtures/13_connected_catalogue.json"
data = json.loads(path.read_text())
places = {
    "Dictadura franquista": "ES",
    "Francisco Franco": "ES",
    "Unión Soviética bajo Stalin": "SU",
    "Joseph Stalin": "SU",
    "Alemania nazi": "DE",
    "Adolf Hitler": "DE",
    "Estado Novo (Portugal)": "PT",
    "António de Oliveira Salazar": "PT",
    "Dictadura militar de Chile": "CL",
    "Augusto Pinochet": "CL",
    "Gobierno de Alberto Fujimori": "PE",
    "Alberto Fujimori": "PE",
    "Rusia durante las presidencias de Putin": "RU",
    "Vladimir Putin": "RU",
    "Turquía durante la presidencia de Erdoğan": "TR",
    "Recep Tayyip Erdoğan": "TR",
    "Venezuela durante la presidencia de Chávez": "VE",
    "Hugo Chávez": "VE",
    "Chavismo": "VE",
    "Peronismo": "AR",
    "Kirchnerismo": "AR",
    "Néstor Kirchner": "AR",
    "Cristina Fernández de Kirchner": "AR",
    "Sudáfrica democrática": "ZA",
    "Nelson Mandela": "ZA",
    "Congreso Nacional Africano": "ZA",
    "Movimiento antiapartheid sudafricano": "ZA",
    "Margaret Thatcher": "GB",
    "Hermanos Musulmanes": "EG",
    "Sandinismo": "NI",
    "Zapatismo": "MX",
    "Integralismo brasileño": "BR",
    "Rexismo": "BE",
    "Carlismo": "ES",
}
ledger = []
for entity in data["entities"]:
    previous = entity.get("places", [])
    current = sorted(
        {{"España": "ES", "Reino Unido": "GB"}.get(value, value) for value in previous}
    )
    if entity["name_es"] in places:
        current = sorted(set(current) | {places[entity["name_es"]]})
    if current != previous:
        ledger.append(
            {
                "entity_uuid": entity["uuid"],
                "from": previous,
                "to": current,
                "reason": "Political context of this named identity, not birthplace or inferred profile applicability.",
            }
        )
    entity["places"] = current
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
(ROOT / "content/editorial/place-review.json").write_text(
    json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
)
