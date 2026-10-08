"""Record the question audit; replace invalid scales without reusing their answers."""

import copy
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"

# New meanings have new IDs. Neither user answers nor legacy estimates are transferred.
# pk: (topic ES, topic EN, left ES, right ES, left EN, right EN, reason)
REPLACEMENTS = {
    57: (
        "Igualdad jurídica de las minorías",
        "Legal equality of minorities",
        "Igualdad de derechos garantizada",
        "Restricción de derechos por pertenencia a una minoría",
        "Guaranteed equal rights",
        "Rights restricted by minority membership",
        "Equality and special privileges were conflated.",
    ),
    94: (
        "Respuesta presupuestaria a una recesión",
        "Fiscal response to recession",
        "Reducción del gasto público",
        "Expansión del gasto público",
        "Reduce public spending",
        "Expand public spending",
        "Fiscal austerity and monetary policy are independent instruments.",
    ),
    111: (
        "Futuro político del Sáhara Occidental",
        "Political future of Western Sahara",
        "Autonomía bajo soberanía marroquí",
        "Referéndum que incluya la independencia",
        "Autonomy under Moroccan sovereignty",
        "Referendum including independence",
        "Spanish annexation is not Sahrawi self-determination.",
    ),
    126: (
        "Tributación de los ingresos por alquiler",
        "Taxation of rental income",
        "Gravamen elevado",
        "Exención tributaria",
        "High taxation",
        "Tax exemption",
        "Prohibiting rental income is different from taxing it.",
    ),
    127: (
        "Tributación de los beneficios empresariales",
        "Corporate profit taxation",
        "Gravamen elevado",
        "Exención tributaria",
        "High taxation",
        "Tax exemption",
        "Private ownership and corporation tax are different questions.",
    ),
    133: (
        "Discriminación en servicios abiertos al público",
        "Discrimination in publicly offered services",
        "Autonomía del proveedor para seleccionar clientela",
        "Deber legal de trato no discriminatorio",
        "Provider discretion to select customers",
        "Legal duty of non-discriminatory treatment",
        "Freedom of association and board quotas were conflated.",
    ),
    136: (
        "Cambio de género en el registro civil",
        "Gender changes in civil registration",
        "Declaración de la persona sin diagnóstico médico",
        "Requisito de diagnóstico médico",
        "Self-declaration without medical diagnosis",
        "Medical diagnosis required",
        "Biological determinism is not a registration procedure.",
    ),
    162: (
        "Responsabilidad civil individual de agentes públicos",
        "Individual civil liability of public officers",
        "Inmunidad amplia frente a demandas civiles",
        "Responsabilidad civil personal por actuaciones ilícitas",
        "Broad immunity from civil claims",
        "Personal civil liability for unlawful acts",
        "Qualified immunity does not mean evidentiary presumption of truth.",
    ),
    164: (
        "Procedimiento de desalojo de viviendas ocupadas",
        "Eviction procedure for occupied housing",
        "Desalojo administrativo rápido",
        "Autorización judicial previa y garantías procesales",
        "Expedited administrative eviction",
        "Prior judicial authorisation and procedural safeguards",
        "Violent eviction versus an absolute right to occupy is a false exhaustive choice.",
    ),
    169: (
        "Medios policiales de dispersión de manifestaciones",
        "Police equipment for dispersing demonstrations",
        "Autorizar proyectiles de impacto y agentes químicos",
        "Prohibir proyectiles de impacto y agentes químicos",
        "Allow impact projectiles and chemical agents",
        "Prohibit impact projectiles and chemical agents",
        "The former pole assumed indiscriminate violence at every demonstration.",
    ),
    188: (
        "Copago en la atención sanitaria",
        "Healthcare co-payments",
        "Atención sin copago directo",
        "Copago amplio por el paciente",
        "No direct patient co-payment",
        "Extensive patient co-payment",
        "Benefit coverage and patient charges are independent.",
    ),
    197: (
        "Incentivos públicos a la natalidad",
        "Public birth incentives",
        "Ayudas específicas por nacimiento",
        "Sin ayudas específicas por nacimiento",
        "Birth-specific benefits",
        "No birth-specific benefits",
        "Opposing subsidies does not entail antinatalism.",
    ),
    200: (
        "Actualización de pensiones en Reino Unido",
        "UK pension uprating",
        "Mantener la regla triple lock",
        "Actualizar únicamente conforme a precios",
        "Retain the triple lock rule",
        "Uprate only in line with prices",
        "Pension uprating and abolition of pensions are different policies.",
    ),
    201: (
        "Actualización de pensiones",
        "Pension uprating",
        "Crecimiento real por encima de los precios",
        "Congelación nominal",
        "Real increases above prices",
        "Nominal freeze",
        "The former pole duplicated pension abolition.",
    ),
    208: (
        "Lengua vehicular en la enseñanza",
        "Language of instruction",
        "Priorizar la lengua regional",
        "Priorizar la lengua estatal",
        "Prioritise the regional language",
        "Prioritise the state language",
        "Eliminating a language of instruction is not a usable policy endpoint.",
    ),
    221: (
        "Condicionalidad laboral de las prestaciones",
        "Work conditions for benefits",
        "Prestación condicionada a trabajar",
        "Prestación sin condición laboral",
        "Benefits conditional on work",
        "Benefits without work conditions",
        "Forced labour and abolition of work were not a meaningful single scale.",
    ),
    247: (
        "Adquisición de nacionalidad por nacimiento",
        "Citizenship by birth",
        "Nacionalidad por nacimiento en el territorio",
        "Nacionalidad por ascendencia",
        "Citizenship by birthplace",
        "Citizenship by parentage",
        "Citizenship rules were conflated with banning naturalisation.",
    ),
    250: (
        "Protección legal frente a la violencia de pareja",
        "Legal protection against intimate partner violence",
        "Mismo régimen jurídico con independencia del sexo",
        "Protección específica para la violencia contra las mujeres",
        "Same legal framework irrespective of sex",
        "Specific protection against violence targeting women",
        "The former pro-men versus pro-women framing misrepresented both positions.",
    ),
    260: (
        "Financiación pública del deporte",
        "Public funding of sport",
        "Financiación pública amplia",
        "Financiación privada exclusivamente",
        "Extensive public funding",
        "Exclusively private funding",
        "Compulsory versus persecuted sport was an artificial opposition.",
    ),
    267: (
        "Edad mínima para votar",
        "Minimum voting age",
        "Reducir la edad mínima",
        "Aumentar la edad mínima",
        "Lower the minimum age",
        "Raise the minimum age",
        "Voting age is independent of other suffrage restrictions.",
    ),
    275: (
        "Selección del poder ejecutivo",
        "Selection of the executive",
        "Designación por cualificación técnica",
        "Selección mediante mandato electoral",
        "Appointment by technical qualification",
        "Selection by electoral mandate",
        "Expertise and populism were conflated with appointment methods.",
    ),
    309: (
        "Protección al consumidor en servicios turísticos",
        "Consumer protection in tourism",
        "Garantías legales reforzadas",
        "Garantías pactadas por contrato",
        "Enhanced statutory safeguards",
        "Contractually agreed safeguards",
        "Civil abandonment is not an alternative legal framework.",
    ),
}


