import json
import tempfile
import unittest
from pathlib import Path

from tests.support import BaseTestCase

COMPLEXITY_UUID = "11111111-1111-1111-1111-111111111111"
SECTION_UUID = "22222222-2222-2222-2222-222222222222"
AXIS_UUID = "33333333-3333-3333-3333-333333333333"
AXIS_TWO_UUID = "44444444-4444-4444-4444-444444444444"
CONDITIONER_UUID = "55555555-5555-5555-5555-555555555555"
IDEOLOGY_UUID = "66666666-6666-6666-6666-666666666666"
TAG_UUID = "77777777-7777-7777-7777-777777777777"
RELIGION_UUID = "88888888-8888-8888-8888-888888888888"
COUNTRY_UUID = "99999999-9999-9999-9999-999999999999"
REGION_UUID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"

CREATED = "2026-01-01T00:00:00.000Z"
MODIFIED = "2026-01-02T00:00:00.000Z"


def fixture(model: str, pk: int, **fields: object) -> dict:
    return {"model": model, "pk": pk, "fields": fields}


def build_fixtures() -> dict[str, list[dict]]:
    return {
        "01_complexities.json": [
            fixture(
                "ideology.ideologyabstractioncomplexity",
                1,
                uuid=COMPLEXITY_UUID,
                name="Concreto",
                name_es="Concreto",
                name_en="Concrete",
                description="Nivel",
                description_es="Nivel",
                description_en="Level",
                complexity="1",
                visible="True",
                created=CREATED,
                modified=MODIFIED,
            )
        ],
        "02_sections.json": [
            fixture(
                "ideology.ideologysection",
                1,
                uuid=SECTION_UUID,
                name_es="Economía",
                name_en="Economy",
                description_es=None,
                description_en=None,
                icon="",
                abstraction_complexity=1,
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "ideology.ideologysectionconditioner",
                1,
                uuid="b1b1b1b1-b1b1-b1b1-b1b1-b1b1b1b1b1b1",
                section=1,
                conditioner=1,
                name="Regla sección",
                name_es="Regla sección",
                description=None,
                condition_values=["a"],
                condition_values_es=["a"],
                condition_values_en=[],
                created=CREATED,
                modified=MODIFIED,
            ),
        ],
        "03_axes.json": [
            fixture(
                "ideology.ideologyaxis",
                1,
                uuid=AXIS_UUID,
                section=1,
                name_es="Libertad",
                name_en="Freedom",
                description_es="d",
                description_en="d",
                left_label_es="Control",
                left_label_en="Control",
                right_label_es="Libertad",
                right_label_en="Freedom",
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "ideology.ideologyaxis",
                2,
                uuid=AXIS_TWO_UUID,
                section=1,
                name_es="Igualdad",
                name_en="Equality",
                left_label_es="Mérito",
                left_label_en="Merit",
                right_label_es="Igualdad",
                right_label_en="Equality",
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "ideology.ideologyaxisconditioner",
                1,
                uuid="b2b2b2b2-b2b2-b2b2-b2b2-b2b2b2b2b2b2",
                axis=1,
                conditioner=1,
                name="Regla eje",
                name_es="Regla eje",
                condition_values=["true"],
                condition_values_es=["true"],
                condition_values_en=[],
                created=CREATED,
                modified=MODIFIED,
            ),
        ],
        "04_conditioners.json": [
            fixture(
                "ideology.ideologyconditioner",
                1,
                uuid=CONDITIONER_UUID,
                name_es="Religión",
                name_en="Religion",
                description_es=None,
                description_en=None,
                type="categorical",
                accepted_values="['catolica', 'laica']",
                accepted_values_es="['catolica', 'laica']",
                accepted_values_en="[]",
                source_axis="None",
                axis_min_value="None",
                axis_max_value="None",
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "ideology.ideologyconditionerconditioner",
                1,
                uuid="b3b3b3b3-b3b3-b3b3-b3b3-b3b3b3b3b3b3",
                conditioner=1,
                target_conditioner=1,
                name="Regla condicionador",
                name_es="Regla condicionador",
                condition_values=["true"],
                condition_values_es=["true"],
                condition_values_en=[],
                created=CREATED,
                modified=MODIFIED,
            ),
        ],
        "05_ideologies.json": [
            fixture(
                "ideology.ideology",
                1,
                uuid=IDEOLOGY_UUID,
                name="Liberalismo",
                name_es="Liberalismo",
                name_en="Liberalism",
                description_supporter_es="s",
                description_supporter_en="s",
                description_detractor_es="d",
                description_detractor_en="d",
                description_neutral_es="n",
                description_neutral_en="n",
                color="#123456",
                flag="",
                background="",
                created=CREATED,
                modified=MODIFIED,
            )
        ],
        "06_axis_definitions.json": [
            fixture(
                "ideology.ideologyaxisdefinition",
                1,
                uuid="c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1",
                ideology=1,
                axis=1,
                value="-40",
                margin_left="5",
                margin_right="5",
                is_indifferent="False",
                justification_es="Justificación en español suficientemente detallada para el eje.",
                justification_en="A sufficiently detailed English justification for the axis.",
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "ideology.ideologyaxisdefinition",
                2,
                uuid="c2c2c2c2-c2c2-c2c2-c2c2-c2c2c2c2c2c2",
                ideology=1,
                axis=2,
                value="None",
                margin_left="0",
                margin_right="0",
                is_indifferent="True",
                justification_es=(
                    "La ideología deja esta dimensión abierta por razones doctrinales."
                ),
                justification_en="The ideology leaves this dimension open for doctrinal reasons.",
                created=CREATED,
                modified=MODIFIED,
            ),
        ],
        "07_conditioner_definitions.json": [
            fixture(
                "ideology.ideologyconditionerdefinition",
                1,
                uuid="d1d1d1d1-d1d1-d1d1-d1d1-d1d1d1d1d1d1",
                ideology=1,
                conditioner=1,
                answer="Indiferente",
                justification_es="El contexto no define la aplicación de esta ideología.",
                justification_en="The context does not define how this ideology is applied.",
                created=CREATED,
                modified=MODIFIED,
            )
        ],
        "08_geography.json": [
            fixture(
                "core.country",
                1,
                uuid=COUNTRY_UUID,
                name="España",
                name_es="España",
                name_en="Spain",
                code2="ES",
                flag="",
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "core.region",
                1,
                uuid=REGION_UUID,
                country=1,
                name="Madrid",
                name_es="Madrid",
                name_en="Madrid",
                flag="",
                created=CREATED,
                modified=MODIFIED,
            ),
        ],
        "09_religions.json": [
            fixture(
                "ideology.religion",
                1,
                uuid=RELIGION_UUID,
                name="Cristianismo",
                name_es="Cristianismo",
                name_en="Christianity",
                description=None,
                created=CREATED,
                modified=MODIFIED,
            )
        ],
        "10_tags.json": [
            fixture(
                "ideology.tag",
                1,
                uuid=TAG_UUID,
                name="Nacionalista",
                name_es="Nacionalista",
                name_en="Nationalist",
                description=None,
                created=CREATED,
                modified=MODIFIED,
            )
        ],
        "11_associations.json": [
            fixture(
                "ideology.ideologytag",
                1,
                uuid="e1e1e1e1-e1e1-e1e1-e1e1-e1e1e1e1e1e1",
                ideology=1,
                tag=1,
                created=CREATED,
                modified=MODIFIED,
            ),
            fixture(
                "ideology.ideologyassociation",
                1,
                uuid="e2e2e2e2-e2e2-e2e2-e2e2-e2e2e2e2e2e2",
                ideology=1,
                country=1,
                region=1,
                religion=1,
                created=CREATED,
                modified=MODIFIED,
            ),
        ],
    }


