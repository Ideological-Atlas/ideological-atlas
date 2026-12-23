import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import generate_position_justifications as justifications


class PositionJustificationChunkTests(unittest.TestCase):
    def test_model_json_parser_accepts_unescaped_control_characters_in_strings(self):
        raw = '{"justifications":[{"es":"primer párrafo\n\nsegundo párrafo"}]}'

        parsed = justifications.parse_model_json(raw)

        self.assertEqual(parsed["justifications"][0]["es"], "primer párrafo\n\nsegundo párrafo")

    def test_cached_partial_repairs_only_axes_that_failed_validation(self):
        axis = {
            "name_es": "Política espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        es = (
            "El material consultado no documenta decisiones de la entidad sobre esta cuestión. "
            "La información disponible se refiere a otros aspectos de su trayectoria pública. "
            "No permite atribuir una postura concreta sobre la materia.\n\n"
            "Harían falta declaraciones o medidas específicas para determinar qué posición sostiene. "
            "La descripción general ofrece contexto, pero no resuelve la pregunta planteada en este eje. "
            "Esta limitación debe mantenerse visible al leer la ubicación existente."
        )
        en = (
            "The material consulted records no decisions by the entity on this question. "
            "The available information concerns other parts of its public record. "
            "It does not establish a specific position on the subject.\n\n"
            "Specific statements or measures would be needed to determine its position. "
            "The general description provides context but does not answer the question in this axis. "
            "This limitation should remain visible when reading the existing placement."
        )
        valid_row = {
            "axis_uuid": "axis-1",
            "evidence_status": "no_direct_evidence",
            "evidence_quote_es": "",
            "es": es,
            "en": en,
            "sources": [{"title": "Biography", "url": "https://example.org"}],
        }
        invalid_row = {
            "axis_uuid": "axis-2",
            "evidence_status": "direct",
            "evidence_quote_es": "This quote is not in the supplied reference material.",
            "es": es,
            "en": en,
            "sources": [{"title": "Biography", "url": "https://example.org"}],
        }
        task = {
            "profile_uuid": "profile-1",
            "entity_uuid": "entity-1",
            "section_uuid": "section-1",
            "chunk_key": "chunk-1",
            "entity": {"name_es": "Ejemplo"},
            "items": [
                {"axis_uuid": "axis-1", "axis": axis, "position": {"status": "no_evidence"}},
                {"axis_uuid": "axis-2", "axis": axis, "position": {"status": "no_evidence"}},
            ],
            "vector": [],
            "positioning": "",
            "content_sources": {},
        }
        reference = {
            "allowed": [("Biography", "https://example.org")],
            "extract_es": "Contexto público.",
        }
        run_dir = Path(tempfile.mkdtemp())
        checkpoint = justifications.checkpoint_path(run_dir, task)
        checkpoint.write_text(
            json.dumps({"status": "partial", "justifications": [valid_row, invalid_row]}),
            encoding="utf-8",
        )
        corrected = {
            "justifications": [
                {**invalid_row, "evidence_status": "no_direct_evidence", "evidence_quote_es": ""}
            ]
        }
        seen_items = []

        def capture_prompt(_entity, items, *_args):
            seen_items.extend(item["axis_uuid"] for item in items)
            return "prompt"

        with (
            patch.object(justifications, "entity_reference", return_value=reference),
            patch.object(justifications, "build_prompt", side_effect=capture_prompt),
            patch.object(
                justifications,
                "api_call",
                return_value={"text": json.dumps(corrected), "usage": {}},
            ) as api,
        ):
            result = justifications.run_task(
                task,
                "test-key",
                "gpt-6-luna",
                justifications.Usage(),
                {},
                False,
                run_dir,
                provider="codex",
            )
        self.assertEqual(seen_items, ["axis-2"])
        self.assertEqual(api.call_count, 1)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["justifications"]), 2)

    def test_codex_provider_uses_signed_in_cli_and_captures_usage(self):
        justifications.CODEX_QUOTA_EXHAUSTED.clear()

        def fake_run(command, **kwargs):
            output_path = Path(command[command.index("-o") + 1])
            output_path.write_text(
                '{"justifications":[{"es":"debate sobre cuotas"}]}', encoding="utf-8"
            )
            return justifications.subprocess.CompletedProcess(
                command,
                0,
                stdout=(
                    '{"type":"turn.completed","usage":{"input_tokens":1200,'
                    '"cached_input_tokens":300,"output_tokens":80}}\n'
                ),
                stderr="",
            )

        with (
            patch.object(justifications.shutil, "which", return_value="codex"),
            patch.object(justifications.subprocess, "run", side_effect=fake_run) as run,
        ):
            result = justifications.codex_cli_call(
                "gpt-6-luna", {"system": "sistema", "user": "solicitud"}
            )
        command = run.call_args.args[0]
        prompt = run.call_args.kwargs["input"]
        self.assertEqual(run.call_args.kwargs["timeout"], 600)
        self.assertIn("gpt-6-luna", command)
        self.assertIn('model_reasoning_effort="high"', command)
        self.assertIn("sistema", prompt)
        self.assertIn("solicitud", prompt)
        self.assertIn("cuotas", result["text"])
        self.assertEqual(result["usage"]["promptTokenCount"], 1200)
        self.assertEqual(result["usage"]["reportedCost"], 0.0)
        self.assertFalse(justifications.CODEX_QUOTA_EXHAUSTED.is_set())

    def test_keeps_first_response_when_corrective_retry_times_out(self):
        justifications.FREE_DAILY_LIMIT.clear()
        axis = {
            "name_es": "Política espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        quote = "El gobierno aprobó un programa estatal de exploración espacial pública."
        item = {
            "axis_uuid": "axis-1",
            "axis": axis,
            "position": {"status": "numeric", "value": -50},
        }
        response = {
            "justifications": [
                {
                    "axis_uuid": "axis-1",
                    "evidence_status": "direct",
                    "evidence_quote_es": quote,
                    "es": "La entidad adoptó medidas documentadas de exploración pública. " * 8,
                    "en": "The entity adopted documented public exploration measures. " * 8,
                    "sources": [{"title": "Report", "url": "https://example.org"}],
                }
            ]
        }
        run_dir = Path(tempfile.mkdtemp())
        quota_error = TimeoutError("Codex CLI timed out")

        def responses(*_args, **_kwargs):
            if responses.calls == 0:
                responses.calls += 1
                return {"text": json.dumps(response), "usage": {}}
            raise quota_error

        responses.calls = 0
        try:
            with (
                patch.object(justifications, "entity_reference", return_value={"allowed": []}),
                patch.object(justifications, "build_prompt", return_value="prompt"),
                patch.object(justifications, "api_call", side_effect=responses),
                patch.object(
                    justifications,
                    "validate_answer",
                    side_effect=[(["needs correction"], []), ([], [])],
                ),
            ):
                result = justifications.run_task(
                    {
                        "profile_uuid": "profile-1",
                        "entity_uuid": "entity-1",
                        "section_uuid": "section-1",
                        "chunk_key": "chunk-1",
                        "entity": {"name_es": "Ejemplo"},
                        "items": [item],
                        "vector": [],
                        "positioning": "",
                    },
                    "test-key",
                    "nvidia/test:free",
                    justifications.Usage(),
                    {},
                    False,
                    run_dir,
                    provider="openrouter",
                )
            self.assertEqual(result["justifications"][0]["axis_uuid"], "axis-1")
            self.assertTrue(
                justifications.checkpoint_path(
                    run_dir,
                    {
                        "profile_uuid": "profile-1",
                        "section_uuid": "section-1",
                        "chunk_key": "chunk-1",
                    },
                ).exists()
            )
        finally:
            justifications.FREE_DAILY_LIMIT.clear()

    def test_retries_a_provider_response_without_choices(self):
        replies = [
            b'{"error":"temporarily unavailable"}',
            b'{"choices":[{"message":{"content":"{\\"justifications\\":[]}"}}],"usage":{}}',
        ]
        with (
            patch.object(justifications, "request_bytes", side_effect=replies) as request,
            patch.object(justifications.time, "sleep"),
        ):
            result = justifications.openai_compatible_call(
                "test-key",
                "test-model",
                {"system": "system", "user": "user"},
                provider="openrouter",
            )
        self.assertEqual(result["text"], '{"justifications":[]}')
        self.assertEqual(request.call_count, 2)
        sent = json.loads(request.call_args.args[0].data)
        self.assertEqual(sent["provider"]["max_price"], {"prompt": 0, "completion": 0})

    def test_local_ollama_uses_the_openai_compatible_endpoint_without_cost(self):
        reply = b'{"choices":[{"message":{"content":"{\\"ok\\":true}"}}],"usage":{"prompt_tokens":12,"completion_tokens":7}}'
        with patch.object(justifications, "request_bytes", return_value=reply) as request:
            result = justifications.openai_compatible_call(
                "local-ollama",
                "qwen3:4b",
                {"system": "system", "user": "user", "json_mode": True},
                provider="ollama",
                json_mode=True,
            )
        sent = json.loads(request.call_args.args[0].data)
        self.assertEqual(
            request.call_args.args[0].full_url,
            justifications.OPENAI_COMPATIBLE["ollama"]["base_url"],
        )
        self.assertEqual(sent["model"], "qwen3:4b")
        self.assertEqual(sent["response_format"], {"type": "json_object"})
        self.assertTrue(sent["messages"][-1]["content"].endswith("/no_think"))
        self.assertEqual(sent["max_tokens"], 6000)
        self.assertEqual(result["usage"]["reportedCost"], 0.0)

    def test_stops_queued_calls_after_the_free_daily_quota_is_exhausted(self):
        justifications.FREE_DAILY_LIMIT.clear()
        exhausted = urllib.error.HTTPError(
            "https://openrouter.ai/api/v1/chat/completions",
            429,
            "rate limit",
            None,
            io.BytesIO(b'{"metadata":{"limit_source":"openrouter_free_tier_daily"}}'),
        )
        try:
            with (
                patch.object(justifications, "request_bytes", side_effect=exhausted),
                self.assertRaisesRegex(RuntimeError, "daily quota exhausted"),
            ):
                justifications.openai_compatible_call(
                    "test-key",
                    "nvidia/test:free",
                    {"system": "system", "user": "user"},
                    provider="openrouter",
                )
            with patch.object(justifications, "request_bytes") as request:
                with self.assertRaisesRegex(RuntimeError, "daily quota exhausted"):
                    justifications.openai_compatible_call(
                        "test-key",
                        "nvidia/test:free",
                        {"system": "system", "user": "user"},
                        provider="openrouter",
                    )
                request.assert_not_called()
        finally:
            justifications.FREE_DAILY_LIMIT.clear()

    def test_checks_account_daily_counter_for_generic_429_errors(self):
        justifications.FREE_DAILY_LIMIT.clear()
        exhausted = urllib.error.HTTPError(
            "https://openrouter.ai/api/v1/chat/completions",
            429,
            "rate limit",
            None,
            io.BytesIO(b'{"error":{"message":"Rate limit exceeded"}}'),
        )
        try:
            with (
                patch.object(justifications, "request_bytes", side_effect=exhausted),
                patch.object(
                    justifications, "openrouter_daily_quota_exhausted", return_value=True
                ) as check_quota,
                self.assertRaisesRegex(RuntimeError, "daily quota exhausted"),
            ):
                justifications.openai_compatible_call(
                    "test-key",
                    "nvidia/test:free",
                    {"system": "system", "user": "user"},
                    provider="openrouter",
                )
            check_quota.assert_called_once()
        finally:
            justifications.FREE_DAILY_LIMIT.clear()

    def test_account_daily_counter_distinguishes_exhausted_from_available_quota(self):
        exhausted = io.BytesIO(b'{"data":{"free_model_daily_requests":{"remaining":0}}}')
        with patch.object(justifications.urllib.request, "urlopen", return_value=exhausted):
            self.assertTrue(
                justifications.openrouter_daily_quota_exhausted("test-key", "generic 429")
            )

        available = io.BytesIO(b'{"data":{"free_model_daily_requests":{"remaining":1}}}')
        with patch.object(justifications.urllib.request, "urlopen", return_value=available):
            self.assertFalse(
                justifications.openrouter_daily_quota_exhausted("test-key", "generic 429")
            )

    def test_missing_evidence_cannot_be_used_to_claim_a_neutral_position(self):
        axis = {
            "name_es": "Intervención espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        es = (
            "Las fuentes consultadas no recogen decisiones de esta entidad sobre la exploración "
            "espacial pública ni sobre la privatización de esa actividad. La ubicación neutral "
            "del catálogo refleja esa falta de referencias, pero no demuestra una postura política "
            "de la entidad en este ámbito. La trayectoria documentada se concentra en otros "
            "asuntos y no permite distinguir sus preferencias sobre el papel del Estado o de "
            "empresas privadas en el espacio."
        )
        en = (
            "The consulted sources record no decisions by this entity on public space exploration "
            "or its privatisation. The catalogue's neutral placement reflects that lack of "
            "references, but does not establish the entity's political position on this issue. "
            "Its documented record focuses on other matters and does not distinguish its views "
            "on the role of the state or private firms in space."
        )
        problems = justifications.validate_text(axis, es, en, "numeric", value=0)
        self.assertTrue(
            any("turns missing evidence into a neutral or central position" in p for p in problems)
        )

    def test_documentary_limit_can_be_explained_without_calling_the_entity_neutral(self):
        axis = {
            "name_es": "Política espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        es = (
            "La trayectoria descrita se concentra en la administración territorial y la política interior, "
            "ámbitos que aportan contexto sobre sus responsabilidades públicas, pero no documentan decisiones "
            "relativas a la exploración espacial ni a la participación privada en ese sector. Por ello, el valor "
            "cercano al centro debe leerse como una ubicación conservada por el catálogo, no como prueba de "
            "equidistancia entre ambos polos. Harían falta declaraciones o decisiones específicas para sostener "
            "una atribución más firme en esta materia."
        )
        en = (
            "The documented career centres on territorial administration and domestic policy, which provide "
            "context about the public responsibilities held but do not record decisions on space exploration "
            "or private participation in that sector. The near-centre value should therefore be read as a "
            "catalogue placement, not as evidence of equal distance from either pole. Specific statements or "
            "decisions would be needed to support a firmer attribution on this issue."
        )
        problems = justifications.validate_text(
            axis, es, en, "numeric", value=0, evidence_status="no_direct_evidence"
        )
        self.assertFalse(
            any("turns missing evidence into a neutral or central position" in p for p in problems)
        )

    def test_explicitly_rejecting_a_central_inference_is_not_flagged(self):
        axis = {
            "name_es": "Cuotas de género",
            "name_en": "Gender quotas",
            "left_es": "Cuotas obligatorias",
            "left_en": "Mandatory quotas",
            "right_es": "Selección sin cuotas",
            "right_en": "Selection without quotas",
            "block_es": "Sociedad",
            "block_en": "Society",
        }
        es = (
            "Las fuentes describen a la asociación y sus posiciones sobre familia y educación. "
            "No tratan la composición de consejos empresariales ni los criterios de selección laboral. "
            "La ubicación central del catálogo no prueba una postura moderada en este asunto.\n\n"
            "La oposición a algunas reformas familiares no basta para inferir su posición sobre cuotas. "
            "No se documentan propuestas de igualdad laboral o nombramientos. El centro queda como "
            "una atribución no confirmada; harían falta declaraciones sobre representación de género."
        )
        en = (
            "The sources describe the association and its positions on family and education. "
            "They do not address company boards or employment selection. The catalogue's central "
            "placement does not prove a moderate position on this issue.\n\n"
            "Opposition to some family reforms is not enough to infer its position on quotas. "
            "No workplace equality or appointment proposals are documented. The centre remains "
            "an unconfirmed attribution; statements on gender representation would be needed."
        )
        problems = justifications.validate_text(
            axis, es, en, "numeric", value=0, evidence_status="no_direct_evidence"
        )
        self.assertFalse(
            any("turns missing evidence into a neutral or central position" in p for p in problems)
        )

    def test_audit_quote_must_be_an_exact_excerpt_from_reference_material(self):
        axis = {
            "name_es": "Política espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        quote = "La entidad defendió la exploración pública y rechazó su privatización comercial."
        task = {
            "items": [{"axis_uuid": "axis-1", "axis": axis, "position": {"status": "no_evidence"}}],
            "reference": {"record_es": quote},
        }
        row = {
            "axis_uuid": "axis-1",
            "evidence_status": "direct",
            "evidence_quote_es": quote,
            "es": "La trayectoria documentada se concentró en reformas institucionales y relaciones laborales. "
            * 5,
            "en": "The documented career focused on institutional reform and labour relations. "
            * 6,
            "sources": [{"title": "Biography", "url": "https://example.org"}],
        }
        problems, missing = justifications.validate_answer(task, {"justifications": [row]})
        self.assertFalse(missing)
        self.assertFalse(any("cita literal" in problem for problem in problems))

        row["evidence_quote_es"] = "Su trayectoria se centró en la política espacial."
        problems, _ = justifications.validate_answer(task, {"justifications": [row]})
        self.assertTrue(any("cita literal" in problem for problem in problems))

    def test_quote_must_come_from_the_excerpt_actually_shown_to_the_model(self):
        axis = {
            "name_es": "Política espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        hidden_quote = "La entidad aprobó un programa de exploración espacial pública."
        excerpt = "Información general sin referencia al eje. " * 100 + hidden_quote
        task = {
            "items": [{"axis_uuid": "axis-1", "axis": axis, "position": {"status": "no_evidence"}}],
            "reference": {
                "extract_es": excerpt,
                "allowed": [("Wikipedia", "https://example.org/article")],
            },
        }
        row = {
            "axis_uuid": "axis-1",
            "evidence_status": "direct",
            "evidence_quote_es": hidden_quote.strip(),
            "es": "La ficha histórica examina decisiones institucionales con prudencia. " * 5,
            "en": "The historical entry examines institutional decisions with care. " * 6,
            "sources": [{"title": "Wikipedia", "url": "https://example.org/article"}],
        }
        problems, _ = justifications.validate_answer(task, {"justifications": [row]})
        self.assertTrue(any("cita literal" in problem for problem in problems))

    def test_generic_biography_quote_cannot_anchor_an_unrelated_axis(self):
        axis = {
            "name_es": "Política espacial",
            "name_en": "Space policy",
            "left_es": "Exploración pública",
            "left_en": "Public exploration",
            "right_es": "Privatización",
            "right_en": "Privatisation",
            "block_es": "Política",
            "block_en": "Politics",
        }
        quote = "Su trayectoria se centró en la reforma institucional y las relaciones laborales."
        task = {
            "items": [{"axis_uuid": "axis-1", "axis": axis, "position": {"status": "no_evidence"}}],
            "reference": {"record_es": quote},
        }
        row = {
            "axis_uuid": "axis-1",
            "evidence_status": "direct",
            "evidence_quote_es": quote,
            "es": "La trayectoria documentada se concentró en reformas institucionales y relaciones laborales. "
            * 5,
            "en": "The documented career focused on institutional reform and labour relations. "
            * 6,
            "sources": [{"title": "Biography", "url": "https://example.org"}],
        }
        problems, _ = justifications.validate_answer(task, {"justifications": [row]})
        self.assertTrue(any("no está relacionada con el eje" in problem for problem in problems))

    def test_catalogue_description_cannot_be_used_as_a_direct_source_quote(self):
        axis = {
            "name_es": "Economía pública",
            "name_en": "Public economics",
            "left_es": "Propiedad pública",
            "left_en": "Public ownership",
            "right_es": "Propiedad privada",
            "right_en": "Private ownership",
            "block_es": "Economía",
            "block_en": "Economics",
        }
        quote = "Defendió la propiedad pública y la gestión democrática de los recursos."
        task = {
            "entity": {"description_neutral_es": quote},
            "items": [{"axis_uuid": "axis-1", "axis": axis, "position": {"status": "no_evidence"}}],
            "reference": {"allowed": []},
        }
        row = {
            "axis_uuid": "axis-1",
            "evidence_status": "direct",
            "evidence_quote_es": quote,
            "es": "La ficha describe la propiedad pública y la gestión democrática de los recursos. "
            * 5,
            "en": "The record describes public ownership and democratic management of resources. "
            * 6,
            "sources": [{"title": "Catalogue", "url": "https://example.org"}],
        }
        problems, _ = justifications.validate_answer(task, {"justifications": [row]})
        self.assertTrue(any("cita literal" in problem for problem in problems))

    def test_cached_wikipedia_extract_is_used_without_a_live_fetch(self):
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary)
            entity_uuid = "cached-wikipedia-entity"
            folder = cache / entity_uuid
            folder.mkdir()
            extract = "La organización defendió la autonomía territorial en sus estatutos."
            (folder / "index.json").write_text(
                json.dumps({"wikipedia_es": extract, "web": []}), encoding="utf-8"
            )
            with (
                patch.object(justifications, "EVIDENCE_CACHE", cache),
                patch.object(justifications, "wikipedia_extract", return_value="") as fetch,
                patch.object(justifications, "wikipedia_sections", return_value=""),
            ):
                reference = justifications.entity_reference(
                    {
                        "uuid": entity_uuid,
                        "source_ids": [],
                        "wikipedia_urls": {"es": "https://es.wikipedia.org/wiki/Organizacion"},
                    },
                    {},
                )
            fetch.assert_not_called()
            self.assertIn(extract, reference["extract_es"])
            self.assertIn(
                ("Wikipedia (es)", "https://es.wikipedia.org/wiki/Organizacion"),
                reference["allowed"],
            )

    def test_non_evidentiary_catalogue_sources_are_not_citable(self):
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary)
            entity_uuid = "entity-with-method-sources"
            (cache / entity_uuid).mkdir()
            (cache / entity_uuid / "index.json").write_text(
                json.dumps({"web": []}), encoding="utf-8"
            )
            sources = {
                "documented-axes-method": {
                    "title": "Positioning method",
                    "url": "https://example.org/method",
                    "locator": "Documents method, not entity positions",
                },
                "jev-audit-2026-09-17": {
                    "title": "Model audit",
                    "url": "https://example.org/model",
                    "publisher": "AI provider",
                },
                "identity-person": {
                    "title": "Identity source",
                    "url": "https://example.org/identity",
                    "locator": "Identity only; not evidence for numerical positions",
                },
            }
            with (
                patch.object(justifications, "EVIDENCE_CACHE", cache),
                patch.object(justifications, "wikipedia_extract", return_value=""),
                patch.object(justifications, "wikipedia_sections", return_value=""),
            ):
                reference = justifications.entity_reference(
                    {
                        "uuid": entity_uuid,
                        "source_ids": list(sources),
                        "wikipedia_urls": {},
                    },
                    sources,
                )
            self.assertEqual(reference["allowed"], [])

    def test_justification_citations_must_be_from_presented_sources(self):
        task = {
            "items": [
                {
                    "axis_uuid": "axis-1",
                    "axis": {
                        "name_es": "Economía pública",
                        "name_en": "Public economics",
                        "left_es": "Propiedad pública",
                        "left_en": "Public ownership",
                        "right_es": "Propiedad privada",
                        "right_en": "Private ownership",
                        "block_es": "Economía",
                        "block_en": "Economics",
                    },
                    "position": {"status": "no_evidence"},
                }
            ],
            "reference": {"allowed": [("Wikipedia", "https://es.wikipedia.org/wiki/Economia")]},
        }
        row = {
            "axis_uuid": "axis-1",
            "evidence_status": "no_direct_evidence",
            "evidence_quote_es": "",
            "es": "Contexto documental limitado. " * 15,
            "en": "The documentary context is limited. " * 15,
            "sources": [{"title": "Unrelated source", "url": "https://example.org/other"}],
        }
        problems, _ = justifications.validate_answer(task, {"justifications": [row]})
        self.assertTrue(any("fuente no permitida" in problem for problem in problems))

    def test_cached_documentary_sources_are_prompted_and_can_anchor_quotes(self):
        quote = (
            "El partido defendió la exploración espacial pública y rechazó privatizar "
            "completamente las misiones orbitales."
        )
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary)
            entity_uuid = "entity-with-cached-evidence"
            folder = cache / entity_uuid
            (folder / "web").mkdir(parents=True)
            (folder / "web" / "source.txt").write_text(quote, encoding="utf-8")
            (folder / "index.json").write_text(
                json.dumps(
                    {
                        "web": [
                            {
                                "title": "Primary source",
                                "url": "https://example.org/space-policy",
                                "publisher": "Archive",
                                "text_type": "paraphrase",
                                "path": "web/source.txt",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            justifications.EXTRACT_CACHE.clear()
            with patch.object(justifications, "EVIDENCE_CACHE", cache):
                reference = justifications.entity_reference(
                    {"uuid": entity_uuid, "source_ids": [], "wikipedia_urls": {}}, {}
                )
                prompt = justifications.build_prompt(
                    {
                        "uuid": entity_uuid,
                        "name_es": "Partido",
                        "name_en": "Party",
                        "entity_type": "organizacion",
                    },
                    [
                        {
                            "axis_uuid": "axis-1",
                            "axis": {
                                "section_uuid": "section-1",
                                "block_es": "I+D",
                                "name_es": "Política espacial",
                                "name_en": "Space policy",
                                "left_es": "Exploración pública",
                                "left_en": "Public exploration",
                                "right_es": "Privatización",
                                "right_en": "Privatisation",
                                "description_es": "Exploración espacial pública frente a privatización.",
                            },
                            "value_label": "0/100",
                            "position": {"status": "numeric", "value": 0},
                        }
                    ],
                    [],
                    "",
                    reference,
                )
            self.assertIn(quote, prompt)
            self.assertIn("https://example.org/space-policy", prompt)
            self.assertIn("SÍNTESIS PARAFRASEADA", prompt)
            self.assertEqual(len(reference["web_evidence"]), 1)
            task = {
                "entity": {"description_es": ""},
                "positioning": "",
                "reference": reference,
                "items": [
                    {
                        "axis_uuid": "axis-1",
                        "axis": {
                            "name_es": "Política espacial",
                            "name_en": "Space policy",
                            "left_es": "Exploración pública",
                            "left_en": "Public exploration",
                            "right_es": "Privatización",
                            "right_en": "Privatisation",
                            "block_es": "I+D",
                            "block_en": "R&D",
                        },
                        "position": {"status": "no_evidence", "value": None},
                    }
                ],
            }
            row = {
                "axis_uuid": "axis-1",
                "evidence_status": "direct",
                "evidence_quote_es": quote,
                "es": "Justificación de muestra",
                "en": "Sample justification",
                "sources": [{"title": "Primary source", "url": "https://example.org/space-policy"}],
            }
            problems, _ = justifications.validate_answer(task, {"justifications": [row]})
            self.assertTrue(any("cita literal" in problem for problem in problems))
            row["evidence_status"] = "no_direct_evidence"
            row["evidence_quote_es"] = ""
            problems, _ = justifications.validate_answer(task, {"justifications": [row]})
            self.assertFalse(any("cita literal" in problem for problem in problems))

    def test_cached_webpage_excerpt_skips_site_navigation(self):
        excerpt = justifications.source_excerpt(
            "Header menu search author details First published in 2020. The article studies civic institutions.",
            {"url": "https://plato.stanford.edu/entries/example/"},
            limit=1200,
        )
        self.assertTrue(excerpt.startswith("First published in 2020"))
        self.assertIn("The article studies civic institutions", excerpt)

    def test_same_section_chunks_keep_distinct_checkpoints_and_rows(self):
        profile_uuid = "profile-1"
        entity_uuid = "entity-1"
        section_uuid = "section-1"
        tasks = []
        for chunk_key, axis_uuids in (("chunk-a", ["axis-1", "axis-2"]), ("chunk-b", ["axis-3"])):
            items = [
                {
                    "axis_uuid": axis_uuid,
                    "axis": {"section_uuid": section_uuid},
                }
                for axis_uuid in axis_uuids
            ]
            task = {
                "profile_uuid": profile_uuid,
                "entity_uuid": entity_uuid,
                "section_uuid": section_uuid,
                "chunk_key": chunk_key,
                "items": items,
            }
            tasks.append(task)

        with tempfile.TemporaryDirectory() as temporary:
            run_dir = Path(temporary)
            for task in tasks:
                path = justifications.checkpoint_path(run_dir, task)
                path.write_text(
                    json.dumps(
                        {
                            "status": "ok",
                            "profile_uuid": profile_uuid,
                            "entity_uuid": entity_uuid,
                            "section_uuid": section_uuid,
                            "justifications": [
                                {
                                    "axis_uuid": item["axis_uuid"],
                                    "es": "razón en español",
                                    "en": "reason in English",
                                    "evidence_status": "direct",
                                    "evidence_quote_es": "cita literal breve de una fuente fiable",
                                    "sources": [{"title": "Source", "url": "https://example.org"}],
                                }
                                for item in task["items"]
                            ],
                        }
                    ),
                    encoding="utf-8",
                )

            self.assertNotEqual(
                justifications.checkpoint_path(run_dir, tasks[0]),
                justifications.checkpoint_path(run_dir, tasks[1]),
            )
            fixture = justifications.write_fixture(run_dir, tasks, "test-model")

        self.assertEqual(fixture["counts"]["ok"], 2)
        profile = fixture["profiles"][0]
        axes = profile["sections"][0]["axes"]
        self.assertEqual(set(axes), {"axis-1", "axis-2", "axis-3"})
        self.assertEqual(axes["axis-1"]["evidence_status"], "direct")
        self.assertEqual(
            axes["axis-1"]["evidence_quote_es"], "cita literal breve de una fuente fiable"
        )


if __name__ == "__main__":
    unittest.main()
