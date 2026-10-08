# Justificaciones de posición: qué se ha reescrito

15 de septiembre de 2026.

> **Tercera iteración (generador con OpenRouter).** Los textos se redactan con
> `openai/gpt-oss-20b` a través de OpenRouter, en bloques de veinte ejes, un
> párrafo de 350 a 550 caracteres por idioma y sin cifras.
> La auditoría previa a la importación se hace con
> `backend/scripts/review_position_justifications.py`.

## Estado actual del generador

El prompt entrega a la entidad, el catálogo de fuentes permitidas y material
factual de Wikipedia: el extracto de la introducción y las secciones de
ideología, trayectoria o historia (`content/editorial/wikipedia-extracts/`).
Sobre esa base, el generador aplica estas reglas editoriales:

- **Lado de la escala explícito.** Cada eje se presenta como
  ««polo izquierdo» (valores negativos) frente a «polo derecho» (valores
  positivos)» y con la posición ya interpretada en palabras («en el extremo del
  lado negativo «Estado constitucionalista»»). El modelo tiene prohibido
  invertir el lado.
- **Cero cifras.** Ni puntuación, ni márgenes, ni porcentajes, ni años, ni
  ordinales: las fechas se describen en palabras («tras el autogolpe», «en la
  década de los noventa»). `validate_text` rechaza cualquier dígito.
- **Porqué, no mecánica.** Se exige al menos un hecho concreto del material de
  referencia y se prohíben las frases de relleno; cuando el material no cubre
  ese eje, la posición se deriva de los rasgos centrales documentados de la
  entidad sin inventar episodios.
- **Reintento selectivo.** Solo los defectos duros (cifras, longitud, falta de
  ejes o de fuentes, negación del polo correcto) pagan una segunda llamada; las
  advertencias de estilo quedan registradas en el informe.
- **Fuentes cerradas y verificadas.** Se citan 1-3 URLs de la lista permitida
  (Wikipedia de la entidad, Wikidata y las fuentes catalogadas) y las que no
  responden se descartan. Los identificadores internos nunca llegan al cliente.
- **Reanudable y barato.** Cada bloque se guarda en
  `content/editorial/justification-runs/<modelo>/`; al repetir el comando solo
  se regeneran los bloques que incumplen las reglas actuales. `--no-vector` ya
  omite el resumen de 280 ejes, que antes se colaba en cada llamada.

### Uso

```sh
python backend/scripts/generate_position_justifications.py \
  --provider openrouter --model openai/gpt-oss-20b \
  --paragraphs 1 --length short --no-vector --chunk-size 20 --concurrency 16 \
  --only Kirchnerismo --only "Margaret Thatcher"
python backend/scripts/review_position_justifications.py --sample 2
```

La revisión imprime, por entidad, ejes de muestra y un recuento de textos con
cifras, sin fuentes o que niegan el polo que les asigna el catálogo.

### Reparación y conflictos de valor

- `backend/scripts/repair_position_justifications.py` reescribe una a una las
  filas que incumplen la norma (cifras, textos recortados, negación del polo)
  sin volver a pagar el bloque entero. `--dry-run` lista los casos.
- El modelo puede añadir un aviso `conflict` cuando la evidencia documental
  sitúe a la entidad en el lado contrario al valor asignado. Ese aviso no cambia
  el texto ni el número: se acumula en
  [`value-conflicts.md`](value-conflicts.md) para que la revisión editorial
  decida si el valor debe moverse.
- Los contextos públicos (respuestas y justificaciones) se generan y revisan por
  separado: ver [`context-assessments.md`](context-assessments.md).

> **Actualización (segunda iteración).** Los textos compuestos por
> `rewrite_position_justifications.py` se sustituyen por justificaciones
> redactadas con Gemini, eje a eje y con fuentes verificadas. El generador
> anterior se conserva como respaldo y como texto de la vista previa mientras una
> sección no tenga justificación generada. La cadena nueva es
> `backend/scripts/generate_position_justifications.py` → fixture
> `14_position_justifications.json` → importador → endpoint
> `/api/profiles/{uuid}/justifications/` → ficha por pestañas. La muestra de
> revisión está en [`justification-pilot.md`](justification-pilot.md).

