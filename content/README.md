# Contenido del atlas conectado

La fuente de verdad del nuevo catálogo es `fixtures/13_connected_catalogue.json`: entidades, perfiles, relaciones y fuentes independientes. `fixtures/media-manifest.json` asigna explícitamente cada medio, con sus metadatos y hash. Los originales y miniaturas están en `fixtures/connected-media/`.

## Perfiles completos de comparación

`backend/scripts/generate_complete_profiles.py` materializa un perfil general para cada entidad activa (305 entidades; 306 perfiles publicados porque Thatcher conserva dos etapas) y completa cada perfil con los 280 ejes de las definiciones heredadas. Los valores, márgenes y estados de indiferencia se conservan; las posiciones nuevas llevan la fuente `legacy-fixture-positions` y una justificación breve bilingüe trazable a `06_axis_definitions.json`. El texto largo de esa fixture permanece archivado porque no cabe dentro del límite de 400 KB de un ítem de DynamoDB.

Estos perfiles están disponibles para comparar, pero son provisionales: la etiqueta de interpretación y la nota editorial exigen sustituir cada fila por fuentes documentales antes de presentar una revisión histórica como definitiva. Las cinco asignaciones introducidas para etapas conectadas sin identidad legacy directa están declaradas explícitamente en el script y requieren una revisión específica. La generación es idempotente y no modifica respuestas personales.

## Respuestas contextuales

`backend/scripts/generate_context_assessments.py` revisa secuencialmente las 35 preguntas contextuales reales (las cuatro visibles y las 31 históricamente ocultas) para cada perfil publicado. Cada decisión se guarda en un checkpoint independiente y solo se considera `answered` cuando el modelo devuelve una opción válida y cita una fuente ya asociada a la entidad o a la etapa; en otro caso queda como `not_applicable` o `no_evidence`. El proceso es reanudable y no inventa valores:

```sh
python backend/scripts/generate_context_assessments.py --check
python backend/scripts/generate_context_assessments.py --pilot --dry-run
python backend/scripts/generate_context_assessments.py --limit 5
python backend/scripts/generate_context_assessments.py                 # las 481 etapas, 16.835 preguntas
python backend/scripts/generate_context_assessments.py --apply          # solo con la fixture completa
```

La comparación conectada devuelve solo las decisiones `answered`, incluidas las preguntas que siguen `visible: false` en el cuestionario general, y permite que el usuario responda esas preguntas comparables. Las decisiones resueltas se incorporan a la afinidad mediante el modificador existente, con sus límites positivo y negativo. `populate_context_answers.py` queda como compatibilidad del material legacy; no debe usarse para promover respuestas editoriales nuevas.

## Ampliación curada (movimientos, organizaciones, figuras y regímenes)

`backend/scripts/curated/` contiene el texto propio de 175 entidades nuevas: 50 movimientos, 54 organizaciones, 20 figuras políticas y 51 regímenes históricos. La cadena de herramientas es:

```sh
python backend/scripts/verify_curated_identities.py      # títulos canónicos y Wikidata
python backend/scripts/build_curated_portraits.py        # retrato acreditado de cada figura
python backend/scripts/add_curated_entities.py           # entidades, perfiles, medios y fuentes
```

`verify_curated_identities.py` guarda la verificación offline en `editorial/curated-identity.json`; `build_curated_portraits.py` conserva el retrato de Wikidata con autoría y licencia de Commons en `editorial/curated-portraits.json` y en `connected-media/`. Las 20 figuras nuevas tienen ahora siluetas generadas, revisadas y registradas con su prompt, herramienta y fecha en `editorial/silhouette-review.json`; los retratos de referencia se conservan acreditados por separado.

`add_curated_entities.py` escribe un perfil general por entidad con los 280 ejes y asigna a cada posición una media ponderada y explícita de las posiciones ya catalogadas de las referencias que declara el propio dato, con el margen ampliado por incertidumbre y dispersión. La fuente compartida `editorial-blend-positions` enlaza al script y cada fila cita las referencias usadas. Son posiciones **provisionales y trazables, no investigación documental propia**: sustitúyanse con fuentes de la entidad antes de presentarlas como definitivas. El script es idempotente y reemplaza los mismos identificadores estables.

Estado tras la ampliación: 721 entidades activas y 493 perfiles publicados (207 pensamientos, 116 movimientos, 170 organizaciones, 161 figuras, 67 regímenes), 136.721 posiciones numéricas y 926 fuentes. La matriz de cobertura editorial queda en 20/20 celdas. Detalle y validación en [`../docs/curated-catalogue-expansion.md`](../docs/curated-catalogue-expansion.md).

