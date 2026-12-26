"""Apply editorial party and ideological colours to political figures."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
LEDGER = ROOT / "content/editorial/figure-color-decisions.json"

NEUTRAL = "#64748b"
COLORS = {
    "Adolfo Suárez": ("#1d4ed8", "Centro reformista y UCD."),
    "Felipe González": ("#dc2626", "PSOE."),
    "Alfonso Guerra": ("#dc2626", "PSOE."),
    "Julio Anguita": ("#b91c1c", "Izquierda Unida y tradición comunista."),
    "José María Aznar": ("#1e40af", "Partido Popular."),
    "José Luis Rodríguez Zapatero": ("#dc2626", "PSOE."),
    "Mariano Rajoy": ("#1e40af", "Partido Popular."),
    "Alfredo Pérez Rubalcaba": ("#dc2626", "PSOE."),
    "Soraya Sáenz de Santamaría": ("#1e40af", "Partido Popular."),
    "Pedro Sánchez": ("#dc2626", "PSOE."),
    "Pablo Iglesias Turrión": ("#8e2f8e", "Podemos e izquierda transformadora."),
    "Íñigo Errejón": ("#7c3aed", "Izquierda transformadora y Más Madrid."),
    "Yolanda Díaz": ("#8e2f8e", "Izquierda transformadora y Sumar."),
    "Isabel Díaz Ayuso": ("#1e40af", "Partido Popular."),
    "Santiago Abascal": ("#15803d", "Vox."),
    "Francisco Franco": ("#374151", "Autoritarismo nacionalcatólico."),
    "Joseph Stalin": ("#991b1b", "Comunismo soviético."),
    "Alberto Núñez Feijóo": ("#1e40af", "Partido Popular."),
    "Albert Rivera": ("#ea580c", "Ciudadanos."),
    "Jordi Pujol": ("#1e3a8a", "Catalanismo de centro y Convergència."),
    "Xabier Arzalluz": ("#047857", "Nacionalismo vasco y PNV."),
    "Carles Puigdemont": ("#0ea5e9", "Independentismo catalán y Junts."),
    "Oriol Junqueras": ("#ca8a04", "Republicanismo catalán y ERC."),
    "Arnaldo Otegi": ("#047857", "Izquierda abertzale."),
    "Juan José Ibarretxe": ("#047857", "Nacionalismo vasco y PNV."),
    "Manuel Azaña": ("#7c3aed", "Republicanismo y Segunda República."),
    "Alejandro Lerroux": ("#e65100", "Republicanismo radical."),
    "Santiago Carrillo": ("#991b1b", "Comunismo español."),
    "Antonio García-Trevijano": ("#0369a1", "Republicanismo constitucional."),
    "Miguel Ángel Revilla": ("#0f766e", "Regionalismo cántabro."),
    "Esperanza Aguirre": ("#1e40af", "Partido Popular."),
    "Susana Díaz": ("#dc2626", "PSOE."),
    "Ada Colau": ("#8e2f8e", "Izquierda municipalista y Barcelona en Comú."),
    "Adolf Hitler": ("#212121", "Nacionalsocialismo."),
    "António de Oliveira Salazar": ("#37474f", "Autoritarismo corporativo."),
    "Augusto Pinochet": ("#455a64", "Dictadura militar y derecha autoritaria."),
    "Alberto Fujimori": ("#455a64", "Derecha autoritaria y fujimorismo."),
    "Vladimir Putin": ("#37474f", "Autoritarismo nacionalista ruso."),
    "Recep Tayyip Erdoğan": ("#00695c", "Islamismo conservador y nacionalismo turco."),
    "Néstor Kirchner": ("#b71c1c", "Kirchnerismo y peronismo de izquierda."),
    "Cristina Fernández de Kirchner": (
        "#b71c1c",
        "Kirchnerismo y peronismo de izquierda.",
    ),
    "Hugo Chávez": ("#b71c1c", "Chavismo y socialismo bolivariano."),
}


def main() -> None:
    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))
    figures = [
        entity
        for entity in catalogue["entities"]
        if entity["status"] != "retired" and entity["entity_type"] in {"figura", "opinion"}
    ]
    ledger = []
    for entity in figures:
        previous = entity["color"]
        new, reason = COLORS.get(
            entity["name_es"],
            (previous, "Color editorial existente alineado con afiliación e identidad pública."),
        )
        if previous == NEUTRAL and entity["name_es"] not in COLORS:
            raise SystemExit(f"Missing colour decision for {entity['name_es']}")
        entity["color"] = new
        ledger.append(
            {
                "entity_uuid": entity["uuid"],
                "name_es": entity["name_es"],
                "previous_color": previous,
                "color": new,
                "reason": reason,
                "status": "reviewed",
            }
        )
    catalogue_path.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Applied {len(ledger)} reviewed figure colours")


if __name__ == "__main__":
    main()
