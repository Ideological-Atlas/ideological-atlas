# Evidencia visual y reproducción local

Las capturas muestran respuestas sintéticas de prueba, no las respuestas de ninguna cuenta existente. Se eligió una respuesta numérica en el nivel binario para comprobar conjuntamente las cinco categorías; no demuestra cobertura de todos los niveles ni de todas las identidades.

La última corrección recupera la [comparativa combinada original](../comparison-restoration.md). Las capturas de la comparativa independiente de abajo son históricas, no el diseño final aceptado.

Ampliación curada del catálogo ([detalle](../curated-catalogue-expansion.md)), con 480 perfiles
publicados y la nueva interfaz de progreso y celebración:

- [Progreso de la comparativa en curso, ES oscuro](discovery-progress-es-dark-1440.png): barra, porcentaje, tiempo y etapas mientras el servidor compara.
- [Comparativa completada con confeti, ES oscuro](discovery-celebration-es-dark-1440.png): primeros puestos por categoría, empates y paleta.
- [Entidad curada: Cartismo](entity-curated-es-dark-1440.png): descripción, perspectivas, perfil general y fuentes.
- [Figura nueva sin silueta aprobada](entity-figure-pending-es-dark-1440.png): el retrato queda como referencia acreditada y la interfaz muestra el aviso de silueta pendiente.
- [Justificación de una posición, ES oscuro](axis-justification-es-dark-1440.png): el desplegable «Por qué esta posición» con los dos párrafos, el resumen numérico y las fuentes y el método ([detalle](../position-justifications.md)).
- [Justificación detallada generada con Gemini](axis-justification-gemini-es-dark-1400.png): el régimen de Alberto Fujimori en «Dirigismo vs Acracia», con el panel de fuentes rediseñado (dominio, título, editor y fecha) y sin referencias internas de fixture.

Vista restaurada, comprobada en navegador:

- [Comparativa combinada en escritorio, ES oscuro](restored-comparison-es-dark-1440.png): ficha, niveles, secciones y controles originales; respuestas sintéticas.
- [La misma estructura en EN claro](restored-comparison-en-light-1440.png).
- [Comparativa en móvil, ES oscuro](restored-comparison-es-dark-375.png).
- [Silueta aportada, con procedencia y licencia pendiente visibles](supplied-silhouette-390.png).

Pasada anterior, con comparativas gráficas y siluetas:

- [Comparativa por ejes en móvil](comparison-es-390.png), sin respuestas: los ejes permanecen visibles aunque no se pueda calcular la afinidad.
- [Descubrimiento con siluetas en escritorio](discovery-silhouettes-es-1440.png) y [móvil](discovery-silhouettes-es-390.png).
- [Silueta en tema oscuro](silhouette-es-dark-390.png) y [claro](silhouette-es-light-390.png), con el mismo encuadre y fondo blanco.
- [Estado de aceptación y pendientes](../connected-atlas-recovery-status.md). La revisión editorial completa no está terminada.

Capturas históricas de la pasada anterior (los retratos fotográficos han sido sustituidos):

- [Descubrimiento en escritorio](discovery-es-dark-1440.png).
- [Descubrimiento en móvil](discovery-es-dark-390.png).
- [Motivos de las ilustraciones editoriales](editorial-motifs.png), distintos de símbolos oficiales y retratos documentados.
- [Revisión visual y contraste](visual-review.md), con capturas adicionales a 320, 375, 414 y 768 píxeles.

Comandos desde la raíz del proyecto, con los servicios locales en marcha:

```sh
uv run --directory backend python -m unittest discover -s tests -q
uv run --directory backend ruff check src/app
uv run --directory backend mypy src/app
uv run --directory backend python scripts/validate_connected_release.py --archives
pnpm --dir frontend lint
pnpm --dir frontend test
pnpm --dir frontend typecheck
NEXT_BUILD_DIR=.next-release-check pnpm --dir frontend build
NEXT_BUILD_DIR=.next-release-check pnpm --dir frontend start --port 3031
```

En otra terminal, con esa compilación servida:

```sh
E2E_BASE_URL=http://localhost:3031 node e2e/ui/scripts/with-local-admin.mjs
E2E_BASE_URL=http://localhost:3031 node e2e/ui/scripts/capture-connected.mjs
```

El primer script crea y elimina su propio administrador temporal; no cambia contraseñas de usuarios existentes. La prueba de subida borra únicamente el archivo que acaba de crear y conserva el original local. La compilación separada no sustituye al servidor de desarrollo de `localhost:3000`. No ejecutar dos suites de Playwright simultáneamente sobre el mismo directorio de resultados ni reconstruir el directorio que está sirviendo una prueba.

Las comprobaciones editoriales, cifras y límites están en el [informe](../connected-atlas-editorial-report.md). Ninguno de estos comandos despliega la aplicación.
