"""Reassess revised questions against documents, without copying legacy responses."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    path = ROOT / "content/fixtures/13_connected_catalogue.json"
    data = json.loads(path.read_text())
    axes = {
        r["pk"]: r["fields"]["uuid"].replace("-", "")
        for r in json.loads((ROOT / "content/fixtures/03_axes.json").read_text())
        if r["model"] == "ideology.ideologyaxis"
    }
    decisions = []
    for profile in data["profiles"]:
        sources = set(profile["source_ids"])
        added = []
        if sources & {"charter", "constitution", "mandela"}:
            source = next(s for s in ("charter", "constitution", "mandela") if s in sources)
            position = {
                "axis_uuid": axes[1057],
                "status": "numeric",
                "value": -90,
                "margin_left": 10,
                "margin_right": 10,
                "source_ids": [source],
                "justification_es": "El documento rechaza la subordinación jurídica por pertenencia racial y defiende derechos iguales. Esto respalda el polo de igualdad legal de la pregunta revisada. No se infieren privilegios ni posiciones sobre otros asuntos.",
                "justification_en": "The document rejects legal subordination by racial membership and advocates equal rights. This supports the revised question's legal-equality pole. No special privileges or positions on other matters are inferred.",
            }
            added.append(position)
        if "thatcher" in sources:
            added.append(
                {
                    "axis_uuid": axes[1094],
                    "status": "numeric",
                    "value": -65,
                    "margin_left": 25,
                    "margin_right": 25,
                    "source_ids": ["thatcher"],
                    "justification_es": "El manifiesto de 1979 propone reducir la proporción del gasto público y las necesidades de endeudamiento. La estimación se refiere a esa orientación presupuestaria, no al instrumento monetario que aparecía mezclado en la pregunta retirada.",
                    "justification_en": "The 1979 manifesto proposes reducing public spending's share and borrowing requirements. This estimate concerns its fiscal orientation, not the monetary instrument conflated in the retired question.",
                }
            )
        if "mandela" in sources:
            # General left/right and social progress are not specifically racial equality.
            profile["scope_axis_uuids"] = [axes[1057]]
            profile["scope_label_es"] = "Igualdad jurídica sin dominación racial"
            profile["scope_label_en"] = "Legal equality without racial domination"
            profile["positions"] = [
                p
                for p in profile["positions"]
                if p["axis_uuid"] not in {axes[35], axes[38], axes[57]}
            ]
        if "sentiments" in sources:
            profile["status"] = "retired"
            profile["interpretation_es"] = (
                "Retirado de la comparación: el cuestionario no contiene un eje directo de sufragio femenino. La declaración no basta para puntuar la orientación política general, la división de poderes o toda la propiedad privada. No se fuerzan coincidencias temáticas."
            )
            profile["interpretation_en"] = (
                "Withdrawn from comparison: the questionnaire has no direct women's suffrage axis. The declaration does not establish a general political orientation, separation of powers or an entire property doctrine. Thematic matches are not forced."
            )
        for position in added:
            profile["positions"] = [
                p for p in profile["positions"] if p["axis_uuid"] != position["axis_uuid"]
            ] + [position]
        if added or sources & {"mandela", "sentiments"}:
            decisions.append(
                {
                    "profile_uuid": profile["uuid"],
                    "new_documentary_positions": [p["axis_uuid"] for p in added],
                    "status": profile["status"],
                    "reason": "Question meaning checked against the cited document; no automatic cross-question or cross-level transfer.",
                }
            )
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/revised-profile-axis-review.json").write_text(
        json.dumps(decisions, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Documentary reassessment of {len(decisions)} profiles against revised question meanings"
    )


if __name__ == "__main__":
    main()
