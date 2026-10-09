"""Prepare the two launch drafts without guessing or inheriting political positions.

Run after saving the reviewed portrait and reference assets. Existing identities
are never overwritten, so running this again preserves subsequent editorial work.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from curated.ids import entity_uuid, profile_uuid

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
EDITORIAL = ROOT / "content/editorial"
DATE = "2026-10-09"
PARTY_ID = entity_uuid("Democracia 21 (Spain)")
MIRIAM_ID = entity_uuid("Miriam González Durántez")
JUDICIAL_AXIS = "c5dfc6d162fb420088656bf92e26775a"
SITE_SOURCE = "democracia21-official-site-2026-10-09"
BIO_SOURCE = "miriam-official-biography-2026-10-09"
INTERVIEW_SOURCE = "miriam-efe-interview-2026-07-18"
COLOUR = "#F7D416"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def public_questions() -> tuple[list[dict], list[dict]]:
    levels = {
        row["pk"]
        for row in load(FIXTURES / "01_complexities.json")
        if row["fields"].get("visible") is True
    }
    sections = {
        row["pk"]
        for row in load(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
        and row["fields"].get("abstraction_complexity") in levels
    }
    axes = [
        row["fields"]
        for row in load(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
        and row["fields"]["section"] in sections
        and row["fields"].get("visible", True)
    ]
    contexts = [
        row["fields"]
        for row in load(FIXTURES / "04_conditioners.json")
        if row["model"] == "ideology.ideologyconditioner"
        and row["fields"].get("type") != "axis_range"
        and not str(row["fields"].get("name_es", "")).startswith("[TEST")
    ]
    return axes, contexts


def position(axis: dict, *, miriam: bool) -> dict:
    uuid = axis["uuid"].replace("-", "")
    subject_es = "Miriam González Durántez" if miriam else "la organización"
    subject_en = "Miriam González Durántez" if miriam else "the organisation"
    row = {
        "axis_uuid": uuid,
        "status": "no_evidence",
        "value": None,
        "margin_left": 0,
        "margin_right": 0,
        "source_ids": [],
        "justification_es": f"No se ha verificado una declaración directa de {subject_es} que permita situar su posición entre «{axis['left_label_es']}» y «{axis['right_label_es']}». Este eje queda pendiente de la revisión documental tras la presentación; la falta de evidencia no equivale a neutralidad ni permite copiar posiciones de otras entidades.",
        "justification_en": f"No direct statement by {subject_en} has been verified that places their position between ‘{axis.get('left_label_en') or axis['left_label_es']}’ and ‘{axis.get('right_label_en') or axis['right_label_es']}’. Documentary review following the launch remains pending; missing evidence does not imply neutrality or justify copying another entity's positions.",
    }
    if miriam and uuid == JUDICIAL_AXIS:
        row.update(
            {
                "status": "numeric",
                "value": 85,
                "margin_left": 15,
                "margin_right": 15,
                "source_ids": [INTERVIEW_SOURCE],
                "justification_es": "En su entrevista con EFE, González Durántez defiende que los propios jueces elijan a los miembros judiciales del Consejo y que los partidos dejen de intervenir en esa selección. Su propuesta se sitúa hacia el autogobierno judicial en este eje. La estimación mantiene un margen porque la declaración no precisa el procedimiento para todos los vocales ni describe un modelo completo de gobierno de la judicatura.",
                "justification_en": "In her EFE interview, González Durántez argues that judges should select the judicial members of the Council and that parties should stop intervening in that selection. This places her proposal towards judicial self-government on this axis. The estimate retains a margin because the statement does not specify the procedure for every Council member or set out a complete model of judicial governance.",
            }
        )
    return row


def profile(entity: dict, axes: list[dict], contexts: list[dict]) -> dict:
    miriam = entity["uuid"] == MIRIAM_ID
    return {
        "uuid": profile_uuid(entity["uuid"], "launch-2026"),
        "entity_uuid": entity["uuid"],
        "name_es": "Etapa fundacional",
        "name_en": "Founding stage",
        "period_start": 2026,
        "period_end": None,
        "editorial_version": "direct-evidence-launch-draft-2026-10-09",
        "status": "draft",
        "scope": "general",
        "source_ids": entity["source_ids"],
        "interpretation_es": "Borrador con evidencia directa exclusivamente. Revisión documental pendiente tras la presentación del diez de octubre. Las relaciones biográficas y organizativas no transfieren puntuaciones; los ejes sin respaldo permanecen sin evidencia.",
        "interpretation_en": "Draft using direct evidence only. Documentary review after the tenth-of-October launch remains pending. Biographical and organisational relationships do not transfer scores; unsupported axes remain without evidence.",
        "positions": [position(axis, miriam=miriam) for axis in axes],
        "context_answers": {},
        "context_assessments": {
            question["uuid"].replace("-", ""): {
                "status": "no_evidence",
                "answer": None,
                "source_ids": [],
                "justification_es": f"No se ha verificado una declaración directa que responda a «{question['name_es']}». Pregunta pendiente de revisión documental; no se sustituye la ausencia de evidencia por una respuesta indiferente ni por una deducción biográfica.",
                "justification_en": f"No direct statement answering ‘{question.get('name_en') or question['name_es']}’ has been verified. Documentary review remains pending; missing evidence is not replaced with an indifferent answer or a biographical inference.",
                "model": "editorial-direct-evidence",
                "generated_at": DATE,
            }
            for question in contexts
        },
    }


def main() -> None:
    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    data = load(catalogue_path)
    if {PARTY_ID, MIRIAM_ID} <= {row["uuid"] for row in data["entities"]}:
        print("Both identities already exist; preserving subsequent editorial work.")
        return
    if {PARTY_ID, MIRIAM_ID} & {row["uuid"] for row in data["entities"]}:
        raise ValueError(
            "Only one draft identity exists; resolve the partial import before retrying"
        )
    drafts = load(EDITORIAL / "democracia21-draft.json")
    assets = FIXTURES / "connected-media"
    for entity in drafts["entities"]:
        for path in {entity["media"]["path"], entity["media"]["original_path"]}:
            if not (assets / Path(path).name).is_file():
                raise ValueError(f"Save the reviewed asset before importing: {path}")
    axes, contexts = public_questions()
    profiles = [profile(entity, axes, contexts) for entity in drafts["entities"]]
    relation = {
        "uuid": uuid5(
            NAMESPACE_URL, f"https://ideologicalatlas.com/relation/{PARTY_ID}/led_by/{MIRIAM_ID}"
        ).hex,
        "source_uuid": PARTY_ID,
        "target_uuid": MIRIAM_ID,
        "relation_type": "led_by",
        "status": "draft",
        "source_ids": [INTERVIEW_SOURCE],
        "note_es": "Miriam González Durántez es la fundadora de Democracia 21 de España. Esta relación no transfiere respuestas entre sus perfiles.",
        "note_en": "Miriam González Durántez is the founder of Spain's Democracia 21. This relationship does not transfer answers between their profiles.",
    }
    for key, rows in (
        ("entities", drafts["entities"]),
        ("sources", drafts["sources"]),
        ("profiles", profiles),
        ("relations", [relation]),
    ):
        existing = {row["uuid"] for row in data[key]}
        data[key].extend(row for row in rows if row["uuid"] not in existing)
    save(catalogue_path, data)
    manifest_path = FIXTURES / "media-manifest.json"
    manifest = load(manifest_path)
    for entity in drafts["entities"]:
        digest = hashlib.sha256(
            (assets / Path(entity["media"]["path"]).name).read_bytes()
        ).hexdigest()
        manifest.append(
            {
                "entity_uuid": entity["uuid"],
                "name": entity["name_es"],
                "media": entity["media"],
                "review_status": "reviewed",
                "sha256": digest,
                "reason": "Reviewed visual preparation; political profile remains draft until post-launch review.",
            }
        )
    save(manifest_path, manifest)
    detail_path = FIXTURES / "14_position_justifications.json"
    details = load(detail_path)
    sections = {row["uuid"].replace("-", ""): row["section"] for row in axes}
    section_ids = {
        row["pk"]: row["fields"]["uuid"].replace("-", "")
        for row in load(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    for row in profiles:
        grouped: dict[str, dict] = {}
        for answer in row["positions"]:
            section_uuid = section_ids[sections[answer["axis_uuid"]]]
            grouped.setdefault(section_uuid, {})[answer["axis_uuid"]] = {
                "es": answer["justification_es"],
                "en": answer["justification_en"],
                "source_ids": answer["source_ids"],
                "status": "ok" if answer["status"] == "numeric" else "no_evidence",
            }
        details["profiles"].append(
            {
                "profile_uuid": row["uuid"],
                "entity_uuid": row["entity_uuid"],
                "model": "editorial-direct-evidence",
                "generated_at": DATE,
                "sections": [
                    {"section_uuid": uuid, "axes": values} for uuid, values in grouped.items()
                ],
            }
        )
    save(detail_path, details)
    print(
        json.dumps(
            {
                "entities": [PARTY_ID, MIRIAM_ID],
                "profiles": [row["uuid"] for row in profiles],
                "axes_per_profile": len(axes),
                "contexts_per_profile": len(contexts),
                "status": "draft",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
