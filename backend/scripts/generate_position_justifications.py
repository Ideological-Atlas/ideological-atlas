"""Generate detailed, entity- and axis-specific justifications with Gemini.

For every published profile the script asks the model to explain, axis by axis,
*why* the entity holds that value: its trajectory, doctrine or historical
record against the meaning of the two poles. Results are written as a fixture
grouped by profile and section so the backend can store them in their own
DynamoDB items (a full profile with long texts does not fit in the 400 KB item
limit) and the interface can load them by section.

The command is resumable: every answered chunk is stored under the run
directory and skipped on the next execution. Nothing is published until the
fixture is imported.

Examples:
    python backend/scripts/generate_position_justifications.py --check
    python backend/scripts/generate_position_justifications.py --pilot
    python backend/scripts/generate_position_justifications.py --only "Gobierno de Alberto Fujimori"
    python backend/scripts/generate_position_justifications.py --limit 5
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import html as html_module
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content" / "fixtures"
EDITORIAL = ROOT / "content" / "editorial"
EVIDENCE_CACHE = EDITORIAL / "evidence-cache"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
OUTPUT = FIXTURES / "14_position_justifications.json"
POSITIONING = EDITORIAL / "entity-positioning.json"
RUNS = EDITORIAL / "justification-runs"
API_ROOT = "https://generativelanguage.googleapis.com/v1beta"

LENGTH_PROFILES = {
    "short": {"range": "450 a 650", "min": 300, "max": 1800},
    "medium": {"range": "600 a 1.000", "min": 400, "max": 1250},
    "long": {"range": "700 a 1.200", "min": 500, "max": 1600},
}
SINGLE_LENGTH_PROFILES = {
    "short": {"range": "350 a 550", "min": 250, "max": 900},
    "medium": {"range": "450 a 700", "min": 300, "max": 1100},
    "long": {"range": "600 a 900", "min": 400, "max": 1400},
}
PARAGRAPH_RULES = {
    1: "Escribe UN ÚNICO párrafo por idioma, denso y continuo (sin saltos de línea en el JSON).",
    2: "Escribe DOS párrafos por idioma, separados por una línea en blanco (\\n\\n en el JSON).",
}
CURRENT_LENGTH = LENGTH_PROFILES["medium"]
CURRENT_PARAGRAPHS = 2

SKIP_VECTOR = False
FREE_DAILY_LIMIT = threading.Event()
CODEX_QUOTA_EXHAUSTED = threading.Event()
OPENROUTER_SLOT = Path("/tmp/ideological-atlas-openrouter-free-slot.lock")
OPENROUTER_REQUEST_INTERVAL = 3.1

INTERNAL_SOURCE_IDS = {
    "legacy-fixture-positions",
    "legacy-fixture-context",
    "editorial-blend-positions",
    "documented-axes-method",
}

BANNED = (
    "fixture",
    "legacy",
    "estimación heredada",
    "requires documentary review",
    "requiere revisión documental",
    "como ia",
    "as an ai",
)

SYSTEM_INSTRUCTION = """\
Eres un analista de historia política que redacta fichas para un atlas ideológico bilingüe.

Para cada eje que recibas debes explicar qué evidencia permite interpretar la posición de la entidad,
apoyándote en hechos reales de su trayectoria, su doctrina, sus decisiones de gobierno o su contexto
histórico, y en el significado de los dos polos de la escala. Si las fuentes no tratan el eje, no inventes
una causa ni presentes la ubicación numérica como una postura probada: explica con contexto verificable
por qué la evidencia disponible no permite atribuírsela y delimita la ubicación como inferencia del catálogo.
Nunca expliques el funcionamiento interno
del proyecto (fixtures, importaciones, revisiones pendientes, estimaciones provisionales).

Además de la justificación debes rellenar el campo "conflicto". Déjalo vacío ("") en el caso normal:
cuando la justificación encaja con el lado de la escala que se te indica. Escríbelo solo si la evidencia
documental sitúa a la entidad claramente en el lado contrario o muy lejos del valor asignado; en ese caso
resume en una frase, sin cifras, qué evidencia lo contradice y hacia qué lado apuntaría. Ese aviso no
altera la justificación: el texto debe seguir explicando el lado asignado.

Cada eje se te da con su escala y con la posición de la entidad ya interpretada en palabras: los valores
negativos corresponden siempre al primer polo de la escala y los positivos al segundo. Usa esa
interpretación tal cual; nunca inviertas el lado.

Prohibido escribir cifras en la justificación: ni la puntuación, ni los márgenes, ni porcentajes, ni años,
ni ordinales. Los hechos con fecha se describen en palabras (\"tras el autogolpe\", \"en la década de los
noventa\", \"a comienzos del siglo veinte\").

Formato obligatorio por eje, en español de España y en inglés británico:
- {format_rule} Longitud por idioma: {length_range} caracteres en total. Si superas el máximo indicado, la respuesta se considera inválida.
- Primer párrafo: explica el hecho concreto y verificable que mejor ilumina el eje y el contexto en que
  ocurrió. Si el material no contiene un hecho relacionado, identifica con precisión ese límite y usa
  solo rasgos documentados para formular una inferencia prudente; no conviertas el valor catalogado en
  una afirmación probada ni atribuyas una preferencia a partir de su cercanía al centro. En ambos casos,
  deja claro qué polo corresponde al valor conservado. No basta
  con afirmar que la entidad \"defiende\", \"prioriza\" o \"favorece\" algo en abstracto. Nunca niegues el lado
  indicado ni argumentes a favor del polo contrario.
- Segundo párrafo: matiza la posición (el margen declarado, las tensiones internas, lo que la aleja del
  extremo) y contrástala con el polo opuesto solo cuando haya base documental para ello. Si el material
  es insuficiente, delimita qué queda como inferencia y qué evidencia haría falta; no rellenes con
  comparaciones abstractas ni repitas la definición de diccionario del polo contrario.
- Si el valor es 0 o muy próximo al centro y hay evidencia directa de una posición intermedia, explica
  qué hechos sostienen esa moderación. Si no hay evidencia directa, no la llames neutral, moderada ni
  equidistante: contextualiza el vacío documental y presenta el centro únicamente como ubicación del catálogo.
- Si la posición no es numérica, explica por qué ese eje no se puntúa para esa entidad.
- Prohibidas las frases de relleno (\"esto lo sitúa claramente en ese extremo\", \"se diferencia de la
  alternativa opuesta\", \"resulta evidente que\"): cada frase debe aportar información.
- Tono enciclopédico y neutral, sin juicios morales propios ni lenguaje de campaña.

Fuentes: cita entre una y tres fuentes de la lista "FUENTES PERMITIDAS" que recibirás, copiando su URL
exacta. No inventes ni añadas ninguna otra fuente, artículo, informe ni autor.

Hechos: usa exclusivamente el "MATERIAL DE REFERENCIA" y la descripción de la entidad. No menciones
leyes, decretos, organismos, instituciones ni cifras concretas que no aparezcan ahí.

No inventes citas textuales, cifras exactas ni acontecimientos. Si un dato no es seguro, describe la
posición con lo que sí es documentable.

No atribuyas a la entidad medidas, plataformas, campañas ni instituciones que no aparezcan en el
MATERIAL DE REFERENCIA: si no hay un episodio concreto para ese eje, justifica la posición con los rasgos
generales que sí están documentados, sin rellenar con ejemplos inventados.

Cuando el material no describa ese eje en concreto, no conviertas el silencio de las fuentes en una
postura neutral ni inventes una relación causal. Explica qué rasgos y circunstancias sí están
documentados, por qué permiten solo una inferencia limitada sobre ese eje y qué aspecto concreto queda
sin respaldo propio. No afirmes que la entidad carecía de una postura; di que el material consultado no
permite documentarla. Distingue expresamente la evidencia directa de la extrapolación y presenta el
valor como una ubicación conservada por el catálogo, no como una postura demostrada. La falta de
evidencia nunca significa neutralidad, moderación ni cercanía al centro; no atribuyas esas posiciones
por defecto. Si el material no permite sostener una explicación sustantiva, dilo con claridad y no
rellenes con lugares comunes. El contexto histórico,
geográfico e institucional solo se incorpora cuando figure en el material de referencia. Tampoco
repitas la definición del eje sin explicar el caso concreto de la entidad.

Devuelve exclusivamente JSON válido con todos los ejes solicitados y sin texto adicional, con esta forma exacta:

{"justifications": [{"id": "<el ID numérico recibido>", "evidence_status": "direct" o "no_direct_evidence", "evidence_quote_es": "<cita literal de 8 a 30 palabras del material, o cadena vacía si no hay una prueba pertinente>", "es": "<dos párrafos separados por una línea en blanco>",
"en": "<dos párrafos separados por una línea en blanco>",
"conflicto": "<aviso breve o cadena vacía>",
"sources": [{"title": "<título>", "url": "<https://...>", "publisher": "<editor>"}]}]}

Marca "direct" solo si el material incluye un hecho pertinente para el eje; en tal caso copia como ancla
interna una cita literal de 8 a 30 palabras. Marca "no_direct_evidence" si las fuentes describen a la
entidad pero no tratan ese eje y deja la cita vacía. La cita no es una cita atribuida a la entidad.
Las afirmaciones factuales deben poder comprobarse en el ancla o en el material recibido. Cuando falte
evidencia directa, explica qué contexto sí está documentado y por qué no basta para probar una postura;
no uses el silencio para justificar una puntuación neutral.

No devuelvas un objeto indexado por identificador: la clave raíz debe ser "justifications" y cada fila debe incluir su "id".
Usa en "id" el identificador numérico que acompaña a cada eje, sin inventar otros ni cambiar el orden.
Responde TODOS los ejes pedidos, ni uno menos: si el bloque contiene 10 ejes, el array debe contener 10 filas.
"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "justifications": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "axis_uuid": {"type": "string"},
                    "evidence_status": {"type": "string", "enum": ["direct", "no_direct_evidence"]},
                    "evidence_quote_es": {"type": "string"},
                    "es": {"type": "string"},
                    "en": {"type": "string"},
                    "sources": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "url": {"type": "string"},
                                "publisher": {"type": "string"},
                            },
                            "required": ["title", "url"],
                        },
                    },
                    "conflicto": {"type": "string"},
                },
                "required": ["axis_uuid", "evidence_status", "evidence_quote_es", "es", "en"],
            },
        }
    },
    "required": ["justifications"],
}


