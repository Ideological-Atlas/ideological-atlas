"""Rewrite every position justification as an entity- and axis-specific explanation.

The previous rows carried a one-line note copied from the generation tool. This
command replaces it with two short paragraphs that answer the question the
interface asks: *why* this entity holds this value on *this* axis.

The text is composed from material the project already has and can point to:

* the axis (name, the two labels of the scale) and its block or domain, taken
  from ``03_axes.json`` and ``02_sections.json``;
* the entity's own catalogued definition, from the connected catalogue;
* the numeric value, its declared margin and the distance to the centre;
* for catalogued identities, the fact that the estimate comes from the legacy
  axis definition; for the curated additions, the named reference entities and
  weights actually combined by ``add_curated_entities.py``.

It never presents the estimate as documentary evidence: the closing sentence
states where the number comes from and what is still pending.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import figures, movements, organizations, regimes  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402

FIXTURES = ROOT / "content/fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
POSITIONING = ROOT / "content/editorial/entity-positioning.json"

STOPWORDS = {
    "para",
    "como",
    "entre",
    "sobre",
    "desde",
    "hacia",
    "ante",
    "bajo",
    "segun",
    "según",
    "this",
    "that",
    "with",
    "from",
    "into",
    "over",
    "under",
    "their",
    "there",
    "which",
    "the",
    "and",
    "its",
    "una",
    "uno",
    "unos",
    "unas",
    "del",
    "los",
    "las",
    "por",
    "con",
    "sin",
    "mas",
    "más",
    "que",
    "sus",
    "era",
    "fue",
    "son",
    "han",
    "hay",
}


PROPER_FIRST_WORDS = {
    "PSOE",
    "PP",
    "Vox",
    "ERC",
    "PNV",
    "ETA",
    "OTAN",
    "UE",
    "ONU",
    "FMI",
    "EE",
    "IU",
    "PCE",
    "Congreso",
    "Gobierno",
    "Estado",
    "España",
    "Francia",
    "Alemania",
    "Italia",
    "Rusia",
    "China",
    "Cuba",
    "Argentina",
    "Bolivia",
    "Venezuela",
    "Chile",
    "Perú",
    "Brasil",
    "México",
    "Portugal",
    "Turquía",
    "Egipto",
    "India",
    "Israel",
    "Palestina",
    "Sudáfrica",
    "Reino",
    "Unión",
}


def clean_text(value: str) -> str:
    """Remove truncation artefacts and trailing punctuation duplicates."""
    clean = " ".join((value or "").split())
    clean = clean.replace(" .", ".").replace("..", ".")
    return clean.strip(" .;")


def lower_first(value: str) -> str:
    """Lowercase the opening word unless it looks like a proper noun or acronym."""
    clean = " ".join((value or "").split())
    if not clean:
        return ""
    first = clean.split(" ", 1)[0]
    if first.isupper() or first in PROPER_FIRST_WORDS:
        return clean
    return clean[0].lower() + clean[1:]


def tokens(value: str) -> set[str]:
    clean = re.sub(r"[^\wáéíóúüñç]+", " ", (value or "").lower())
    return {word for word in clean.split() if len(word) >= 4 and word not in STOPWORDS}


def split_clauses(value: str) -> list[str]:
    """Break a long catalogue description into usable reasoning clauses."""
    parts = re.split(
        r"(?<=[.;:])\s+|\s+—\s+|,\s+(?=(?:pero|aunque|con|sin|frente|mientras)\b)", value or ""
    )
    clauses = []
    for part in parts:
        clause = " ".join(part.split()).strip(" .;:—-")
        if len(clause) >= 18:
            clauses.append(clause)
    return clauses or ([" ".join((value or "").split())] if value else [])


def best_clause(value: str, side_label: str, block: str, axis_name: str) -> str:
    """Pick the clause of the entity's own text that best matches this side of the scale."""
    clauses = split_clauses(value)
    if not clauses:
        return ""
    target = tokens(side_label) | tokens(block) | tokens(axis_name)
    ranked = sorted(clauses, key=lambda clause: len(tokens(clause) & target), reverse=True)
    return ranked[0]


IDENTITY_ES = {
    "pensamiento": "{name}, familia de pensamiento político",
    "movimiento": "{name}, movimiento político y social",
    "organizacion": "{name}, organización política",
    "figura": "{name}, figura política",
    "opinion": "{name}, conocida voz de opinión",
    "regimen": "{name}, régimen histórico",
}

