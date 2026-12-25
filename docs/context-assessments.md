# Contextos documentados: respuestas y justificaciones

15 de septiembre de 2026. Actualizado el 25 de diciembre de 2026.

Las treinta y cinco preguntas públicas de contexto (contexto nacional, estructura
territorial, OTAN, Unión Europea, Oriente Próximo, pena de muerte, idioma,
edad de voto y demás) se respondían con material heredado:
`populate_context_answers.py` copiaba las respuestas de las antiguas
definiciones de ideología y, donde no había ninguna, aplicaba heurísticas por
palabras clave. El resultado era con frecuencia falso: Ada Colau aparecía como
«Sionismo/Pro-Israel».

## Revisión de diciembre de 2026

Todas las respuestas de las 725 fichas se volvieron a decidir desde cero. Las anteriores, unas
heredadas y otras generadas con modelos pequeños, atribuían posturas sin base, por ejemplo la pena
de muerte a figuras democráticas. Ahora cada respuesta se apoya en una prueba concreta: una
declaración, un voto, una ley, un programa o un documento propio, con su enlace.

Reglas que siguen esas respuestas:

- El texto dice qué prueba hay y de cuándo es. Puede llevar fechas y cifras, y mide entre 60 y 700
  caracteres por idioma. Antes se exigían al menos 200 y ninguna cifra, lo que obligaba a rellenar
  y a esconder el dato que permite comprobarlo.
- El voto de un grupo vale para quien tenía escaño ese día, y el texto lo cuenta así.
- El silencio no es una respuesta. Si no hay prueba, la pregunta queda en `no_evidence`, no se
  muestra y no suma ni resta afinidad.
- En las preguntas que admiten varias opciones, la respuesta las une con "|".
- `not_applicable` se usa cuando la pregunta no se plantea por el país, la época o la propia
  posición de la ficha.

Lo que sigue describe la herramienta anterior, que se conserva por si hace falta, pero no debe
volver a ejecutarse sobre fichas ya revisadas.

## Cómo se generaban en septiembre de 2026

`backend/scripts/generate_context_assessments.py` decide cada pregunta con el
mismo grounding que las justificaciones de eje: el extracto y las secciones de
ideología, programa o trayectoria de la Wikipedia de la entidad, más Wikidata.
Devuelve una evaluación editorial con estado, respuesta, fuentes y justificación
bilingüe:

- `answered`: la respuesta copia exactamente una opción aceptada, cita una o dos
  URLs permitidas y explica en un párrafo de 260 a 520 caracteres por idioma por
  qué esa entidad responde eso. Sin cifras ni referencias internas.
- `no_evidence`: el material no permite decidir. La pregunta se oculta en la
  ficha y no puntúa en la afinidad.
- `not_applicable`: la pregunta no se aplica (por ejemplo, una pregunta sobre
  Escocia en una entidad peruana). Se resuelve con el grafo de dependencias, sin
  llamada al modelo.

La ejecución es reanudable: cada pregunta se guarda en
`content/editorial/context-runs/<proveedor-modelo>/` y se salta en la siguiente
pasada. Los perfiles se procesan en paralelo (`--concurrency`) y las preguntas de
cada perfil en orden topológico, para que las dependencias usen respuestas ya
decididas.

```sh
python backend/scripts/generate_context_assessments.py \
  --manifest content/editorial/batches/batch-2026-09-15-b.json --concurrency 8
python backend/scripts/generate_context_assessments.py \
  --manifest content/editorial/batches/batch-2026-09-15-b.json --apply
python backend/scripts/review_context_assessments.py --entity "Ada Colau" --show
```

`--apply` fusiona el fixture de trabajo (`content/fixtures/14_context_assessments.json`)
en el catálogo conectado: escribe `context_assessments` en el perfil, sustituye
`context_answers` por las respuestas realmente documentadas y registra las
nuevas fuentes como `SOURCE` con URL verificada. Solo toca los perfiles
incluidos en la ejecución.

## Blindaje

- `populate_context_answers.py` no sobrescribe ninguna pregunta que ya tenga
  evaluación editorial, de modo que volver a ejecutarlo no reintroduce los
  valores heredados.
- `add_curated_entities.py` conserva `context_answers` y `context_assessments`
  al reconstruir un perfil existente.
- El panel público de la ficha muestra, bajo cada respuesta, el bloque «Por qué
  esta respuesta» con la justificación y las fuentes verificadas
  (`ConditionerCard` + `SourceList`). El API ya servía `target_justification` y
  `target_source_ids`; ahora el cliente los usa.

## Criterios de revisión

Antes de importar, `review_context_assessments.py` informa del número de
preguntas respondidas, no aplicables y sin evidencia, y de cuántas respuestas se
quedaron sin fuente pública, contienen cifras o usan una opción inválida. El
objetivo para cada lote es: cero respuestas inválidas, cero cifras y fuente
pública en todas las preguntas respondidas.

La revisión de los ejes (valores contradictorios, cifras, textos recortados)
vive en `docs/position-justifications.md` y en
`content/editorial/value-conflicts.md`.