class ImportContentTestCase(BaseTestCase):
    def test_connected_import_is_idempotent_and_preserves_disabled_rules(self) -> None:
        from app.cli.import_content import main
        from app.services.content_cache import get_content
        from tests.test_connected_discovery import profile

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self._write_fixtures(directory)
            data = {
                "entities": [
                    {
                        "uuid": "entity",
                        "entity_type": "pensamiento",
                        "name_es": "Pensamiento",
                        "name_en": "Thought",
                        "description_es": "Descripción",
                        "description_en": "Description",
                        "status": "published",
                    }
                ],
                "profiles": [profile("entity", "profile", {AXIS_UUID.replace("-", ""): 30})],
                "sources": [
                    {
                        "uuid": "source",
                        "title": "Evidence",
                        "url": "https://example.org/source",
                        "publisher": "Test",
                        "accessed": "2026-09-14",
                    }
                ],
                "relations": [],
            }
            (directory / "13_connected_catalogue.json").write_text(json.dumps(data))
            # An archive is not another source for the ordinary importer.
            (directory / "archive").mkdir()
            (directory / "archive/13_connected_catalogue.json").write_text("invalid legacy data")
            axes = json.loads((directory / "03_axes.json").read_text())
            for row in axes:
                if row["model"] == "ideology.ideologyaxisconditioner":
                    row["fields"]["active"] = False
            (directory / "03_axes.json").write_text(json.dumps(axes))
            args = ["--fixtures", str(directory), "--skip-media"]
            self.assertEqual(main(args), 0)
            self.assertEqual(main(args), 0)
            content = get_content(force_reload=True)
            self.assertEqual(set(content.entities), {"entity"})
            from app.services.profile_index import profile_index

            self.assertEqual(set(profile_index(content)), {"profile"})
            self.assertEqual(set(content.sources), {"source"})
            self.assertFalse(content.axis_rules)

    def _write_fixtures(self, directory: Path) -> None:
        for name, payload in build_fixtures().items():
            (directory / name).write_text(json.dumps(payload), encoding="utf-8")

    def test_justifications_missing_from_the_fixture_are_deleted(self) -> None:
        from app.cli.import_content import main
        from app.db.client import table

        def sections(*names: str) -> str:
            row = {"es": "Texto", "en": "Text", "source_ids": [], "status": "ok"}
            rows = [{"section_uuid": name, "axes": {"axis": row}} for name in names]
            profile = {"profile_uuid": "profile", "entity_uuid": "entity", "sections": rows}
            return json.dumps({"sources": [], "profiles": [profile]})

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self._write_fixtures(directory)
            path = directory / "14_position_justifications.json"
            for names in (("first", "second"), ("second",)):
                path.write_text(sections(*names), encoding="utf-8")
                main(["--fixtures", str(directory), "--skip-media"])
                stored = table().query_all(pk="JUSTIFICATION#profile")
                self.assertEqual([row["sk"] for row in stored], [f"SECTION#{n}" for n in names])

    def test_import_content_populates_dynamodb(self) -> None:
        from app.cli.import_content import main
        from app.db.client import table
        from app.services.content_cache import get_content

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self._write_fixtures(directory)

            exit_code = main(
                [
                    "import-content",
                    "--fixtures",
                    str(directory),
                    "--media",
                    str(directory),
                    "--skip-media",
                ]
            )

        self.assertEqual(exit_code, 0)

        content = get_content(force_reload=True)
        complexity_uuid = COMPLEXITY_UUID.replace("-", "")
        section_uuid = SECTION_UUID.replace("-", "")
        ideology_uuid = IDEOLOGY_UUID.replace("-", "")

        self.assertIn(complexity_uuid, content.complexities)
        self.assertIn(section_uuid, content.sections)
        self.assertEqual(content.sections[section_uuid]["complexity_uuid"], complexity_uuid)
        self.assertEqual(len(content.axes), 2)
        self.assertEqual(len(content.conditioners), 1)
        self.assertEqual(len(content.rules), 3)

        conditioner = content.conditioners[CONDITIONER_UUID.replace("-", "")]
        self.assertEqual(conditioner["accepted_values_es"], ["catolica", "laica"])
        self.assertEqual(conditioner["complexity_uuids"], [complexity_uuid])
        self.assertEqual(len(content.conditioners_of(complexity_uuid)), 1)

        ideology = content.ideologies[ideology_uuid]
        self.assertEqual(ideology["name_en"], "Liberalism")
        self.assertEqual(ideology["axis_definition_count"], 2)
        self.assertEqual(ideology["tag_uuids"], [TAG_UUID.replace("-", "")])
        self.assertEqual(ideology["country_ids"], [1])
        self.assertEqual(ideology["region_ids"], [1])
        self.assertEqual(ideology["religion_uuids"], [RELIGION_UUID.replace("-", "")])
        self.assertEqual(len(content.ideology_index()), 0)

        definitions = table().query_all(pk=f"IDEOLOGY#{ideology_uuid}", sk_prefix="AXISDEF#")
        self.assertEqual(len(definitions), 2)
        indifferent = [item for item in definitions if item["is_indifferent"]]
        self.assertEqual(len(indifferent), 1)
        self.assertIsNone(indifferent[0]["value"])
        self.assertEqual(
            indifferent[0]["justification_es"],
            "La ideología deja esta dimensión abierta por razones doctrinales.",
        )

        conditioner_definitions = table().query_all(
            pk=f"IDEOLOGY#{ideology_uuid}", sk_prefix="CONDDEF#"
        )
        self.assertEqual(
            conditioner_definitions[0]["justification_en"],
            "The context does not define how this ideology is applied.",
        )

        version = table().get(pk="CONTENT", sk="VERSION")
        self.assertTrue(version and version.get("version"))

    def test_import_is_idempotent(self) -> None:
        from app.cli.import_content import main
        from app.services.content_cache import get_content

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self._write_fixtures(directory)
            arguments = [
                "import-content",
                "--fixtures",
                str(directory),
                "--media",
                str(directory),
                "--skip-media",
            ]

            self.assertEqual(main(arguments), 0)
            self.assertEqual(main(arguments), 0)

        content = get_content(force_reload=True)
        self.assertEqual(len(content.ideologies), 1)
        self.assertEqual(len(content.axes), 2)
        self.assertEqual(len(content.rules), 3)

    def test_what_the_fixtures_drop_is_switched_off_but_not_what_the_panel_added(self) -> None:
        from app.cli.import_content import main
        from app.repositories import content as content_repo
        from app.services.content_cache import get_content

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self._write_fixtures(directory)
            arguments = ["--fixtures", tmp, "--media", tmp, "--skip-media"]
            self.assertEqual(main(arguments), 0)
            added = content_repo.put_rule(
                "axis",
                AXIS_UUID.replace("-", ""),
                CONDITIONER_UUID.replace("-", ""),
                {"name": "Del panel", "condition_values": ["true"]},
            )

            path = directory / "03_axes.json"
            rows = json.loads(path.read_text())
            dropped = {
                row["fields"]["uuid"].replace("-", "")
                for row in rows
                if row["model"] == "ideology.ideologyaxisconditioner"
            }
            self.assertTrue(dropped)
            kept = [row for row in rows if row["model"] != "ideology.ideologyaxisconditioner"]
            path.write_text(json.dumps(kept))
            self.assertEqual(main(arguments), 0)

        active = {rule["uuid"]: rule.get("active", True) for rule in get_content(True).rules}
        self.assertTrue(active[added["uuid"]])
        self.assertEqual({active[uuid] for uuid in dropped}, {False})

    def test_module_entrypoint_dispatches_import_content(self) -> None:
        from app.cli.__main__ import main as cli_main
        from app.services.content_cache import get_content

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self._write_fixtures(directory)

            exit_code = cli_main(
                [
                    "import-content",
                    "--fixtures",
                    str(directory),
                    "--media",
                    str(directory),
                    "--skip-media",
                ]
            )

        self.assertEqual(exit_code, 0)
        content = get_content(force_reload=True)
        self.assertEqual(len(content.ideologies), 1)
        self.assertEqual(len(content.axes), 2)


if __name__ == "__main__":
    unittest.main()