@dataclass
class Usage:
    prompt: int = 0
    cached: int = 0
    output: int = 0
    calls: int = 0
    failed: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

    reported_cost: float = 0.0

    def add(self, prompt: int, output: int, cached: int = 0, cost: float = 0.0) -> None:
        with self.lock:
            self.prompt += prompt
            self.cached += cached
            self.output += output
            self.reported_cost += cost
            self.calls += 1

    def fail(self) -> None:
        with self.lock:
            self.failed += 1


def known_prices(model: str, fallback: tuple[float, float, float]) -> tuple[float, float, float]:
    """Published price for a known model id, or the provider default."""
    lowered = model.lower()
    for key, prices in KNOWN_PRICES.items():
        if key in lowered:
            return prices
    return fallback


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def manifest_entities(path: Path) -> list[str]:
    """Entity names listed in a batch manifest, in file order."""
    payload = load(path)
    if isinstance(payload, list):
        return [str(name) for name in payload]
    return [str(name) for name in payload.get("entities", [])]


def clip(value: str, limit: int) -> str:
    clean = " ".join((value or "").split())
    return clean if len(clean) <= limit else clean[: limit - 1].rsplit(" ", 1)[0] + "…"


def source_excerpt(text: str, source: dict, limit: int = 1200) -> str:
    """Prefer the article body to site navigation when presenting cached pages."""
    clean = " ".join((text or "").split())
    lowered = clean.casefold()
    url = str(source.get("url") or "").casefold()
    start = -1
    if "plato.stanford.edu" in url:
        start = lowered.find("first published")
    if start < 0:
        abstract = re.search(r"\babstract\s*:", lowered)
        if abstract:
            start = abstract.start()
    if start < 0:
        title = str(source.get("title") or "").strip()
        if len(title) >= 12:
            candidate = lowered.rfind(title.casefold())
            if candidate >= 200:
                start = candidate
    return clip(clean[start:] if start >= 0 else clean, limit)


def presented_reference_blocks(reference: dict) -> list[tuple[str, str, bool]]:
    """Return the exact factual text shown to the model and whether it can be quoted."""
    blocks: list[tuple[str, str, bool]] = []
    for key, label, limit in (
        ("extract_es", "ES", 2800),
        ("extract_en", "EN", 1600),
        ("record_es", "ES·trayectoria", 3200),
        ("record_en", "EN·record", 1800),
    ):
        value = clip(str(reference.get(key) or ""), limit)
        if value:
            blocks.append((label, value, True))
    for source in reference.get("web_evidence") or []:
        text = str(source.get("prompt_text") or "")
        if not text:
            continue
        is_paraphrase = source.get("text_type") == "paraphrase"
        material_kind = (
            "SÍNTESIS PARAFRASEADA; no atribuyas estas palabras textuales a la fuente"
            if is_paraphrase
            else "EXTRACTO DE LA FUENTE"
        )
        label = f"{material_kind}·{source.get('publisher') or source.get('title')}"
        blocks.append((label, f"{source.get('url') or ''} {text}".strip(), not is_paraphrase))
    return blocks


def request_bytes(request: urllib.request.Request, timeout: int) -> bytes:
    """Read a request with a hard deadline.

    urllib's own timeout only covers idle socket reads, so a provider that keeps
    the connection alive while the model thinks can wedge a worker for hours.
    The call runs in a daemon thread that is abandoned when the deadline passes.
    """
    box: dict[str, object] = {}

    def work() -> None:
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                box["data"] = response.read()
        except Exception as error:
            box["error"] = error

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(timeout + 30)
    if thread.is_alive():
        raise TimeoutError(f"answer not received within {timeout + 30}s")
    if "error" in box:
        raise box["error"]  # type: ignore[misc]
    return box.get("data") or b""  # type: ignore[return-value]


def api_call(
    key: str,
    model: str,
    body: dict,
    timeout: int = 240,
    attempts: int = 4,
    provider: str = "gemini",
) -> dict:
    if provider == "codex":
        return codex_cli_call(model, body, max(timeout, 600))
    if provider in {"deepseek", "openrouter", "ollama"}:
        return openai_compatible_call(
            key,
            model,
            body,
            timeout,
            attempts,
            provider=provider,
            json_mode=bool(body.get("json_mode")),
        )
    url = f"{API_ROOT}/models/{model}:generateContent"
    last: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        try:
            payload = json.loads(request_bytes(request, timeout).decode("utf-8"))
            meta = payload.get("usageMetadata", {})
            candidates = payload.get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            return {
                "text": "".join(part.get("text", "") for part in parts).strip(),
                "usage": {
                    "promptTokenCount": int(meta.get("promptTokenCount") or 0),
                    "cachedTokenCount": int(meta.get("cachedContentTokenCount") or 0),
                    "candidatesTokenCount": int(meta.get("candidatesTokenCount") or 0),
                },
            }
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            last = RuntimeError(f"HTTP {error.code}: {detail}")
            if error.code == 400:
                lowered = detail.lower()
                dropped = False
                for field in ("reasoning", "response_format"):
                    if field in body and field in lowered:
                        body.pop(field)
                        dropped = True
                if dropped:
                    continue
            if error.code in {429, 500, 502, 503, 504}:
                time.sleep(5 + 10 * attempt)
                continue
            raise last from error
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            time.sleep(5 + 10 * attempt)
    raise RuntimeError(f"API call failed after {attempts} attempts: {last}")


def codex_cli_call(model: str, body: dict, timeout: int = 600) -> dict:
    """Use the signed-in ChatGPT subscription through the Codex CLI."""
    if CODEX_QUOTA_EXHAUSTED.is_set():
        raise RuntimeError("Codex subscription quota exhausted; resume when it resets")
    executable = shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex CLI is not installed or is missing from PATH")
    system = str(body.get("system") or "")
    user = str(body.get("user") or "")
    prompt = (
        "Sigue las instrucciones del sistema y responde únicamente con el JSON solicitado. "
        "No uses herramientas ni modifiques archivos.\n\n"
        f"INSTRUCCIONES DE SISTEMA:\n{system}\n\nSOLICITUD:\n{user}\n"
    )
    descriptor, output_name = tempfile.mkstemp(prefix="atlas-codex-answer-", suffix=".txt")
    os.close(descriptor)
    output_path = Path(output_name)
    try:
        completed = subprocess.run(
            [
                executable,
                "exec",
                "--ephemeral",
                "--json",
                "--sandbox",
                "read-only",
                "-m",
                model,
                "-c",
                'model_reasoning_effort="high"',
                "-o",
                str(output_path),
                "-",
            ],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=ROOT,
            check=False,
        )
        if completed.returncode:
            detail = (completed.stderr or completed.stdout).strip()[-1200:]
            lowered = detail.casefold()
            if any(
                marker in lowered
                for marker in (
                    "usage limit",
                    "quota",
                    "rate limit",
                    "weekly limit",
                    "reached your limit",
                    "try again after",
                    "try again in",
                )
            ):
                CODEX_QUOTA_EXHAUSTED.set()
                raise RuntimeError(f"Codex subscription quota exhausted: {detail}")
            raise RuntimeError(f"Codex CLI failed ({completed.returncode}): {detail}")
        answer = output_path.read_text(encoding="utf-8").strip()
        lowered_answer = answer.casefold()
        try:
            answer_json = json.loads(answer)
        except json.JSONDecodeError:
            answer_json = None
        is_expected_json = isinstance(answer_json, dict) and bool(
            {"justifications", "axes"}.intersection(answer_json)
        )
        if not is_expected_json and any(
            marker in lowered_answer
            for marker in (
                "usage limit",
                "quota",
                "rate limit",
                "weekly limit",
                "reached your limit",
                "try again after",
                "try again in",
            )
        ):
            CODEX_QUOTA_EXHAUSTED.set()
            raise RuntimeError(f"Codex subscription quota exhausted: {answer[:1200]}")
        usage: dict[str, int] = {}
        for line in completed.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "turn.completed":
                usage = event.get("usage") or {}
        return {
            "text": answer,
            "usage": {
                "promptTokenCount": int(usage.get("input_tokens") or 0),
                "cachedTokenCount": int(usage.get("cached_input_tokens") or 0),
                "candidatesTokenCount": int(usage.get("output_tokens") or 0),
                "reportedCost": 0.0,
            },
        }
    finally:
        output_path.unlink(missing_ok=True)


OPENAI_COMPATIBLE = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/chat/completions",
        "extra": {"thinking": {"type": "disabled"}},
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
        "extra": {"reasoning": {"enabled": False}},
    },
    "ollama": {
        "base_url": os.environ.get(
            "ATLAS_OLLAMA_BASE_URL", "http://127.0.0.1:11455/v1/chat/completions"
        ),
        "extra": {},
    },
}

