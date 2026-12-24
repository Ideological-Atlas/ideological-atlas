"""First documentary profiles: explicit per-question judgments, never template inheritance."""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from build_connected_catalogue import identifier, make_entity

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"

SOURCES = [
    (
        "locke",
        "Second Treatise of Government (1689)",
        "https://www.gutenberg.org/files/7370/7370-h/7370-h.htm",
        "John Locke / Project Gutenberg",
        "Chapters V, VII–XIII and XIX",
    ),
    (
        "marx",
        "Manifesto of the Communist Party (1848)",
        "https://www.marxists.org/archive/marx/works/1848/communist-manifesto/ch02.htm",
        "Karl Marx and Friedrich Engels / Marxists Internet Archive",
        "Chapter II; transitional measures",
    ),
    (
        "charter",
        "The Freedom Charter (1955)",
        "https://www.anc1912.org.za/the-freedom-charter-2/",
        "Congress of the People / ANC",
        "The People Shall Govern; National Wealth; Equal Rights; Learning; Houses",
    ),
    (
        "constitution",
        "Constitution of South Africa, 1996",
        "https://www.gov.za/documents/constitution/chapter-2-bill-rights",
        "Republic of South Africa",
        "Chapter 2, sections 9, 15–19, 22–27 and 29–31",
    ),
    (
        "thatcher",
        "Conservative General Election Manifesto 1979",
        "https://www.margaretthatcher.org/document/110858",
        "Conservative Party / Margaret Thatcher Foundation",
        "Foreword; Our five tasks; Nationalisation; Health and welfare; Council houses",
    ),
    (
        "thatcher-launch",
        "1979 manifesto launch",
        "https://www.margaretthatcher.org/document/104000",
        "Margaret Thatcher Foundation",
        "Election press conference, 11 April 1979",
    ),
    (
        "fuero",
        "Fuero de los Españoles, texto original de 1945",
        "https://www.boe.es/gazeta/dias/1945/07/18/pdfs/BOE-1945-199.pdf",
        "Boletín Oficial del Estado",
        "Articles 6, 10, 12, 16, 22, 26, 30 and 33–35; original version, not later amendments",
    ),
    (
        "sentiments",
        "Declaration of Sentiments (1848)",
        "https://www.nps.gov/wori/learn/historyculture/declaration-of-sentiments.htm",
        "Seneca Falls Convention / US National Park Service",
        "Political representation, property, employment and legal equality",
    ),
    (
        "mandela",
        "I am prepared to die (1964)",
        "https://www.nelsonmandela.org/news/entry/i-am-prepared-to-die",
        "Nelson Mandela Foundation",
        "Speech conclusion and original signed document, April 1964",
    ),
]

