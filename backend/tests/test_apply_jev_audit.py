import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "scripts" / "apply_jev_audit.py"
spec = importlib.util.spec_from_file_location("apply_jev_audit", SCRIPT)
apply_audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = apply_audit
spec.loader.exec_module(apply_audit)


def position(axis_uuid: str, value: int = 0) -> dict:
    return {
        "axis_uuid": axis_uuid,
        "status": "numeric",
        "value": value,
        "margin_left": 5,
        "margin_right": 5,
        "justification_es": "Texto",
        "justification_en": "Text",
        "source_ids": ["source"],
    }


class TrimTests(unittest.TestCase):
    def test_trim_drops_inactive_axes_until_the_profile_limit(self):
        active = {f"active-{index}" for index in range(279)}
        profile = {
            "positions": [position(axis) for axis in sorted(active)]
            + [position("old-1"), position("old-2"), position("old-3")]
        }
        removed = apply_audit.trim_positions(profile, active)
        self.assertEqual(len(profile["positions"]), 280)
        self.assertEqual(len(removed), 2)
        self.assertTrue(all(item["axis_uuid"] not in active for item in removed))

    def test_trim_leaves_a_profile_below_the_limit_untouched(self):
        active = {f"active-{index}" for index in range(279)}
        profile = {"positions": [position(axis) for axis in sorted(active)]}
        removed = apply_audit.trim_positions(profile, active)
        self.assertEqual(removed, [])
        self.assertEqual(len(profile["positions"]), 279)


class NoteTests(unittest.TestCase):
    axis = {
        "name_es": "Mercado libre vs Planificación",
        "name_en": "Free market vs Planning",
        "left_es": "Mercado libre",
        "left_en": "Free market",
        "right_es": "Planificación",
        "right_en": "Planning",
    }

    def test_notes_name_the_correct_pole_and_contain_no_digits(self):
        spanish = apply_audit.note_es("Entidad", self.axis, -50, 0.9)
        english = apply_audit.note_en("Entity", self.axis, -50, 0.9)
        self.assertIn("Mercado libre", spanish)
        self.assertIn("Free market", english)
        self.assertIsNone(next((char for char in spanish if char.isdigit()), None))
        self.assertIsNone(next((char for char in english if char.isdigit()), None))


class PolicyTests(unittest.TestCase):
    def test_fill_and_update_require_the_configured_thresholds(self):
        fill_row = {
            "proposal": True,
            "catalogue": {"value": None},
            "jev": {"evidence": 0.0},
        }
        self.assertTrue(apply_audit.should_fill(fill_row, 0.0))
        self.assertFalse(apply_audit.should_fill(fill_row, 0.5))
        update_row = {
            "proposal": False,
            "catalogue": {"value": -100},
            "verdict": "direction_conflict",
            "jev": {"evidence": 0.9},
        }
        verdicts = {"direction_conflict", "magnitude_conflict"}
        self.assertTrue(apply_audit.should_update(update_row, 0.6, verdicts))
        self.assertFalse(apply_audit.should_update(update_row, 0.95, verdicts))
        update_row["verdict"] = "agree"
        self.assertFalse(apply_audit.should_update(update_row, 0.6, verdicts))

    def test_ensure_source_is_idempotent(self):
        payload = {"sources": []}
        source = apply_audit.source_payload(
            type(
                "Args",
                (),
                {
                    "source_uuid": "jev-audit",
                    "source_title": "Title",
                    "source_url": "https://example.com",
                    "source_publisher": "Publisher",
                    "source_accessed": "2026-09-17",
                    "source_locator": "Locator",
                },
            )()
        )
        apply_audit.ensure_source(payload, source)
        apply_audit.ensure_source(payload, source)
        self.assertEqual(len(payload["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
