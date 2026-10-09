# Democracia 21 y Miriam González Durántez

Preparación: 9 de octubre de 2026. Estado: dos borradores; publicación pendiente de
revisión documental después de la presentación del 10 de octubre.

## Preparado

- Democracia 21: entidad `a07bd7e910415907ac92cec3e8019afd`, perfil
  `cec539bbf6ee5429832f1041eb54bf6f`.
- Miriam González Durántez: entidad `d232b3884ac0501391e9ebd7159cd5b4`, perfil
  `2785014be9e35278b70042545b22686c`.
- Relación `led_by` documentada por la entrevista con EFE del 18 de julio.
- Cada perfil recoge los 279 ejes públicos actuales, incluidas las preguntas
  condicionales, y las 35 preguntas de contexto. La ausencia de documentación
  mantiene valores nulos y explicaciones bilingües, sin respuestas indiferentes.
- Miriam tiene una posición documentada sobre la elección judicial del CGPJ:
  `c5dfc6d162fb420088656bf92e26775a`. La fuente defiende que los jueces elijan a
  los jueces sin intervención partidista. La asignación al polo de autogobierno
  judicial es una calibración editorial, con margen, sin extenderla a todo el
  modelo de justicia ni al partido.
- Retrato geométrico generado con la herramienta integrada `image_gen`. La
  fotografía de referencia y la adaptación se acreditan bajo CC BY 3.0.
  Instrucciones y referencias: `miriam-portrait-generation.json`.
- SVG de organización adaptado del favicon servido por la web oficial. Es una
  referencia gráfica anterior a la presentación, identificada como tal, pendiente
  de contrastar con la marca definitiva. El original se conserva sin cambios.

## Revisión después de la presentación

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
cinco avisos preexistentes correspondientes a la ficha de Adolf Hitler; no son
una aprobación de esa ficha ni deben ocultarse. Las dos incorporaciones deben
pasar sus revisiones sin avisos propios.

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

La segunda fase requiere retomar el trabajo cuando las fuentes existan. No se
ha creado ninguna ejecución programada.