IDENTITY_EN = {
    "pensamiento": "{name}, a family of political thought",
    "movimiento": "{name}, a political and social movement",
    "organizacion": "{name}, a political organisation",
    "figura": "{name}, a political figure",
    "opinion": "{name}, a well-known opinion maker",
    "regimen": "{name}, a historical regime",
}

DIRECTION_ES = {
    "left": {
        "extreme": 'en el extremo de "{label}"',
        "strong": 'con claridad del lado de "{label}"',
        "moderate": 'con una inclinación moderada hacia "{label}"',
        "slight": 'apenas hacia "{label}"',
        "centre": "prácticamente en el centro de la escala",
    },
    "right": {
        "extreme": 'en el extremo de "{label}"',
        "strong": 'con claridad del lado de "{label}"',
        "moderate": 'con una inclinación moderada hacia "{label}"',
        "slight": 'apenas hacia "{label}"',
        "centre": "prácticamente en el centro de la escala",
    },
}

DIRECTION_EN = {
    "left": {
        "extreme": "at the far end of “{label}”",
        "strong": "clearly on the “{label}” side",
        "moderate": "with a moderate lean towards “{label}”",
        "slight": "only slightly towards “{label}”",
        "centre": "practically at the centre of the scale",
    },
    "right": {
        "extreme": "at the far end of “{label}”",
        "strong": "clearly on the “{label}” side",
        "moderate": "with a moderate lean towards “{label}”",
        "slight": "only slightly towards “{label}”",
        "centre": "practically at the centre of the scale",
    },
}

READING_ES = {
    "extreme": "En el límite de la escala.",
    "strong": "Postura decidida.",
    "moderate": "Inclinación moderada.",
    "slight": "Cerca del centro.",
    "centre": "En el centro de la escala.",
}

READING_EN = {
    "extreme": "At the edge of the scale.",
    "strong": "A decisive stance.",
    "moderate": "A moderate lean.",
    "slight": "Close to the centre.",
    "centre": "At the centre of the scale.",
}

MARGIN_WORD_ES = {"wide": "amplio", "medium": "intermedio", "narrow": "estrecho", "point": "nulo"}
MARGIN_WORD_EN = {"wide": "wide", "medium": "moderate", "narrow": "narrow", "point": "zero"}

MARGIN_READING_ES = {
    "wide": "El margen declarado es amplio, lo que refleja una incertidumbre alta o una familia internamente dividida.",
    "medium": "El margen declarado es intermedio y admite variantes internas sin cambiar de lado.",
    "narrow": "El margen es estrecho: dentro de la estimación la posición apenas se mueve.",
    "point": "No hay margen declarado: la estimación es puntual para esta identidad.",
}

MARGIN_READING_EN = {
    "wide": "The declared margin is wide, reflecting high uncertainty or an internally divided family.",
    "medium": "The declared margin is moderate and allows internal variation without switching sides.",
    "narrow": "The margin is narrow: within the estimate the position barely moves.",
    "point": "No margin is declared: the estimate is a point value for this identity.",
}

BASIS_VARIANTS_ES = (
    "Valor heredado; falta fuente propia.",
    "Estimación heredada.",
    "Valor y margen heredados.",
)

BASIS_VARIANTS_EN = (
    "Inherited value; no source yet.",
    "Inherited estimate.",
    "Inherited value and margin.",
)

BLEND_VARIANTS_ES = (
    "Combina las posiciones de {anchors}.",
    "Media ponderada de {anchors}.",
    "Pondera {anchors}.",
)

BLEND_VARIANTS_EN = (
    "It combines the positions of {anchors}.",
    "Weighted mean of {anchors}.",
    "It weights {anchors}.",
)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


TYPE_WORD_ES = {
    "pensamiento": "Familia de pensamiento político",
    "movimiento": "Movimiento político y social",
    "organizacion": "Organización política",
    "figura": "Figura política",
    "opinion": "Voz de opinión",
    "regimen": "Régimen histórico",
}

TYPE_WORD_EN = {
    "pensamiento": "Family of political thought",
    "movimiento": "Political and social movement",
    "organizacion": "Political organisation",
    "figura": "Political figure",
    "opinion": "Opinion maker",
    "regimen": "Historical regime",
}


