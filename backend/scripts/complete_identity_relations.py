"""Explicit missing identity links; no positions are inherited through these edges."""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "content/fixtures/13_connected_catalogue.json"
data = json.loads(path.read_text())
entities = {e["name_es"]: e for e in data["entities"]}
sources = {s["uuid"] for s in data["sources"]}
relations = {r["uuid"]: r for r in data["relations"]}
for origin, target, kind, evidence in [
    ("Venezuela durante la presidencia de Chávez", "Hugo Chávez", "governed_by", "Hugo Chávez"),
    (
        "Gobierno de Alberto Fujimori",
        "Alberto Fujimori",
        "governed_by",
        "Gobierno de Alberto Fujimori",
    ),
    ("Franquismo", "Francisco Franco", "advocated_by", "Francisco Franco"),
    ("Salazarismo", "António de Oliveira Salazar", "advocated_by", "António de Oliveira Salazar"),
    ("Pujolismo", "Jordi Pujol", "advocated_by", "Pujolismo"),
    ("Lerrouxismo", "Alejandro Lerroux", "advocated_by", "Lerrouxismo"),
    ("Sudáfrica democrática", "Nelson Mandela", "governed_by", "Nelson Mandela"),
    ("Nelson Mandela", "Congreso Nacional Africano", "member_of", "Nelson Mandela"),
]:
    sid = "identity-" + entities[evidence]["uuid"]
    assert sid in sources, evidence
    rid = uuid5(NAMESPACE_URL, f"atlas/identity-relation/{origin}/{kind}/{target}").hex
    relations[rid] = {
        "uuid": rid,
        "source_uuid": entities[origin]["uuid"],
        "target_uuid": entities[target]["uuid"],
        "relation_type": kind,
        "source_ids": [sid],
        "status": "published",
        "note_es": "Vínculo histórico documentado en la fuente de identidad. No se presupone que abarque todas las etapas ni se transfieren puntuaciones.",
        "note_en": "Historical link documented in the identity reference. It is not assumed to cover every stage and no scores are transferred.",
    }
data["relations"] = list(relations.values())
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
print(f"Catalogue now contains {len(relations)} explicit documented relations")
