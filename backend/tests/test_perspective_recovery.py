import importlib.util
import unittest
from copy import deepcopy
from pathlib import Path

from app.schemas.connected import Entity

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/restore_entity_perspectives.py"
spec = importlib.util.spec_from_file_location("restore_entity_perspectives", SCRIPT)
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)


class PerspectiveRecoveryTests(unittest.TestCase):
    def test_recovery_keeps_editorial_changes_and_never_copies_to_split_identities(self):
        entities = [{"uuid": uuid, "status": "published"} for uuid in ("kept", "split", "new")]
        entities[0]["description_neutral_es"] = "Reviewed text"
        catalogue = {"entities": entities, "profiles": [{"positions": [42]}]}
        legacy = [
            {
                "model": "ideology.ideology",
                "fields": {
                    "uuid": uuid,
                    "description_neutral_es": "Original neutral",
                    "description_supporter_es": "Original supporter",
                    "description_detractor_en": "Original critic",
                },
            }
            for uuid in ("kept", "split")
        ]
        resolutions = [
            {"legacy_uuid": "kept", "action": "keep", "destinations": ["kept"]},
            {"legacy_uuid": "split", "action": "split", "destinations": ["split", "new"]},
        ]
        self.assertEqual(recovery.restore(catalogue, legacy, resolutions), 1)
        self.assertEqual(entities[0]["description_neutral_es"], "Reviewed text")
        self.assertEqual(entities[0]["description_supporter_es"], "Original supporter")
        self.assertEqual(entities[0]["perspectives_source_uuid"], "kept")
        self.assertNotIn("description_supporter_es", entities[1])
        self.assertNotIn("description_supporter_es", entities[2])
        self.assertEqual(catalogue["profiles"], [{"positions": [42]}])
        before = deepcopy(catalogue)
        self.assertEqual(recovery.restore(catalogue, legacy, resolutions), 0)
        self.assertEqual(before, catalogue)

    def test_entity_serialization_preserves_all_perspective_fields(self):
        entity = Entity(
            uuid="identity",
            entity_type="pensamiento",
            name_es="Entidad",
            name_en="Entity",
            description_es="ES",
            description_en="EN",
            description_supporter_es="A favor",
            description_detractor_en="Against",
            perspectives_source_uuid="original",
        )
        self.assertEqual(entity.model_dump()["description_supporter_es"], "A favor")
        self.assertEqual(entity.model_dump()["description_detractor_en"], "Against")
        self.assertEqual(entity.model_dump()["perspectives_source_uuid"], "original")