## Justificaciones de posición

`backend/scripts/rewrite_position_justifications.py` reescribe las 132.560 justificaciones numéricas (y explica las no numéricas) con dos párrafos por fila: qué mide el eje y dónde queda la entidad, por qué se sitúa ahí y de dónde sale el número. El «porqué» usa, por este orden, la postura documentada de la entidad —`editorial/entity-positioning.json` para las 44 fichas que solo tenían una línea biográfica—, la combinación de referencias en las altas curadas o el perfil documentado de la propia entidad. Cada posición cita la fuente de identidad, las fuentes documentales ya asociadas a esa entidad, las referencias ponderadas cuando la posición es curada y la fuente de método. No cambia valores, márgenes ni estados; es idempotente y no convierte una estimación en evidencia documental.

La extensión está limitada por el tope de 400 KB por ítem de DynamoDB: ~400 caracteres por idioma y fila dejan el mayor ítem en 379 KB y la fixture en 183 MB. Detalle, límites y comprobaciones en [`../docs/position-justifications.md`](../docs/position-justifications.md).

### Justificaciones detalladas con Gemini

`backend/scripts/generate_position_justifications.py` sustituye esos textos por justificaciones de dos párrafos (600-800 caracteres por idioma) escritas con el modelo configurado en `GEMINI_MODEL`, explicando por qué cada entidad ocupa ese valor en ese eje, con fuentes propuestas por el modelo y verificadas por HTTP. La cadena es:

```sh
python backend/scripts/generate_position_justifications.py --check      # valida clave y modelo
python backend/scripts/generate_position_justifications.py --pilot --report docs/justification-pilot.md
python backend/scripts/generate_position_justifications.py --concurrency 12   # reanudable
```

El resultado se guarda en `fixtures/14_position_justifications.json` (agrupado por perfil y sección) y el importador lo lleva a ítems propios `JUSTIFICATION#<perfil>` / `SECTION#<sección>`, porque un perfil con textos largos no cabe en el límite de 400 KB de DynamoDB. El endpoint `GET /api/profiles/{uuid}/justifications/?section=<sección>` los sirve por pestaña y devuelve el texto de respaldo cuando una sección aún no está generada. Las fuentes internas de fixture (`legacy-fixture-positions`, `legacy-fixture-context`, `editorial-blend-positions`) se filtran y no llegan a la interfaz.

La caché de reanudación vive en `editorial/justification-runs/<modelo>/` y está ignorada por git; solo se versiona la fixture resultante. Muestra de revisión en [`../docs/justification-pilot.md`](../docs/justification-pilot.md).

### Ampliación española documentada

`backend/scripts/curated/spain/` contiene las 241 entidades españolas del período
democrático que faltaban: partidos con representación y de nicho, sindicatos,
patronal, think tanks, sociedad civil, organizaciones armadas o ilegalizadas,
figuras políticas, movimientos y etapas de gobierno. La cadena completa está en
[`../docs/spain-democracy-expansion.md`](../docs/spain-democracy-expansion.md) y
el lote de trabajo en `editorial/batches/batch-spain-democracy.json`.

La ampliación de Reino Unido y Estados Unidos, con sus criterios y sus fechas de
revisión, está en [`../docs/uk-usa-expansion.md`](../docs/uk-usa-expansion.md).

Los criterios de la categoría de generadores de opinión están en
[`../docs/opinion-makers.md`](../docs/opinion-makers.md).

```sh
python backend/scripts/spain_identity.py
python backend/scripts/build_spain_portraits.py
python backend/scripts/build_spain_copy.py
python backend/scripts/add_spain_entities.py
python backend/scripts/generate_documented_positions.py \
    --manifest content/editorial/batches/batch-spain-democracy.json
python backend/scripts/generate_context_assessments.py \
    --manifest content/editorial/batches/batch-spain-democracy.json --apply
python backend/scripts/audit_documented_positions.py
```

Cada entidad recibe identidad verificada con Wikidata, descripción bilingüe
propia, medio y perfil general. Los ejes se deciden con el material factual
cacheado en `editorial/evidence-cache/` y cada fila cita sus fuentes. Los valores
se refinan para no concentrarse en múltiplos de cinco y los márgenes reflejan la
incertidumbre de cada lado. Un perfil solo se publica cuando cubre los 279 ejes
públicos y, después, responde las 35 preguntas contextuales con opción válida,
fuente pública y justificación bilingüe. Todo el proceso es reanudable por
checkpoints y no consulta Wikipedia durante la navegación.

