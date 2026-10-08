# Recuperación de carencias: estado verificable

15 de septiembre de 2026. **El plan completo no está terminado.** Este documento distingue implementación técnica, medios y revisión editorial; prevalece sobre cualquier afirmación de entrega completa anterior.

## Implementado en esta pasada

Actualización posterior a la reclamación visual del usuario: se ha [restaurado la comparativa combinada del atlas](comparison-restoration.md), con controles personales y las tres perspectivas. La composición independiente anterior se descarta como solución aceptada.

Actualización posterior a la segunda reclamación: [ampliación curada del catálogo](curated-catalogue-expansion.md) con 175 entidades nuevas (50 movimientos, 54 organizaciones, 20 figuras y 51 regímenes) y un panel de progreso y celebración visible en «Descubre tus afinidades».

Tercera reclamación: [reescritura de las justificaciones de posición](position-justifications.md). Los textos compuestos se sustituyen por justificaciones detalladas escritas con Gemini (`generate_position_justifications.py`), que se guardan por perfil y sección y se cargan por pestaña; las fuentes de fixture desaparecen de la interfaz y el panel de fuentes se rediseña. Las 132.560 filas numéricas tienen dos párrafos que explican el eje, dónde queda la entidad y **por qué** —postura documentada de la entidad (`editorial/entity-positioning.json` para las 44 fichas que solo tenían una línea biográfica), combinación de referencias en las altas curadas o perfil documentado propio—, además del margen y la procedencia del número con las fuentes reales de cada fila; el desplegable del eje pasa a llamarse «Por qué esta posición».