# Prices published by the providers (USD per million tokens): input, output, cached input.
KNOWN_PRICES: dict[str, tuple[float, float, float]] = {
    "deepseek-flash": (0.15, 0.60, 0.003),
    "deepseek-v4-flash-latest": (0.04, 0.10, 0.01),
    "deepseek-v4-flash": (0.089, 0.177, 0.0177),
    "ling-3.0-flash": (0.021, 0.063, 0.0042),
    "mistral-nemo": (0.019, 0.030, 0.019),
    "qwen3.7-flash": (0.03, 0.13, 0.006),
    "gpt-oss-20b": (0.03, 0.13, 0.03),
    "llama-3.1-8b-instruct": (0.05, 0.08, 0.025),
}


def openai_compatible_call(
    key: str,
    model: str,
    prompt: dict,
    timeout: int = 240,
    attempts: int = 4,
    provider: str = "deepseek",
    json_mode: bool = False,
) -> dict:
    """OpenAI-compatible providers (DeepSeek, OpenRouter); thinking is disabled on purpose."""
    if provider == "openrouter" and FREE_DAILY_LIMIT.is_set():
        raise RuntimeError("OpenRouter free daily quota exhausted; resume after its reset")
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": prompt["system"]},
            {"role": "user", "content": prompt["user"]},
        ],
        "max_tokens": prompt.get("max_tokens", 32000),
        "temperature": 0.7,
        "stream": False,
        **OPENAI_COMPATIBLE[provider]["extra"],
    }
    if provider == "openrouter":
        # This completion workflow is authorised to use free inference only.
        # Keep a provider-level zero-price ceiling in addition to the :free slug.
        body["provider"] = {"max_price": {"prompt": 0, "completion": 0}}
    if provider == "ollama":
        body["messages"][-1]["content"] += "\n/no_think"
        body["max_tokens"] = min(body["max_tokens"], 6000)
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    url = OPENAI_COMPATIBLE[provider]["base_url"]
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://ideologicalatlas.com"
        headers["X-Title"] = "Ideological Atlas"
    last: Exception | None = None
    for attempt in range(attempts):
        if provider == "openrouter" and key.startswith("sk-or-v1-"):
            wait_for_openrouter_slot()
        request = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"), headers=headers
        )
        try:
            payload = json.loads(request_bytes(request, timeout).decode("utf-8"))
            choices = payload.get("choices")
            if not choices:
                last = RuntimeError(
                    "provider returned no choices: " + json.dumps(payload, ensure_ascii=False)[:500]
                )
                time.sleep(5 + 10 * attempt)
                continue
            usage = payload.get("usage", {})
            return {
                "text": choices[0]["message"]["content"],
                "usage": {
                    "promptTokenCount": int(
                        usage.get("prompt_cache_miss_tokens") or usage.get("prompt_tokens") or 0
                    ),
                    "cachedTokenCount": int(
                        usage.get("prompt_cache_hit_tokens")
                        or (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
                        or 0
                    ),
                    "candidatesTokenCount": int(usage.get("completion_tokens") or 0),
                    "reportedCost": float(usage.get("cost") or 0.0),
                },
            }
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            last = RuntimeError(f"HTTP {error.code}: {detail}")
            if (
                provider == "openrouter"
                and error.code == 429
                and openrouter_daily_quota_exhausted(key, detail)
            ):
                FREE_DAILY_LIMIT.set()
                raise RuntimeError(
                    "OpenRouter free daily quota exhausted; resume after its reset"
                ) from error
            if error.code == 400:
                lowered = detail.lower()
                dropped = False
                for field in ("reasoning", "response_format"):
                    if field in body and field in lowered:
                        body.pop(field)
                        dropped = True
                if dropped:
                    continue
            if error.code in {429, 500, 502, 503, 504}:
                time.sleep(5 + 10 * attempt)
                continue
            raise last from error
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
            time.sleep(5 + 10 * attempt)
    raise RuntimeError(f"DeepSeek call failed after {attempts} attempts: {last}")


def openrouter_daily_quota_exhausted(key: str, error_detail: str) -> bool:
    """Detect the account-wide free-model daily cap from error or key counters."""
    if "openrouter_free_tier_daily" in error_detail:
        return True
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8")).get("data") or {}
        counters = data.get("free_model_daily_requests") or {}
        remaining = counters.get("remaining")
        return remaining is not None and int(remaining) <= 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def wait_for_openrouter_slot() -> None:
    """Pace requests across all shard processes under OpenRouter's shared free RPM cap."""
    OPENROUTER_SLOT.parent.mkdir(parents=True, exist_ok=True)
    with OPENROUTER_SLOT.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            lock_file.seek(0)
            try:
                next_slot = float(lock_file.read().strip() or "0")
            except ValueError:
                next_slot = 0.0
            wait = next_slot - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            lock_file.seek(0)
            lock_file.truncate()
            lock_file.write(str(time.monotonic() + OPENROUTER_REQUEST_INTERVAL))
            lock_file.flush()
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def parse_model_json(text: str) -> dict:
    """Parse model JSON while tolerating raw control characters inside text values."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Some otherwise valid model responses include literal newlines in a
        # string instead of escaping them. Keep the content so normal validation
        # can decide whether the answer is usable rather than losing the chunk.
        return json.loads(text, strict=False)


def normalise_answer(answer: dict, mapping: dict[str, str] | None = None) -> dict:
    """Resolve the identifiers of the answer against the requested axes.

    Models copy short numeric ids much more reliably than 32-character UUIDs, so
    the prompt uses "1", "2", ... and this function maps them back. A real UUID
    returned instead of the short id is accepted as well.
    """
    mapping = mapping or {}
    rows = answer.get("justifications")
    if isinstance(rows, list):
        return {"justifications": [_resolve(row, mapping) for row in rows]}
    if isinstance(rows, dict):
        mapped = [
            _resolve({"id": key, **value}, mapping)
            for key, value in rows.items()
            if isinstance(value, dict) and ("es" in value or "en" in value)
        ]
        if mapped:
            return {"justifications": mapped}
    mapped = []
    for key, value in answer.items():
        if isinstance(value, dict) and ("es" in value or "en" in value):
            mapped.append(_resolve({"id": key, **value}, mapping))
    return {"justifications": mapped} if mapped else answer


def _resolve(row: dict, mapping: dict[str, str]) -> dict:
    """Turn a short id (or a real UUID) into the catalogue axis identifier."""
    identifier = str(row.get("id") or row.get("axis_uuid") or "").strip()
    resolved = mapping.get(identifier, identifier)
    return {**row, "axis_uuid": resolved}


def extract_json(payload: dict) -> dict:
    candidates = payload.get("candidates") or []
    if not candidates:
        raise ValueError(f"No candidates in response: {json.dumps(payload)[:300]}")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        finish = candidates[0].get("finishReason")
        raise ValueError(f"Empty model answer (finishReason={finish})")
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def verify_url(url: str, cache: dict[str, bool]) -> bool:
    if url in cache:
        return cache[url]
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if host.endswith("wikipedia.org") or host.endswith("wikidata.org"):
        # The prompt only accepts these curated articles, and the API answers 429
        # when a run verifies hundreds of them: trusted without an HTTP probe.
        cache[url] = True
        return True
    ok = False
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme in {"http", "https"} and parsed.hostname:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "IdeologicalAtlas/1.0 (source verification; contact: project maintainers)",
                "Accept": "text/html,application/json;q=0.9,*/*;q=0.5",
            },
        )
        try:
            ok = len(request_bytes(request, 20)) > 0
        except urllib.error.HTTPError as error:
            ok = error.code in {403, 405, 429}  # exists but blocks automated reads
        except Exception:
            ok = False
    cache[url] = ok
    return ok


ACCENTS = str.maketrans("áàäâãéèëêíìïîóòöôõúùüûñç", "aaaaaeeeeiiiiooooouuuunc")


def _stems(text: str) -> set[str]:
    """Rough stems (first five letters, unaccented) to compare a label with the prose."""
    clean = (text or "").lower().translate(ACCENTS)
    return {word[:5] for word in re.split(r"\W+", clean) if len(word) >= 5}


NEGATION_CUES = (
    "no ",
    "nunca",
    "tampoco",
    "sin ",
    "evita",
    "evitó",
    "evito",
    "ausencia",
    "carece",
    "renunci",
    "se opone",
    "opuesto",
    "contrario",
    "lejos de",
    "en lugar de",
    "en vez de",
    "rechaza",
    "no ha",
    "no se",
    "never",
    "avoid",
    "absence",
    "shuns",
    "rejects",
    "instead of",
    "rather than",
)


def pole_stance(window: str, stems: set[str]) -> str:
    """How the prose treats one pole: it affirms it, negates it, or never names it."""
    clean = (window or "").lower().translate(ACCENTS)
    seen = False
    for stem in stems:
        index = clean.find(stem)
        while index != -1:
            seen = True
            before = clean[max(0, index - 50) : index]
            if not any(cue in before for cue in NEGATION_CUES):
                return "affirms"
            index = clean.find(stem, index + 1)
    return "negates" if seen else "absent"


def asserts_pole(window: str, stems: set[str]) -> bool:
    """True when some of the pole's terms appear without a negation right before them."""
    return pole_stance(window, stems) == "affirms"


def ensure_two_paragraphs(text: str) -> str:
    """Normalise the paragraph structure of one answer."""
    clean = text.replace("\\n", "\n").strip()
    if CURRENT_PARAGRAPHS == 1:
        return " ".join(clean.split())
    if "\n" in clean or len(clean) < 400:
        return clean
    boundaries = [match.end() for match in re.finditer(r"(?<=[.!?])\s+", clean)]
    if not boundaries:
        return clean
    middle = len(clean) / 2
    cut = min(boundaries, key=lambda position: abs(position - middle))
    return clean[:cut].rstrip() + "\n\n" + clean[cut:].lstrip()


def validate_text(
    axis: dict,
    es: str,
    en: str,
    status: str,
    label_numeric: str | None = None,
    bounds: dict | None = None,
    value: int | None = None,
    evidence_status: str | None = None,
) -> list[str]:
    limits = bounds or CURRENT_LENGTH
    problems: list[str] = []
    for label, text, _name, _left, _right in (
        ("es", es, axis["name_es"], axis["left_es"], axis["right_es"]),
        (
            "en",
            en,
            axis["name_en"] or axis["name_es"],
            axis["left_en"] or axis["left_es"],
            axis["right_en"] or axis["right_es"],
        ),
    ):
        floor = limits["min"] if label == "es" else max(200, limits["min"] - 80)
        if len(text) < floor:
            problems.append(f"{label} too short ({len(text)})")
        if len(text) > limits["max"]:
            problems.append(f"{label} too long ({len(text)})")
        if CURRENT_PARAGRAPHS > 1:
            paragraphs = [
                part.strip() for part in re.split(r"\n\s*\n|\n", text.strip()) if part.strip()
            ]
            if len(paragraphs) < 2 or min(len(part) for part in paragraphs) < 120:
                problems.append(f"{label} needs two separated paragraphs")
        if re.search(r"\d", text):
            problems.append(f"{label} contains digits")
        low = text.lower()
        for banned in BANNED:
            if banned in low:
                problems.append(f"{label} contains banned text {banned!r}")
        absence = (
            r"(?:\b(?:ausencia|falta|sin|absence|lack of|without)\b|"
            r"\bno\b.{0,80}\b(?:hay|existe|documenta|menci[oó]n|registra|recoge|"
            r"aborda|describe|evidence|data|source|reference|mention|record)\b)"
        )
        evidence = (
            r"\b(?:evidencia|evidence|datos|data|fuentes?|sources?|referencias?|references?|"
            r"menciones?|mentions?|pruebas?|proofs?|informaci[oó]n|information|material)\b"
        )
        centre = r"\b(?:neutr\w*|centr\w*|moderad\w*|indiferente|equidistante)\b"
        causation = (
            r"(?:\b(?:sit[uú]a|coloca|ubica|refleja|deriva|indica)\b|"
            r"\bse (?:debe|basa)\b|\bobedece\b|\bpor ello\b|\bpor tanto\b|"
            r"\btherefore\b|\bbecause\b|\bdue to\b|\breflects\b|\bplaces\b|"
            r"\bcentres? on\b)"
        )
        neutral_pattern = (
            rf"(?:{absence}.{{0,180}}{evidence}.{{0,100}}{causation}.{{0,100}}{centre}|"
            rf"{centre}.{{0,100}}{causation}.{{0,180}}{absence}.{{0,180}}{evidence})"
        )
        clauses = re.split(
            r"(?<=[.!?;])\s+|\b(?:pero|but|however|although|aunque|sin embargo)\b",
            low,
        )
        neutral_claim = next(
            (
                (clause, match)
                for clause in clauses
                if (match := re.search(neutral_pattern, clause))
            ),
            None,
        )
        if neutral_claim:
            clause, _match = neutral_claim
            explicitly_rejects_inference = re.search(
                r"\b(?:no|not|cannot|can't|does not|doesn't|never)\b.{0,140}"
                r"\b(?:prueb\w*|demostr\w*|establec\w*|signific\w*|permit\w*|"
                r"infer\w*|atrib\w*|equival\w*|prove\w*|establish\w*|show\w*|"
                r"demonstrat\w*|mean\w*|support\w*|treat\w*|regard\w*)\b",
                clause,
            )
        else:
            explicitly_rejects_inference = False
        if neutral_claim and not explicitly_rejects_inference:
            problems.append(f"{label} turns missing evidence into a neutral or central position")
        if status == "numeric" and value is not None and abs(int(value)) >= 10:
            correct = _left if int(value) < 0 else _right
            opposite = _right if int(value) < 0 else _left
            mentioned = _stems(low)
            if _stems(correct):
                stance = pole_stance(text[:300], _stems(correct))
                if stance == "negates":
                    # Value conflicts are reported, not rewritten: the editorial
                    # decision about the number belongs to the review of
                    # content/editorial/value-conflicts.md.
                    problems.append(f"{label} aviso: el texto apunta al polo contrario")
                elif stance == "absent":
                    problems.append(f"{label} aviso: no nombra el polo al inicio")
            if _stems(opposite) & mentioned and not _stems(correct) & mentioned:
                problems.append(f"{label} aviso: no nombra el polo correcto")
        if status == "numeric":
            candidates = " ".join(
                [
                    axis["name_es"],
                    axis["name_en"],
                    axis["left_es"],
                    axis["left_en"],
                    axis["right_es"],
                    axis["right_en"],
                    axis["block_es"],
                    axis["block_en"],
                ]
            )
            words = {token for token in re.split(r"\W+", candidates.lower()) if len(token) >= 5}
            text_words = [token for token in re.split(r"\W+", low) if token]
            if words and not any(
                word in low
                or any(
                    text_word.startswith(word[:5]) or word.startswith(text_word[:5])
                    for text_word in text_words
                )
                for word in words
            ):
                problems.append(f"{label} aviso: no nombra el eje ni sus polos")
    if es.strip() == en.strip():
        problems.append("translations are identical")
    return problems


EXTRACTS = ROOT / "content" / "editorial" / "wikipedia-extracts"
EXTRACTS_FULL = EXTRACTS / "full"
EXTRACTS_SECTIONS = EXTRACTS / "sections"
EXTRACTS_FULLTEXT = EXTRACTS / "fulltext"
EXTRACT_LIMITS = {False: 3000, True: 24000}
EXTRACT_CACHE: dict[str, dict[str, str]] = {}
REFERENCE_LOCK = threading.Lock()
SECTION_LIMIT = 5200
SECTION_KEYWORDS = (
    "ideolog",
    "historia",
    "pensamiento",
    "doctrina",
    "programa",
    "gobierno",
    "presiden",
    "trayectoria",
    "posici",
    "polític",
    "politic",
    "actuaci",
    "econom",
    "biograf",
    "carrera",
    "mandato",
    "vida",
    "legado",
    "eleccion",
    "partido",
    "movimiento",
    "gobiern",
)
SECTION_SKIP = (
    "referenc",
    "enlaces",
    "véase",
    "vease",
    "notas",
    "bibliograf",
    "see also",
    "external links",
    "notes",
    "references",
    "further reading",
    "galería",
    "gallery",
)


def wikipedia_extract(language: str, url: str, full: bool = False) -> str:
    """Factual extract of the entity article, cached on disk.

    ``full=False`` returns the lead section only; ``full=True`` returns the
    beginning of the whole article (lead plus the first history sections), which
    is what gives the model concrete episodes to justify each axis with.
    """
    match = re.search(r"wikipedia\.org/wiki/(.+)$", url or "")
    if not match:
        return ""
    title = urllib.parse.unquote(match.group(1))
    key = hashlib.sha1(f"{language}:{title}:{full}".encode()).hexdigest()
    path = (EXTRACTS_FULL if full else EXTRACTS) / f"{key}.txt"
    limit = EXTRACT_LIMITS[full]
    if path.exists():
        return path.read_text(encoding="utf-8")[:limit]
    query = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "extracts",
            "exintro": 0 if full else 1,
            "explaintext": 1,
            "redirects": 1,
            "titles": title,
        }
    )
    try:
        payload = wiki_json(f"https://{language}.wikipedia.org/w/api.php?{query}")
        pages = payload.get("query", {}).get("pages", [])
        extract = (pages[0].get("extract") or "") if pages else ""
    except Exception:
        extract = ""
    path.parent.mkdir(parents=True, exist_ok=True)
    if extract:
        path.write_text(extract, encoding="utf-8")
    return extract[:limit]


