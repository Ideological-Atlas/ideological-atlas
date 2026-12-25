# Ampliación española del período democrático

16 de septiembre de 2026.

## Qué añade

El catálogo incorpora las entidades españolas del período democrático que
faltaban: partidos con representación y partidos de nicho con presencia pública,
sindicatos, patronal, think tanks, sociedad civil, organizaciones armadas o
ilegalizadas, figuras políticas, movimientos y etapas de gobierno. La
selección completa, con sus identificadores de Wikipedia y Wikidata, vive en
`backend/scripts/curated/spain/` y el lote de trabajo en
`content/editorial/batches/batch-spain-democracy.json`.

Las entidades se crean con identidad y descripción propias del proyecto,
medios, relaciones y fuentes de identidad. Cada perfil general recibe después
los ejes documentados y las respuestas contextuales.

## Cadena de herramientas

```sh
python backend/scripts/spain_identity.py            # títulos canónicos y Wikidata
python backend/scripts/build_spain_portraits.py     # retrato acreditado de cada figura
python backend/scripts/build_spain_copy.py          # descripciones bilingües
python backend/scripts/add_spain_entities.py        # entidades, medios y perfiles borrador
python backend/scripts/generate_documented_positions.py \
    --manifest content/editorial/batches/batch-spain-democracy.json
python backend/scripts/generate_context_assessments.py \
    --manifest content/editorial/batches/batch-spain-democracy.json
python backend/scripts/audit_documented_positions.py
```

Todo es reanudable: `spain-identity.json` guarda la identidad verificada,
`content/editorial/evidence-cache/<uuid>/` el material factual con URL, editor y
hash, `content/editorial/position-runs/<modelo>/` cada bloque de ejes y
`content/editorial/context-runs/<modelo>/` cada respuesta contextual. Repetir un
comando solo procesa lo que falta.

## Cómo se decide cada valor

1. `documented_evidence.py` reúne el artículo de Wikipedia en español e inglés,
   los datos estructurados de Wikidata y el texto de la web oficial, con
   limitador de tasa para no abusar de las API.
2. `generate_documented_positions.py` agrupa los ejes por sección en bloques de
   ocho y pide al modelo, para cada uno, un valor entero, dos márgenes, una
   justificación bilingüe y entre una y tres fuentes. Las justificaciones de
   fila admiten cifras; la distinción entre decisión documentada e inferencia de
   familia se guarda en el checkpoint.
3. El script descarta las URLs que no responden por HTTP, normaliza las que sí y
   escribe las posiciones y las fuentes en `13_connected_catalogue.json` con
   escritura atómica. Un perfil solo pasa a `published` cuando cubre los ejes
   públicos completos.
4. `audit_documented_positions.py` comprueba que ninguna fila quede sin fuente o
   justificación, que los valores no se concentren en múltiplos de cinco y que
   los márgenes no sean sistemáticamente simétricos.

## Respuestas contextuales

Los perfiles nuevos responden las treinta y cinco preguntas contextuales reales
(las específicamente españolas incluidas: contexto regional, estructura
territorial, independencia de Cataluña, Euskadi, Galicia, Canarias, Baleares y
Madrid, OTAN, Unión Europea, eurozona, Oriente Próximo, pena de muerte, lenguas
o jornada laboral). El generador usa la misma caché de evidencia, exige una
opción aceptada y una fuente pública para cada respuesta afirmativa, y deja
`no_evidence` o `not_applicable` cuando el material no permite decidir.

## Límites

Los valores son decisiones editoriales asistidas por modelo y trazables a las
fuentes citadas, no una revisión documental firmada por una persona. La revisión
visual de las siluetas nuevas sigue pendiente, y el control estricto
`validate_connected_release.py --editorial` continúa fallando por las revisiones
heredadas ajenas a esta ampliación.

## Estado de ejecución

Estado al cerrar esta entrega: 241 entidades nuevas escritas en el catálogo (752
entidades y 723 perfiles en total), 241 identidades verificadas con Wikidata y
241 descripciones bilingües propias. Doce perfiles están publicados con sus 279
ejes documentados —3.348 posiciones, todas con justificación bilingüe y al menos
una fuente viva— y con sus 35 respuestas contextuales aplicadas (420 decisiones:
154 respondidas, 66 sin evidencia y 200 no aplicables). Los 229 perfiles
restantes quedan en borrador y se completan con el mismo comando reanudable.

`audit_documented_positions.py` no encuentra errores: ningún valor publicado cae
en un múltiplo de cinco que no sea el centro o un extremo, y ningún perfil
supera el umbral de márgenes simétricos. La suite completa del backend pasa (241
pruebas) y el test nuevo de la ampliación cubre identificadores, fuentes,
justificaciones, redondeo, márgenes y respuestas contextuales.

La infraestructura y las 241 identidades están completas: cada entidad tiene
título canónico, identificador de Wikidata, descripción bilingüe propia, medio y
perfil general. Los perfiles publicados y sus respuestas contextuales se generan
por lotes y quedan disponibles en cuanto cada perfil cubre los 279 ejes:

```sh
python backend/scripts/generate_documented_positions.py \
    --manifest content/editorial/batches/batch-spain-democracy.json --concurrency 6
python backend/scripts/generate_context_assessments.py \
    --manifest content/editorial/batches/batch-spain-democracy.json --concurrency 4
python backend/scripts/generate_context_assessments.py --apply
python backend/scripts/audit_documented_positions.py
```

`generate_documented_positions.py` es idempotente: salta los perfiles ya
publicados, reintenta los ejes que falten —primero en bloque y después de uno en
uno— y vuelve a pasar el refinamiento numérico sobre los valores redondeados.
`audit_documented_positions.py` distingue los perfiles pendientes de los errores
reales: solo falla si un perfil publicado deja filas sin fuente, concentra más
de un tercio de sus valores en múltiplos de cinco o repite márgenes simétricos
en más de cuatro de cada cinco filas.

Las siluetas de las figuras nuevas están pendientes de generación y revisión
visual; hasta entonces la interfaz muestra el aviso de silueta pendiente, con el
retrato acreditado de Wikidata conservado como referencia.

## Ampliación tras las elecciones del 29 de noviembre de 2026

El 25 de diciembre de 2026 se añadieron 25 entidades (19 figuras, 5 organizaciones y un movimiento)
y 31 relaciones, y se pusieron al día 46 fichas españolas. El catálogo queda en 779 entidades, 751
perfiles y 78 relaciones. Cada posición y cada respuesta de contexto cita una fuente. Lo que no se
pudo probar queda como `no_evidence`.

Los retratos siguen el estilo geométrico aprobado y parten de fotografías con licencia libre. La
excepción es Emilio Delgado: su referencia es la foto pública de su perfil, que no tiene licencia
libre, no se guarda en el repositorio y consta en los créditos. Aliança Catalana, Ara Més y los Sindicatos de Inquilinas llevan una
marca propia con siglas, no su logotipo oficial.

Conviene revisar estas fichas cuando se forme el nuevo Gobierno.