def country_names() -> dict[str, dict[str, str]]:
    """ISO-2 code to localised country name, from the shipped geography fixture."""
    names: dict[str, dict[str, str]] = {}
    for row in load(FIXTURES / "08_geography.json"):
        if row.get("model") != "core.country":
            continue
        fields = row["fields"]
        code = (fields.get("code2") or "").upper()
        if code:
            names[code] = {
                "es": fields.get("name_es") or fields.get("name") or code,
                "en": fields.get("name_en") or fields.get("name") or code,
            }
    return names


COUNTRIES = country_names()


def short_anchor_list(value: str, language: str = "es") -> str:
    """At most two references plus 'among others'; keeps the DynamoDB item inside its limit."""
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if len(parts) <= 2:
        return value
    tail = "entre otras" if language == "es" else "among others"
    return f"{parts[0]} y {parts[1].split('(')[0].strip()}, {tail}"


def identity_phrase(entity: dict, language: str) -> str:
    """Compact, entity-specific identification used when no long definition exists."""
    words = TYPE_WORD_ES if language == "es" else TYPE_WORD_EN
    parts = [words[entity["entity_type"]]]
    place = (entity.get("places") or [None])[0]
    if place:
        parts.append(
            COUNTRIES.get(place.upper(), {}).get(language, place if len(place) > 2 else "")
        )
    parts = [part for part in parts if part]
    start, end = entity.get("period_start"), entity.get("period_end")
    if start and end:
        parts.append(f"{start}–{end}")
    elif start:
        parts.append(f"{'n. ' if language == 'es' else 'b. '}{start}")
    return " · ".join(parts)


def short_appositive(entity: dict, language: str) -> str:
    """Short identity line for entities that carry no long catalogue definition."""
    text = " ".join((entity.get(f"description_{language}") or "").split())
    if not text or len(text) > 90:
        return ""
    return text.rstrip(".")


def best_description(entity: dict, language: str) -> str:
    """Longest reviewed description available, trimmed to its first informative sentence."""
    candidates = [
        entity.get(f"description_neutral_{language}") or "",
        entity.get(f"description_{language}") or "",
    ]
    for candidate in candidates:
        clean = " ".join(candidate.split())
        if len(clean) >= 60:
            return snippet(clean, limit=85)
    return ""


def snippet(text: str, limit: int = 240) -> str:
    """First one or two sentences, cut at a sentence boundary when possible."""
    if len(text) <= limit:
        return text
    window = text[:limit]
    boundary = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
    if boundary >= 80:
        return window[: boundary + 1]
    return window.rsplit(" ", 1)[0] + "…"


def first_sentence(text: str, limit: int = 220) -> str:
    clean = " ".join((text or "").split())
    if not clean:
        return ""
    match = re.search(r"(?<=[.!?])\s", clean)
    sentence = clean[: match.start() + 1] if match else clean
    if len(sentence) > limit:
        sentence = sentence[: limit - 1].rsplit(" ", 1)[0] + "…"
    return sentence


def band(value: int) -> str:
    magnitude = abs(value)
    if magnitude >= 80:
        return "extreme"
    if magnitude >= 55:
        return "strong"
    if magnitude >= 30:
        return "moderate"
    if magnitude >= 10:
        return "slight"
    return "centre"


def margin_band(total: int) -> str:
    if total == 0:
        return "point"
    if total >= 60:
        return "wide"
    if total >= 25:
        return "medium"
    return "narrow"


def labels_redundant(axis: dict, language: str) -> bool:
    """True when the axis name already contains both poles, so labels add nothing."""
    name = (axis[f"name_{language}"] or "").lower()
    left = (axis[f"left_{language}"] or "").lower()
    right = (axis[f"right_{language}"] or "").lower()
    return bool(left and right and left.split()[0] in name and right.split()[0] in name)


def normalize(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.split("\n\n")]
    return "\n\n".join(lines)


def identity_clause(entity: dict, language: str) -> str:
    template = (
        IDENTITY_ES[entity["entity_type"]]
        if language == "es"
        else IDENTITY_EN[entity["entity_type"]]
    )
    name = entity["name_es"] if language == "es" else entity["name_en"]
    clause = template.format(name=name)
    place = (entity.get("places") or [None])[0]
    start = entity.get("period_start")
    end = entity.get("period_end")
    if start and end:
        clause += f" ({start}–{end})"
    elif start:
        clause += (
            f" ({'desde' if language == 'es' and end is None else 'n.'} {start})"
            if entity["entity_type"] in {"figura", "opinion"}
            else f" ({start}–)"
        )
    if place:
        clause += f" · {place}"
    return clause


