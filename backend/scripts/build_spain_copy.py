"""Write the bilingual identity copy of every Spanish expansion entry.

The text is authored by the project from the entity's Wikipedia material: one
neutral description plus the strongest documented case for and against it. The
result is stored in ``content/editorial/spain-copy.json`` and is fully
resumable; the generator never runs at request time.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import spain  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402
from documented_evidence import batch_intros, collect, intro_text  # noqa: E402
from generate_position_justifications import api_call, load_env  # noqa: E402

IDENTITY = ROOT / "content/editorial/spain-identity.json"
OUTPUT = ROOT / "content/editorial/spain-copy.json"
USER_AGENT = "IdeologicalAtlas/1.0 (Spanish expansion copy generation)"

SYSTEM = (
    "Eres un editor de enciclopedia política. Escribes en español y en inglés, "
    "con tono neutral, sin adjetivos valorativos gratuitos, sin cifras inventadas "
    "y sin mencionar Wikipedia, Wikidata, modelos ni herramientas."
)

RULES = """Escribe la ficha editorial de la entidad a partir únicamente del material adjunto.
Devuelve JSON con exactamente estas claves:
{"neutral_es": "...", "neutral_en": "...", "support_es": "...", "support_en": "...",
 "critique_es": "...", "critique_en": "..."}

Reglas:
- neutral_es / neutral_en: 450-800 caracteres. Qué es, cuándo surge, qué defiende y qué
  papel ha tenido. Sin tomar partido.
- support_es / support_en: 220-420 caracteres. El mejor argumento documentado que sus
  defensores dan a su favor, en tercera persona.
- critique_es / critique_en: 220-420 caracteres. La crítica documentada más relevante que
  recibe, en tercera persona.
