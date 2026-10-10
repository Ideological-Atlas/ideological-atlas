"""Apply the dated, separately reviewed launch evidence to the two prepared profiles."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"
REVIEW = ROOT / "content/editorial/democracia21-launch-evidence.json"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def review_profile(profile: dict, evidence: dict) -> None:
    uuid = profile["entity_uuid"]
    documented = evidence["positions"][uuid]
    if not set(documented) <= {row["axis_uuid"] for row in profile["positions"]}:
        raise ValueError("Reviewed evidence refers to an axis outside the prepared profile")
    profile.update(
        status="published",
        editorial_version=f"direct-evidence-launch-reviewed-{evidence['reviewed_at']}",
        source_ids=evidence["entity_updates"][uuid]["source_ids"],
        interpretation_es="Revisión documental posterior a la presentación, con declaraciones directas atribuibles a esta entidad. Los valores son estimaciones editoriales respecto a los polos de cada eje; los márgenes reflejan el alcance de la documentación. Las respuestas sin respaldo siguen sin evidencia y las relaciones no transfieren puntuaciones.",
        interpretation_en="Documentary review after the launch, using direct statements attributable to this entity. Values are editorial estimates against each axis endpoints; margins reflect documentary specificity. Unsupported answers remain without evidence and relationships do not transfer scores.",
    )
    for position in profile["positions"]:
        answer = documented.get(position["axis_uuid"])
        if answer:
            position.update(status="numeric", **answer)
        else:
            for locale in ("es", "en"):
                key = f"justification_{locale}"
                prefix = position[key].split(". ", 1)[0]
                suffix = (
                    " La documentación disponible tras la presentación no responde con suficiente precisión a este eje. La ausencia de evidencia no equivale a neutralidad ni permite copiar posiciones de otras entidades."
                    if locale == "es"
                    else " The documentation available after the launch does not answer this axis with sufficient precision. Missing evidence does not imply neutrality or justify copying another entity's positions."
                )
                position[key] = prefix + "." + suffix
            position.update(
                status="no_evidence", value=None, margin_left=0, margin_right=0, source_ids=[]
            )
    profile["context_answers"] = {}
    contexts = evidence["contexts"][uuid]
    if not set(contexts) <= set(profile["context_assessments"]):
        raise ValueError("Reviewed evidence refers to an unknown context question")
    for key, assessment in profile["context_assessments"].items():
        if key in contexts:
            assessment.update(status="answered", **contexts[key])
            profile["context_answers"][key] = contexts[key]["answer"]
        else:
            for locale in ("es", "en"):
                field = f"justification_{locale}"
                prefix = assessment[field].split(". ", 1)[0]
                assessment[field] = prefix + (
                    ". Revisada la documentación disponible tras la presentación, no se sustituye la falta de evidencia por indiferencia ni por una deducción biográfica."
                    if locale == "es"
                    else ". Following review of the available launch documentation, missing evidence is not replaced with indifference or a biographical inference."
                )
            assessment.update(status="no_evidence", answer=None, source_ids=[])
        assessment["generated_at"] = evidence["reviewed_at"]


def main() -> None:
    evidence = load(REVIEW)
    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    catalogue = load(catalogue_path)
    selected = set(evidence["entity_updates"])
    entities = {row["uuid"]: row for row in catalogue["entities"]}
    if not selected <= entities.keys():
        raise ValueError("Prepare both identities before applying the launch review")
    sources = {row["uuid"]: row for row in catalogue["sources"]}
    for source in evidence["sources"]:
        if source["uuid"] in sources and sources[source["uuid"]] != source:
            raise ValueError("Use a new source identifier instead of rewriting shared evidence")
        if source["uuid"] not in sources:
            catalogue["sources"].append(source)
    for uuid, updates in evidence["entity_updates"].items():
        entities[uuid].update(updates)
    profiles = {row["uuid"]: row for row in catalogue["profiles"] if row["entity_uuid"] in selected}
    for profile in profiles.values():
        review_profile(profile, evidence)
    for relation in catalogue["relations"]:
        if {relation["source_uuid"], relation["target_uuid"]} <= selected:
            relation.update(status="published", source_ids=["democracia21-launch-site-2026-10-10"])

    details_path = FIXTURES / "14_position_justifications.json"
    details = load(details_path)
    for detail in details["profiles"]:
        if detail["profile_uuid"] not in profiles:
            continue
        positions = {row["axis_uuid"]: row for row in profiles[detail["profile_uuid"]]["positions"]}
        detail["generated_at"] = evidence["reviewed_at"]
        for section in detail["sections"]:
            for axis, row in section["axes"].items():
                position = positions[axis]
                row.update(
                    es=position["justification_es"],
                    en=position["justification_en"],
                    source_ids=position["source_ids"],
                    # Text quality is reviewed even when the position has no evidence.
                    status="ok",
                )
    manifest_path = FIXTURES / "media-manifest.json"
    manifest = load(manifest_path)
    for row in manifest:
        if row["entity_uuid"] in selected:
            media = entities[row["entity_uuid"]]["media"]
            asset = FIXTURES / "connected-media" / Path(media["path"]).name
            row.update(
                media=media,
                sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),
                reason="Visuals and direct documentary evidence reviewed after the public launch.",
            )
    save(catalogue_path, catalogue)
    save(details_path, details)
    save(manifest_path, manifest)
    print(json.dumps({uuid: len(rows) for uuid, rows in evidence["positions"].items()}))


if __name__ == "__main__":
    main()