## Generación con Gemini

- **Modelo y clave**: `GEMINI_MODEL` y `GEMINI_API_KEY` del `.env` (override con `--model` y `--api-key`). El preflight `--check` verifica que el modelo responde antes de gastar nada.
- **Contexto por llamada**: entidad (nombre, tipo, periodo, lugar, descripción catalogada y, si existe, su postura en `content/editorial/entity-positioning.json`), vector compacto de las 280 posiciones del perfil para mantener coherencia y un bloque de ejes con nombre, polos, descripción de la pregunta, valor, margen y estado.
- **Reglas del prompt**: dos párrafos de 600-800 caracteres por idioma, primero la razón concreta y verificable de la entidad en ese eje, después el matiz del margen y el contraste con el polo opuesto; prohibido hablar de fixtures, estimaciones heredadas o del funcionamiento interno, e inventar citas, cifras o fuentes.
- **Validación automática**: JSON válido, longitud mínima y máxima, dos párrafos separados, español distinto del inglés, mención del eje o de sus polos, ausencia de textos internos y fuentes con URL que responde. Si algo falla se reintenta una vez pidiendo solo las correcciones; si aun así queda incompleto, se conserva el texto anterior y se registra.
- **Fuentes**: 1-3 por eje, propuestas por el modelo y verificadas por HTTP (403/405/429 cuentan como existentes). Las que no responden se descartan; nunca se publican referencias a fixtures.
- **Reanudación y coste**: cada bloque se guarda en `content/editorial/justification-runs/<modelo>/` (ignorado por git) con tokens de entrada y salida, de modo que repetir el comando solo procesa lo pendiente. `--report` escribe una muestra legible.

## Almacenamiento y carga

Un perfil completo con textos largos no cabe en el límite de 400 KB por ítem de
DynamoDB, así que cada sección se guarda aparte (`JUSTIFICATION#<perfil>` /
`SECTION#<sección>`, ≤25 ejes y ~40 KB) y el endpoint público la sirve bajo
demanda. La ficha carga la justificación de la pestaña activa con un esqueleto
breve y, si la sección aún no se ha generado, muestra el texto de respaldo del
perfil con `status: fallback`.

El panel de fuentes se ha rediseñado: cada referencia aparece con su dominio,
su título enlazado, el editor y la fecha, sin metadatos internos. Las fuentes
`legacy-fixture-positions`, `legacy-fixture-context` y
`editorial-blend-positions` se filtran en el backend y tampoco llegan al
cliente.

## El problema

Cada posición del catálogo llevaba una nota de una línea del generador
(«Estimación heredada de la fixture; conserva el valor y el margen originales y
requiere revisión documental»). No explicaba qué mide el eje, por qué la entidad
queda en ese lado ni de dónde salía el número, y la ficha de la entidad apenas
aparecía. En la interfaz, ese texto era todo el contenido desplegable.

## Qué hay ahora

Las 132.560 posiciones numéricas —las 280 de cada perfil publicado, heredadas y
curadas— tienen una justificación de dos párrafos, en español e inglés, escrita
por `backend/scripts/rewrite_position_justifications.py`:

1. **Lectura de la posición.** Bloque temático, eje, los dos polos de la escala,
   valor sobre 100, lado hacia el que queda, fuerza de la posición (extremo,
   decidida, moderada, leve o central) y margen declarado.
