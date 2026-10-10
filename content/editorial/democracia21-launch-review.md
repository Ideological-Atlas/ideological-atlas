# Democracia 21 y Miriam González Durántez

Preparación: 9 de octubre de 2026. Revisión documental completada después de la
presentación del 10 de octubre. Las dos fichas y su relación están aprobadas para
publicación selectiva; la verificación de producción forma parte del release.

## Contenido revisado

- Democracia 21: entidad `a07bd7e910415907ac92cec3e8019afd`, perfil
  `cec539bbf6ee5429832f1041eb54bf6f`.
- Miriam González Durántez: entidad `d232b3884ac0501391e9ebd7159cd5b4`, perfil
  `2785014be9e35278b70042545b22686c`.
- Relación `led_by` contrastada con la web oficial posterior a la presentación.
- Cada perfil revisa los 279 ejes públicos actuales y las 35 preguntas de contexto.
  Democracia 21 tiene 13 posiciones numéricas con evidencia; Miriam, 12.
  Cada ficha responde expresamente al contexto español y a la continuidad en la UE.
  Los restantes ejes y contextos conservan valores nulos y explicaciones bilingües.
- Las fuentes y calibraciones independientes se conservan en
  `democracia21-launch-evidence.json`; `review_democracia21_launch.py` las aplica
  exclusivamente a las dos identidades preparadas. Las justificaciones por sección
  coinciden con los perfiles. La escala representa una interpretación editorial,
  con margen cuando la declaración no cubre completamente los polos del eje.
- Se revisó el discurso oficial enlazado desde la web mediante sus subtítulos
  automáticos españoles, desde el inicio hasta el final de la intervención política.
  Las fuentes de puntuación enlazan intervalos concretos. No se usan como hechos
  las cifras monetarias que la transcripción automática confunde. El checksum y
  el alcance de esta revisión están registrados, sin republicar la transcripción.
- Las entrevistas personales de Miriam no trasladan al partido su método de
  elección del CGPJ. La inhabilitación permanente declarada por el partido no se
  atribuye a Miriam sin una declaración personal equivalente. El objetivo de
  alquiler asequible tampoco se convierte en una postura sobre control de precios.
- Retrato geométrico generado con la herramienta integrada `image_gen`. La
  fotografía de referencia y la adaptación se acreditan bajo CC BY 3.0.
  Instrucciones y referencias: `miriam-portrait-generation.json`.
- SVG adaptado de los trazados del logotipo denominativo oficial, contrastado con
  los Estatutos, artículo segundo. El color amarillo corresponde a la web actual.
  Se conserva la referencia oficial y se archiva el icono provisional anterior.
  Las imágenes se revisaron conjuntamente al tamaño de tarjeta.

## Criterios de revisión y futuras ampliaciones

1. Consultar https://democracia21.es/ y sus documentos, intervenciones o vídeos
   oficiales publicados tras la presentación. Registrar fecha de acceso y
   páginas, apartados o tiempos que respalden cada respuesta. Verificar también
   la identidad gráfica; actualizar el símbolo y su trazabilidad si cambia.
2. Revisar individualmente todos los ejes y preguntas de contexto de ambas
   entidades. Mantener `no_evidence` donde no exista declaración directa.
   No trasladar posiciones por afiliación, profesión, parentesco o similitud.
3. Actualizar las fuentes, los perfiles y las justificaciones detalladas por
   sección. Las justificaciones de ambas representaciones deben coincidir en
   contenido y fuentes. Mantener su procedencia editorial por perfil, sin
   atribuirlas al modelo usado antiguamente para otras entidades.
4. Revisar las descripciones y las expectativas documentadas por las pruebas
   de borradores frente a las nuevas declaraciones. Marcar las dos entidades,
   perfiles y relación como `published` únicamente después de esa revisión.
   No rebajar la cobertura exigida por afinidades para forzar su participación.

## Validación y publicación selectiva

Desde la raíz del repositorio, la simulación sin argumentos de AWS es offline:

```sh
PYTHONPATH=backend/src backend/.venv/bin/python backend/scripts/publish_connected_entities.py \
  --entity-uuid a07bd7e910415907ac92cec3e8019afd \
  --entity-uuid d232b3884ac0501391e9ebd7159cd5b4
```

Comprobar esquemas, referencias, medios y cobertura mediante el validador de
release y las pruebas de contenido/importación. El chequeo visual global tiene
cuatro avisos preexistentes correspondientes a la ficha de Adolf Hitler; no son
una aprobación de esa ficha ni deben ocultarse. Las dos incorporaciones deben
pasar sus revisiones sin avisos propios.

El estado de evidencia pertenece a la posición del perfil. En las justificaciones
detalladas, `status` representa la calidad del texto y debe respetar el contrato
`ok`, `partial` o `fallback`. Una explicación revisada de falta de evidencia usa
`ok`, mientras que la posición sigue siendo `no_evidence` con valor nulo. El
publicador valida ese contrato antes de escribir y las pruebas de navegador
comprueban también las respuestas de API con errores de servidor.

La API ahora exige `published` también para búsquedas, detalles, facetas,
etiquetas y relaciones de entidades. Antes de importar estas fichas, construir
el paquete con `make build-backend` y desplegarlo mediante el flujo CDK del
proyecto. Revisar el diff y confirmar que no se introducen cambios ajenos a esta
API. El frontend y las interfaces HTTP conservan su forma actual. Las pruebas
comprueban que los borradores no aparecen públicamente en ninguno de los dos
idiomas.

Hacer commit y push con los filtros de Git LFS activos. A continuación, simular
contra producción añadiendo estos argumentos al comando anterior:

```sh
  --aws-profile ideological-atlas --region eu-west-3 \
  --table ideological_atlas \
  --bucket ideological-atlas-app-mediabucketbcbb02ba-riqrp6z19dvn
```

Tras revisar la simulación, publicar añadiendo `--apply` y un nombre de copia
nuevo, por ejemplo `--backup /tmp/democracia21-release-2026-10-10.json`. El script
bloquea borradores, referencias inválidas, cambios en fuentes compartidas y
colisiones de medios. Las escrituras del catálogo y su versión son una única
transacción con condiciones frente a modificaciones concurrentes. No importa
el catálogo completo, cuentas ni respuestas de usuarios. El backup debe
conservarse fuera del repositorio antes de cerrar la publicación.

Comprobar búsqueda, detalles, fuentes y comparación por los cuatro niveles en
español e inglés, móvil y escritorio. Confirmar públicamente las URL de los
perfiles y el contenido/hash de las imágenes. Revisar errores de API y consola.
Una ficha con documentación escasa puede ser consultable sin resultar elegible
en afinidades. Esta ampliación de datos no necesita un despliegue de frontend.

Para revertir, el mismo script acepta `--restore-backup RUTA --table
ideological_atlas --aws-profile ideological-atlas`. Simula por defecto; `--apply`
restaura únicamente los registros afectados y renueva la versión. Rechaza
registros modificados posteriormente. Conserva medios inmutables y fuentes
nuevas, que pueden haber empezado a utilizar otras fichas.

La revisión posterior a la presentación ya está completada. La publicación no
altera las reglas de cobertura de afinidades: una ficha parcial puede consultarse
y compararse sin resultar elegible para cualquier conjunto de respuestas.
