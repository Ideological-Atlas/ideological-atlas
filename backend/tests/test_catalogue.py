"""Slugs, cards, facets, comparisons and quick test of the connected catalogue."""

import unittest

from app.services import catalogue
from app.services.content_cache import Content
from app.services.facet_names import PLACES, TOPICS, place_label, place_value, topic_label
from tests.support import BaseTestCase
from tests.test_connected_discovery import profile


def entity(uuid: str, name_es: str, name_en: str | None = None, **extras) -> dict:
    return {
        "uuid": uuid,
        "name_es": name_es,
        "name_en": name_en or name_es,
        "description_es": "Descripción",
        "description_en": "Description",
        "entity_type": "pensamiento",
        "status": "published",
        **extras,
    }


def content_with(entities: list[dict], **extras) -> Content:
    return Content(entities={item["uuid"]: item for item in entities}, **extras)


class SlugTestCase(unittest.TestCase):
    def test_slugs_are_unique_across_languages_and_resolve_back(self) -> None:
        content = content_with(
            [
                entity("a" * 32, "Socialismo utópico", "Utopian socialism"),
                entity("b" * 32, "Liberalismo", "Liberalism"),
                entity("c" * 32, "Liberalism", "Otro", entity_type="movimiento"),
                entity("d" * 32, "Liberalismo", "Más", entity_type="pensamiento"),
                entity("e" * 32, "Borrador", status="draft"),
            ]
        )
        slugs = catalogue.entity_slugs(content)

        self.assertEqual(slugs["a" * 32], {"es": "socialismo-utopico", "en": "utopian-socialism"})
        self.assertEqual(slugs["c" * 32]["es"], "liberalism-movimiento")
        self.assertEqual(slugs["d" * 32]["es"], "liberalismo-pensamiento")
        self.assertNotIn("e" * 32, slugs)
        for uuid, names in slugs.items():
            for slug in names.values():
                self.assertEqual(catalogue.entity_uuid_from_slug(content, slug), uuid)

    def test_former_slug_leads_to_the_entity_unless_somebody_else_uses_it(self) -> None:
        content = content_with(
            [
                entity("a" * 32, "Nuevo", former_slugs=["viejo", "ajeno"]),
                entity("b" * 32, "Ajeno"),
            ]
        )
        self.assertEqual(catalogue.entity_uuid_from_slug(content, "viejo"), "a" * 32)
        self.assertEqual(catalogue.entity_uuid_from_slug(content, "ajeno"), "b" * 32)


class FacetTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.content = content_with(
            [
                entity("a" * 32, "Uno", places=["ES"], topics=["trabajo", "partido"]),
                entity("b" * 32, "Dos", places=["España"], topics=["Trabajo", "partido político"]),
                entity("c" * 32, "Tres", places=["Atlántida"], topics=["algo nuevo"]),
            ]
        )

    def test_codes_and_names_are_one_facet(self) -> None:
        facets = catalogue.facets(self.content)
        self.assertEqual(facets["places"], ["Atlántida", "España"])
        self.assertEqual(facets["topics"], ["Algo nuevo", "Partido", "Trabajo"])

    def test_every_writing_of_a_filter_finds_the_same_entities(self) -> None:
        for value in ("ES", "España", "espana", "Spain"):
            key = catalogue.facet_key("places", value)
            found = [
                uuid[0]
                for uuid, item in self.content.entities.items()
                if key in catalogue.facet_values(item, "places")
            ]
            self.assertEqual(found, ["a", "b"], value)

    def test_labels_are_translated(self) -> None:
        labels = catalogue.facet_labels(self.content, "en")
        self.assertEqual(labels["España"], "Spain")
        self.assertEqual(labels["ES"], "Spain")
        self.assertEqual(labels["Trabajo"], "Work")
        self.assertEqual(labels["Partido"], "Political party")

    def test_every_value_of_the_real_catalogue_has_both_names(self) -> None:
        import json
        from pathlib import Path

        path = Path(__file__).parents[2] / "content/fixtures/13_connected_catalogue.json"
        entities = json.loads(path.read_text())["entities"]
        published = [item for item in entities if item["status"] == "published"]
        spanish = {es for es, _, _ in PLACES}
        self.assertEqual(
            {place_value(value) for item in published for value in item["places"]} - spanish, set()
        )
        self.assertEqual(place_label("SU", "en"), "Soviet Union")
        missing = {
            value
            for item in published
            for value in item["topics"]
            if value.casefold() not in TOPICS
        }
        self.assertEqual(missing, set())
        self.assertEqual(topic_label("ONG", "es"), "ONG")