# Every tuple identifies the original question, estimate, uncertainty and documentary rationale.
# Broad positions are editorial interpretations of this text, not facts measured on a numeric scale.
LOCKE = [
    (
        35,
        -45,
        30,
        "Reforma del absolutismo mediante consentimiento.",
        "Reforms absolutism through consent.",
    ),
    (
        36,
        45,
        30,
        "Gobierno limitado, no desaparición del gobierno.",
        "Limited government, not statelessness.",
    ),
    (37, -60, 30, "Protección de propiedad e intercambio.", "Protection of property and exchange."),
    (
        38,
        -25,
        40,
        "Igualdad natural; límites históricos de inclusión.",
        "Natural equality; historically limited inclusion.",
    ),
    (
        40,
        40,
        30,
        "Consentimiento y legislativo representativo.",
        "Consent and representative legislature.",
    ),
    (
        41,
        -85,
        15,
        "Leyes públicas y límites al legislador.",
        "Public laws and limits on legislators.",
    ),
    (
        51,
        -70,
        25,
        "Propiedad protegida, sujeta a límites naturales.",
        "Protected property, subject to natural limits.",
    ),
    (70, 55, 25, "Poder político fiduciario y limitado.", "Limited political power held in trust."),
    (
        71,
        65,
        25,
        "Poder legislativo distinto del ejecutivo.",
        "Legislature distinct from the executive.",
    ),
    (87, -65, 25, "Trabajo como fundamento de la apropiación.", "Labour grounds appropriation."),
    (
        129,
        -55,
        35,
        "Libertad bajo leyes comunes, no arbitrariedad.",
        "Freedom under common laws, not arbitrariness.",
    ),
]
MARX = [
    (
        35,
        -90,
        10,
        "Ruptura revolucionaria con el orden burgués.",
        "Revolutionary break with bourgeois society.",
    ),
    (
        36,
        -65,
        25,
        "Centralización transitoria del poder proletario.",
        "Transitional centralisation of proletarian power.",
    ),
    (
        37,
        85,
        15,
        "Centralización del crédito y la producción.",
        "Centralisation of credit and production.",
    ),
    (
        38,
        -75,
        20,
        "Transformación de relaciones sociales tradicionales.",
        "Transformation of traditional social relations.",
    ),
    (
        39,
        -80,
        20,
        "Ampliación de producción en manos estatales.",
        "Expansion of state-controlled production.",
    ),
    (45, 85, 15, "Plan común para fuerzas productivas.", "Common plan for productive forces."),
    (
        51,
        85,
        15,
        "Abolición de propiedad burguesa productiva.",
        "Abolition of bourgeois productive property.",
    ),
    (
        52,
        -85,
        15,
        "Fiscalidad fuertemente progresiva y expropiación.",
        "Steep progressive taxation and expropriation.",
    ),
    (
        86,
        85,
        15,
        "Centralización de medios de producción.",
        "Centralisation of means of production.",
    ),
    (87, 90, 10, "Propiedad productiva de carácter colectivo.", "Collective productive property."),
    (
        91,
        90,
        10,
        "Banco nacional con monopolio exclusivo.",
        "National bank with exclusive monopoly.",
    ),
    (128, -95, 5, "Abolición del derecho de herencia.", "Abolition of inheritance rights."),
    (
        277,
        -90,
        10,
        "Transporte y crédito bajo control estatal.",
        "State control of transport and credit.",
    ),
]
CHARTER = [
    (
        35,
        -85,
        15,
        "Sustitución del apartheid por igualdad política.",
        "Replacement of apartheid with political equality.",
    ),
    (
        36,
        -20,
        35,
        "Estado democrático con amplias funciones sociales.",
        "Democratic state with extensive social responsibilities.",
    ),
    (
        37,
        55,
        25,
        "Riqueza mineral y banca bajo control público.",
        "Public control of mineral wealth and banks.",
    ),
    (
        38,
        -85,
        15,
        "Igualdad sin distinción racial o sexual.",
        "Equality irrespective of race or sex.",
    ),
    (
        40,
        65,
        25,
        "Sufragio universal y representación democrática.",
        "Universal suffrage and democratic representation.",
    ),
    (
        45,
        55,
        25,
        "Industria pública y comercio permitido.",
        "Public industry with permitted private trade.",
    ),
    (
        51,
        35,
        30,
        "Propiedad plural con recursos nacionalizados.",
        "Plural ownership with nationalised resources.",
    ),
    (
        55,
        -75,
        20,
        "Atención gratuita para madres y menores.",
        "Free care for mothers and children.",
    ),
    (57, -90, 10, "Igualdad de todos los grupos nacionales.", "Equality for all national groups."),
    (59, -85, 15, "Libertad de predicación y culto.", "Freedom to preach and worship."),
    (
        62,
        -80,
        20,
        "Iguales derechos lingüísticos y culturales.",
        "Equal language and cultural rights.",
    ),
    (
        87,
        30,
        30,
        "Nacionalización sin abolir todo comercio privado.",
        "Nationalisation without abolishing all private commerce.",
    ),
    (129, -70, 25, "Derecho a expresarse y organizarse.", "Right to speak and organise."),
    (157, -85, 15, "Libertad de reunión y organización.", "Freedom of assembly and organisation."),
    (
        204,
        -90,
        10,
        "Educación superior abierta mediante ayudas.",
        "Higher education accessible through assistance.",
    ),
    (224, -80, 20, "Derecho de trabajadores a huelga.", "Workers' right to strike."),
    (255, -90, 10, "Libertad religiosa explícita.", "Explicit religious freedom."),
    (277, -80, 20, "Banca, minas y monopolios públicos.", "Public banks, mines and monopolies."),
]
CONSERVATIVES = [
    (
        35,
        55,
        25,
        "Conservación institucional y reforma de mercado.",
        "Institutional conservation and market reform.",
    ),
    (
        36,
        30,
        30,
        "Reducir intervención, mantener autoridad estatal.",
        "Reduce intervention, retain state authority.",
    ),
    (
        37,
        -65,
        20,
        "Empresa privada y reversión de nacionalizaciones.",
        "Private enterprise and reversal of nationalisation.",
    ),
    (
        38,
        40,
        30,
        "Familia, orden y responsabilidad individual.",
        "Family, order and individual responsibility.",
    ),
    (41, -90, 10, "Parlamento y Estado de derecho.", "Parliament and the rule of law."),
    (45, -65, 20, "Competencia con economía mixta.", "Competition within a mixed economy."),
    (
        51,
        -65,
        20,
        "Acceso a propiedad de viviendas y acciones.",
        "Wider ownership of homes and shares.",
    ),
    (
        52,
        45,
        25,
        "Reducción impositiva manteniendo servicios sociales.",
        "Tax cuts while retaining social services.",
    ),
    (
        55,
        -40,
        30,
        "Compromiso con el NHS y provisión mixta.",
        "Commitment to the NHS and mixed provision.",
    ),
    (
        67,
        -70,
        20,
        "Cooperación con aliados y Comunidad Europea.",
        "Cooperation with allies and European Community.",
    ),
    (86, -65, 20, "Mercados y reducción de controles.", "Markets and fewer controls."),
    (87, -65, 20, "Extensión de propiedad individual.", "Extension of individual ownership."),
    (
        94,
        -55,
        25,
        "Disciplina monetaria y menor endeudamiento.",
        "Monetary discipline and lower borrowing.",
    ),
    (
        223,
        45,
        25,
        "Negociación salarial responsable descentralizada.",
        "Responsible decentralised wage bargaining.",
    ),
    (
        224,
        35,
        30,
        "Restricción de huelgas y piquetes secundarios.",
        "Restrictions on strikes and secondary picketing.",
    ),
    (
        242,
        -85,
        15,
        "Venta de viviendas municipales a inquilinos.",
        "Sale of council houses to tenants.",
    ),
    (
        277,
        65,
        20,
        "Reversión de nacionalizaciones industriales.",
        "Reversal of industrial nationalisation.",
    ),
]
FUERO = [
    (
        35,
        85,
        15,
        "Orden nacionalcatólico y continuidad autoritaria.",
        "National-Catholic order and authoritarian continuity.",
    ),
    (
        36,
        -85,
        15,
        "Derechos subordinados a principios del Estado.",
        "Rights subordinated to state principles.",
    ),
    (
        37,
        30,
        35,
        "Propiedad privada con subordinación social.",
        "Private property subordinated to social interests.",
    ),
    (
        38,
        90,
        10,
        "Religión oficial y jerarquía familiar.",
        "Official religion and family hierarchy.",
    ),
    (
        40,
        -90,
        10,
        "Representación orgánica, sin pluralismo electoral.",
        "Organic representation, without electoral pluralism.",
    ),
    (
        51,
        -30,
        30,
        "Propiedad reconocida con función social.",
        "Property recognised with a social function.",
    ),
    (59, 85, 15, "Culto público exclusivamente católico.", "Exclusively Catholic public worship."),
    (
        71,
        -85,
        15,
        "Garantías suspendibles por el gobierno.",
        "Guarantees suspendable by the government.",
    ),
    (81, -65, 25, "Confesionalidad católica del Estado.", "Catholic confessional state."),
    (
        129,
        85,
        15,
        "Expresión limitada por principios del régimen.",
        "Expression limited by regime principles.",
    ),
    (
        157,
        70,
        25,
        "Reunión subordinada al marco del régimen.",
        "Assembly subordinated to the regime framework.",
    ),
    (
        255,
        85,
        15,
        "Restricción del culto público no católico.",
        "Restriction of non-Catholic public worship.",
    ),
]
SOUTH_AFRICA = [
    (
        35,
        -65,
        25,
        "Orden constitucional que desmantela discriminación.",
        "Constitutional order dismantling discrimination.",
    ),
    (
        36,
        -10,
        35,
        "Estado limitado por derechos exigibles.",
        "State constrained by enforceable rights.",
    ),
    (
        37,
        15,
        35,
        "Actividad privada y deberes sociales estatales.",
        "Private activity and state social duties.",
    ),
    (
        38,
        -85,
        15,
        "Igualdad por sexo, raza y orientación.",
        "Equality by sex, race and orientation.",
    ),
    (
        40,
        60,
        25,
        "Participación electoral libre y universal.",
        "Free universal electoral participation.",
    ),
    (
        41,
        -95,
        5,
        "Derechos vinculantes y tutela judicial.",
        "Binding rights and judicial protection.",
    ),
    (
        51,
        -20,
        35,
        "Propiedad protegida; expropiación reglada.",
        "Protected property; regulated expropriation.",
    ),
    (
        57,
        -90,
        10,
        "Igualdad y medidas contra discriminación.",
        "Equality and anti-discrimination measures.",
    ),
    (59, -95, 5, "Libertad religiosa constitucional.", "Constitutional religious freedom."),
    (62, -75, 25, "Protección de lengua y cultura.", "Language and cultural protection."),
    (
        87,
        -15,
        35,
        "Propiedad protegida junto a reforma agraria.",
        "Protected property alongside land reform.",
    ),
    (
        129,
        -65,
        25,
        "Expresión protegida con límites específicos.",
        "Protected expression with specific limits.",
    ),
    (
        157,
        -80,
        20,
        "Reunión pacífica y sin armas protegida.",
        "Protected peaceful and unarmed assembly.",
    ),
    (224, -70, 25, "Derecho constitucional de huelga.", "Constitutional right to strike."),
    (
        254,
        -95,
        5,
        "Prohibición de discriminar por orientación sexual.",
        "Ban on sexual-orientation discrimination.",
    ),
    (255, -95, 5, "Creencia y práctica religiosa libres.", "Free religious belief and practice."),
]


