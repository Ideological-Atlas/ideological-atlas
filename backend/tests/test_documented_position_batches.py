"""Position requests pack axes across blocks without losing axis identity."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))

import generate_documented_positions as positions  # noqa: E402


class DocumentedPositionBatchTests(unittest.TestCase):
    def test_missing_axes_are_packed_once_with_stable_checkpoint_keys(self) -> None:
        axes = [
            {"uuid": f"axis-{index}", "section_uuid": f"section-{index % 3}"} for index in range(7)
        ]
        tasks = positions.build_axis_tasks(
            {"uuid": "entity-1"},
            "profile-1",
            axes,
            {"https://example.org": {"title": "Source"}},
            "documentary context",
            axes_per_call=3,
        )

        self.assertEqual([len(task["axes"]) for task in tasks], [3, 3, 1])
        flattened = [axis["uuid"] for task in tasks for axis in task["axes"]]
        self.assertEqual(len(flattened), len(set(flattened)))
        self.assertEqual(set(flattened), {axis["uuid"] for axis in axes})
        self.assertTrue(all(task["section_uuid"] == "all-public-axes" for task in tasks))
        self.assertEqual(
            [task["chunk"] for task in tasks],
            [
                task["chunk"]
                for task in positions.build_axis_tasks(
                    {"uuid": "entity-1"},
                    "profile-1",
                    axes,
                    {"https://example.org": {"title": "Source"}},
                    "documentary context",
                    axes_per_call=3,
                )
            ],
        )

    def test_empty_axis_gaps_create_no_requests(self) -> None:
        self.assertEqual(
            positions.build_axis_tasks({}, "profile", [], {}, "", axes_per_call=24), []
        )

    def test_single_axis_retry_excludes_existing_positions(self) -> None:
        axes = [{"uuid": f"axis-{index}"} for index in range(279)]
        existing = {axis["uuid"] for axis in axes[:247]}
        answered = {axis["uuid"]: {} for axis in axes[247:271]}

        remaining = positions.axes_not_answered(axes, answered, existing)

        self.assertEqual(
            [axis["uuid"] for axis in remaining], [f"axis-{index}" for index in range(271, 279)]
        )

    def test_openrouter_position_batch_has_room_for_all_bilingual_rows(self) -> None:
        body = positions.model_body("system", "prompt", "openrouter")
        self.assertEqual(body["max_tokens"], 24000)
        self.assertTrue(body["json_mode"])

    def test_checkpoint_requires_the_exact_axis_set(self) -> None:
        expected = [{"uuid": "axis-a"}, {"uuid": "axis-b"}]
        same_size_but_stale = {"axes": {"axis-a": {}, "axis-old": {}}}
        exact = {"axes": {"axis-a": {}, "axis-b": {}}}

        self.assertFalse(positions.checkpoint_matches_axes(same_size_but_stale, expected))
        self.assertTrue(positions.checkpoint_matches_axes(exact, expected))
        self.assertFalse(
            positions.checkpoint_matches_axes(
                {"axes": {"axis-a": {}, "axis-b": {}}, "problems": ["invalid"]},
                expected,
            )
        )


if __name__ == "__main__":
    unittest.main()