- Comparativa gráfica por ejes usando los mismos valores y márgenes que la afinidad. Incluye posición del perfil y respuesta propia, fuentes, orden del cuestionario, orden por coincidencias/diferencias y filtro de comparables.
- Selector de los cuatro niveles públicos. Se muestran los ejes aunque falten respuestas o cobertura para un porcentaje general, agrupados por secciones. Se distinguen indiferencia, ausencia de respuesta, cuestión abierta, no aplicabilidad, falta de evidencia, eje inactivo y fuera del ámbito temático. Consultar no modifica respuestas; editar la fila propia guarda únicamente respuestas personales, no el perfil comparado.
- Resolución común de imagen de etapa, con fallback a entidad. Componente visual compartido en tarjetas, ficha, vista rápida y comparación.
- 44 figuras con silueta negra visualmente revisada: 43 derivados y una imagen aportada por el usuario. La autoría y licencia de esta última están pendientes de verificar. Originales conservados y medios locales con modificaciones y texto alternativo ES/EN. El fondo blanco común mantiene el negro legible también en modo oscuro. Se prioriza el parecido sobre forzar un ángulo inventado; las excepciones de orientación constan en el manifiesto.
- Las organizaciones y regímenes activos usan una recreación monocroma revisada de su marca o emblema principal. `content/editorial/symbol-decisions.json` conserva fuente, selección, condición de derechos, revisión y checksum; los archivos oficiales no se redistribuyen. Las siluetas de figuras tienen un color editorial de partido o familia ideológica y fondo exterior transparente, sin perder los detalles blancos interiores.
- Aznar y Feijóo requirieron una segunda referencia: [Aznar, 15 de junio de 1996](https://commons.wikimedia.org/wiki/File:Jos%C3%A9_Mar%C3%ADa_Aznar_1996_(cropped).jpg), con bigote, y [Feijóo, 29 de enero de 2018](https://commons.wikimedia.org/wiki/File:Alberto_N%C3%BA%C3%B1ez_Feij%C3%B3o_2018_(cropped).jpg), con gafas. Los intentos rechazados y sus referencias se conservan, sin asignarlos a las fichas.
- Recuento de entidades y perfiles participantes por categoría. Matriz editorial de 20 celdas que cuenta identidades distintas, no etapas duplicadas.
- Exportación administrativa de entidades, perfiles, relaciones y fuentes como fixture. Autenticación y cabeceras privadas; excluye cuentas, respuestas, sesiones y actores del registro de auditoría. El cliente evita redirecciones que perdían la selección de idioma.
- Archivo adicional del estado local inicial: `content/archive/2026-09-14-full-review-start/`, 688 archivos con inventario y hashes; se mantienen los dos archivos previos de 288 y 291 archivos. La importación no carga esos archivos de seguridad.
- Índice individual de 78.622 registros heredados con huella del original y destinos. Es un registro de trabajo pendiente, no una revisión completada.
- Panel de progreso real en la comparativa: barra, porcentaje, tiempo, etapas, número de respuestas y tamaño del catálogo publicado. La celebración de resultados muestra los primeros puestos de cada categoría, los empates y la paleta del confeti; con movimiento reducido se anuncia sin animación.

## Bloqueos de aceptación

| Control | Estado |
| --- | --- |
| Dos entidades generales elegibles por categoría y nivel | 20/20 celdas |
| Revisión documental individual heredada | 78.622 pendientes |
| Siluetas de las 64 figuras | 44 visualmente revisadas; 20 pendientes (figuras nuevas); autoría y licencia de la imagen aportada para Hitler pendientes |
| Posiciones curadas provisionales | 49.000 filas trazables a referencias catalogadas, sin revisión documental propia |
| Justificaciones por fila | 132.560 reescritas con eje, entidad, motivo, valor, margen y procedencia; los valores siguen siendo estimaciones del proyecto |

La generación de la silueta de Hitler fue rechazada por la herramienta y no se reintentó. Posteriormente el usuario aportó `d95fw6h-3d91adbc-a488-4626-b171-227b307a1d5a.jpg`: se conserva sin cambios y se sirve localmente como silueta, sin atribuirle generación por IA ni la autoría/licencia de la fotografía anterior. Perfil izquierdo de cabeza sobre blanco, con esvástica en el cuello presente en el archivo original; composición documentada como excepción. La fotografía anterior permanece archivada. La procedencia conocida es la aportación del usuario, no una publicación original verificada; los metadatos del JPEG no identifican autor ni licencia. Su revisión visual está completada, pero el control de entrega sigue fallando por derechos pendientes antes de publicar.

Tras la ampliación curada, las entidades activas son 721 y los perfiles publicados 493 (207 pensamientos, 116 movimientos, 170 organizaciones, 161 figuras, 67 regímenes). No se han rebajado umbrales, copiado respuestas entre niveles ni retirado preguntas para hacer pasar la matriz. Los 77.280 valores y 1.342 respuestas de contexto originales están preservados, pero **no están individualmente revisados**; las posiciones nuevas son combinaciones ponderadas y trazables de esas referencias, no investigación documental propia.

## Reproducción

Comprobaciones tras la ampliación curada: 214 pruebas de backend, 30 de frontend, Ruff, mypy, TypeScript, lint y compilación optimizada superados. Los 18 recorridos del catálogo conectado pasan, incluidos los dos nuevos (progreso visible antes de los resultados y celebración sin animación). Se conservan [capturas actuales](connected-atlas-validation/README.md) y el [detalle de cada corrección](curated-catalogue-expansion.md). La importación de los 566 medios y las perspectivas recuperadas ha terminado sin errores. Los tres archivos de seguridad y las referencias del catálogo pasan la validación de integridad. Estos resultados técnicos no completan la revisión editorial ni verifican la licencia de la imagen aportada.

### Perfiles completos provisionales

La primera generación del 15 de septiembre añadió perfiles generales para 305 entidades activas con valores y márgenes procedentes de `06_axis_definitions.json` (fuente `legacy-fixture-positions`), y está archivada en `content/archive/2026-09-15-complete-profiles/`. La ampliación curada posterior añadió 175 entidades y 49.000 posiciones combinadas de forma ponderada y explícita sobre esas mismas referencias (fuente `editorial-blend-positions`, ver [`curated-catalogue-expansion.md`](curated-catalogue-expansion.md)). La API local devuelve 480 entidades activas, 481 perfiles publicados y 132.560 posiciones numéricas. Ambas tandas son material comparativo provisional, no una revisión documental final.

```sh
uv run --directory backend python scripts/validate_connected_release.py --archives
uv run --directory backend python scripts/audit_connected_coverage.py
uv run --directory backend python scripts/validate_connected_release.py --editorial --visual --coverage
uv run --directory backend python -m unittest discover -s tests -q
pnpm --dir frontend lint
pnpm --dir frontend test
NEXT_BUILD_DIR=.next-release-check pnpm --dir frontend build
```

El primer control pasa; los controles de entrega editorial deben fallar con los pendientes anteriores. El servidor de comprobación debe detenerse antes de reconstruir su mismo directorio. Para probar navegador sobre una compilación independiente:

```sh
NEXT_BUILD_DIR=.next-release-check pnpm --dir frontend start --port 3031
E2E_BASE_URL=http://localhost:3031 node e2e/ui/scripts/with-local-admin.mjs
```

La cuenta de prueba es temporal; no se cambian contraseñas de cuentas existentes. No se reinicia DynamoDB ni se despliega la aplicación.