def main():
    path = FIXTURES / "03_axes.json"
    rows = json.loads(path.read_text())
    original = [row for row in rows if row["model"] == "ideology.ideologyaxis" and row["pk"] < 1000]
    existing = {row["pk"] for row in rows if row["model"] == "ideology.ideologyaxis"}
    ledger = []
    for row in original:
        fields = row["fields"]
        if "[TEST" in fields["name_es"]:
            continue
        entry = {
            "pk": row["pk"],
            "uuid": fields["uuid"],
            "name_es": fields["name_es"],
            "decision": "retain",
            "review": "polarity_and_structure",
            "reason": "Deliberate policy continuum; repeated topics across levels remain independent.",
        }
        if row["pk"] == 34:
            fields["visible"] = False
            entry.update(
                decision="hide", reason="Moral self-evaluation is not a public affinity axis."
            )
        if row["pk"] in REPLACEMENTS:
            es, en, left, right, left_en, right_en, reason = REPLACEMENTS[row["pk"]]
            fields["visible"] = False
            new = copy.deepcopy(row)
            new["pk"] = 1000 + row["pk"]
            revised = new["fields"]
            revised.update(
                uuid=str(uuid5(NAMESPACE_URL, f"atlas/question-review/2026-09/{row['pk']}")),
                visible=True,
                name=es,
                name_es=es,
                name_en=en,
                left_label=left,
                left_label_es=left,
                right_label=right,
                right_label_es=right,
                left_label_en=left_en,
                right_label_en=right_en,
            )
            revised["description_es"] = (
                f"Sitúa tu preferencia entre «{left}» y «{right}». Los extremos son referencias: puedes elegir posiciones intermedias y un margen. Esta pregunta no determina tus respuestas en otros niveles."
            )
            revised["description_en"] = (
                f"Place your preference between ‘{left_en}’ and ‘{right_en}’. The endpoints are references: intermediate positions and a margin are available. This question does not determine your answers at other levels."
            )
            revised["description"] = revised["description_es"]
            if new["pk"] not in existing:
                rows.append(new)
                for rule in list(rows):
                    if (
                        rule["model"] == "ideology.ideologyaxisconditioner"
                        and rule["fields"]["axis"] == row["pk"]
                    ):
                        replacement_rule = copy.deepcopy(rule)
                        replacement_rule["pk"] += 10000
                        replacement_rule["fields"]["axis"] = new["pk"]
                        rows.append(replacement_rule)
            entry.update(
                decision="replace",
                reason=reason,
                replacement_uuid=revised["uuid"],
                replacement_pk=new["pk"],
                answers_migrated=False,
            )
        ledger.append(entry)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/question-review.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
    )
    complexities_path = FIXTURES / "01_complexities.json"
    levels = json.loads(complexities_path.read_text())
    intros = {
        1: (
            "Una orientación general sobre cambio y continuidad. Es una aproximación amplia, no una identidad política completa.",
            "A broad orientation towards change and continuity, not a complete political identity.",
        ),
        2: (
            "Tres dimensiones independientes: autoridad, economía y cuestiones sociales. Contesta cada una por sí misma.",
            "Three independent dimensions: authority, economics and social questions. Answer each separately.",
        ),
        3: (
            "Preferencias sobre instituciones y políticas generales. Los temas reaparecen con mayor detalle, sin copiar tus respuestas anteriores.",
            "Preferences about institutions and broad policies. Topics reappear in more detail without copying your earlier answers.",
        ),
        4: (
            "Decisiones concretas sobre políticas públicas. Algunas preguntas dependen del lugar o del contexto indicado. Las afinidades se calculan solo dentro de este nivel.",
            "Specific public-policy decisions. Some questions depend on the place or context selected. Affinities are calculated within this level only.",
        ),
    }
    for row in levels:
        fields = row["fields"]
        if fields["complexity"] in intros:
            es, en = intros[fields["complexity"]]
            fields.update(description=es, description_es=es, description_en=en)
    complexities_path.write_text(json.dumps(levels, ensure_ascii=False, indent=2) + "\n")
    print(
        f"Audited {len(ledger)} original axes; {len(REPLACEMENTS)} invalid scales replaced without answer migration"
    )


if __name__ == "__main__":
    main()