def http_json(url: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "IdeologicalAtlas/1.0 (grounding; contact: project maintainers)"},
    )
    return json.loads(request_bytes(request, 30).decode("utf-8"))


WIKI_LOCK = threading.Lock()
WIKI_LAST_CALL = [0.0]
WIKI_INTERVAL = 1.0


def wiki_json(url: str, attempts: int = 4) -> dict:
    """Serialised, rate-limited Wikipedia API call (the API answers 429 when hammered)."""
    last: Exception | None = None
    for attempt in range(attempts):
        with WIKI_LOCK:
            wait = WIKI_INTERVAL - (time.monotonic() - WIKI_LAST_CALL[0])
            if wait > 0:
                time.sleep(wait)
            try:
                payload = http_json(url)
            except Exception as error:
                payload = {}
                last = error
            WIKI_LAST_CALL[0] = time.monotonic()
        if payload:
            return payload
        time.sleep(2 + 3 * attempt)
    if last:
        raise last
    return {}


def strip_html(html: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_module.unescape(text)
    text = re.sub(r"\[\s*\d+\s*\]", " ", text)
    return " ".join(text.split())


def wikipedia_sections(language: str, url: str) -> str:
    """Plain text of the sections that usually explain positions and record.

    The extracts API truncates plain text to the lead, so the sections with the
    political record are fetched one by one and cached on disk.
    """
    match = re.search(r"wikipedia\.org/wiki/(.+)$", url or "")
    if not match:
        return ""
    title = urllib.parse.unquote(match.group(1))
    key = hashlib.sha1(f"{language}:{title}:sections".encode()).hexdigest()
    path = EXTRACTS_SECTIONS / f"{key}.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")[:SECTION_LIMIT]
    base = f"https://{language}.wikipedia.org/w/api.php?"
    try:
        index = wiki_json(
            base
            + urllib.parse.urlencode(
                {
                    "action": "parse",
                    "format": "json",
                    "formatversion": "2",
                    "page": title,
                    "prop": "sections",
                    "redirects": 1,
                }
            )
        )
        sections = (index.get("parse") or {}).get("sections") or []
    except Exception:
        sections = []
    eligible = [
        section
        for section in sections
        if section.get("toclevel") == 1
        and not any(word in str(section.get("line") or "").lower() for word in SECTION_SKIP)
    ]
    preferred = [
        section
        for section in eligible
        if any(word in str(section.get("line") or "").lower() for word in SECTION_KEYWORDS)
    ]
    # Articles without an "Ideología"/"Historia" heading still have a record: fall
    # back to the first sections of the article so the model is not left empty.
    ordered = preferred + [section for section in eligible if section not in preferred]
    chunks: list[str] = []
    for section in ordered:
        line = str(section.get("line") or "")
        try:
            payload = wiki_json(
                base
                + urllib.parse.urlencode(
                    {
                        "action": "parse",
                        "format": "json",
                        "formatversion": "2",
                        "page": title,
                        "prop": "text",
                        "section": str(section.get("index")),
                        "disableeditsection": 1,
                    }
                )
            )
        except Exception:
            continue
        raw = (payload.get("parse") or {}).get("text") or ""
        if isinstance(raw, dict):
            raw = raw.get("*") or ""
        text = strip_html(str(raw))
        if len(text) < 200:
            continue
        chunks.append(f"{line}. {text[:2400]}")
        if len(chunks) >= 3:
            break
    extract = "\n\n".join(chunks)
    path.parent.mkdir(parents=True, exist_ok=True)
    if extract:
        path.write_text(extract, encoding="utf-8")
    return extract[:SECTION_LIMIT]


