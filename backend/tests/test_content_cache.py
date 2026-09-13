import unittest

from tests.support import (
    AXIS_TWO_UUID,
    AXIS_UUID,
    COMPLEXITY_UUID,
    CONDITIONER_UUID,
    IDEOLOGY_UUID,
    SECTION_UUID,
    BaseTestCase,
    seed_content,
)


class ContentCacheTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        seed_content()

    def test_loads_all_entities(self) -> None:
        from app.services.content_cache import get_content

        content = get_content()

        self.assertIn(COMPLEXITY_UUID, content.complexities)
        self.assertIn(SECTION_UUID, content.sections)
        self.assertIn(AXIS_UUID, content.axes)
        self.assertIn(CONDITIONER_UUID, content.conditioners)
        self.assertIn(IDEOLOGY_UUID, content.ideologies)

    def test_localized_resolution(self) -> None:
        from app.services.content_cache import get_content, localized

        content = get_content()
        axis = content.axes[AXIS_UUID]

        self.assertEqual(localized(axis, "name", "es"), "Libertad")
        self.assertEqual(localized(axis, "name", "en"), "Freedom")
        self.assertEqual(localized(axis, "name", "fr"), "Libertad")

    def test_sections_and_axes_by_parent(self) -> None:
        from app.services.content_cache import get_content

        content = get_content()

        self.assertEqual(
            [item["uuid"] for item in content.sections_of(COMPLEXITY_UUID)], [SECTION_UUID]
        )
        axis_uuids = {item["uuid"] for item in content.axes_of(SECTION_UUID)}
        self.assertEqual(axis_uuids, {AXIS_UUID, AXIS_TWO_UUID})

    def test_conditioner_complexity_inference_from_axis_rule(self) -> None:
        from app.services.content_cache import get_content

        content = get_content()
        conditioner = content.conditioners[CONDITIONER_UUID]

        self.assertEqual(conditioner["complexity_uuids"], [COMPLEXITY_UUID])
        self.assertEqual(content.conditioner_inferred_complexity(CONDITIONER_UUID), COMPLEXITY_UUID)

    def test_conditioners_of_complexity_includes_ruled_conditioner(self) -> None:
        from app.services.content_cache import get_content

        content = get_content()
        result = content.conditioners_of(COMPLEXITY_UUID)

        self.assertEqual([item["uuid"] for item in result], [CONDITIONER_UUID])

    def test_ideology_index_applies_visibility_and_threshold(self) -> None:
        from app.services.content_cache import get_content

        content = get_content()
        self.assertEqual([item["uuid"] for item in content.ideology_index()], [IDEOLOGY_UUID])

        content.ideologies[IDEOLOGY_UUID]["axis_definition_count"] = 3
        self.assertEqual(content.ideology_index(), [])

    def test_axis_definition_complexity(self) -> None:
        from app.services.content_cache import get_content

        content = get_content()
        section_uuid, complexity_uuid = content.axis_definition_complexity(AXIS_UUID)

        self.assertEqual(section_uuid, SECTION_UUID)
        self.assertEqual(complexity_uuid, COMPLEXITY_UUID)
        self.assertEqual(content.axis_definition_complexity("missing"), (None, None))


if __name__ == "__main__":
    unittest.main()
