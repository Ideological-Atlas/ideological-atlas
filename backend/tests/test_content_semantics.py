"""Semantic guardrails for the catalog's broad ideological axes."""

import json
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "content" / "fixtures"


def load(name: str) -> list[dict[str, Any]]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class BroadAxisSemanticsTest(unittest.TestCase):
    """Catch profile orientations that contradict the ideology's own description."""

    @classmethod
    def setUpClass(cls) -> None:
        ideology_names = {
            entry["pk"]: entry["fields"]["name_es"] for entry in load("05_ideologies.json")
        }
        cls.definitions = {
            (ideology_names[fields["ideology"]], fields["axis"]): fields
            for entry in load("06_axis_definitions.json")
            for fields in [entry["fields"]]
        }

    def value(self, ideology: str, axis: int) -> int:
        definition = self.definitions[(ideology, axis)]
        self.assertFalse(definition["is_indifferent"], f"{ideology} axis {axis} is indifferent")
        return definition["value"]

    def test_profiles_keep_their_broad_political_orientation(self) -> None:
        expected_ranges = {
            "Riverismo-Ciudadanos (ES)": {
                35: (25, 75),  # Conservador moderado
                37: (-80, -15),  # Mercado predominante
                44: (25, 100),  # Unidad territorial
                72: (-100, 0),  # Monarquía constitucional
                75: (-100, 0),  # Centralismo moderado
                77: (0, 100),  # Secesión como delito
                88: (25, 100),  # Apertura comercial
            },
            "Oteguismo (ES)": {
                35: (-100, -25),  # Izquierda abertzale
                38: (-100, -25),  # Progresismo social
                45: (25, 100),  # Economía dirigida
                86: (25, 100),  # Planificación/intervención
            },
            "Sionismo laborista": {
                35: (-75, 0),  # Socialismo sionista
            },
        }

        for ideology, axes in expected_ranges.items():
            for axis, (minimum, maximum) in axes.items():
                with self.subTest(ideology=ideology, axis=axis):
                    self.assertTrue(
                        minimum <= self.value(ideology, axis) <= maximum,
                        f"{ideology} axis {axis} is outside [{minimum}, {maximum}]",
                    )

    def test_centrism_does_not_inherit_extreme_positions(self) -> None:
        broad_axes = (
            35,
            37,
            38,
            45,
            55,
            63,
            72,
            75,
            81,
            86,
            87,
            88,
            96,
            101,
            102,
            130,
            136,
            170,
            183,
            193,
        )
        for axis in broad_axes:
            with self.subTest(axis=axis):
                self.assertLessEqual(abs(self.value("Centrismo", axis)), 35)

        for (ideology, axis), _definition in self.definitions.items():
            if ideology == "Centrismo" and axis != 34:
                with self.subTest(ideology=ideology, axis=axis):
                    self.assertLessEqual(abs(self.value(ideology, axis)), 35)

    def test_explicit_descriptions_do_not_cross_political_poles(self) -> None:
        expected_ranges = {
            # Both descriptions explicitly reject a single left/right identity.
            ("Antifascismo", 35): (-10, 10),
            ("Populismo", 35): (-10, 10),
            ("Partido-movimiento", 35): (-10, 10),
            # Neither umbrella position defines the form of the head of state.
            ("Populismo", 72): (-10, 10),
            # Zionism established a Jewish national state as a republic; neither
            # the general nor confessional current implies a monarchy.
            ("Sionismo", 72): (25, 75),
            ("Sionismo religioso", 72): (25, 75),
            ("Neoconservadurismo", 72): (25, 75),
            ("Fusionismo", 72): (25, 75),
            ("Paleoconservadurismo", 72): (0, 50),
            # The descriptions are explicit about the relationship between faith
            # and the state, so the values cannot point to strict secularism.
            ("Kemalismo", 81): (50, 100),
            ("Tradicionalismo católico", 81): (-100, -1),
            ("Evangelismo político", 81): (-100, 0),
        }
        for (ideology, axis), (minimum, maximum) in expected_ranges.items():
            with self.subTest(ideology=ideology, axis=axis):
                self.assertTrue(
                    minimum <= self.value(ideology, axis) <= maximum,
                    f"{ideology} axis {axis} is outside [{minimum}, {maximum}]",
                )

        unrelated_to_state_form = (
            "Partido-movimiento",
            "Atlantismo Pro-OTAN",
            "Nacionalismo",
            "Soberanismo",
            "Paneslavismo",
            "Pangermanismo",
            "Panasianismo",
            "Panhispanismo",
            "Iberoamericanismo",
            "Panturquismo",
            "Bioconservadurismo",
            "Pinochetismo",
            "Fujimorismo",
            "Salazarismo",
        )
        for ideology in unrelated_to_state_form:
            with self.subTest(ideology=ideology, axis=72):
                self.assertEqual(self.value(ideology, 72), 0)


if __name__ == "__main__":
    unittest.main()