FULLTEXT_LIMIT = 200_000
FULLTEXT_UNAVAILABLE = False


def wikipedia_fulltext(language: str, url: str) -> str:
    """Whole plain-text article, cached on disk.

    The extracts API truncates plain text to the lead, so the complete article is
    fetched in a single parse request (section-by-section fetching makes the API
    answer 429) and cleaned before the caller picks the passages that matter.
    """
    match = re.search(r"wikipedia\.org/wiki/(.+)$", url or "")
    if not match:
        return ""
    global FULLTEXT_UNAVAILABLE
    if FULLTEXT_UNAVAILABLE:
        return ""
    title = urllib.parse.unquote(match.group(1))
    key = hashlib.sha1(f"{language}:{title}:fulltext".encode()).hexdigest()
    path = EXTRACTS_FULLTEXT / f"{key}.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")[:FULLTEXT_LIMIT]
    base = f"https://{language}.wikipedia.org/w/api.php?"
    try:
        payload = wiki_json(
            base
            + urllib.parse.urlencode(
                {
                    "action": "parse",
                    "format": "json",
                    "formatversion": "2",
                    "page": title,
                    "prop": "text",
                    "redirects": 1,
                    "disableeditsection": 1,
                }
            )
        )
    except Exception:
        # The API answers 429 when it is hammered: stop asking for the rest of the run.
        FULLTEXT_UNAVAILABLE = True
        return ""
    raw = (payload.get("parse") or {}).get("text") or ""
    if isinstance(raw, dict):
        raw = raw.get("*") or ""
    extract = article_text(str(raw))
    path.parent.mkdir(parents=True, exist_ok=True)
    if extract:
        path.write_text(extract, encoding="utf-8")
    return extract[:FULLTEXT_LIMIT]


ARTICLE_NOISE = (
    r"<(table|style|figure|sup)\b.*?</\1>",
    r'<div class="[^"]*(navbox|infobox|metadata|reflist|mw-references)[^"]*".*?</div>',
    r'<ol class="references".*?</ol>',
)


def article_text(html: str) -> str:
    """Plain text of an article, dropping tables, boxes, notes and references."""
    text = html or ""
    for pattern in ARTICLE_NOISE:
        text = re.sub(pattern, " ", text, flags=re.S | re.I)
    text = re.sub(r"<h[2-6][^>]*>(.*?)</h[2-6]>", r"\n\n\1\n\n", text, flags=re.S | re.I)
    text = re.sub(r"</(p|li|div|td|tr)>", "\n", text, flags=re.I)
    text = strip_html(text)
    lines = [
        line.strip()
        for line in text.split("\n")
        if len(line.strip()) > 30 and not line.strip().startswith("^")
    ]
    return "\n".join(lines)


def relevant_passages(text: str, terms: set[str], limit: int = 2400) -> str:
    """Paragraphs of an article that mention the terms of the question."""
    paragraphs = [
        part.strip() for part in re.split(r"\n{1,}", text or "") if len(part.strip()) > 80
    ]
    scored = []
    for index, paragraph in enumerate(paragraphs):
        clean = paragraph.lower().translate(ACCENTS)
        score = sum(1 for term in terms if term in clean)
        if score:
            scored.append((score, index, paragraph))
    if not scored:
        return ""
    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen = sorted(scored[:8], key=lambda item: item[1])
    return " ".join(paragraph for _, _, paragraph in chosen)[:limit]


def entity_reference(entity: dict, content_sources: dict[str, dict]) -> dict:
    """Cached documentary extracts and the closed list of sources the model may cite."""
    uuid = entity["uuid"]
    with REFERENCE_LOCK:
        if uuid in EXTRACT_CACHE:
            return EXTRACT_CACHE[uuid]
        evidence_index = EVIDENCE_CACHE / uuid / "index.json"
        try:
            cached = load(evidence_index) if evidence_index.exists() else {}
        except (OSError, json.JSONDecodeError):
            cached = {}
        links = entity.get("wikipedia_urls") or {}
        extract_es = str(cached.get("wikipedia_es") or "").strip() if links.get("es") else ""
        extract_en = str(cached.get("wikipedia_en") or "").strip() if links.get("en") else ""
        if links.get("es") and not extract_es:
            extract_es = wikipedia_extract("es", links["es"], full=True)
        if links.get("en") and not extract_en:
            extract_en = wikipedia_extract("en", links["en"], full=True)
        if links.get("es") and not extract_es:
            extract_es = wikipedia_extract("es", links["es"])
        if links.get("en") and not extract_en:
            extract_en = wikipedia_extract("en", links["en"])
        record_es = wikipedia_sections("es", links.get("es", "")) if links.get("es") else ""
        record_en = wikipedia_sections("en", links.get("en", "")) if links.get("en") else ""
        allowed: list[tuple[str, str]] = []
        for language, url in links.items():
            language_extract = extract_es if language == "es" else extract_en
            language_record = record_es if language == "es" else record_en
            if language_extract or language_record:
                allowed.append((f"Wikipedia ({language})", url))
        web_evidence: list[dict[str, str]] = []
        for source in (cached.get("web") or [])[:4]:
            relative = Path(str(source.get("path") or ""))
            if relative.is_absolute() or ".." in relative.parts:
                continue
            source_path = (EVIDENCE_CACHE / uuid / relative).resolve()
            if not source_path.is_relative_to((EVIDENCE_CACHE / uuid).resolve()):
                continue
            try:
                text = source_path.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if not text:
                continue
            title = str(source.get("title") or source.get("url") or "Fuente documental")
            url = str(source.get("url") or "").strip()
            publisher = str(source.get("publisher") or "").strip()
            text_type = str(source.get("text_type") or "verbatim_excerpt")
            web_evidence.append(
                {
                    "title": title,
                    "url": url,
                    "publisher": publisher,
                    "text_type": text_type,
                    "text": text,
                    "prompt_text": source_excerpt(text, source),
                }
            )
            if url:
                allowed.append((title, url))
        EXTRACT_CACHE[uuid] = {
            "extract_es": extract_es,
            "extract_en": extract_en,
            "record_es": record_es,
            "record_en": record_en,
            "web_evidence": web_evidence,
            "allowed": allowed,
        }
    return EXTRACT_CACHE[uuid]


def build_prompt(
    entity: dict,
    axes_block: list[dict],
    vector: list[dict],
    positioning: str,
    reference: dict | None = None,
) -> str:
    lines = [
        "ENTIDAD",
        f"- Nombre: {entity['name_es']} / {entity['name_en']}",
        f"- Tipo: {entity['entity_type']}",
        f"- Lugar: {', '.join(str(place) for place in entity.get('places') or []) or 'no indicado'}",
        f"- Descripción catalogada: {clip(entity.get('description_neutral_es') or entity.get('description_es') or '', 700)}",
    ]
    period = " a ".join(
        str(part) for part in (entity.get("period_start"), entity.get("period_end")) if part
    )
    if period:
        lines.insert(3, f"- Periodo: {period}")
    if positioning:
        lines.append(f"- Rasgos documentados de su postura: {clip(positioning, 500)}")
    reference = reference or {}
    material_blocks = presented_reference_blocks(reference)
    if material_blocks:
        lines.append("")
        lines.append(
            "MATERIAL DE REFERENCIA (única base factual permitida; no añadas datos que no estén aquí. "
            "Si un hecho concreto no aparece en este material, no lo menciones: escribe la justificación "
            "con lo que sí aparece, aunque sea más general)"
        )
        lines.extend(f"[{label}] {text}" for label, text, _quoteable in material_blocks)
    allowed = reference.get("allowed") or []
    if allowed:
        lines.append("")
        lines.append("FUENTES PERMITIDAS (cita solo estas, con su URL exacta; ninguna otra)")
        for title, url in allowed:
            lines.append(f"- {title}: {url}")
    if vector:
        lines.append("")
        lines.append(
            "RESTO DEL PERFIL (nombre del eje = valor, para mantener coherencia; no lo comentes)"
        )
        lines.append("; ".join(f"{row['name']}={row['value']}" for row in vector))
    lines.append("")
    lines.append("EJES A JUSTIFICAR")
    for index, item in enumerate(axes_block, start=1):
        axis = item["axis"]
        lines.extend(
            [
                f"{index}. ID: {index}",
                f"   Bloque: {axis['block_es']}",
                f"   Eje: {axis['name_es']} / {axis['name_en']}",
                f'   Escala: "{axis["left_es"]}" (valores negativos) frente a "{axis["right_es"]}" (valores positivos)',
                f"   Definición del eje: {clip(axis.get('description_es') or axis.get('description_en') or '', 500)}",
                f"   Posición de la entidad: {item['value_label']} → {position_direction(axis, item['position'])}",
            ]
        )
    lines.append("")
    lines.append(
        "Redacta ahora la justificación de cada ID en los dos idiomas, sin ninguna cifra, "
        f"con {CURRENT_LENGTH['range']} caracteres por idioma y fuentes reales. "
        "Devuelve el JSON pedido usando ese mismo ID."
    )
    return "\n".join(lines)


