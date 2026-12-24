"""Generate documented answers and justifications for the public context questions.

Every published profile has to answer the same thirty-five public context
questions (national framework, territorial structure, NATO or EU membership,
Middle East stance, death penalty, language and so on). The answers inherited
from the legacy fixtures are copies of old ideology rows plus keyword
fallbacks, so they are frequently wrong: Ada Colau appeared as
"Sionismo/Pro-Israel". This command decides each question from the entity's own
Wikipedia material, writes a bilingual justification and cites the exact
permitted URL. Questions the material cannot decide are recorded as
``no_evidence`` and hidden by the public API.

The run is resumable: every question is checkpointed under
``content/editorial/context-runs/<provider-model>/`` and skipped on the next
execution. ``--apply`` merges the assembled fixture into the connected
catalogue, replacing the inherited answer with the documented one.

Typical use:

    python backend/scripts/generate_context_assessments.py --check
    python backend/scripts/generate_context_assessments.py \
        --manifest content/editorial/batches/batch-2026-09-15-b.json
    python backend/scripts/generate_context_assessments.py --manifest ... --apply
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from documented_evidence import evidence_reference as cached_evidence_reference
from generate_position_justifications import (
    ACCENTS,
    api_call,
    axis_view,
    clip,
    entity_reference,
    load_env,
    manifest_entities,
    relevant_passages,
    source_uuid,
    wikipedia_fulltext,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
EDITORIAL = ROOT / "content" / "editorial"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
OUTPUT = FIXTURES / "14_context_assessments.json"
RUNS = EDITORIAL / "context-runs"

STATUS_VALUES = {"answered", "not_applicable", "no_evidence"}
LENGTH = {"min": 240, "max": 640, "range": "260 a 520"}
BANNED_JUSTIFICATION = (
    "fixture",
    "legacy",
    "no hay datos",
    "no existen datos",
    "no se dispone de datos",
    "no se puede determinar",
    "insufficient data",
    "no data is available",
    "cannot be determined",
    "como ia",
    "as an ai",
)


def compact(value: str) -> str:
    return value.replace("-", "")


def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def conditioners() -> list[dict]:
    rows = load_json(FIXTURES / "04_conditioners.json")
    result = [
        {**row["fields"], "pk": row["pk"]}
        for row in rows
        if row["model"] == "ideology.ideologyconditioner"
        and row["fields"].get("type") != "axis_range"
        and row["fields"].get("visible") is True
        and not str(row["fields"].get("name_es", "")).startswith("[TEST")
    ]
    return sorted(result, key=lambda item: (item.get("created", ""), compact(item["uuid"])))


def dependency_rules() -> list[dict]:
    rows = load_json(FIXTURES / "04_conditioners.json")
    return [
        row["fields"]
        for row in rows
        if row["model"] == "ideology.ideologyconditionerconditioner"
        and row["fields"].get("active", True)
    ]


def question_order(questions: list[dict], rules: list[dict]) -> list[dict]:
    """Return a stable topological order with prerequisite questions first."""

    questions_by_pk = {question["pk"]: question for question in questions}
    prerequisites = {question["pk"]: set() for question in questions}
    dependants: dict[int, set[int]] = defaultdict(set)
    for rule in rules:
        source = rule.get("conditioner")
        target = rule.get("target_conditioner")
        if source not in questions_by_pk or target not in questions_by_pk:
            continue
        prerequisites[target].add(source)
        dependants[source].add(target)

    def sort_key(pk: int) -> tuple[str, str]:
        question = questions_by_pk[pk]
        return question.get("created", ""), compact(question["uuid"])

    ready = sorted((pk for pk, deps in prerequisites.items() if not deps), key=sort_key)
    ordered: list[dict] = []
    while ready:
        current = ready.pop(0)
        ordered.append(questions_by_pk[current])
        for dependant in sorted(dependants[current], key=sort_key):
            prerequisites[dependant].discard(current)
            if not prerequisites[dependant] and dependant not in {item["pk"] for item in ordered}:
                ready.append(dependant)
        ready.sort(key=sort_key)

    if len(ordered) != len(questions):
        raise ValueError("Context conditioner graph contains a cycle")
    return ordered


def profiles(catalogue: dict) -> list[dict]:
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    identity_path = EDITORIAL / "spain-identity.json"
    identity = (
        json.loads(identity_path.read_text(encoding="utf-8")) if identity_path.exists() else {}
    )
    rows = [
        {
            "profile": profile,
            "entity": entities[profile["entity_uuid"]],
            "identity": identity.get(profile["entity_uuid"], {}),
        }
        for profile in catalogue["profiles"]
        if profile.get("status") == "published"
        and profile["entity_uuid"] in entities
        and entities[profile["entity_uuid"]].get("status") == "published"
    ]
    return sorted(
        rows,
        key=lambda row: (
            row["entity"].get("name_es", ""),
            row["profile"].get("period_start") or -(10**9),
            row["profile"]["uuid"],
        ),
    )


def justification_index() -> dict[str, dict[str, dict]]:
    """Generated axis justifications per profile, when the fixture is available."""
    path = FIXTURES / "14_position_justifications.json"
    if not path.exists():
        return {}
    payload = load_json(path)
    if not isinstance(payload, dict):
        return {}
    index: dict[str, dict[str, dict]] = {}
    for profile in payload.get("profiles", []):
        rows = index.setdefault(profile["profile_uuid"], {})
        for section in profile.get("sections", []):
            for axis_uuid, row in (section.get("axes") or {}).items():
                rows[axis_uuid] = {"es": row.get("es", ""), "en": row.get("en", "")}
    return index


def accepted_values(conditioner: dict) -> list[str]:
    values = conditioner.get("accepted_values_es") or conditioner.get("accepted_values") or []
    return [str(value) for value in values]


NATIONAL_CONTEXT_UUID = "ea9aae1e"


def expected_national_context(entity: dict, conditioner: dict) -> str:
    """Catalogue identity data for the national-framework question.

    The answer is fixed by the entity's places (a Spanish politician cannot be
    framed as British), and every country-specific question hangs from it, so the
    model receives it as the expected value instead of deciding it at random.
    """
    if not compact(conditioner.get("uuid", "")).startswith(NATIONAL_CONTEXT_UUID):
        return ""
    places = {str(place).lower() for place in entity.get("places") or []}
    if places & {"gb", "uk", "reino unido", "gran bretaña"}:
        return "Reino Unido"
    if places & {"es", "españa", "spain"}:
        return "España"
    return "Indiferente"


STOPWORDS = {
    "para",
    "como",
    "este",
    "esta",
    "esto",
    "sobre",
    "entre",
    "desde",
    "hasta",
    "deberia",
    "deberian",
    "consideras",
    "pregunta",
    "opcion",
    "pais",
    "that",
    "this",
    "with",
    "from",
    "should",
    "your",
    "country",
    "question",
    "option",
    "options",
    "acuerdo",
}


def question_terms(conditioner: dict) -> set[str]:
    """Significant words of the question, used to pick the relevant passages."""
    blob = " ".join(
        [
            str(conditioner.get("name_es") or ""),
            str(conditioner.get("name_en") or ""),
            str(conditioner.get("description_es") or ""),
            str(conditioner.get("description_en") or ""),
            *accepted_values(conditioner),
        ]
    )
    clean = blob.lower().translate(ACCENTS)
    return {word for word in re.split(r"\W+", clean) if len(word) >= 4 and word not in STOPWORDS}


# Context question -> axis-name keywords of the same catalogue that document that
# stance. They are passed to the model as the profile's own documented position.
RELATED_AXES: dict[str, tuple[str, ...]] = {
    "cbe736ea": ("libertad de culto", "religión forzada", "religios"),
    "eb59329e": ("secesion", "centralismo", "federalismo", "uninacionalismo"),
    "376f2d19": ("monarquía", "sucesión"),
    "3157691c": ("mancomunidad",),
    "27e5a6a5": ("monarquía vs república", "república"),
    "794e82a6": ("centralismo vs federalismo", "estructura territorial", "federalismo"),
    "96407dea": ("otan",),
    "47a93f3d": ("unión europea",),
    "17ea00be": ("unión europea",),
    "8a49592e": ("moneda común", "soberanía monetaria", "eurozona"),
    "0ec6372f": ("justicia universal", "diplomacia de valores", "intervencionismo"),
    "3e5fad31": ("pena de muerte",),
    "73f5ab8c": ("idioma nacional", "protección lingüística", "idioma único"),
    "0d387fb5": ("jornada laboral",),
    "fe52a076": ("orientación sexual",),
    "669aae9f": ("libertad de culto", "religión forzada"),
    "e4b44f93": ("voto",),
    "82ef2836": ("alcohol",),
    "4ca01aa3": ("tabaco",),
    "604a2247": ("partidos",),
}


def related_axis_keywords(conditioner_uuid: str) -> tuple[str, ...]:
    """Axis keywords mapped to a context question, matched by uuid prefix."""
    compact_uuid = compact(conditioner_uuid)
    for prefix, keywords in RELATED_AXES.items():
        if compact_uuid.startswith(prefix):
            return keywords
    return ()


def axis_range_conditioners() -> dict[int, dict]:
    """Conditioners that are derived from an axis range instead of being asked."""
    rows = load_json(FIXTURES / "04_conditioners.json")
    return {
        row["pk"]: row["fields"]
        for row in rows
        if row["model"] == "ideology.ideologyconditioner"
        and row["fields"].get("type") == "axis_range"
    }


def axis_pk_to_uuid() -> dict[int, str]:
    rows = load_json(FIXTURES / "03_axes.json")
    return {
        row["pk"]: row["fields"]["uuid"].replace("-", "")
        for row in rows
        if row["model"] == "ideology.ideologyaxis"
    }


def axis_context_values(
    profile: dict, ranges: dict[int, dict], pk_to_uuid: dict[int, str]
) -> dict[int, str]:
    """Resolve every axis-range conditioner of one profile to "true"/"false"."""
    values = {
        position["axis_uuid"]: position.get("value")
        for position in profile.get("positions", [])
        if position.get("status") == "numeric"
    }
    resolved: dict[int, str] = {}
    for pk, fields in ranges.items():
        axis_uuid = pk_to_uuid.get(fields.get("source_axis"))
        value = values.get(axis_uuid)
        minimum = fields.get("axis_min_value")
        maximum = fields.get("axis_max_value")
        if value is None or minimum is None or maximum is None:
            continue
        resolved[pk] = "true" if float(minimum) <= value <= float(maximum) else "false"
    return resolved


def related_positions_of(conditioner: dict, positioned: dict[str, dict]) -> list[dict]:
    """Clearly decided axis positions of the profile that bear on this question.

    Weak or middle-of-the-scale values are skipped: deriving a context answer
    from a lukewarm blend position is how invented stances get published.
    """
    keywords = related_axis_keywords(conditioner["uuid"])
    if not keywords:
        return []
    found = [
        item
        for item in positioned.values()
        if item.get("strength", 0) >= 50
        and any(keyword in str(item.get("name_es") or "").lower() for keyword in keywords)
    ]
    found.sort(key=lambda item: str(item.get("name_es") or ""))
    return found[:4]


def dependency_status(
    question: dict,
    answers_by_pk: dict[int, dict],
    rules_by_target: dict[int, list[dict]],
    axis_values: dict[int, str] | None = None,
) -> str:
    """Resolve whether a question can be answered from completed prerequisites.

    Some prerequisites are not questions but axis ranges ("Contexto: Monarquía"
    is true when the profile's axis on monarchy is negative enough). Those are
    resolved from the profile's own positions, so the public question they gate
    is not blocked forever.
    """

    axis_values = axis_values or {}
    for rule in rules_by_target.get(question["pk"], []):
        source = answers_by_pk.get(rule["conditioner"])
        if source is None and rule["conditioner"] in axis_values:
            source = {"status": "answered", "answer": axis_values[rule["conditioner"]]}
        if source is None:
            # A prerequisite this run cannot resolve (an unanswered internal
            # question or an axis the profile does not score) must not hide the
            # public question: decide it from the material instead.
            continue
        if source.get("status") == "no_evidence":
            return "no_evidence"
        if source.get("status") == "not_applicable":
            return "not_applicable"
        accepted = rule.get("condition_values_es") or rule.get("condition_values") or ["true"]
        if source.get("answer") not in accepted:
            return "not_applicable"
    return "applicable"


SYSTEM = """\
Eres un analista de historia política que redacta fichas para un atlas ideológico bilingüe. Decides UNA
pregunta de contexto para una entidad concreta.

Cómo decidir:
1. El MATERIAL DE REFERENCIA es tu base principal y la única cita permitida.
2. Si el bloque "POSICIÓN YA DOCUMENTADA DE LA ENTIDAD EN EJES RELACIONADOS" aparece, úsalo como base
   principal: son posiciones claramente decantadas y la respuesta debe ser coherente con ellas. No
   derives una respuesta de un eje que no aparezca en ese bloque.
3. Si el material trata la cuestión, respóndela con él.
4. Si no la trata, deduce la respuesta de la doctrina, el programa o la práctica documentada de la
   entidad y preséntala como consecuencia (\"su defensa de… implica…\", \"de ahí su rechazo a…\").
5. Si tampoco hay doctrina que la determine, responde con la posición pública de la entidad que conozcas
   con certeza (por ejemplo, su apoyo al derecho a decidir, su oposición a la pena de muerte o su
   rechazo de la salida de la Unión Europea). No inventes detalles concretos: ni fechas, ni leyes, ni
   cifras, ni citas; y si no estás seguro de cuál es su postura, usa "no_evidence".
6. Usa "no_evidence" solo cuando ni el material ni la posición pública conocida permitan decidir, y
   "not_applicable" solo si la pregunta no puede aplicarse objetivamente a la entidad (por ejemplo,
   una pregunta sobre la independencia de Escocia para una entidad peruana).

Ejemplos:
- Pena de muerte para una entidad cuyo material documenta derechos humanos y rechazo de la violencia
  estatal -> answered "false": su rechazo de la violencia institucional implica oponerse a la pena capital.
- Independencia de Escocia para un régimen peruano -> not_applicable.
- Salida de la Unión Europea para una entidad cuyo material describe su apuesta por la integración
  europea -> answered "false": su europeísmo implica permanecer en la Unión.

Formato de la respuesta:
- "answer" copia exactamente una de las opciones válidas cuando el estado es "answered".
- Justificación: un único párrafo por idioma, de 260 a 520 caracteres, enciclopédico y neutral, que
  explique POR QUÉ esa entidad responde eso, apoyándose en el rasgo o la práctica que lo sostiene.
- Prohibido escribir cifras: ni años, ni porcentajes, ni ordinales. Los hechos con fecha se describen
  con palabras (\"tras el golpe de estado\", \"en la década de los noventa\").
- Cita entre una y dos fuentes de la lista FUENTES PERMITIDAS copiando su URL exacta. Ninguna otra.

Devuelve exclusivamente este JSON, sin texto adicional:
{"status":"answered|not_applicable|no_evidence","answer":"<opción válida o null>",
"sources":[{"title":"<título>","url":"<https://...>","publisher":"<editor>"}],
"justification_es":"<un párrafo>","justification_en":"<one paragraph>"}
"""


def prompt(
    row: dict,
    conditioner: dict,
    reference: dict,
    fulltext_es: str = "",
    fulltext_en: str = "",
    positioned: dict[str, dict] | None = None,
) -> str:
    profile = row["profile"]
    entity = row["entity"]
    options = accepted_values(conditioner)
    description = entity.get("description_neutral_es") or entity.get("description_es") or ""
    lines = [
        "ENTIDAD Y ETAPA",
        f"- Entidad: {entity.get('name_es', '')} / {entity.get('name_en', '')}",
        f"- Tipo: {entity.get('entity_type', '')}",
        f"- Descripción: {clip(description, 900)}",
        f"- Etapa: {profile.get('name_es', '')} / {profile.get('name_en', '')}",
        f"- Interpretación: {clip(profile.get('interpretation_es') or '', 700)}",
    ]
    terms = question_terms(conditioner)
    related_es = relevant_passages(fulltext_es, terms)
    related_en = relevant_passages(fulltext_en, terms)
    related_positions = related_positions_of(conditioner, positioned or {})
    if related_positions:
        lines += [
            "",
            "POSICIÓN YA DOCUMENTADA DE LA ENTIDAD EN EJES RELACIONADOS "
            "(úsala como base principal de la respuesta)",
        ]
        for item in related_positions:
            lines.append(f"- {item['name_es']}: {item['direction']}")
            if item.get("justification"):
                lines.append(f"  {item['justification']}")
    extract_es = reference.get("extract_es") or ""
    record_es = reference.get("record_es") or ""
    extract_en = reference.get("extract_en") or ""
    if related_es or related_en or extract_es or record_es or extract_en:
        lines += [
            "",
            "MATERIAL DE REFERENCIA (base factual; si un hecho concreto no está aquí, no lo inventes)",
        ]
        if related_es:
            lines.append(f"[ES·relacionado con la pregunta] {clip(related_es, 2600)}")
        if related_en:
            lines.append(f"[EN·related to the question] {clip(related_en, 1800)}")
        if extract_es:
            lines.append(f"[ES·resumen] {clip(extract_es, 1800)}")
        if record_es:
            lines.append(f"[ES·trayectoria] {clip(record_es, 2000)}")
        if extract_en:
            lines.append(f"[EN·summary] {clip(extract_en, 1000)}")
    allowed = reference.get("allowed") or []
    if allowed:
        lines += ["", "FUENTES PERMITIDAS (cita solo estas, con su URL exacta)"]
        lines += [f"- {title}: {url}" for title, url in allowed]
    lines += [
        "",
        "PREGUNTA",
        f"- Nombre: {conditioner.get('name_es', '')} / {conditioner.get('name_en', '')}",
        f"- Descripción: {clip(conditioner.get('description_es') or '', 700)}",
        f"- Opciones válidas: {json.dumps(options, ensure_ascii=False)}",
    ]
    expected = expected_national_context(entity, conditioner)
    if expected:
        lines.append(
            f'- Respuesta esperada según el catálogo de identidad: "{expected}". Mantenla salvo que el '
            "material de referencia la contradiga."
        )
    lines += [
        "",
        f"Responde con una justificación de {LENGTH['range']} caracteres por idioma, sin cifras, "
        "y con una o dos fuentes permitidas. Devuelve solo el JSON pedido.",
    ]
    return "\n".join(lines)


def context_problems(assessment: dict, options: list[str]) -> list[str]:
    """Editorial checks for one assessment; an empty list means it can be published."""
    problems: list[str] = []
    status = assessment.get("status")
    if status not in STATUS_VALUES:
        return [f"unknown status {status!r}"]
    if status != "answered":
        return []
    es = str(assessment.get("justification_es") or "")
    en = str(assessment.get("justification_en") or "")
    if assessment.get("answer") not in options:
        problems.append("answer is not one of the accepted options")
    if not assessment.get("sources"):
        problems.append("answered without a permitted source")
    for label, text in (("es", es), ("en", en)):
        floor = LENGTH["min"] if label == "es" else LENGTH["min"] - 40
        if len(text) < floor:
            problems.append(f"{label} too short ({len(text)})")
        if len(text) > LENGTH["max"]:
            problems.append(f"{label} too long ({len(text)})")
        if re.search(r"\d", text):
            problems.append(f"{label} contains digits")
        low = text.lower()
        for banned in BANNED_JUSTIFICATION:
            if banned in low:
                problems.append(f"{label} contains banned text {banned!r}")
    if es.strip() and es.strip() == en.strip():
        problems.append("translations are identical")
    return problems


def parse_response(text: str, options: list[str], allowed_urls: dict[str, dict]) -> dict:
    clean = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.MULTILINE).strip()
    try:
        result = json.loads(clean)
    except json.JSONDecodeError:
        start, end = clean.find("{"), clean.rfind("}")
        if start < 0 or end <= start:
            return {"status": "no_evidence", "answer": None}
        try:
            result = json.loads(clean[start : end + 1])
        except json.JSONDecodeError:
            return {"status": "no_evidence", "answer": None}
    if not isinstance(result, dict):
        return {"status": "no_evidence", "answer": None}
    status = str(result.get("status", "no_evidence")).strip().lower()
    if status not in STATUS_VALUES:
        status = "no_evidence"
    answer = result.get("answer")
    answer = str(answer).strip() if answer is not None else None
    sources: list[dict] = []
    for source in result.get("sources") or []:
        if not isinstance(source, dict):
            continue
        url = str(source.get("url") or "").strip()
        if url in allowed_urls and url not in {item["url"] for item in sources}:
            fallback = allowed_urls[url]
            sources.append(
                {
                    "title": str(source.get("title") or "").strip() or fallback["title"],
                    "url": url,
                    "publisher": str(source.get("publisher") or "").strip()
                    or fallback.get("publisher", ""),
                }
            )
    assessment = {
        "status": status,
        "answer": answer,
        "sources": sources,
        "justification_es": str(result.get("justification_es") or "").strip(),
        "justification_en": str(result.get("justification_en") or "").strip(),
    }
    problems = context_problems(assessment, options)
    if problems:
        return {
            "status": "no_evidence",
            "answer": None,
            "sources": [],
            "justification_es": "",
            "justification_en": "",
            "problems": problems,
        }
    assessment["answer"] = answer if status == "answered" else None
    if status != "answered":
        assessment["sources"] = []
    return assessment


def checkpoint_path(run_dir: Path, profile_uuid: str, conditioner_uuid: str) -> Path:
    key = hashlib.sha1(f"{profile_uuid}:{conditioner_uuid}".encode()).hexdigest()[:20]
    return run_dir / f"{key}.json"


def save_checkpoint(run_dir: Path, profile_uuid: str, conditioner_uuid: str, result: dict) -> dict:
    path = checkpoint_path(run_dir, profile_uuid, conditioner_uuid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def skipped_assessment(profile_uuid: str, question: dict, status: str, model: str) -> dict:
    reason = (
        "La pregunta no se aplica según las respuestas de contexto anteriores."
        if status == "not_applicable"
        else "No se puede resolver porque falta evidencia en una pregunta de contexto previa."
    )
    return {
        "status": status,
        "answer": None,
        "sources": [],
        "justification_es": reason,
        "justification_en": (
            "The question does not apply according to previous context answers."
            if status == "not_applicable"
            else "The question cannot be resolved because a previous context answer lacks evidence."
        ),
        "profile_uuid": profile_uuid,
        "entity_uuid": "",
        "conditioner_uuid": compact(question["uuid"]),
        "model": model,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def reference_urls(reference: dict) -> dict[str, dict]:
    urls: dict[str, dict] = {}
    for title, url in reference.get("allowed") or []:
        publisher = title.split(" (")[0].strip() or "Wikipedia"
        urls[url] = {"title": title, "publisher": publisher}
    return urls


def profile_reference(entity: dict, catalogue_sources: dict[str, dict]) -> dict:
    """Evidence bundle: the shared cache when it exists, live Wikipedia otherwise."""
    links = entity.get("wikipedia_urls") or {}
    identity = {
        "wiki_es": urllib.parse.unquote(links.get("es", "").split("/wiki/")[-1]).replace("_", " "),
        "wiki_en": urllib.parse.unquote(links.get("en", "").split("/wiki/")[-1]).replace("_", " "),
        "wikidata": entity.get("wikidata_id") or "",
    }
    try:
        cached = cached_evidence_reference(entity, identity, catalogue_sources)
    except Exception:
        cached = None
    return cached or entity_reference(entity, catalogue_sources)


def run_one(
    row: dict,
    conditioner: dict,
    reference: dict,
    fulltext_es: str,
    fulltext_en: str,
    positioned: dict[str, dict],
    key: str,
    model: str,
    provider: str,
    run_dir: Path,
    force: bool,
) -> dict:
    profile_uuid = row["profile"]["uuid"]
    conditioner_uuid = compact(conditioner["uuid"])
    path = checkpoint_path(run_dir, profile_uuid, conditioner_uuid)
    if path.exists() and not force:
        cached = load_json(path)
        if (
            isinstance(cached, dict)
            and not cached.get("problems")
            and cached.get("status") in STATUS_VALUES
        ):
            return cached
    options = accepted_values(conditioner)
    allowed = reference_urls(reference)
    user = prompt(row, conditioner, reference, fulltext_es, fulltext_en, positioned)
    body = (
        {"system": SYSTEM, "user": user, "json_mode": True}
        if provider in {"deepseek", "openrouter"}
        else {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }
    )
    result: dict = {"status": "no_evidence", "answer": None}
    for attempt in range(2):
        result = parse_response(
            api_call(key, model, body, provider=provider)["text"], options, allowed
        )
        if not result.get("problems"):
            break
        if attempt == 0:
            follow_up = (
                user
                + "\n\nTu respuesta anterior incumplía estas reglas: "
                + "; ".join(result["problems"][:4])
                + ". Devuelve de nuevo el JSON completo corregido."
            )
            if provider in {"deepseek", "openrouter"}:
                body["user"] = follow_up
            else:
                body["contents"][0]["parts"][0]["text"] = follow_up
    result = {
        field: result[field]
        for field in (
            "status",
            "answer",
            "sources",
            "justification_es",
            "justification_en",
            "problems",
        )
        if field in result
    }
    result.update(
        {
            "profile_uuid": profile_uuid,
            "entity_uuid": row["entity"]["uuid"],
            "conditioner_uuid": conditioner_uuid,
            "model": model,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    )
    return save_checkpoint(run_dir, profile_uuid, conditioner_uuid, result)


def run_profile(
    row: dict,
    questions: list[dict],
    rules_by_target: dict[int, list[dict]],
    key: str,
    model: str,
    provider: str,
    run_dir: Path,
    force: bool,
    catalogue_sources: dict[str, dict],
    axes: dict[str, dict],
    justifications: dict[str, dict],
    ranges: dict[int, dict],
    pk_to_uuid: dict[int, str],
) -> int:
    """Answer one profile in dependency order; returns the number of API calls."""
    identity = row.get("identity") or {}
    reference = cached_evidence_reference(row["entity"], identity, catalogue_sources)
    if reference is None:
        reference = profile_reference(row["entity"], catalogue_sources)
    links = row["entity"].get("wikipedia_urls") or {}
    fulltext_es = wikipedia_fulltext("es", links.get("es", "")) if links.get("es") else ""
    fulltext_en = wikipedia_fulltext("en", links.get("en", "")) if links.get("en") else ""
    # The shared evidence cache stores the whole article: prefer it when the live
    # fetch is unavailable.
    fulltext_es = fulltext_es or str(reference.get("extract_es") or "")
    fulltext_en = fulltext_en or str(reference.get("extract_en") or "")
    profile_justifications = justifications.get(row["profile"]["uuid"], {})
    positioned: dict[str, dict] = {}
    for position in row["profile"].get("positions", []):
        axis = axes.get(position["axis_uuid"])
        if not axis:
            continue
        text = (
            (profile_justifications.get(position["axis_uuid"]) or {}).get("es")
            or position.get("justification_es")
            or ""
        )
        direction = ""
        if position.get("status") == "numeric" and position.get("value") is not None:
            value = int(position["value"])
            if abs(value) >= 10:
                pole = axis["left_es"] if value < 0 else axis["right_es"]
                side = "lado izquierdo" if value < 0 else "lado derecho"
                direction = f'{side} "{pole}" ({value}/100)'
        positioned[position["axis_uuid"]] = {
            "name_es": axis.get("name_es") or "",
            "direction": direction,
            "justification": clip(text, 420),
            "strength": abs(int(position["value"]))
            if position.get("status") == "numeric" and position.get("value") is not None
            else 0,
        }
    axis_values = axis_context_values(row["profile"], ranges, pk_to_uuid)
    answers_by_pk: dict[int, dict] = {}
    calls = 0
    for conditioner in questions:
        status = dependency_status(conditioner, answers_by_pk, rules_by_target, axis_values)
        if status == "applicable":
            result = run_one(
                row,
                conditioner,
                reference,
                fulltext_es,
                fulltext_en,
                positioned,
                key,
                model,
                provider,
                run_dir,
                force,
            )
            calls += 1
        else:
            result = skipped_assessment(row["profile"]["uuid"], conditioner, status, model)
            result["entity_uuid"] = row["entity"]["uuid"]
            save_checkpoint(run_dir, row["profile"]["uuid"], compact(conditioner["uuid"]), result)
        answers_by_pk[conditioner["pk"]] = result
    return calls


def assemble(run_dir: Path, rows: list[dict], questions: list[dict], model: str) -> dict:
    profiles_out = []
    sources: dict[str, dict] = {}
    complete = True
    counts: dict[str, int] = dict.fromkeys(STATUS_VALUES, 0)
    accessed = time.strftime("%Y-%m-%d", time.gmtime())
    for row in rows:
        assessments = {}
        for conditioner in questions:
            path = checkpoint_path(run_dir, row["profile"]["uuid"], compact(conditioner["uuid"]))
            if not path.exists():
                complete = False
                continue
            assessment = load_json(path)
            if not isinstance(assessment, dict) or assessment.get("status") not in STATUS_VALUES:
                complete = False
                continue
            counts[assessment["status"]] += 1
            source_ids = []
            for source in assessment.get("sources") or []:
                url = str(source.get("url") or "").strip()
                if not url:
                    continue
                uuid = source_uuid(url)
                sources[uuid] = {
                    "uuid": uuid,
                    "title": str(source.get("title") or "").strip() or uuid,
                    "url": url,
                    "publisher": str(source.get("publisher") or "").strip(),
                    "accessed": accessed,
                    "locator": "",
                }
                source_ids.append(uuid)
            assessments[compact(conditioner["uuid"])] = {
                "status": assessment["status"],
                "answer": assessment.get("answer"),
                "source_ids": source_ids,
                "justification_en": str(assessment.get("justification_en") or ""),
                "justification_es": str(assessment.get("justification_es") or ""),
                "model": assessment.get("model", model),
                "generated_at": assessment.get("generated_at", ""),
            }
        if len(assessments) != len(questions):
            complete = False
        profiles_out.append(
            {"profile_uuid": row["profile"]["uuid"], "context_assessments": assessments}
        )
    return {
        "schema_version": 1,
        "model": model,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "question_count": len(questions),
        "profile_count": len(rows),
        "complete": complete,
        "counts": counts,
        "sources": sorted(sources.values(), key=lambda item: item["uuid"]),
        "profiles": profiles_out,
    }


def apply_fixture(catalogue: dict, fixture: dict) -> int:
    """Merge the assessments of the covered profiles and drop the stale answers."""
    if not fixture.get("complete"):
        raise SystemExit(
            "The assessment fixture is incomplete; finish the resumable run before --apply"
        )
    known = {profile["uuid"]: profile for profile in catalogue["profiles"]}
    sources = {source["uuid"]: source for source in catalogue["sources"]}
    for source in fixture.get("sources", []):
        sources.setdefault(source["uuid"], source)
    catalogue["sources"] = sorted(sources.values(), key=lambda item: item["uuid"])
    changed = 0
    for row in fixture["profiles"]:
        profile = known.get(row["profile_uuid"])
        if profile is None:
            raise SystemExit(f"Fixture references an unknown profile: {row['profile_uuid']}")
        assessments = row["context_assessments"]
        profile["context_assessments"] = assessments
        profile["context_answers"] = {
            uuid: assessment["answer"]
            for uuid, assessment in assessments.items()
            if assessment.get("status") == "answered" and assessment.get("answer")
        }
        changed += 1
    return changed


def atomic_write(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--pilot", action="store_true", help="only the first published profile")
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--manifest", type=Path, help="batch manifest with the entity names")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--provider", choices=("gemini", "deepseek", "openrouter"), default="openrouter"
    )
    parser.add_argument("--model")
    parser.add_argument("--api-key")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    env = load_env()
    key_names = {
        "gemini": "GEMINI_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    model_names = {
        "gemini": "GEMINI_MODEL",
        "deepseek": "DEEPSEEK_MODEL",
        "openrouter": "OPENROUTER_MODEL",
    }
    key = (
        args.api_key
        or os.environ.get(key_names[args.provider])
        or env.get(key_names[args.provider])
    )
    model = (
        args.model
        or os.environ.get(model_names[args.provider])
        or env.get(model_names[args.provider])
    )
    if not model:
        model = {
            "deepseek": "deepseek-flash",
            "openrouter": "openai/gpt-oss-20b",
        }.get(args.provider, "")
    if args.provider == "openrouter" and model.startswith("~"):
        model = "openai/gpt-oss-20b"
    catalogue = load_json(CATALOGUE)
    questions = question_order(conditioners(), dependency_rules())
    rules_by_target: dict[int, list[dict]] = defaultdict(list)
    for rule in dependency_rules():
        rules_by_target[rule["target_conditioner"]].append(rule)
    rows = profiles(catalogue)
    only = list(args.only)
    if args.manifest:
        if not args.manifest.exists():
            raise SystemExit(f"manifest not found: {args.manifest}")
        only.extend(name for name in manifest_entities(args.manifest) if name not in only)
    if only:
        rows = [
            row
            for row in rows
            if row["entity"].get("name_es") in only or row["entity"].get("name_en") in only
        ]
    if args.pilot:
        rows = rows[:1]
    elif args.limit:
        rows = rows[: args.limit]
    catalogue_sources = {source["uuid"]: source for source in catalogue["sources"]}
    axes = axis_view()
    justifications = justification_index()
    ranges = axis_range_conditioners()
    pk_to_uuid = axis_pk_to_uuid()
    print(
        f"profiles={len(rows)} questions={len(questions)} model={model or '(missing)'} "
        f"concurrency={args.concurrency}"
    )
    if args.check:
        if not key or not model:
            raise SystemExit(f"Missing API key/model for {args.provider}")
        print("configuration=ok")
        return 0
    if args.apply:
        fixture = load_json(args.output)
        if not isinstance(fixture, dict):
            raise SystemExit("Invalid assessment fixture")
        # Re-read the catalogue so a long position run that wrote profiles in the
        # meantime is not rolled back by this apply.
        catalogue = load_json(CATALOGUE)
        changed = apply_fixture(catalogue, fixture)
        atomic_write(CATALOGUE, json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n")
        print(f"applied_profiles={changed} output={CATALOGUE}")
        return 0
    if not key or not model:
        raise SystemExit(
            f"Missing API key/model for {args.provider}; use --check after configuring it"
        )
    if not rows:
        raise SystemExit("No profiles selected")
    run_dir = RUNS / re.sub(r"[^a-z0-9.-]+", "-", f"{args.provider}-{model}".lower())
    if args.dry_run:
        reference = entity_reference(rows[0]["entity"], catalogue_sources)
        print(prompt(rows[0], questions[0], reference))
        return 0
    started = time.time()
    calls = 0
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futures = [
            pool.submit(
                run_profile,
                row,
                questions,
                rules_by_target,
                key,
                model,
                args.provider,
                run_dir,
                args.force,
                catalogue_sources,
                axes,
                justifications,
                ranges,
                pk_to_uuid,
            )
            for row in rows
        ]
        for done, future in enumerate(futures, start=1):
            try:
                calls += int(future.result() or 0)
            except Exception as error:
                print(f"[{done}/{len(futures)}] error: {error}")
                continue
            if done % 5 == 0 or done == len(futures):
                print(
                    f"[{done}/{len(futures)}] profiles · calls={calls} · "
                    f"{time.time() - started:.0f}s"
                )
    fixture = assemble(run_dir, rows, questions, model)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"calls={calls} complete={fixture['complete']} counts={fixture['counts']} "
        f"sources={len(fixture['sources'])} fixture={args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
