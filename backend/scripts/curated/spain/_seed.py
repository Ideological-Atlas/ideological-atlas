"""Compact seed rows for the Spanish democratic-period expansion.

Every row is ``(name_es, name_en, start, end, palette, motif, wiki_es, wiki_en)``.
``wiki_es``/``wiki_en`` may be omitted; the resolver then searches Wikipedia for
the entity name and keeps the first article that carries a Wikidata item.
"""

from __future__ import annotations

from typing import Any

PALETTE = {
    "centro": "#4f6d8a",
    "socialista": "#c0342b",
    "popular": "#1f4e9c",
    "izquierda": "#8e2f8e",
    "nacionalista": "#1f7a5c",
    "verde": "#2f7d32",
    "liberal": "#d08b1e",
    "ultra": "#3b3b3b",
    "sindical": "#b34700",
    "patronal": "#5b6b7a",
    "civica": "#6a5acd",
    "revolucionaria": "#a11212",
    "armada": "#222222",
}


def rows(items: list[tuple]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items:
        name_es, name_en, start, end, palette, motif = item[:6]
        wiki_es = item[6] if len(item) > 6 else None
        wiki_en = item[7] if len(item) > 7 else None
        out.append(
            {
                "name_es": name_es,
                "name_en": name_en,
                "start": start,
                "end": end,
                "color": PALETTE[palette],
                "motif": motif,
                "wiki_es": wiki_es or name_es,
                "wiki_en": wiki_en or name_en,
            }
        )
    return out