def main() -> None:
    path = FIXTURES / "13_connected_catalogue.json"
    data = json.loads(path.read_text())
    if data.get("profiles"):
        raise SystemExit(
            "Initial profile seeding already performed; edit the reviewed profiles instead"
        )
    entities = {e["name_en"]: e for e in data["entities"]}
    axes = {
        r["pk"]: r["fields"]["uuid"].replace("-", "")
        for r in json.loads((FIXTURES / "03_axes.json").read_text())
        if r["model"] == "ideology.ideologyaxis"
    }
    additions = [
        (
            "Congreso Nacional Africano",
            "African National Congress",
            "organizacion",
            "Organización política sudafricana. Su Carta de la Libertad de 1955 es un programa histórico concreto, distinto de sus gobiernos posteriores.",
            "South African political organisation. Its 1955 Freedom Charter is a specific historical programme, distinct from its later governments.",
        ),
        (
            "Movimiento antiapartheid sudafricano",
            "Internal resistance to apartheid",
            "movimiento",
            "Movilización plural contra la segregación racial en Sudáfrica. El perfil del Congreso del Pueblo recoge la plataforma común de 1955, no todas las estrategias del movimiento.",
            "Plural resistance to racial segregation in South Africa. The Congress of the People profile represents the common 1955 platform, not every movement strategy.",
        ),
        (
            "Margaret Thatcher",
            "Margaret Thatcher",
            "figura",
            "Política conservadora británica. Su programa de 1979 se distingue de las políticas efectivamente aplicadas en sus gobiernos posteriores.",
            "British Conservative politician. Her 1979 programme is distinct from policies implemented by her later governments.",
        ),
        (
            "Sudáfrica democrática",
            "Democratic South Africa",
            "regimen",
            "Orden democrático sudafricano posterior al apartheid. El perfil de 1996–1999 describe instituciones y garantías jurídicas, no presupone la realización material de todos los derechos sociales.",
            "South Africa's post-apartheid democratic order. The 1996–1999 profile describes institutions and legal safeguards, without assuming every social right was materially realised.",
        ),
        (
            "Nelson Mandela",
            "Nelson Mandela",
            "figura",
            "Dirigente sudafricano del movimiento antiapartheid y presidente entre 1994 y 1999.",
            "South African anti-apartheid leader and president from 1994 to 1999.",
        ),
    ]
    for args in additions:
        if args[1] not in entities:
            entity = make_entity(*args)
            data["entities"].append(entity)
            entities[args[1]] = entity
    data["sources"] = [
        {
            "uuid": name,
            "title": title,
            "url": url,
            "publisher": publisher,
            "accessed": "2026-09-14",
            "locator": locator,
        }
        for name, title, url, publisher, locator in SOURCES
    ]
    definitions = [
        (
            "Classical Liberalism",
            "Principios de Locke",
            "Lockean principles",
            1689,
            1689,
            "locke",
            LOCKE,
            "general",
        ),
        ("Marxism", "Manifiesto de 1848", "1848 Manifesto", 1848, 1848, "marx", MARX, "general"),
        (
            "African National Congress",
            "Carta de la Libertad",
            "Freedom Charter",
            1955,
            1955,
            "charter",
            CHARTER,
            "general",
        ),
        (
            "Internal resistance to apartheid",
            "Congreso del Pueblo",
            "Congress of the People",
            1955,
            1955,
            "charter",
            CHARTER,
            "general",
        ),
        (
            "Conservative Party (UK)",
            "Programa electoral de 1979",
            "1979 election programme",
            1979,
            1979,
            "thatcher",
            CONSERVATIVES,
            "general",
        ),
        (
            "Margaret Thatcher",
            "Candidatura de 1979",
            "1979 candidacy",
            1979,
            1979,
            "thatcher",
            CONSERVATIVES,
            "general",
        ),
        (
            "Francoist Spain",
            "Instituciones del Fuero de 1945",
            "Institutions under the 1945 Fuero",
            1945,
            1945,
            "fuero",
            FUERO,
            "general",
        ),
        (
            "Democratic South Africa",
            "Orden constitucional de 1996–1999",
            "1996–1999 constitutional order",
            1996,
            1999,
            "constitution",
            SOUTH_AFRICA,
            "general",
        ),
        (
            "Suffragism",
            "Seneca Falls: derechos civiles",
            "Seneca Falls: civil rights",
            1848,
            1848,
            "sentiments",
            [
                (35, -85, 15, "Igualdad política de las mujeres.", "Political equality for women."),
                (
                    38,
                    -90,
                    10,
                    "Ruptura con subordinación jurídica femenina.",
                    "Break with women's legal subordination.",
                ),
                (
                    51,
                    -50,
                    25,
                    "Derecho femenino a propiedad y salario.",
                    "Women's rights to property and earnings.",
                ),
                (71, 60, 30, "Participación en creación de leyes.", "Participation in lawmaking."),
                (
                    87,
                    -50,
                    25,
                    "Propiedad independiente de las mujeres.",
                    "Independent property ownership for women.",
                ),
            ],
            "thematic",
        ),
        (
            "Nelson Mandela",
            "Declaración de Rivonia",
            "Rivonia statement",
            1964,
            1964,
            "mandela",
            [
                (
                    35,
                    -90,
                    10,
                    "Sociedad democrática sin dominación racial.",
                    "Democratic society without racial domination.",
                ),
                (
                    38,
                    -90,
                    10,
                    "Iguales oportunidades y convivencia.",
                    "Equal opportunities and coexistence.",
                ),
                (
                    57,
                    -95,
                    5,
                    "Rechazo de dominación blanca y negra.",
                    "Rejection of white and black domination.",
                ),
            ],
            "thematic",
        ),
    ]
    data["profiles"] = []
    for name, es, en, start, end, source, positions, scope in definitions:
        entity = entities[name]
        entity["status"] = "published"
        entity["source_ids"] = sorted({*entity.get("source_ids", []), source})
        # Explicit editorial review of each document; matching shared platforms is documented,
        # not inherited along an entity relationship.
        values = [
            {
                "axis_uuid": axes[pk],
                "status": "numeric",
                "value": value,
                "margin_left": margin,
                "margin_right": margin,
                "source_ids": [source],
                "justification_es": why_es,
                "justification_en": why_en,
            }
            for pk, value, margin, why_es, why_en in positions
        ]
        sources = [source, "thatcher-launch"] if name == "Margaret Thatcher" else [source]
        profile = {
            "uuid": uuid5(NAMESPACE_URL, f"atlas-profile/{entity['uuid']}/{en}").hex,
            "entity_uuid": entity["uuid"],
            "name_es": es,
            "name_en": en,
            "period_start": start,
            "period_end": end,
            "editorial_version": "documentary-1",
            "status": "published",
            "scope": scope,
            "scope_axis_uuids": [v["axis_uuid"] for v in values] if scope == "thematic" else [],
            "scope_label_es": "Derechos civiles" if scope == "thematic" else "",
            "scope_label_en": "Civil rights" if scope == "thematic" else "",
            "interpretation_es": "Estimación editorial situada en la escala de cada pregunta: ±90 compromiso casi íntegro con un polo, ±65 orientación fuerte, ±30 preferencia parcial. 0 combinación. Los márgenes expresan incertidumbre interpretativa, no probabilidad estadística. Solo cubre el documento y periodo indicados. Las preguntas omitidas carecen de evidencia suficiente. No significan neutralidad.",
            "interpretation_en": "Editorial estimate on each question's scale: ±90 near-total commitment to one pole, ±65 strong orientation, ±30 partial preference. 0 a combination. Margins express interpretive uncertainty, not statistical probability. Limited to the stated document and period. Omitted questions lack sufficient evidence and do not indicate neutrality.",
            "source_ids": sources,
            "positions": values,
        }
        data["profiles"].append(profile)
    # Two stages of the same figure, with their own document and explicit differences.
    # Later stages are not manufactured from early ones; they require their own review.
    relations = [
        ("Classical Liberalism", "Liberalism", "current_of", "locke"),
        ("Conservative Party (UK)", "Margaret Thatcher", "led_by", "thatcher"),
        (
            "Internal resistance to apartheid",
            "African National Congress",
            "advocated_by",
            "charter",
        ),
        ("Internal resistance to apartheid", "Nelson Mandela", "advocated_by", "mandela"),
    ]
    data["relations"] = [
        {
            "uuid": identifier(a + kind + b),
            "source_uuid": entities[a]["uuid"],
            "target_uuid": entities[b]["uuid"],
            "relation_type": kind,
            "source_ids": [source],
            "status": "published",
        }
        for a, b, kind, source in relations
    ]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    candidates_path = ROOT / "content/editorial/wikipedia-candidates.json"
    candidates = json.loads(candidates_path.read_text())
    for args in additions:
        name = args[1]
        title = (
            "History of South Africa (1994–present)" if name == "Democratic South Africa" else name
        )
        entity = entities[name]
        if not any(c["uuid"] == entity["uuid"] for c in candidates):
            candidates.append(
                {
                    "uuid": entity["uuid"],
                    "language": "en",
                    "title": title,
                    "expected": "person"
                    if entity["entity_type"] == "figura"
                    else entity["entity_type"],
                }
            )
    candidates_path.write_text(json.dumps(candidates, ensure_ascii=False, indent=2) + "\n")
    print(f"Wrote {len(data['profiles'])} independently sourced profiles")


if __name__ == "__main__":
    main()