def source_uuid(url: str) -> str:
    return "web-" + hashlib.sha1(url.strip().encode("utf-8")).hexdigest()[:16]


def axis_view() -> dict[str, dict]:
    axes = [
        row["fields"]
        for row in load(FIXTURES / "03_axes.json")
        if row["model"] == "ideology.ideologyaxis"
    ]
    sections = {
        row["pk"]: row["fields"]
        for row in load(FIXTURES / "02_sections.json")
        if row["model"] == "ideology.ideologysection"
    }
    view: dict[str, dict] = {}
    for fields in axes:
        uuid = fields["uuid"].replace("-", "")
        section = sections.get(fields.get("section")) or {}
        if not section or not fields.get("visible", True):
            continue
        if "[TEST" in (fields.get("name_es") or ""):
            continue
        view[uuid] = {
            "uuid": uuid,
            "name_es": fields.get("name_es") or "",
            "name_en": fields.get("name_en") or "",
            "left_es": fields.get("left_label_es") or fields.get("left_label") or "",
            "right_es": fields.get("right_label_es") or fields.get("right_label") or "",
            "left_en": fields.get("left_label_en") or fields.get("left_label") or "",
            "right_en": fields.get("right_label_en") or fields.get("right_label") or "",
            "description_es": fields.get("description_es") or fields.get("description") or "",
            "description_en": fields.get("description_en") or fields.get("description") or "",
            "block_es": section.get("name_es") or "",
            "block_en": section.get("name_en") or section.get("name_es") or "",
            "section_uuid": section.get("uuid", "").replace("-", ""),
        }
    return view


DIRECTION_BANDS = ((80, "extremo"), (55, "claro"), (30, "moderado"), (10, "leve"), (0, "centro"))


def position_direction(axis: dict, position: dict) -> str:
    """Describe the side in words so the model cannot invert the scale."""
    if position.get("status") != "numeric" or position.get("value") is None:
        return "sin posición numérica"
    value = int(position["value"])
    if abs(value) < 10:
        return "prácticamente en el centro de la escala"
    pole = axis["left_es"] if value < 0 else axis["right_es"]
    side = "negativo" if value < 0 else "positivo"
    band = next(name for limit, name in DIRECTION_BANDS if abs(value) >= limit)
    grado = {
        "extremo": "en el extremo",
        "claro": "claramente",
        "moderado": "con una inclinación moderada",
        "leve": "ligeramente",
        "centro": "en el centro",
    }[band]
    return f'{grado} del lado {side} "{pole}"'


def row_score(row: dict) -> tuple[int, int, int]:
    """Prefer cited, auditable answers within the requested length range."""
    texts = [str(row.get("es") or ""), str(row.get("en") or "")]
    within = sum(1 for text in texts if CURRENT_LENGTH["min"] <= len(text) <= CURRENT_LENGTH["max"])
    evidence_status = row.get("evidence_status")
    quote = str(row.get("evidence_quote_es") or "").strip()
    grounded = int(
        (evidence_status == "direct" and bool(quote))
        or (evidence_status == "no_direct_evidence" and not quote)
    )
    return (1 if row.get("sources") else 0, grounded, within)


def value_label(position: dict) -> str:
    status = position.get("status")
    if status != "numeric":
        return f"sin valor numérico (estado: {status})"
    value = position.get("value")
    margins = f"−{position.get('margin_left', 0)}/+{position.get('margin_right', 0)}"
    return f"{value}/100 (margen {margins})"


def checkpoint_path(run_dir: Path, task: dict) -> Path:
    """Give every profile/section chunk its own resumable file."""
    chunk_key = task.get("chunk_key")
    suffix = f"__{chunk_key}" if chunk_key else ""
    return run_dir / f"{task['profile_uuid']}__{task['section_uuid']}{suffix}.json"