class CardTestCase(unittest.TestCase):
    def test_card_leaves_out_the_long_texts(self) -> None:
        item = entity(
            "a" * 32,
            "Uno",
            description_neutral_es="Texto largo",
            media={"path": "Connected/a.png", "alt_es": "Alt", "alt_en": "Alt", "author": "X"},
        )
        item["description_es"] = "palabra " * 100
        card = catalogue.entity_card(content_with([item]), item, "es")
        self.assertLessEqual(len(card["description"]), catalogue.CARD_DESCRIPTION_LENGTH + 1)
        self.assertTrue(card["description"].endswith("palabra…"))
        self.assertNotIn("description_neutral_es", card)
        self.assertNotIn("author", card["media"])


class ComparisonTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"uuid": "section", "complexity_uuid": "level"}},
            axes={f"a{i}": {"uuid": f"a{i}", "section_uuid": "section"} for i in range(4)},
            entities={"one": entity("one", "Uno"), "two": entity("two", "Dos")},
            profiles={
                "p1": profile("one", "p1", {"a0": 90, "a1": 0, "a2": -80, "a3": 50}),
                "p2": profile("two", "p2", {"a0": 90, "a1": 0, "a2": 80, "a3": 50}),
            },
        )

    def compare(self, a: str, b: str) -> dict:
        entities = self.content.entities
        return catalogue.compare_entities(self.content, entities[a], entities[b], "es")

    def test_rows_and_score_are_symmetric(self) -> None:
        there, back = self.compare("one", "two"), self.compare("two", "one")

        self.assertEqual(there["affinity"], back["affinity"])
        self.assertEqual([row["axis"]["uuid"] for row in there["agreements"]], ["a0", "a3", "a1"])
        self.assertEqual(there["differences"][0]["axis"]["uuid"], "a2")
        self.assertEqual(there["differences"][0]["value_a"], back["differences"][0]["value_b"])

    def test_without_shared_evidence_there_is_no_score(self) -> None:
        self.content.profiles["p2"] = profile("two", "p2", {"a0": 90})
        result = self.compare("one", "two")
        self.assertIsNone(result["affinity"])
        self.assertEqual(result["agreements"], [])


class QuickTestTestCase(unittest.TestCase):
    def test_axes_are_balanced_unconditional_and_not_redundant(self) -> None:
        import random

        generator = random.Random(3)
        sections = {
            f"s{number}": {"uuid": f"s{number}", "complexity_uuid": "level", "created": str(number)}
            for number in range(4)
        }
        axes = {
            f"s{section}-{number}": {
                "uuid": f"s{section}-{number}",
                "section_uuid": f"s{section}",
                "created": str(number),
            }
            for section in range(4)
            for number in range(6)
        }
        profiles, entities = {}, {}
        for number in range(40):
            values = {uuid: generator.randint(-100, 100) for uuid in axes}
            values["s0-1"] = values["s0-0"]  # the same question twice
            values["s1-0"] = 10  # everybody agrees
            uuid = f"p{number}"
            entities[uuid] = entity(uuid, uuid)
            profiles[uuid] = profile(uuid, uuid, values)
        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections=sections,
            axes=axes,
            entities=entities,
            profiles=profiles,
            rules=[{"kind": "axis", "owner_uuid": "s2-0", "conditioner_uuid": "context"}],
        )

        result = catalogue.quick_test(content, "es")

        chosen = [row["uuid"] for row in result["axes"]]
        self.assertEqual(result["complexity_uuid"], "level")
        self.assertEqual(len(chosen), catalogue.QUICK_TEST_AXES)
        self.assertLess(len({"s0-0", "s0-1"} & set(chosen)), 2)
        self.assertNotIn("s1-0", chosen)
        self.assertNotIn("s2-0", chosen)
        per_section = [sum(uuid.startswith(section) for uuid in chosen) for section in sections]
        self.assertGreaterEqual(min(per_section), 3)