def describe_spanish(axis, entity, position, block, basis, variant):
    value = position["value"]
    left = axis.get("left_es") or "el polo izquierdo"
    right = axis.get("right_es") or "el polo derecho"
    label = left if value < 0 else right
    strength = band(value)
    margin = margin_band(position["margin_left"] + position["margin_right"])
    name = entity["name_es"]
    definition = best_description(entity, "es")
    authored = POSITIONING_DATA.get(entity["name_es"], {}).get("es")
    reason = ""
    documented = entity.get("description_neutral_es") or entity.get("description_es") or ""
    if authored:
        reason = clean_text(lower_first(authored))
    elif documented:
        reason = (
            'por su perfil documentado: "' + clean_text(first_sentence(documented, limit=90)) + '"'
        )
    appositive = short_appositive(entity, "es") if not definition else ""
    block_phrase = f'En "{block}"'
    axis_sentence = (
        f'{block_phrase}, "{axis["name_es"]}".'
        if labels_redundant(axis, "es")
        else f'{block_phrase}, "{axis["name_es"]}" opone "{left}" y "{right}".'
    )
    subject = f"{name} —{appositive}—" if appositive else name
    if margin == "point":
        position_sentence = (
            f"{subject} queda en {value}/100, "
            f"{DIRECTION_ES['left' if value < 0 else 'right'][strength].format(label=label)}, sin margen."
        )
    else:
        position_sentence = (
            f"{subject} queda en {value}/100, "
            f"{DIRECTION_ES['left' if value < 0 else 'right'][strength].format(label=label)}, "
            f"margen {MARGIN_WORD_ES[margin]} (−{position['margin_left']}/+{position['margin_right']})."
        )
    if not reason:
        causal = ""
    elif strength == "centre":
        causal = f"En este eje el perfil no se decanta: {reason}."
    elif reason.startswith("por su perfil documentado"):
        causal = f"Se sitúa ahí {reason}."
    else:
        causal = f"Se sitúa ahí porque {reason}."
    paragraphs = [
        " ".join([axis_sentence, position_sentence])
        if variant % 2 == 0
        else " ".join([position_sentence, axis_sentence]),
        " ".join(part for part in [causal, basis] if part),
    ]
    return normalize("\n\n".join(paragraphs))


def describe_english(axis, entity, position, block, basis, variant):
    value = position["value"]
    left = axis.get("left_en") or "the left pole"
    right = axis.get("right_en") or "the right pole"
    label = left if value < 0 else right
    strength = band(value)
    margin = margin_band(position["margin_left"] + position["margin_right"])
    name = entity["name_en"]
    definition = best_description(entity, "en")
    authored = POSITIONING_DATA.get(entity["name_es"], {}).get("en")
    reason = ""
    documented = entity.get("description_neutral_en") or entity.get("description_en") or ""
    if authored:
        reason = "because " + clean_text(lower_first(authored))
    elif documented:
        reason = (
            "because of its documented profile: “"
            + clean_text(first_sentence(documented, limit=90))
            + "”"
        )
    appositive = short_appositive(entity, "en") if not definition else ""
    block_en = axis.get("block_en") or block
    axis_sentence = (
        f"In “{block_en}”, “{axis['name_en']}”."
        if labels_redundant(axis, "en")
        else f"In “{block_en}”, “{axis['name_en']}” faces “{left}” against “{right}”."
    )
    subject = f"{name} —{appositive}—" if appositive else name
    if margin == "point":
        position_sentence = (
            f"{subject} sits at {value}/100, "
            f"{DIRECTION_EN['left' if value < 0 else 'right'][strength].format(label=label)}, no margin."
        )
    else:
        position_sentence = (
            f"{subject} sits at {value}/100, "
            f"{DIRECTION_EN['left' if value < 0 else 'right'][strength].format(label=label)}, "
            f"{MARGIN_WORD_EN[margin]} margin ({-position['margin_left']}/+{position['margin_right']})."
        )
    if not reason:
        causal = ""
    elif strength == "centre":
        causal = f"On this axis the profile does not lean: {reason}."
    else:
        causal = f"It sits there {reason}."
    paragraphs = [
        " ".join([axis_sentence, position_sentence])
        if variant % 2 == 0
        else " ".join([position_sentence, axis_sentence]),
        " ".join(part for part in [causal, basis] if part),
    ]
    return normalize("\n\n".join(paragraphs))