- Nada de listas, viñetas ni saltos de línea dentro de los textos.
- No repitas la misma frase en los tres bloques ni en los dos idiomas.
- Si el material no permite sostener un argumento, escribe el argumento más prudente que
  sí se pueda documentar con él; nunca inventes hechos, fechas ni citas."""


def fetch_extract(language: str, title: str, limit: int = 14000) -> str:
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "extracts",
            "explaintext": 1,
            "exsectionformat": "plain",
            "redirects": 1,
            "titles": title,
        }
    )
    request = urllib.request.Request(
        f"https://{language}.wikipedia.org/w/api.php?{query}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    pages = payload.get("query", {}).get("pages", [])
    if not pages:
        return ""
    text = pages[0].get("extract") or ""
    return " ".join(text.split())[:limit]


def validate(record: dict) -> list[str]:
    problems: list[str] = []
    for language in ("es", "en"):
        neutral = record.get(f"neutral_{language}") or ""
        if not (400 <= len(neutral) <= 1200):
            problems.append(f"neutral_{language} length {len(neutral)}")
        for field in ("support", "critique"):
            value = record.get(f"{field}_{language}") or ""
            if not (150 <= len(value) <= 950):
                problems.append(f"{field}_{language} length {len(value)}")
    if record.get("neutral_es", "").strip() == record.get("neutral_en", "").strip():
        problems.append("neutral text identical in both languages")
    return problems


def generate(item: dict, identity: dict, key: str, model: str, provider: str) -> dict:
    wiki_es = identity.get("wiki_es")
    wiki_en = identity.get("wiki_en")
    batch_intros("es", [wiki_es])
    batch_intros("en", [wiki_en])
    material_es = intro_text("es", wiki_es)[:4000]
    material_en = intro_text("en", wiki_en)[:4000]
    if not material_es and not material_en:
        # Entities without a Wikipedia article (small foundations, recent bodies)
        # fall back to the Wikidata description and the official website text.
        evidence = collect(
            {"uuid": entity_uuid(item["name_en"]), "name_es": item["name_es"]}, identity
        )
        facts = evidence.get("wikidata") or {}
        material_es = " ".join(
            str(value) for key, value in facts.items() if key.startswith("description")
        )
        web = []
        folder = ROOT / evidence.get("cache_dir", "")
        for row in evidence.get("web", [])[:3]:
            path = folder / row["path"]
            if path.exists():
                web.append(path.read_text(encoding="utf-8")[:2500])
        material_en = "\n".join(web) or material_es
    if not material_es and not material_en:
        raise RuntimeError("no Wikipedia material")
    user = (
        f"Entidad: {item['name_es']} ({item['name_en']}), tipo {item['kind']}, "
        f"período {item.get('start')}-{item.get('end')}.\n\n"
        f"MATERIAL EN ESPAÑOL:\n{material_es or '(vacío)'}\n\n"
        f"MATERIAL EN INGLÉS:\n{material_en or '(vacío)'}\n\n{RULES}"
    )
    last_error: Exception | None = None

    def body(prompt_text: str) -> dict:
        if provider in {"openrouter", "deepseek"}:
            return {
                "system": SYSTEM,
                "user": prompt_text,
                "json_mode": True,
                "max_tokens": 4000,
            }
        return {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
            "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
        }

    for attempt in range(3):
        payload = api_call(
            key,
            model,
            body(user),
            provider=provider,
        )
        text = payload.get("text") or ""
        try:
            clean = text.strip()
            if clean.startswith("```"):
                clean = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", clean)
                clean = re.sub(r"\s*```$", "", clean)
            record = json.loads(clean)
        except json.JSONDecodeError as error:
            last_error = error
            time.sleep(3 + 3 * attempt)
            continue
        problems = validate(record)
        if not problems:
            record["model"] = model
            record["generated_at"] = time.strftime("%Y-%m-%d")
            return record
        last_error = RuntimeError("; ".join(problems))
        user = user + f"\n\nCorrige exactamente estos defectos: {'; '.join(problems)}."
        time.sleep(3 + 3 * attempt)
    raise RuntimeError(f"copy failed for {item['name_es']}: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument("--provider", choices=("gemini", "openrouter"), default="gemini")
    parser.add_argument("--model", default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    env = load_env()
    if args.provider == "openrouter":
        key = os.environ.get("OPENROUTER_API_KEY") or env.get("OPENROUTER_API_KEY")
        model = args.model or env.get("OPENROUTER_MODEL") or "~deepseek/deepseek-v4-flash-latest"
    else:
        key = os.environ.get("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
        model = args.model or env.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    if not key:
        raise SystemExit("missing API key")

    identity = json.loads(IDENTITY.read_text(encoding="utf-8"))
    records = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    items = spain.ALL
    if args.only:
        items = [item for item in items if item["name_es"] in set(args.only)]
    if args.limit:
        items = items[: args.limit]
    pending = [
        item
        for item in items
        if args.force or not records.get(entity_uuid(item["name_en"]), {}).get("neutral_es")
    ]
    print(f"entries={len(items)} pending={len(pending)} model={model}")
    if not pending:
        return 0
    batch_intros(
        "es",
        [(identity.get(entity_uuid(item["name_en"])) or {}).get("wiki_es") for item in pending],
    )
    batch_intros(
        "en",
        [(identity.get(entity_uuid(item["name_en"])) or {}).get("wiki_en") for item in pending],
    )

    failures: list[str] = []
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = {
            pool.submit(
                generate,
                item,
                identity.get(entity_uuid(item["name_en"]), {}),
                key,
                model,
                args.provider,
            ): item
            for item in pending
        }
        for done, future in enumerate(as_completed(futures), start=1):
            item = futures[future]
            try:
                record = future.result()
                records[entity_uuid(item["name_en"])] = record
            except Exception as error:  # pragma: no cover - network diagnostics
                failures.append(f"{item['name_es']}: {error}")
            if done % 10 == 0 or done == len(futures):
                OUTPUT.write_text(
                    json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                print(f"[{done}/{len(futures)}] failures={len(failures)}", flush=True)
    OUTPUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"written={len(records)} failures={len(failures)}")
    for line in failures:
        print(f"  - {line}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
