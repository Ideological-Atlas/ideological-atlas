"""Spanish democratic-period entities added to the connected catalogue.

Identity data only. The bilingual descriptions and the documented positions are
materialised by ``build_spain_copy.py`` and ``generate_documented_positions.py``
so that no runtime call to Wikipedia is needed and every row keeps its sources.
"""

from __future__ import annotations

from . import figures, movements, organizations, regimes
from ._seed import rows


def _entries(kind: str, items: list[tuple]) -> list[dict]:
    return [dict(row, kind=kind) for row in rows(items)]


ORGANIZATIONS = _entries("organizacion", organizations.ROWS)
FIGURES = _entries("figura", figures.ROWS)
MOVEMENTS = _entries("movimiento", movements.ROWS)
REGIMES = _entries("regimen", regimes.ROWS)

ALL = ORGANIZATIONS + FIGURES + MOVEMENTS + REGIMES

__all__ = ["ALL", "FIGURES", "MOVEMENTS", "ORGANIZATIONS", "REGIMES"]