## Importación local

Con los servicios locales en marcha:

```sh
docker exec ideological_atlas_backend uv run python -m app.cli import-content --fixtures /content/fixtures --media /content/fixtures/flags --publish
uv run --directory backend python scripts/validate_connected_release.py --archives
```

`--publish` actualiza la versión de contenido del entorno local; no despliega infraestructura ni publica nada en Internet. Los estados editoriales de cada registro no se cambian por este parámetro. La importación hace upsert por claves estables, valida referencias antes de escribir y no modifica respuestas de usuarios.

## Entidad, perfil y relación

- Entidad: pensamiento político —incluidos modelos y conceptos analíticos—, movimiento, organización, figura o régimen histórico. Una identidad revisada no implica que exista un perfil comparable.
- Perfil: interpretación documentada para una etapa y ámbito específicos. `published` es requisito para participar en afinidades; la entidad también debe estar publicada. Los conceptos descriptivos no reciben un programa político inventado.
- Relación: vínculo con fuentes, sin herencia de puntuaciones. El antiguo padre único no determina el nuevo grafo.
- Posición: `numeric`, `open`, `not_applicable` o `no_evidence`. Todo valor numérico exige fuente y justificación ES/EN. Los márgenes representan incertidumbre editorial, no errores estadísticos medidos.

No se exige completar todos los ejes, imitar perfiles vecinos, variar números para aparentar humanidad ni resolver contradicciones entre niveles.

## Cuestionario

Los archivos 01–04 conservan niveles, secciones, preguntas y condicionadores. Los cuatro niveles públicos mantienen su orden. Los identificadores retirados se conservan con `visible: false`; las 22 preguntas cuyo significado cambió tienen identificadores nuevos, sin copiar respuestas guardadas.

Las reglas combinan sus condiciones con AND y los valores aceptados con OR. `active: false` desactiva una regla también al reimportar sobre una base existente. Al importar se apagan también, sin borrarlos, las preguntas, contextos y reglas que una versión anterior de los archivos creó y que ya no están en ellos; lo creado desde el panel se respeta. Una regla cuya pregunta o contexto de origen está retirado no se aplica. Los rangos derivados cumplen `mínimo < valor <= máximo`, y el que empieza en -100 incluye ese extremo. Una regla solo debe existir cuando la respuesta previa decide si la pregunta tiene sentido (país, religión, monarquía o república…), no para reservarla a quien está en un extremo; `test_every_live_question_can_be_reached` comprueba que ninguna pregunta quede inalcanzable. Los contextos derivados no otorgan puntos. Las que llevan `multiple: true` admiten varias opciones, guardadas en una sola respuesta separadas por `|`; `option_groups` dice qué opciones resumen a otras («Todas las ramas del Islam») y, si la lista está vacía, que la opción excluye al resto. Dos respuestas múltiples suman afinidad según la parte que comparten y solo restan si no coinciden en nada. Toda pregunta de contexto admite además «Indiferente», aunque no figure entre sus opciones: no suma ni resta afinidad frente a una respuesta concreta. En las reglas sobre preguntas de sí o no, quien es indiferente cuenta como «no»: ve lo que da por hecho que nada cambia, pero no los detalles de un cambio que no ha pedido. Los condicionadores públicos del cuestionario general se limitan a los necesarios para aplicabilidad; la revisión del catálogo conectado mantiene aparte las 35 preguntas comparables reales y no reactiva automáticamente reglas históricas de aplicabilidad.

## Material anterior

05–07 y 12 se conservan como compatibilidad y material de auditoría, no como perfiles publicados del nuevo descubrimiento. Las 77.280 posiciones y 1.342 respuestas de contexto sin respaldo documental no se promocionan. Las 276 fichas tienen decisión y destinos en `editorial/legacy-resolutions.json`.

`archive/` contiene archivos completos e inventarios verificados, incluidos cambios locales. No forma parte de la importación ordinaria.

## Revisión y medios

Los registros de decisiones están en `editorial/`: identidades, definiciones, preguntas, condicionadores, enlaces, medios y reasignaciones de preguntas a perfiles. Véase `../docs/connected-atlas-editorial-report.md` para cifras, limitaciones y pruebas.

