import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import apply_completed_justification_checkpoints as apply_checkpoints


class CompletedJustificationCheckpointTests(unittest.TestCase):
    def test_applies_only_ok_rows_and_preserves_existing_sections(self):
        checkpoints = [
            {
                "status": "ok",
                "missing": [],
                "profile_uuid": "profile-1",
                "entity_uuid": "entity-1",
                "section_uuid": "stale-section",
                "justifications": [
                    {
                        "axis_uuid": "a" * 32,
                        "es": "Explicación española.",
                        "en": "English explanation.",
                        "evidence_status": "direct",
                        "evidence_quote_es": "Cita documentada.",
                        "sources": [
                            {
                                "title": "Fuente primaria",
                                "url": "https://example.org/source",
                                "publisher": "Example",
                            }
                        ],
                    }
                ],
            },
            {"status": "partial", "profile_uuid": "profile-1", "justifications": []},
        ]
        target = {"profile-1": "entity-1"}
        axes = {"a" * 32: "real-section"}

        updates, sources, complete_count = apply_checkpoints.collect_updates(
            checkpoints, target, axes, "2026-09-30"
        )
        merged = apply_checkpoints.merge_fixture(
            {
                "sources": [],
                "profiles": [
                    {
                        "profile_uuid": "profile-1",
                        "entity_uuid": "entity-1",
                        "sections": [
                            {"section_uuid": "oldsection", "axes": {"old-axis": {"status": "ok"}}}
                        ],
                    }
                ],
            },
            target,
            updates,
            sources,
        )

        profile = merged["profiles"][0]
        sections = {row["section_uuid"]: row["axes"] for row in profile["sections"]}
        self.assertEqual(complete_count, 1)
        self.assertEqual(sections["oldsection"]["old-axis"]["status"], "ok")
        self.assertEqual(sections["real-section"]["a" * 32]["status"], "ok")
        self.assertEqual(len(merged["sources"]), 1)

    def test_rejects_completed_row_with_unverifiable_evidence_shape(self):
        checkpoint = {
            "status": "ok",
            "missing": [],
            "profile_uuid": "profile-1",
            "entity_uuid": "entity-1",
            "section_uuid": "section-1",
            "justifications": [
                {
                    "axis_uuid": "a" * 32,
                    "es": "Explicación española.",
                    "en": "English explanation.",
                    "evidence_status": "direct",
                    "evidence_quote_es": "",
                    "sources": [{"title": "Fuente", "url": "https://example.org/source"}],
                }
            ],
        }

        with self.assertRaisesRegex(ValueError, "inconsistent evidence quote"):
            apply_checkpoints.collect_updates(
                [checkpoint], {"profile-1": "entity-1"}, {"a" * 32: "section-1"}, "2026-09-30"
            )

    def test_applies_clean_rows_from_partial_chunk_and_skips_problem_axes(self):
        checkpoint = {
            "status": "partial",
            "profile_uuid": "profile-1",
            "entity_uuid": "entity-1",
            "missing": ["c" * 32],
            "problems": ["b" * 32 + ": aviso: no nombra el polo al inicio"],
            "justifications": [
                {
                    "axis_uuid": "a" * 32,
                    "es": "Explicación española.",
                    "en": "English explanation.",
                    "evidence_status": "direct",
                    "evidence_quote_es": "Cita documentada.",
                    "sources": [{"title": "Fuente", "url": "https://example.org/a"}],
                },
                {
                    "axis_uuid": "b" * 32,
                    "es": "Texto marcado por la auditoría.",
                    "en": "Text flagged by the audit.",
                    "evidence_status": "direct",
                    "evidence_quote_es": "Cita documentada.",
                    "sources": [{"title": "Fuente", "url": "https://example.org/b"}],
                },
            ],
        }

        updates, sources, complete_count = apply_checkpoints.collect_updates(
            [checkpoint],
            {"profile-1": "entity-1"},
            {"a" * 32: "section-1", "b" * 32: "section-1", "c" * 32: "section-1"},
            "2026-09-30",
        )

        self.assertEqual(complete_count, 0)
        self.assertEqual(list(updates["profile-1"]["section-1"]), ["a" * 32])
        self.assertEqual(len(sources), 1)


if __name__ == "__main__":
    unittest.main()
