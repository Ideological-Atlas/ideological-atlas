# Ampliación curada del catálogo conectado

15 de septiembre de 2026.

## Qué se ha añadido

El catálogo conectado pasa de 305 a 480 entidades activas con perfiles generales
publicados, y de 306 a 481 perfiles publicados (Margaret Thatcher conserva sus dos
etapas). La ampliación se compone de contenido nuevo, redactado para esta entrega y
verificado contra Wikipedia y Wikidata:

| Categoría | Antes | Añadidas | Ahora |
| --- | --- | --- | --- |
| Movimientos | 38 | 50 | 88 |
| Organizaciones | 6 | 54 | 60 |
| Figuras políticas | 44 | 20 | 64 |
| Regímenes históricos | 10 | 51 | 61 |
| Pensamientos | 207 | 0 | 207 |

Cada entidad incorpora nombre ES/EN, alias, descripción neutral, perspectivas a favor
y en contra en ambos idiomas, periodo, color, enlaces de Wikipedia verificados con
identificador de Wikidata, medio propio y una nota editorial que declara el estado
provisional de sus posiciones. Cada perfil general cubre los 280 ejes del catálogo
(49.000 posiciones nuevas); el catálogo pasa de 83.560 a 132.560 posiciones numéricas.

## Método de las posiciones

Las entidades nuevas no tenían definiciones heredadas propias, así que sus posiciones
se construyen con una combinación ponderada y explícita de las posiciones ya
catalogadas de las referencias que cada entidad declara en
`backend/scripts/curated/` (por ejemplo, el cartismo combina sindicalismo, socialismo
utópico, liberalismo igualitario y republicanismo). La herramienta
`backend/scripts/add_curated_entities.py`:

- calcula la media ponderada por eje y amplía el margen con la incertidumbre declarada
  de las referencias más su dispersión y un margen base de seis puntos;
- escribe la justificación bilingüe en cada fila citando las referencias y su peso, y
  la interpretación del perfil deja claro que no es investigación documental propia;
- atribuye todo a la fuente compartida `editorial-blend-positions`, que explica el
  método y enlaza al script, de modo que cualquier revisor puede localizar el origen de
  cada valor;
- es idempotente: al repetirse reemplaza los mismos identificadores estables en lugar
  de duplicar entidades, perfiles ni fuentes.

Este método respeta la regla del proyecto de no inventar puntuaciones sin trazabilidad,
pero **no sustituye la revisión documental**: cada fila debe reemplazarse con fuentes
propias de la entidad antes de presentar el perfil como definitivo.

## Identidad y medios

- `backend/scripts/verify_curated_identities.py` resuelve cada título candidato a
  artículo canónico, comprueba redirecciones y guarda el identificador de Wikidata en
  `content/editorial/curated-identity.json`. Las 175 entidades nuevas quedaron
  verificadas; la aplicación nunca consulta Wikipedia en tiempo de navegación.
- Pensamientos y movimientos reciben un pictograma editorial vectorial full-bleed. Cada decisión de
  `content/editorial/entity-visual-decisions.json` explica en `meaning_es` qué representa el icono, y sin
  esa explicación las pruebas fallan. Varias fichas pueden compartir icono: hasta diciembre de 2026 no se
  podía repetir ninguno y casi todos acababan sin relación con la idea. Las imágenes se guardan en caché un
  año, así que un dibujo nuevo necesita un nombre nuevo (`-v2`, `-v3`). Organizaciones
  y regímenes usan una recreación monocroma de su marca o emblema principal, revisada
  en `content/editorial/symbol-decisions.json`, con el mismo tratamiento gráfico que el
  resto del catálogo y sin redistribuir los archivos oficiales.
- Las 20 figuras conservan el retrato acreditado de Wikidata como
  `content/editorial/curated-portraits.json`, con autoría y licencia de Wikimedia
  Commons. El atlas muestra siluetas negras para las figuras: se probó una derivación
  local determinista y se descartó por parecido insuficiente, sin publicar los recortes
  descartados. La interfaz muestra «silueta pendiente de revisión» y
  `content/editorial/silhouette-review.json` registra las 20 revisiones pendientes.

## Interfaz de la comparativa

La reclamación del usuario tenía dos partes visibles:

- **Progreso**: «Descubre tus afinidades» muestra ahora un panel de progreso con barra,
  porcentaje, tiempo transcurrido y tres etapas reales (reunir respuestas, comparar con
  el catálogo publicado y calcular porcentajes y cobertura), además del número de
  respuestas incluidas. Con movimiento reducido el panel no anima la barra.
- **Celebración**: al terminar, la vista anuncia «Comparativa completada» con los
  primeros puestos de cada categoría, los empates y la paleta usada por el confeti. El
  confeti se lanza una vez por conjunto de respuestas y sesión; si el sistema pide
  movimiento reducido, la celebración se muestra sin animación en lugar de disparar un
  confeti invisible.

## Validación

```sh
uv run --directory backend python scripts/validate_connected_release.py --archives
uv run --directory backend python scripts/audit_connected_coverage.py
uv run --directory backend python -m unittest discover -s tests -t . -q
pnpm --dir frontend lint
pnpm --dir frontend test
node e2e/ui/scripts/with-local-admin.mjs tests/connected-atlas.spec.ts
```

- Integridad de fixtures y archivos: correcta (511 entidades, 482 perfiles, 469
  fuentes, 566 medios importados).
- Matriz de cobertura editorial: 20/20 celdas con al menos dos entidades distintas.
- 214 pruebas de backend, 30 de frontend, lint, TypeScript y compilación comprobados.
- 19 recorridos de navegador del catálogo conectado superados, incluidos los tres nuevos
  (progreso visible, celebración sin animación y justificación por eje).

## Pendientes que esta entrega no cierra

El control estricto
`uv run --directory backend python scripts/validate_connected_release.py --editorial --visual --coverage`
sigue fallando, y debe fallar, por:

- la revisión documental individual heredada (78.622 registros);
- las 20 siluetas de figuras nuevas, pendientes de aprobación visual;
- la autoría y licencia de la imagen aportada para Hitler, todavía sin verificar.

Las 49.000 posiciones nuevas son provisionales y trazables, no revisadas una a una.
