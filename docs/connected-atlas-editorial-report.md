# Atlas conectado: revisión y validación local

Fecha: 14 de septiembre de 2026. Esta revisión sustituye al informe anterior, que describía una migración incompleta como si ya estuviera validada.

**Actualización posterior:** este informe describe la migración inicial, no el cumplimiento del plan completo. La [recuperación de carencias](connected-atlas-recovery-status.md) incorpora comparativa gráfica, 43 siluetas y controles estrictos. Persisten 78.622 revisiones individuales pendientes y solo 6/20 celdas de cobertura; los retratos fotográficos descritos más abajo ya no son la presentación aceptada ni la utilizada para figuras revisadas.

## Resultado y límites de la primera versión

El nuevo catálogo contiene 336 registros: 305 identidades activas y 31 registros retirados o redirigidos. Hay 207 pensamientos/modelos, 38 movimientos, 6 organizaciones, 44 figuras y 10 regímenes. Las 276 fichas originales tienen una resolución trazable.

Hay **10 perfiles publicados: 9 generales y 1 temático**, con representación de las cinco categorías. No hay 305 perfiles completos ni 77.280 estimaciones nuevas verificadas. Las fichas sin perfil documentado siguen siendo consultables, pero no participan en el descubrimiento. Un nivel avanzado puede no alcanzar cobertura: se informa de ello, sin bajar de nivel silenciosamente ni rellenar cifras.

| Categoría | Perfiles documentados |
| --- | --- |
| Pensamiento | Principios de Locke, 1689; Manifiesto marxista, 1848 |
| Movimiento | Congreso del Pueblo contra el apartheid, 1955 |
| Organización | ANC: Carta de la Libertad, 1955; Partido Conservador: manifiesto, 1979 |
| Figura | Thatcher: candidaturas de 1979 y 1983; Mandela: declaración de Rivonia, 1964, solo en su ámbito de igualdad jurídica |
| Régimen | Instituciones del Fuero franquista, 1945; orden constitucional sudafricano, 1996–1999 |

Son 138 posiciones numéricas en perfiles publicados, incluidas posiciones históricas conservadas en preguntas hoy ocultas que **no puntúan**. Las estimaciones se justifican por documento, no por etiquetas ni relaciones. Los perfiles de textos normativos describen esas instituciones o propuestas; no prueban el cumplimiento material de todos los derechos. Las etapas de Thatcher compiten por separado. La coincidencia entre una candidatura y el programa que defendió se documenta explícitamente.

Se retiró de la comparación el primer perfil de Seneca Falls: el cuestionario no contiene una pregunta directa sobre sufragio femenino, y su declaración no permite inferir una doctrina económica completa. Se mantuvo la ficha y la decisión. El perfil temático de Mandela no usa la pregunta binaria general como sustituto de igualdad racial: su posición documentada es consultable, pero no alcanza las tres preguntas necesarias para presentar un porcentaje en su nivel.

## Decisiones editoriales

Se leyeron las definiciones de las 305 identidades activas y se reescribieron 63 en ES/EN para sustituir texto vacío, separar variantes o eliminar generalizaciones. Se detectó y corrigió una descripción externa vandalizada; Wikidata ya no sobrescribe automáticamente el texto editorial.

29 etiquetas personalistas sin identidad doctrinal independiente se consolidaron en la persona correspondiente, conservando alias y redirección. Pujolismo y lerrouxismo mantienen una identidad diferenciada. Chavismo, Hugo Chávez y Venezuela durante su presidencia son tres entidades, no sinónimos. Se documentaron también regímenes, figuras y corrientes por separado para los otros casos históricos.

El grafo contiene 46 relaciones documentadas, con varias influencias posibles. No se convirtió sin revisión la antigua jerarquía de 216 padres en relaciones publicadas. Las etapas y las posiciones no se heredan por estos enlaces.

Los 280 ejes originales no marcados como prueba tienen registro de decisión: 257 conservados, 22 sustituidos con identificadores nuevos y uno oculto por ser autoevaluación moral. Quedan 279 preguntas públicas con instrucciones neutrales ES/EN. Se conserva la repetición temática deliberada entre niveles. Las 184 reglas tienen revisión registrada; 101 se desactivaron porque imponían consistencia política o una dependencia incorrecta. Se conservan los contextos de aplicabilidad y las pruebas ocultas.

Las 77.280 posiciones y 1.342 respuestas de contexto anteriores se preservan como material sin evidencia suficiente. Revisar ese material no equivale a validar individualmente su historicidad: no se promociona a puntuaciones publicadas. Las preguntas revisadas se cotejaron de nuevo con las fuentes antes de añadir posiciones a perfiles; no se copiaron respuestas de usuarios.

