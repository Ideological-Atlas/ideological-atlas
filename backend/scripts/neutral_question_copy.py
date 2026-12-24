"""Remove loaded motivational essays without changing an existing question's meaning."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    path = ROOT / "content/fixtures/03_axes.json"
    rows = json.loads(path.read_text())
    reviewed = []
    for row in rows:
        fields = row["fields"]
        if (
            row["model"] != "ideology.ideologyaxis"
            or "[TEST" in fields.get("name_es", "")
            or fields.get("visible") is False
        ):
            continue
        left, right = fields["left_label_es"], fields["right_label_es"]
        left_en, right_en = fields["left_label_en"], fields["right_label_en"]
        fields["description_es"] = (
            f'Esta pregunta contrasta "{left}" y "{right}". Sitúa tu preferencia entre esas referencias. Los extremos no son las únicas respuestas posibles. El margen permite expresar un intervalo de posiciones aceptables. No presupone tus motivos ni modifica tus respuestas en otros niveles.'
        )
        fields["description_en"] = (
            f"This question contrasts ‘{left_en}’ with ‘{right_en}’. Place your preference between these reference points; the endpoints are not the only possible answers. The margin expresses a range of acceptable positions. No motives are assumed and answers at other levels are not changed."
        )
        fields["description"] = fields["description_es"]
        reviewed.append(
            {
                "uuid": fields["uuid"],
                "pk": row["pk"],
                "meaning_changed": False,
                "decision": "Neutral instructions replace unsupported motivational narrative; polarity retained.",
            }
        )
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    section_path = ROOT / "content/fixtures/02_sections.json"
    sections = json.loads(section_path.read_text())
    for row in sections:
        fields = row["fields"]
        if row["model"] != "ideology.ideologysection" or "[TEST" in fields.get("name_es", ""):
            continue
        fields["description_es"] = (
            f"Preguntas sobre {fields['name_es'].lower()} en este nivel de detalle. Cada posición se responde de forma independiente. Los condicionadores solo regulan la aplicabilidad; no otorgan puntos adicionales de afinidad."
        )
        fields["description_en"] = (
            f"Questions about {fields['name_en'].lower()} at this level of detail. Each position is answered independently. Context rules only determine applicability and award no additional affinity points."
        )
        fields["description"] = fields["description_es"]
    section_path.write_text(json.dumps(sections, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/question-copy-review.json").write_text(
        json.dumps(reviewed, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Neutral ES/EN instructions for {len(reviewed)} non-test visible questions; saved answers untouched"
    )


if __name__ == "__main__":
    main()
