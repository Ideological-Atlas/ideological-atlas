"""Add period cartouches to historical regimes that shared the same core symbol."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"

LABELS = {
    "Unión Soviética bajo Lenin (1917-1924)": "1917-1924",
    "Unión Soviética bajo Stalin": "1928-1953",
    "Unión Soviética bajo Jrushchov (1953-1964)": "1953-1964",
    "Unión Soviética bajo Brézhnev (1964-1982)": "1964-1982",
    "Unión Soviética bajo Gorbachov (1985-1991)": "1985-1991",
    "Venezuela durante la presidencia de Chávez": "1999-2013",
    "Venezuela bajo Maduro (desde 2013)": "desde 2013",
    "Argentina bajo la Junta Militar (1976-1983)": "1976-1983",
    "Argentina kirchnerista (2003-2015)": "2003-2015",
    "Restauración borbónica en España (1874-1931)": "1874-1931",
    "Dictadura de Primo de Rivera (1923-1930)": "1923-1930",
    "España durante el gobierno de Felipe González": "1982-1996",
    "España durante el gobierno de José María Aznar": "1996-2004",
    "España durante el gobierno de José Luis Rodríguez Zapatero": "2004-2011",
    "España durante el gobierno de Mariano Rajoy": "2011-2018",
    "España durante el gobierno de Pedro Sánchez": "desde 2018",
}


def main() -> None:
    catalogue = json.loads((FIXTURES / "13_connected_catalogue.json").read_text(encoding="utf-8"))
    entities = {entity["name_es"]: entity for entity in catalogue["entities"]}
    for name, label in LABELS.items():
        entity = entities[name]
        path = FIXTURES / "connected-media" / Path(entity["media"]["path"]).name
        source = path.read_text(encoding="utf-8")
        source = re.sub(r'<g id="atlas-stage">.*?</g>', "", source, flags=re.S)
        cartouche = (
            '<g id="atlas-stage">'
            '<rect x="402" y="279" width="164" height="24" rx="12" '
            'fill="#101827" opacity=".58"/>'
            '<text x="484" y="295" text-anchor="middle" '
            'font-family="Arial,Helvetica,sans-serif" font-size="12" font-weight="700" '
            f'fill="#fff8e8">{label}</text></g>'
        )
        source = source.replace('<path d="M236 306h128"', cartouche + '<path d="M236 306h128"')
        path.write_text(source, encoding="utf-8")
    print(f"Applied {len(LABELS)} historical period cartouches")


if __name__ == "__main__":
    main()