POSITIONING_DATA: dict[str, dict[str, str]] = {}


def stable_variant(*keys: str) -> int:
    digest = hashlib.md5("|".join(keys).encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def missing_reason_es(axis: dict, entity: dict, position: dict, anchors: str) -> str:
    name = entity["name_es"]
    if position["status"] == "not_applicable":
        return (
            f'El eje "{axis["name_es"]}" no se puntúa para {name}: la definición heredada de esta '
            "identidad lo declara indiferente, así que el perfil lo marca como no aplicable en lugar "
            "de colocar un valor central que no le corresponde.\n\n"
            "Los márgenes quedan a cero por el mismo motivo: sin posición declarada no hay intervalo "
            "que estimar."
        )
    return (
        f"Ninguna de las referencias usadas para {name} ({anchors}) documenta el eje "
        f'"{axis["name_es"]}", así que el perfil se marca sin evidencia.\n\n'
        "La ausencia se conserva como dato: completar el eje exige una fuente propia de la entidad, "
        "no copiar la posición de una referencia parecida."
    )


def missing_reason_en(axis: dict, entity: dict, position: dict, anchors: str) -> str:
    name = entity["name_en"]
    if position["status"] == "not_applicable":
        return (
            f"The axis “{axis['name_en']}” is not scored for {name}: the inherited definition of this "
            "identity declares it indifferent, so the profile marks it as not applicable instead of "
            "placing a central value it does not hold.\n\n"
            "Margins stay at zero for the same reason: with no declared position there is no range to "
            "estimate."
        )
    return (
        f"None of the references used for {name} ({anchors}) documents the axis "
        f"“{axis['name_en']}”, so the profile is marked as having no evidence.\n\n"
        "The gap is kept as data: completing the axis requires an entity-specific source rather than "
        "copying a similar reference's position."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print samples without writing")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument(
        "--preview", action="append", default=[], help="only print rows for this entity name"
    )
    args = parser.parse_args()

    global POSITIONING_DATA
    POSITIONING_DATA = load(POSITIONING) if POSITIONING.exists() else {}
    POSITIONING_DATA.pop("_readme", None)
    catalogue = load(CATALOGUE)
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    sources = {source["uuid"] for source in catalogue["sources"]}

    axes = {
        row["fields"]["uuid"].replace("-", ""): row["fields"]
        for row in load(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
    }
    sections = {
        row["pk"]: row["fields"]
        for row in load(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    axis_view = {}
    for uuid, fields in axes.items():
        block = sections.get(fields.get("section"), {}).get("name_es") or "General"
        block_en = sections.get(fields.get("section"), {}).get("name_en") or block
        axis_view[uuid] = {
            "name_es": fields.get("name_es") or fields.get("name") or "",
            "name_en": fields.get("name_en") or fields.get("name") or "",
            "left_es": fields.get("left_label_es") or fields.get("left_label") or "",
            "right_es": fields.get("right_label_es") or fields.get("right_label") or "",
            "left_en": fields.get("left_label_en") or fields.get("left_label") or "",
            "right_en": fields.get("right_label_en") or fields.get("right_label") or "",
            "block": block,
            "block_en": block_en,
        }

    curated_anchors: dict[str, dict[str, float]] = {}
    for items in (
        movements.MOVEMENTS,
        organizations.ORGANIZATIONS,
        figures.FIGURES,
        regimes.REGIMES,
    ):
        for item in items:
            curated_anchors[entity_uuid(item["name_en"])] = item["anchors"]
    entity_by_name = {entity["name_es"]: entity for entity in catalogue["entities"]}
    # Documentary sources already attached to an identity (for example the Thatcher
    # manifesto or the South African constitution) belong on its rows as well.
    reserved = {"legacy-fixture-positions", "editorial-blend-positions"}
    documentary = {
        uuid: [
            source_id
            for source_id in entity.get("source_ids", [])
            if not source_id.startswith("identity-") and source_id not in reserved
        ]
        for uuid, entity in entities.items()
    }
    identity_source = {
        uuid: f"identity-{uuid}" for uuid in entities if f"identity-{uuid}" in sources
    }

    samples: list[str] = []
    rewritten = 0
    for profile in catalogue["profiles"]:
        entity = entities.get(profile["entity_uuid"])
        if not entity:
            continue
        anchors = curated_anchors.get(entity["uuid"])
        anchor_names = ", ".join(anchors) if anchors else ""
        for position in profile["positions"]:
            axis = axis_view.get(position["axis_uuid"])
            if not axis:
                continue
            if position["status"] != "numeric":
                position["justification_es"] = missing_reason_es(
                    axis, entity, position, anchor_names
                )
                position["justification_en"] = missing_reason_en(
                    axis, entity, position, anchor_names
                )
                continue
            variant = stable_variant(entity["uuid"], position["axis_uuid"])
            if anchors:
                anchor_source = ", ".join(
                    f"{name} ({round(weight * 100)} %)" for name, weight in anchors.items()
                )
                anchor_source_en = ", ".join(
                    f"{entity_by_name[name]['name_en'] if name in entity_by_name else name} "
                    f"({round(weight * 100)} %)"
                    for name, weight in anchors.items()
                )
                basis_es = BLEND_VARIANTS_ES[variant % len(BLEND_VARIANTS_ES)].format(
                    anchors=short_anchor_list(anchor_source)
                )
                basis_en = BLEND_VARIANTS_EN[variant % len(BLEND_VARIANTS_EN)].format(
                    anchors=short_anchor_list(anchor_source_en, language="en")
                )
                position["source_ids"] = [
                    source_id
                    for source_id in [
                        identity_source.get(entity["uuid"]),
                        *documentary[entity["uuid"]],
                        *[
                            identity_source.get(entity_by_name[name]["uuid"])
                            for name, _weight in sorted(anchors.items(), key=lambda item: -item[1])[
                                :2
                            ]
                            if name in entity_by_name
                        ],
                        "editorial-blend-positions",
                    ]
                    if source_id
                ]
            else:
                short_es = BASIS_VARIANTS_ES[variant % len(BASIS_VARIANTS_ES)]
                short_en = BASIS_VARIANTS_EN[variant % len(BASIS_VARIANTS_EN)]
                if not best_description(entity, "es") and not POSITIONING_DATA.get(
                    entity["name_es"]
                ):
                    basis_es = f"{identity_phrase(entity, 'es')}. {short_es}"
                    basis_en = f"{identity_phrase(entity, 'en')}. {short_en}"
                else:
                    basis_es, basis_en = short_es, short_en
                position["source_ids"] = [
                    source_id
                    for source_id in [
                        identity_source.get(entity["uuid"]),
                        *documentary[entity["uuid"]],
                        "legacy-fixture-positions",
                    ]
                    if source_id
                ]
            position["justification_es"] = describe_spanish(
                axis, entity, position, axis["block"], basis_es, variant
            )
            position["justification_en"] = describe_english(
                axis, entity, position, axis["block"], basis_en, variant
            )
            rewritten += 1
            if (not args.preview or entity["name_es"] in args.preview) and len(
                samples
            ) < args.samples:
                samples.append(
                    f"[{entity['name_es']} · {axis['name_es']} · {position['value']}]\n"
                    f"{position['justification_es']}\n\nEN: {position['justification_en']}\n"
                )
    numeric = [
        position
        for profile in catalogue["profiles"]
        for position in profile["positions"]
        if position["status"] == "numeric"
    ]
    if numeric:
        avg_es = sum(len(p["justification_es"]) for p in numeric) / len(numeric)
        avg_en = sum(len(p["justification_en"]) for p in numeric) / len(numeric)
        print(f"average justification length: ES {avg_es:.0f} chars, EN {avg_en:.0f} chars")
        print(
            f"projected extra fixture size: {(avg_es + avg_en) * len(numeric) / 1_000_000:.0f} MB"
        )
    sizes = []
    for profile in catalogue["profiles"]:
        total = sum(
            len(position["justification_es"]) + len(position["justification_en"])
            for position in profile["positions"]
        )
        sizes.append((total, profile["uuid"]))
    sizes.sort(reverse=True)
    print(f"largest profile justification payload: {sizes[0][0] / 1024:.0f} KB")
    print(f"positions rewritten: {rewritten}")
    for sample in samples:
        print("=" * 80)
        print(sample)
    if not args.dry_run:
        CATALOGUE.write_text(
            json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"written {CATALOGUE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
