<!-- Hallmark · pre-emit critique: P4 H4 E4 S4 R4 V3 -->
# Comprobación visual final

> Registro histórico de la primera revisión de composición. No certifica la entrega completa ni la aprobación de las fotografías, sustituidas posteriormente por siluetas. Consultar el [estado actual](../connected-atlas-recovery-status.md) y las [capturas actuales](README.md).

Revisión con Hallmark sobre el descubrimiento y las tarjetas de la enciclopedia. Las puntuaciones del comentario son autoevaluación de diseño, no métricas de usuarios ni una certificación de accesibilidad. Se conserva la identidad existente: tipografía, marca verde, cabecera y estructura de resultados por cinco categorías. La cuadrícula representa categorías comparables, no una sección promocional de tres características.

## Hallazgos corregidos

- **Mayor — contraste insuficiente.** `frontend/src/app/globals.css`, variables `--primary` y uso de `.text-primary`. El enlace verde sobre la tarjeta oscura tenía 4,36:1; el botón claro, 3,30:1. Se separaron texto y relleno en variables semánticas. Ahora los enlaces tienen 7,13:1 en claro y 12,71:1 en oscuro; los botones, 5,02:1 y 4,94:1. Las pruebas verifican colores calculados por el navegador, no solo valores declarados.
- **Menor — iconografía inconsistente.** `frontend/src/components/molecules/DiscoveryCard.tsx`, enlace de comparación. La flecha Unicode se representaba como emoji en las capturas. Se sustituyó por `north_east` de Material Symbols, la familia ya usada por la aplicación.
- **Menor — título comprimido en la clasificación a 320 píxeles.** En esa misma tarjeta, la imagen y el porcentaje dejaban demasiado poco espacio al nombre. La fila compacta sitúa el porcentaje debajo del título en móvil; se comprueba que «Liberalismo» no se parta dentro de la palabra.

## Comprobaciones de composición

Título, nivel, destacados y clasificación tienen jerarquías separadas. Los resultados permanecen visibles; no dependen de un modal o de terminar la animación. El porcentaje tiene cifras tabulares y no sale de la tarjeta. El retrato destacado conserva rostro y barbilla; la ficha amplia contiene los retratos en un marco cuadrado para evitar un recorte horizontal excesivo.

Se comprobaron 320, 375, 390, 414, 768 y 1440 píxeles, con capturas reales y sin marcos de navegador dibujados. Los nombres largos de entidades pueden ocupar varias líneas deliberadamente; las acciones permanecen separadas de esos nombres. El confeti está solicitado por el producto y respeta movimiento reducido.

Esta pasada no certifica todas las pantallas contra los 58 criterios estilísticos de Hallmark ni contra todas las pautas WCAG. Los colores de identidad que representan los datos se conservan; cada porcentaje también se expresa mediante texto, sin depender solo del color.

Hallazgos de esta pasada: **0 críticos abiertos · 0 mayores abiertos · 0 menores abiertos**; 3 corregidos.