## Imágenes y Wikipedia

Las 305 identidades activas tienen medio propio servido desde la aplicación. Se revisaron visualmente los 44 retratos y las 276 imágenes legacy. Se rechazaron las antiguas asignaciones pseudoheráldicas, que incluían símbolos inadecuados; las sustituciones son explícitas, no búsquedas automáticas por nombre o familia.

Los retratos son referencias fotográficas reconocibles de la persona. Las organizaciones y los regímenes usan una recreación vectorial monocroma de su marca o emblema principal, revisada en `content/editorial/symbol-decisions.json`; la adaptación conserva la forma y el periodo, pero no redistribuye el archivo oficial. Los restantes símbolos documentados incluyen periodo y procedencia; por ejemplo, la bandera venezolana de siete estrellas se identifica como correspondiente al inicio de la presidencia de Chávez, no a todos sus años. Originales y miniaturas se conservan; el recorte de presentación es CSS y no altera los originales.

282 identidades activas tienen enlace de Wikipedia verificado. En las restantes se oculta el enlace; no se fabrica una URL ni se sustituye por una biografía, un libro o un concepto más amplio. Se rechazó expresamente el libro de Bastani como identidad equivalente a toda la corriente de comunismo de lujo. Las comprobaciones y los candidatos rechazados quedan registrados. El idioma preferido es el de la interfaz; cualquier alternativa se indica.

Las fichas muestran autoría, licencia, procedencia, modificaciones y textos alternativos. Las licencias de Commons son individuales. Las recreaciones de marcas se identifican como adaptaciones editoriales y no como archivos oficiales; cuando el original no es reutilizable, solo se enlaza la referencia y se redistribuye el SVG monocromo. La página de ampliación en Wikipedia queda separada de las fuentes de cada posición.

## Integridad y funcionamiento

Los dos archivos completos de recuperación contienen 288 y 291 archivos, respectivamente. Se verificaron los SHA-256 del archivo y de cada miembro, incluidos los cambios sin commit. No se reinició DynamoDB ni se alteraron las credenciales existentes.

La afinidad usa el mismo nivel para las cinco categorías, todos los perfiles publicados elegibles, cobertura mínima del 70 % (30 % en el cuarto nivel desde diciembre de 2026) y al menos tres preguntas comparables —o todas las disponibles si el nivel tiene menos—. Un ámbito temático estrecho no rebaja ese mínimo. La indiferencia no suma coincidencia. No hay media global, bonus por condicionadores ni copia entre niveles. Los empates, exclusiones y errores parciales se conservan.

La interfaz presenta resultados permanentes, clasificaciones por categoría y comparaciones con fuentes. El confeti usa la paleta de todos los primeros puestos, incluidos empates; se prueba ejecución única y movimiento reducido. Se corrigió además la protección de rutas que confundía `/profiles/…` con el perfil privado `/profile`.

## Comprobaciones

- Backend: 200 tests superados, más Ruff y mypy.
- Frontend: 30 tests superados y comprobación de tipos.
- Compilación optimizada de Next.js superada en un directorio independiente del servidor de desarrollo.
- Navegador real Chrome: 50 pruebas superadas contra la compilación optimizada; ES/EN, móvil y escritorio, cinco categorías, porcentajes sin recorte, comparación, fuentes, enlaces, búsqueda, vista rápida, reintento, todos los medios locales y confeti. Se incluyen los recorridos de autenticación, páginas públicas y la ilustración interactiva existente. Tras el último ajuste de tarjetas estrechas se repitieron los 12 recorridos de afinidades.
- Editor: guardado de un perfil existente sin modificar sus valores, subida de un medio propio, rechazo de fuentes inexistentes y permisos. Cuenta administradora y archivo temporal de prueba eliminados tras las comprobaciones; ninguna contraseña existente se restableció.
- Importación idempotente probada con el modelo normalizado, reglas desactivadas y archivos archivados excluidos; referencias y manifiestos validados.

Los registros de detalle están en `content/editorial/` y las pruebas reproducibles en `backend/tests/test_connected_discovery.py`, `backend/tests/test_import_content.py` y `e2e/ui/tests/connected-atlas.spec.ts`. No se ha desplegado nada.

Las [capturas y comandos reproducibles](connected-atlas-validation/README.md) incluyen móvil y escritorio. La [revisión visual con Hallmark](connected-atlas-validation/visual-review.md) motivó las correcciones de contraste, iconografía y título de tarjeta a 320 píxeles, manteniendo la identidad de la aplicación.