def run_task(
    task: dict,
    key: str,
    model: str,
    usage: Usage,
    source_cache: dict[str, bool],
    verify_sources: bool,
    run_dir: Path,
    force: bool = False,
    provider: str = "gemini",
) -> dict:
    target = checkpoint_path(run_dir, task)
    cached_rows: list[dict] = []
    repair_axis_ids: set[str] = set()
    reference = entity_reference(task["entity"], task.get("content_sources") or {})
    task["reference"] = reference
    if target.exists() and not force:
        try:
            cached = load(target)
        except json.JSONDecodeError:
            target.unlink(missing_ok=True)
            cached = None
        if cached:
            # Revalidate cached answers on resume. Pole/alignment warnings matter
            # editorially too: a nominally complete chunk with one must be repaired
            # instead of being skipped forever.
            stored = cached.get("justifications") or []
            if stored:
                stored_problems, stored_missing = validate_answer(task, {"justifications": stored})
                if not stored_problems and not stored_missing:
                    cached["status"] = "ok"
                    cached["problems"] = []
                    cached["missing"] = []
                    target.write_text(
                        json.dumps(cached, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    return cached
                repair_axis_ids.update(stored_missing)
                for problem in stored_problems:
                    repair_axis_ids.update(
                        item["axis_uuid"]
                        for item in task["items"]
                        if problem.startswith(item["axis_uuid"])
                    )
                if not repair_axis_ids:
                    repair_axis_ids.update(item["axis_uuid"] for item in task["items"])
                cached_rows = [
                    row for row in stored if str(row.get("axis_uuid") or "") not in repair_axis_ids
                ]
    instruction = SYSTEM_INSTRUCTION.replace("{length_range}", CURRENT_LENGTH["range"]).replace(
        "{format_rule}", PARAGRAPH_RULES[CURRENT_PARAGRAPHS]
    )
    collected: dict[str, dict] = {}
    attempts_by_axis: dict[str, list[dict]] = {}
    problems: list[str] = []
    current_task = task
    if repair_axis_ids:
        current_task = {
            **task,
            "items": [item for item in task["items"] if item["axis_uuid"] in repair_axis_ids],
        }
    for row in cached_rows:
        attempts_by_axis.setdefault(str(row.get("axis_uuid") or ""), []).append(row)
    for attempt_index in range(2):
        prompt = build_prompt(
            current_task["entity"],
            current_task["items"],
            current_task["vector"],
            current_task["positioning"],
            reference,
        )
        if provider in {"deepseek", "openrouter", "ollama", "codex"}:
            body = {"system": instruction, "user": prompt, "json_mode": True}
        else:
            body = {
                "systemInstruction": {"parts": [{"text": instruction}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.7,
                    "responseMimeType": "application/json",
                    "responseSchema": RESPONSE_SCHEMA,
                },
            }
        mapping = {
            str(index): item["axis_uuid"]
            for index, item in enumerate(current_task["items"], start=1)
        }
        try:
            payload = api_call(
                key,
                model,
                body,
                timeout=600 if provider == "codex" else 240,
                provider=provider,
            )
        except Exception:
            # Keep the first response when a corrective retry fails (including
            # a model timeout or exhausted quota); the checkpoint can then be
            # resumed without paying again for the whole chunk.
            if attempt_index > 0 and attempts_by_axis:
                break
            raise
        meta = payload["usage"]
        usage.add(
            int(meta.get("promptTokenCount") or 0),
            int(meta.get("candidatesTokenCount") or 0),
            int(meta.get("cachedTokenCount") or 0),
            float(meta.get("reportedCost") or 0.0),
        )
        answer = normalise_answer(parse_model_json(payload["text"]), mapping)
        problems, missing = validate_answer(current_task, answer)
        current_axis_ids = {item["axis_uuid"] for item in current_task["items"]}
        for row in answer.get("justifications", []):
            for label in ("es", "en"):
                if row.get(label):
                    row[label] = ensure_two_paragraphs(str(row[label]))
        # Treat all editorial defects as repairable, including pole and alignment
        # warnings, so those axes do not silently enter the published fixture.
        hard = problems
        invalid_response_ids = set(missing)
        for problem in hard:
            invalid_response_ids.update(
                axis_uuid for axis_uuid in current_axis_ids if problem.startswith(axis_uuid)
            )
        for axis_uuid in invalid_response_ids:
            # Do not let an answer already rejected by the evidence/format
            # validator outrank a corrected answer by length or citation count.
            attempts_by_axis.pop(axis_uuid, None)
        for row in answer.get("justifications", []):
            axis_uuid = str(row.get("axis_uuid") or "").strip()
            if axis_uuid in current_axis_ids and axis_uuid not in invalid_response_ids:
                attempts_by_axis.setdefault(axis_uuid, []).append(row)
        if (not hard and not missing) or attempt_index == 1:
            break
        retry_ids = set(missing)
        for problem in hard:
            for axis_uuid in current_axis_ids:
                if problem.startswith(axis_uuid):
                    retry_ids.add(axis_uuid)
        if not retry_ids:
            retry_ids = current_axis_ids
        retry_items = [item for item in current_task["items"] if item["axis_uuid"] in retry_ids]
        current_task = {**task, "items": retry_items}
        current_task["reference"] = reference
    for axis_uuid, rows in attempts_by_axis.items():
        collected[axis_uuid] = max(rows, key=row_score)
    final_problems, missing = validate_answer(task, {"justifications": list(collected.values())})
    rows = []
    missing_sources = 0
    for axis_uuid, row in collected.items():
        for label in ("es", "en"):
            if row.get(label):
                row[label] = ensure_two_paragraphs(str(row[label]))
        sources = verified_sources(row, source_cache, verify_sources)
        if not sources:
            missing_sources += 1
        rows.append(
            {
                "axis_uuid": axis_uuid,
                "evidence_status": str(row.get("evidence_status") or "").strip(),
                "evidence_quote_es": str(row.get("evidence_quote_es") or "").strip(),
                "es": str(row.get("es") or "").strip(),
                "en": str(row.get("en") or "").strip(),
                "conflict": str(row.get("conflicto") or "").strip()[:400],
                "sources": sources,
            }
        )
    status = "ok" if not final_problems and not missing else "partial"
    result = {
        "status": status,
        "profile_uuid": task["profile_uuid"],
        "entity_uuid": task["entity_uuid"],
        "section_uuid": task["section_uuid"],
        "model": model,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "problems": final_problems,
        "missing": missing,
        "rows_without_sources": missing_sources,
        "justifications": rows,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def validate_answer(task: dict, answer: dict) -> tuple[list[str], list[str]]:
    """Return (text problems, missing axis ids). Sources are filtered separately."""
    problems: list[str] = []
    expected = {item["axis_uuid"]: item for item in task["items"]}
    seen: set[str] = set()
    for row in answer.get("justifications", []):
        axis_uuid = str(row.get("axis_uuid", "")).strip()
        if axis_uuid not in expected:
            problems.append(f"unknown axis {axis_uuid}")
            continue
        seen.add(axis_uuid)
        item = expected[axis_uuid]
        if not (row.get("sources") or []):
            problems.append(f"{axis_uuid}: sin fuentes")
        allowed_urls = {url for _title, url in (task.get("reference") or {}).get("allowed") or []}
        for source in row.get("sources") or []:
            source_url = str(source.get("url") or "").strip()
            if source_url not in allowed_urls:
                problems.append(f"{axis_uuid}: fuente no permitida {source_url}")
        quote = str(row.get("evidence_quote_es") or "").strip()
        reference = task.get("reference") or {}
        material = " ".join(
            text for _label, text, quoteable in presented_reference_blocks(reference) if quoteable
        )
        evidence_status = str(row.get("evidence_status") or "").strip()
        if evidence_status not in {"direct", "no_direct_evidence"}:
            problems.append(f"{axis_uuid}: falta el estado de evidencia")
        if evidence_status == "direct" and not quote:
            problems.append(f"{axis_uuid}: falta la cita literal de auditoría")
        elif evidence_status == "no_direct_evidence" and quote:
            problems.append(f"{axis_uuid}: una cita exige evidencia directa")
        elif quote:

            def normalise(value: str) -> str:
                return "".join(
                    character
                    for character in unicodedata.normalize("NFKD", value).casefold()
                    if character.isalnum()
                )

            if not 8 <= len(quote.split()) <= 30 or normalise(quote) not in normalise(material):
                problems.append(f"{axis_uuid}: la cita literal no aparece en el material")
            else:
                axis = item["axis"]
                axis_terms = {
                    token
                    for token in re.findall(
                        r"[a-záéíóúüñ]{5,}",
                        " ".join(
                            str(axis.get(key) or "")
                            for key in (
                                "name_es",
                                "name_en",
                                "left_es",
                                "left_en",
                                "right_es",
                                "right_en",
                            )
                        ).casefold(),
                    )
                    if token
                    not in {
                        "public",
                        "political",
                        "política",
                        "politico",
                        "político",
                        "general",
                        "right",
                        "left",
                        "frente",
                        "versus",
                    }
                }
                quote_terms = set(re.findall(r"[a-záéíóúüñ]{5,}", quote.casefold()))
                if not axis_terms.intersection(quote_terms):
                    problems.append(f"{axis_uuid}: la cita literal no está relacionada con el eje")
        es = str(row.get("es") or "").strip()
        en = str(row.get("en") or "").strip()
        problems.extend(
            f"{axis_uuid}: {problem}"
            for problem in validate_text(
                item["axis"],
                es,
                en,
                item["position"]["status"],
                bounds=CURRENT_LENGTH,
                value=item["position"].get("value"),
                evidence_status=evidence_status,
            )
        )
    missing = sorted(set(expected) - seen)
    return problems, missing


def verified_sources(row: dict, source_cache: dict[str, bool], verify: bool) -> list[dict]:
    kept: list[dict] = []
    for source in (row.get("sources") or [])[:3]:
        url = str(source.get("url") or "").strip()
        title = str(source.get("title") or "").strip()
        if not url or not title:
            continue
        if verify and not verify_url(url, source_cache):
            continue
        kept.append(
            {
                "title": title[:200],
                "url": url,
                "publisher": str(source.get("publisher") or "").strip()[:120],
            }
        )
    return kept


def build_tasks(
    catalogue: dict,
    axes: dict[str, dict],
    only: list[str],
    limit: int | None,
    chunk_size: int,
    selected_axes: list[str] | None = None,
) -> list[dict]:
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    content_sources = {source["uuid"]: source for source in catalogue.get("sources", [])}
    positioning = load(POSITIONING) if POSITIONING.exists() else {}
    positioning.pop("_readme", None)
    tasks: list[dict] = []
    for profile in catalogue["profiles"]:
        # Explicit editorial manifests may include a complete-but-unpublished
        # draft. Those profiles need their evidence written before review can
        # promote them; unselected drafts remain untouched in normal runs.
        if profile.get("status") != "published" and not (only and profile.get("status") == "draft"):
            continue
        if profile.get("scope", "general") != "general":
            continue
        entity = entities.get(profile["entity_uuid"])
        if not entity or entity.get("status") == "retired":
            continue
        if only and entity["name_es"] not in only and entity["name_en"] not in only:
            continue
        vector = (
            []
            if SKIP_VECTOR
            else [
                {
                    "name": axes[position["axis_uuid"]]["name_es"],
                    "value": position.get("value") if position.get("status") == "numeric" else 0,
                }
                for position in profile["positions"]
                if position["axis_uuid"] in axes
            ]
        )
        items: list[dict] = []
        wanted = {value.replace("-", "") for value in (selected_axes or [])}
        for position in profile["positions"]:
            axis = axes.get(position["axis_uuid"])
            if not axis:
                continue
            if wanted and position["axis_uuid"] not in wanted:
                continue
            items.append(
                {
                    "axis_uuid": position["axis_uuid"],
                    "axis": axis,
                    "position": position,
                    "value_label": value_label(position),
                    "previous": position.get("justification_es") or "",
                }
            )
        items.sort(key=lambda item: item["axis"]["section_uuid"])
        for chunk_index, start in enumerate(range(0, len(items), chunk_size)):
            chunk = items[start : start + chunk_size]
            chunk_key = hashlib.sha1(
                "|".join(item["axis_uuid"] for item in chunk).encode("utf-8")
            ).hexdigest()[:12]
            tasks.append(
                {
                    "profile_uuid": profile["uuid"],
                    "entity_uuid": entity["uuid"],
                    "entity": entity,
                    "section_uuid": chunk[0]["axis"]["section_uuid"],
                    "chunk_key": chunk_key,
                    "chunk_index": chunk_index,
                    "items": chunk,
                    "vector": vector,
                    "positioning": (positioning.get(entity["name_es"]) or {}).get("es", ""),
                    "content_sources": content_sources,
                }
            )
        if limit and len({task["profile_uuid"] for task in tasks}) >= limit:
            break
    return tasks


def write_fixture(run_dir: Path, tasks: list[dict], model: str) -> dict:
    """Assemble the fixture from the answered chunks of the requested scope."""
    profiles: dict[str, dict] = {}
    sources: dict[str, dict] = {}
    counts = {"ok": 0, "partial": 0, "missing": 0}
    accessed = time.strftime("%Y-%m-%d", time.gmtime())
    for task in tasks:
        path = checkpoint_path(run_dir, task)
        if not path.exists():
            counts["missing"] += len(task["items"])
            continue
        result = load(path)
        counts[result["status"] if result["status"] in counts else "partial"] += 1
        bucket = profiles.setdefault(
            task["profile_uuid"], {"entity_uuid": task["entity_uuid"], "sections": {}}
        )
        section_of = {item["axis_uuid"]: item["axis"]["section_uuid"] for item in task["items"]}
        for row in result.get("justifications", []):
            axis_uuid = str(row.get("axis_uuid", "")).strip()
            if axis_uuid not in section_of:
                continue
            section = bucket["sections"].setdefault(section_of[axis_uuid], {})
            ids: list[str] = []
            for source in (row.get("sources") or [])[:3]:
                url = str(source.get("url") or "").strip()
                title = str(source.get("title") or "").strip()
                if not url or not title:
                    continue
                uuid = source_uuid(url)
                sources[uuid] = {
                    "uuid": uuid,
                    "title": title,
                    "url": url,
                    "publisher": str(source.get("publisher") or "").strip()
                    or urllib.parse.urlparse(url).hostname
                    or "",
                    "accessed": accessed,
                    "locator": "",
                }
                ids.append(uuid)
            section[axis_uuid] = {
                "en": row.get("en", ""),
                "es": row.get("es", ""),
                "evidence_status": row.get("evidence_status", ""),
                "evidence_quote_es": row.get("evidence_quote_es", ""),
                "source_ids": ids,
                "status": result["status"],
            }
    return {
        "model": model,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "counts": counts,
        "sources": sorted(sources.values(), key=lambda item: item["uuid"]),
        "profiles": [
            {
                "profile_uuid": uuid,
                "entity_uuid": data["entity_uuid"],
                "sections": [
                    {"section_uuid": section_uuid, "axes": axes}
                    for section_uuid, axes in sorted(data["sections"].items())
                ],
            }
            for uuid, data in sorted(profiles.items())
        ],
    }


def write_report(path: Path, run_dir: Path, tasks: list[dict], model: str) -> None:
    """Human-readable sample of the answered chunks, for editorial review."""
    lines = [
        "# Muestra de justificaciones generadas",
        "",
        f"Modelo: `{model}`. Textos generados por `generate_position_justifications.py`;",
        "cada fila explica por qué la entidad ocupa ese valor en ese eje, con fuentes verificadas.",
        "",
    ]
    for task in tasks:
        target = checkpoint_path(run_dir, task)
        if not target.exists():
            continue
        result = load(target)
        rows = {row["axis_uuid"]: row for row in result.get("justifications", [])}
        if not rows:
            continue
        lines.append(f"## {task['entity']['name_es']}")
        lines.append("")
        for item in task["items"][:3]:
            row = rows.get(item["axis_uuid"])
            axis = item["axis"]
            if not row:
                continue
            lines.append(f"### {axis['name_es']} · {item['value_label']}")
            lines.append("")
            lines.append(row["es"].strip())
            lines.append("")
            lines.append(row["en"].strip())
            if row.get("sources"):
                lines.append("")
                lines.append(
                    "Fuentes: "
                    + "; ".join(
                        f"[{source['title']}]({source['url']})" for source in row["sources"]
                    )
                )
            lines.append("")
        break
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"report written to {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify key and model, then exit")
    parser.add_argument("--pilot", action="store_true", help="only Gobierno de Alberto Fujimori")
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument(
        "--manifest", type=Path, help="batch manifest with the entity names to generate"
    )
    parser.add_argument("--limit", type=int)
    parser.add_argument("--axis", action="append", default=[], help="only these axis UUIDs")
    parser.add_argument("--max-tasks", type=int)
    parser.add_argument(
        "--task-offset",
        type=int,
        default=0,
        help="skip this many selected chunks before --max-tasks, for daily quota-sized waves",
    )
    parser.add_argument("--chunk-size", type=int, default=40)
    parser.add_argument("--length", choices=tuple(LENGTH_PROFILES), default="medium")
    parser.add_argument("--paragraphs", type=int, choices=(1, 2), default=2)
    parser.add_argument(
        "--run-suffix",
        default="",
        help="extra checkpoint namespace for a materially revised editorial prompt",
    )
    parser.add_argument(
        "--no-vector", action="store_true", help="omit the 280-axis profile summary"
    )
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--dry-run", action="store_true", help="print the first prompt and exit")
    parser.add_argument(
        "--report", type=Path, help="write a readable sample of the answered chunks"
    )
    parser.add_argument("--no-verify-sources", action="store_true")
    parser.add_argument("--force", action="store_true", help="regenerate chunks that are not ok")
    parser.add_argument(
        "--provider",
        choices=("gemini", "deepseek", "openrouter", "ollama", "codex"),
        default="gemini",
    )
    parser.add_argument("--model", default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--price-in", type=float, default=None, help="USD per million input tokens")
    parser.add_argument(
        "--price-out", type=float, default=None, help="USD per million output tokens"
    )
    parser.add_argument(
        "--price-cached", type=float, default=None, help="USD per million cached input tokens"
    )
    args = parser.parse_args()

    env = load_env()
    if args.provider == "codex":
        key = "chatgpt-subscription"
        model = args.model or os.environ.get("CODEX_MODEL") or "gpt-6-luna"
        default_in = default_out = default_cached = 0.0
    elif args.provider == "ollama":
        key = "local-ollama"
        model = args.model or os.environ.get("OLLAMA_MODEL") or "qwen3:4b"
        default_in = default_out = default_cached = 0.0
    elif args.provider == "openrouter":
        key = args.api_key or os.environ.get("OPENROUTER_API_KEY") or env.get("OPENROUTER_API_KEY")
        model = (
            args.model
            or os.environ.get("OPENROUTER_MODEL")
            or env.get("OPENROUTER_MODEL")
            or "~deepseek/deepseek-v4-flash-latest"
        )
        default_in, default_out, default_cached = known_prices(model, (0.04, 0.10, 0.01))
    elif args.provider == "deepseek":
        key = args.api_key or os.environ.get("DEEPSEEK_API_KEY") or env.get("DEEPSEEK_API_KEY")
        model = (
            args.model
            or os.environ.get("DEEPSEEK_MODEL")
            or env.get("DEEPSEEK_MODEL")
            or "deepseek-flash"
        )
        default_in, default_out, default_cached = known_prices(model, (0.15, 0.60, 0.003))
    else:
        key = args.api_key or os.environ.get("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
        model = args.model or os.environ.get("GEMINI_MODEL") or env.get("GEMINI_MODEL")
        default_in, default_out, default_cached = known_prices(model, (0.30, 2.50, 0.03))
    if not key or not model:
        raise SystemExit(
            f"API key and model are required for provider {args.provider} (.env or flags)"
        )
    global CURRENT_LENGTH, CURRENT_PARAGRAPHS, SKIP_VECTOR
    SKIP_VECTOR = args.no_vector
    CURRENT_PARAGRAPHS = args.paragraphs
    CURRENT_LENGTH = (
        SINGLE_LENGTH_PROFILES[args.length]
        if args.paragraphs == 1
        else LENGTH_PROFILES[args.length]
    )
    args.price_in = args.price_in if args.price_in is not None else default_in
    args.price_out = args.price_out if args.price_out is not None else default_out
    args.price_cached = args.price_cached if args.price_cached is not None else default_cached

    if args.check:
        if args.provider in {"deepseek", "openrouter", "ollama", "codex"}:
            payload = api_call(
                key,
                model,
                {"system": "Responde solo con la palabra LISTO", "user": "Di LISTO"},
                provider=args.provider,
            )
        else:
            payload = api_call(
                key,
                model,
                {
                    "contents": [
                        {"role": "user", "parts": [{"text": "Responde solo con la palabra LISTO"}]}
                    ]
                },
                provider="gemini",
            )
        meta = payload["usage"]
        print(
            f"provider={args.provider} model={model} ok "
            f"prompt={meta.get('promptTokenCount')} output={meta.get('candidatesTokenCount')}"
        )
        return 0

    catalogue = load(CATALOGUE)
    axes = axis_view()
    only = list(args.only)
    if args.manifest:
        if not args.manifest.exists():
            raise SystemExit(f"manifest not found: {args.manifest}")
        only.extend(name for name in manifest_entities(args.manifest) if name not in only)
    if args.pilot:
        only = ["Gobierno de Alberto Fujimori"]
    if only:
        known = {entity.get("name_es") for entity in catalogue["entities"]} | {
            entity.get("name_en") for entity in catalogue["entities"]
        }
        unknown = [name for name in only if name not in known]
        if unknown:
            raise SystemExit(f"unknown entity names in --only/--manifest: {unknown}")
    tasks = build_tasks(catalogue, axes, only, args.limit, args.chunk_size, selected_axes=args.axis)
    if args.task_offset < 0:
        raise SystemExit("--task-offset must be zero or greater")
    if args.task_offset:
        tasks = tasks[args.task_offset :]
    if args.max_tasks:
        tasks = tasks[: args.max_tasks]
    if not tasks:
        raise SystemExit("No tasks selected")
    print(f"tasks={len(tasks)} axes={sum(len(task['items']) for task in tasks)} model={model}")
    if args.dry_run:
        print(
            build_prompt(
                tasks[0]["entity"], tasks[0]["items"], tasks[0]["vector"], tasks[0]["positioning"]
            )
        )
        return 0

    model_slug = re.sub(
        r"[^a-z0-9.-]+",
        "-",
        f"{args.provider}-{model}-{args.length}-p{args.paragraphs}-chunks2{('-' + args.run_suffix) if args.run_suffix else ''}".lower(),
    )
    run_dir = RUNS / model_slug
    run_dir.mkdir(parents=True, exist_ok=True)
    usage = Usage()
    source_cache: dict[str, bool] = {}
    started = time.time()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = {
            pool.submit(
                run_task,
                task,
                key,
                model,
                usage,
                source_cache,
                not args.no_verify_sources,
                run_dir,
                args.force,
                args.provider,
            ): task
            for task in tasks
        }
        for done, future in enumerate(as_completed(futures), start=1):
            try:
                result = future.result()
                status = result.get("status")
            except Exception as error:
                usage.fail()
                status = f"error: {error}"
                print(f"[error {done}/{len(futures)}] {status}", flush=True)
            if done % 10 == 0 or done == len(futures):
                elapsed = time.time() - started
                print(
                    f"[{done}/{len(futures)}] {status} · "
                    f"in={usage.prompt} out={usage.output} fails={usage.failed} · {elapsed:.0f}s",
                    flush=True,
                )

    if args.report:
        write_report(args.report, run_dir, tasks, model)
    fixture = write_fixture(run_dir, tasks, model)
    args.output.write_text(
        json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    cost = (
        usage.prompt / 1_000_000 * args.price_in
        + usage.cached / 1_000_000 * args.price_cached
        + usage.output / 1_000_000 * args.price_out
    )
    print(
        f"calls={usage.calls} failed={usage.failed} "
        f"tokens_in={usage.prompt} tokens_cached={usage.cached} tokens_out={usage.output} "
        f"estimated_cost_usd={cost:.2f} reported_cost_usd={usage.reported_cost:.4f} "
        f"fixture={args.output}"
    )
    print(f"scope: {fixture['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
