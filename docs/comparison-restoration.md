<!-- Hallmark · pre-emit critique: P5 H4 E4 S5 R4 V4; restoration of the user's existing design, not theme diversification -->
# Restauración de la comparativa combinada

## Causa de la regresión

La primera implementación conectada reemplazó la plantilla del atlas por una página independiente, de lectura y en una sola columna. Además, el modelo de entidad no conservaba las tres perspectivas de las fichas originales. Los tests de aquella entrega comprobaban presencia de gráficos, pero no la continuidad con el cuestionario ni con la composición que el usuario quería conservar.

## Corrección

- Se reutilizan `AtlasTemplate`, `PageHeader`, `ComplexitySelector`, `SectionTabs`, `AxisCard`, `ConditionerList` y `SectionNavigation`. Ficha y niveles a la izquierda; cabecera de nivel, secciones y cuestionario comparado a la derecha.
- La posición documentada permanece fija. La fila personal permite responder, cambiar márgenes, copiar expresamente una posición, marcar indiferencia y restablecer. No se escribe en perfiles editoriales, ni siquiera cuando el visitante es administrador.
- Los cambios se guardan como respuestas personales, locales o autenticadas según la sesión. No borran respuestas ocultas ni de otros niveles. Los errores de guardado se muestran y no se anuncian como éxito.
- El contexto y las secciones se recorren dentro de la misma vista. Los porcentajes de nivel siguen usando el cálculo del backend; no hay media entre niveles. Las barras laterales distinguen documentación del perfil y respuestas del usuario. La indiferencia no suma afinidad.
- Valores exactos, explicación, fuentes y opciones adicionales quedan desplegables; no desplazan el cuestionario principal.
- «Leer artículo completo» abre la vista lateral con «A favor / Neutral / En contra». Las mismas pestañas están en la ficha enlazable.
- Se recuperan textos de 228 identidades conservadas mediante `restore_entity_perspectives.py`. El proceso es idempotente, no sobreescribe textos existentes, no copia a identidades divididas y no cambia puntuaciones ni estados de revisión. La procedencia heredada queda indicada. Las perspectivas inexistentes se muestran como pendientes, sin inventarlas.
- Las etiquetas de color de entidad se mezclan con el color de texto del tema para mantener su legibilidad, conservando el color de los datos en las barras.

Se mantiene la identidad gráfica existente, por petición expresa: tipografía, cabecera, ondas, controles y estructura del atlas. No se ha generado ninguna imagen para esta corrección ni se ha desplegado. La revisión visual acotada no pretende certificar 58/58 reglas de Hallmark ni todas las pautas WCAG.

## Imagen aportada

La silueta de Hitler aportada por el usuario se sirve localmente sin alterar el JPEG. Sus bytes coinciden con el original. Se conserva la fotografía anterior, pero no se trasladan su autoría ni su licencia al nuevo archivo. Autoría y licencia del archivo aportado siguen pendientes antes de publicar; consta en la ficha y en el control de entrega.

## Validación

212 pruebas de backend y 30 de frontend superadas; Ruff, mypy, TypeScript, lint, compilación optimizada e integridad de fixtures superados. La batería completa de navegador terminó con 64/65 recorridos superados en Chrome (6,4 minutos). El único fallo era un selector exacto que no contemplaba el icono de «Siguiente Sección»; corregido únicamente el selector, se repitieron las nueve pruebas de la vista combinada y pasaron todas (14 segundos). Quedan así comprobados los 65 recorridos, sin afirmar una segunda ejecución completa.

Incluyen comparación ES/EN, edición local y autenticada, contexto y navegación, error de guardado, inmutabilidad del perfil y de otros niveles, perspectivas, editor y silueta aportada. Composición comprobada a 320, 375, 414, 768 y 1440 píxeles en claro y oscuro. [Captura de la vista restaurada](connected-atlas-validation/restored-comparison-es-dark-1440.png).

La revisión documental pendiente y la cobertura editorial incompleta del plan general no se dan por terminadas con esta corrección. Véase el [estado de aceptación](connected-atlas-recovery-status.md).