class LanguageTestCase(unittest.TestCase):
    def test_answers_mean_the_same_in_both_languages(self) -> None:
        from app.repositories.completed import map_answers_for_calculation
        from app.services.affinity import AffinityCalculator
        from app.services.applicability import active_axes

        content = Content(
            complexities={"level": {"uuid": "level"}},
            sections={"section": {"uuid": "section", "complexity_uuid": "level"}},
            axes={"axis": {"uuid": "axis", "section_uuid": "section"}},
            conditioners={
                "faith": {
                    "uuid": "faith",
                    "type": "categorical",
                    "accepted_values_es": ["Sí, católica", "No"],
                    "accepted_values_en": ["Yes, Catholic", "No"],
                }
            },
            rules=[
                {
                    "kind": "axis",
                    "owner_uuid": "axis",
                    "conditioner_uuid": "faith",
                    "condition_values_es": ["Sí, católica"],
                }
            ],
        )
        content.rebuild_conditioner_complexities()

        def mapped(value: str):
            answers = {
                "axis": [{"uuid": "axis", "value": 10}],
                "conditioners": [{"uuid": "faith", "value": value}],
            }
            return map_answers_for_calculation({"answers": answers}, content)

        spanish, english = mapped("Sí, católica"), mapped("Yes, Catholic")
        self.assertEqual(active_axes(content, english), {"axis"})
        self.assertEqual(
            AffinityCalculator(spanish, spanish).calculate_detailed(),
            AffinityCalculator(english, spanish).calculate_detailed(),
        )
        self.assertEqual(content.answer_in("faith", "Sí, católica", "en"), "Yes, Catholic")
        self.assertEqual(content.answer_in("faith", "otra cosa", "en"), "otra cosa")


class PublicCatalogueApiTestCase(BaseTestCase):
    def setUp(self) -> None:
        super().setUp()
        from app.db.client import table
        from app.db.keys import content_gsi
        from tests.support import AXIS_TWO_UUID, AXIS_UUID, seed_content

        seed_content()
        self.uuids = ["1" * 32, "2" * 32]
        for uuid, names in zip(
            self.uuids, (("Marxismo", "Marxism"), ("Fascismo", "Fascism")), strict=True
        ):
            stage = profile(uuid, uuid[::-1][:31] + "9", {AXIS_UUID: 80, AXIS_TWO_UUID: 40})
            pointers = {
                "profile_uuids": [stage["uuid"]],
                "published_profile_uuids": [stage["uuid"]],
            }
            for kind, record in (
                ("ENTITY", {**entity(uuid, *names, places=["ES"]), **pointers}),
                ("PROFILE", stage),
            ):
                key = {"pk": f"{kind}#{record['uuid']}", "sk": "META"}
                table().put({**key, **content_gsi(kind, record["uuid"]), **record})

    def test_entity_answers_to_its_uuid_and_to_both_slugs(self) -> None:
        for identifier in (self.uuids[0], "marxismo", "marxism", "MARXISM"):
            response = self.api().get(
                f"/api/entities/{identifier}/", headers={"accept-language": "en"}
            )
            self.assertEqual(response.status_code, 200, response.text)
            shown = response.json()["entity"]
            self.assertEqual(shown["uuid"], self.uuids[0])
            self.assertEqual(shown["slug"], "marxism")
            self.assertEqual(shown["slugs"], {"es": "marxismo", "en": "marxism"})
        self.assertEqual(self.api().get("/api/entities/nadie/").status_code, 404)

    def test_public_readings_can_be_shared_by_caches(self) -> None:
        for path in (
            "/api/entities/",
            "/api/entities/marxismo/",
            "/api/entities/sitemap/",
            "/api/entities/facets/",
            "/api/entities/compare/marxismo/fascism/",
            "/api/structure/quick-test/",
        ):
            response = self.api().get(path)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIn("public", response.headers["cache-control"], path)
            self.assertIn("Accept-Language", response.headers["vary"], path)
        self.assertNotIn(
            "public", self.api().get("/api/entities/nadie/").headers.get("cache-control", "")
        )

    def test_sitemap_and_place_filter(self) -> None:
        rows = self.api().get("/api/entities/sitemap/").json()
        self.assertEqual(
            {(row["slug_es"], row["slug_en"]) for row in rows},
            {("marxismo", "marxism"), ("fascismo", "fascism")},
        )
        self.assertEqual(self.api().get("/api/entities/?place=Spain").json()["count"], 2)

    def test_events_only_accept_known_names(self) -> None:
        from app.db.client import table

        for _ in range(2):
            response = self.api().post("/api/events/", json={"name": "home_view"})
            self.assertEqual(response.status_code, 204)
        self.assertEqual(self.api().post("/api/events/", json={"name": "x"}).status_code, 400)
        rows = table().query_all(pk="EVENTS")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["total"], 2)
        self.assertEqual(set(rows[0]), {"pk", "sk", "total"})


if __name__ == "__main__":
    unittest.main()