2. **El «porqué» y la procedencia.** Una razón en primera línea y, después, de
   dónde sale el número. La razón se toma por este orden:
   - **postura documentada de la entidad** (`content/editorial/entity-positioning.json`)
     para las 44 fichas cuyo texto catalogado era solo una línea biográfica, como
     Alfonso Guerra, Franco, Thatcher o Mandela: «Se sitúa ahí porque encarna el
     ala clásica del PSOE: defensa de un Estado fuerte en la economía…»;
   - **combinación de referencias** en las altas curadas, que nombra las
     identidades ponderadas por `add_curated_entities.py`;
   - **perfil documentado de la propia entidad** para el resto: «Se sitúa ahí por
     su perfil documentado: “Movimiento obrero británico que reclamó el sufragio
     universal…”», seguido de la procedencia del número (definición heredada del
     eje, con su margen original).

Las posiciones no numéricas (`not_applicable`, `open`, `no_evidence`) explican por
qué no se puntúan en lugar de rellenarse con un valor central.

## Fuentes por fila

Cada posición cita ahora las fuentes que el proyecto realmente puede enlazar:

- la fuente de identidad de la entidad (Wikipedia/Wikidata), ya verificada;
- las fuentes documentales que el catálogo ya tiene asociadas a esa identidad
  (por ejemplo el manifiesto de Thatcher, la Carta de la Libertad o la
  Constitución sudafricana);
- las identidades de las dos referencias de más peso cuando la posición es una
  combinación curada;
- la fuente de método correspondiente (`legacy-fixture-positions` o
  `editorial-blend-positions`), que documenta cómo se obtuvo el número.

## Qué no afirma

La justificación explica la colocación y su procedencia; **no convierte una
estimación del proyecto en evidencia documental**. Los valores siguen siendo los
que ya había: los 77.280 heredados de la fixture y los 49.000 curados por
combinación ponderada. Lo que cambia es que ahora se puede leer por qué están ahí
y qué falta para sustituirlos por fuentes propias de cada entidad. Esa sustitución
sigue pendiente y es el objeto del registro de 78.622 revisiones.

La razón de cada fila procede de la caracterización documentada de la entidad y del
ámbito del eje; no es una tesis académica específica sobre ese eje concreto. Donde
el catálogo todavía no tiene una fuente propia, el texto lo dice al final.

## Límites técnicos que condicionan el texto

DynamoDB limita cada ítem a 400 KB y cada perfil guarda 280 posiciones. Con textos
de ~400 caracteres por idioma y fila, la suma de justificaciones se queda en 294 KB
por perfil y el ítem mayor mide 379 KB, por debajo del límite. Alargar las
justificaciones obligaría a trocear los perfiles o a sacar el texto del ítem, así
que la extensión se fijó en dos párrafos breves y la lista de referencias se recorta
a dos nombres cuando la combinación tiene más. La fixture completa
`13_connected_catalogue.json` pasa de 92 MB a 183 MB por este motivo.

## Interfaz

El desplegable de cada eje en la comparativa se llama ahora **«Por qué esta
posición»** y muestra, en este orden: la justificación en dos párrafos, el resumen
numérico de tu posición y la documentada, y las fuentes y el método. Antes el mismo
espacio mostraba «Valores, explicación y fuentes» con la nota genérica como único
texto.

![Justificación de un eje](../docs/connected-atlas-validation/axis-justification-es-dark-1440.png)

## Reproducción

```sh
python backend/scripts/rewrite_position_justifications.py            # reescribe todas las filas
python backend/scripts/rewrite_position_justifications.py --dry-run  # solo informa y muestra ejemplos
docker exec ideological_atlas_backend uv run python -m app.cli import-content \
  --fixtures /content/fixtures --media /content/fixtures/flags --publish
```

El script es idempotente: reconstruye el mismo texto a partir de la misma
información. No cambia valores, márgenes ni estados.

## Validación

- 214 pruebas de backend correctas (incluye integridad de fixtures y perfiles).
- 30 pruebas de frontend, TypeScript y lint correctos.
- 19 recorridos de navegador del catálogo conectado correctos, uno de ellos nuevo:
  comprueba que la justificación tiene dos párrafos, que nombra la entidad y el eje,
  que incluye el valor y que lista las fuentes.
- Comprobación de tamaño: 0 perfiles por encima de 400 KB; máximo 374 KB.