Las figuras que usan silueta mantienen el negro y sus detalles blancos interiores, sin fondo blanco. `editorial/silhouette-review.json` conserva la revisión, referencias y excepciones; `editorial/figure-color-decisions.json` justifica el color ideológico de cada figura. Las siluetas se guardan en RGBA: el blanco exterior es transparente, mientras el negro y los detalles blancos interiores permanecen opacos. `AtlasMedia` coloca esas siluetas sobre el color completo de la entidad. Todas las organizaciones y regímenes activos usan una recreación vectorial monocroma de su marca o emblema principal; `editorial/symbol-decisions.json` registra fuente, selección, revisión y checksum. Los pensamientos y movimientos usan 323 pictogramas únicos y full-bleed, registrados en `editorial/entity-visual-decisions.json`; el validador rechaza slugs o assets repetidos. Las fotografías se conservan como referencias acreditadas, no como sustituto visible. Las imágenes de Wikimedia mantienen su licencia individual, autoría y enlace de procedencia. El uso del proyecto no cambia esa licencia.

`backend/scripts/apply_entity_symbol_review.py` reaplica el registro de decisión sobre el catálogo y el manifiesto; `backend/scripts/validate_entity_symbols.py` comprueba cobertura, estilo, formato, procedencia y checksum.

`backend/scripts/build_entity_visuals.py` genera los pictogramas únicos de pensamientos y movimientos desde Material Symbols; `backend/scripts/validate_entity_visuals.py` impide repeticiones y encuadres incompletos. Las cinco etapas soviéticas, los dos ciclos venezolanos, los dos argentinos y los dos españoles se distinguen con una cartela de periodo.

`backend/scripts/build_transparent_silhouettes.py` elimina solo el fondo exterior de las siluetas y conserva sus detalles blancos. `backend/scripts/apply_figure_colors.py` aplica y documenta el color de partido o familia ideológica.

`backend/scripts/build_spain_silhouettes.py` deriva las siluetas nuevas desde sus retratos acreditados. `backend/scripts/build_new_entity_symbols.py` crea marcas editoriales únicas para organizaciones y regímenes incorporados después de la primera tanda.

Wikipedia se guarda por idioma después de comprobar identidad. Una persona, un régimen, un libro o una página más amplia no sustituyen automáticamente a la entrada de una corriente. Los enlaces de ampliación no son evidencia de las puntuaciones. La aplicación no consulta Wikipedia durante la navegación.

## Edición y herramientas

`/es/admin/connected` y `/en/admin/connected` permiten editar identidades, etapas, relaciones, fuentes, posiciones, estados y medios. La subida local conserva el original; hay campos explícitos de procedencia, licencia, textos alternativos y encuadre. El formulario valida las referencias al guardar.

Los scripts `build_connected_catalogue.py`, `reviewed_profiles.py` y las migraciones legacy son herramientas históricas de recuperación, no pasos de arranque. La reconstrucción inicial y la generación automática de justificaciones/banderas están protegidas para no sobrescribir el catálogo revisado. No ejecutar toda la carpeta de scripts como una pipeline: algunas decisiones posteriores corrigen deliberadamente las iniciales.

Los clientes se regeneran después de cambiar el backend:

```sh
pnpm --dir frontend regenerateClient:connected
pnpm --dir frontend regenerateClient:performance
```

## Condiciones de entrega (todavía pendientes)

Una validación de integridad no acredita una revisión documental completa. La comprobación estricta es:

```sh
uv run --directory backend python scripts/validate_connected_release.py --archives --editorial --visual --coverage
```

Debe fallar mientras quede alguna revisión individual, alguna figura sin silueta aprobada o alguna de las 20 celdas categoría/nivel sin dos entidades distintas elegibles con perfiles generales. Las etapas de una misma entidad no cuentan como entidades adicionales. El denominador conservador incluye todos los ejes públicos del nivel, incluidos los condicionados; no acredita elegibilidad universal para cualquier contexto de usuario.

Tras la ampliación curada, la matriz de las 20 celdas pasa; el control estricto sigue fallando por las 78.622 revisiones heredadas pendientes.

`backend/scripts/index_legacy_review.py` crea un registro por posición/respuesta original y conserva decisiones al repetirse. Indexar no aprueba: los 78.622 registros siguen pendientes hasta su revisión documental. El editor ofrece la matriz de cobertura y exportación privada de las cuatro colecciones del catálogo, sin usuarios ni respuestas. Véase el [estado de recuperación](../docs/connected-atlas-recovery-status.md).
