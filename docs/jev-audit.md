# Auditoría de valores y justificaciones con TypeSafe Jev

17 de septiembre de 2026.

TypeSafe Jev no es un modelo generativo: recibe un estado y preguntas tipadas
(`Score`, `Choice`, `Noul`) y devuelve decisiones con probabilidades. En este
proyecto se usa como segunda opinión sobre las 138.846 posiciones numéricas,
las 2.125 filas sin valor y las 2.969 justificaciones generadas. No escribe
nada en los fixtures: solo produce informes revisables.

## Uso

```sh
uv run --directory backend python scripts/audit_jev_positions.py --check
uv run --directory backend python scripts/audit_jev_positions.py --dry-run --sample 4x20
uv run --directory backend python scripts/audit_jev_positions.py \
  --sample 4x20 --include-justifications
uv run --directory backend python scripts/audit_jev_positions.py \
  --full --include-missing --include-justifications --concurrency 24
```

La clave se resuelve en este orden: `TYPESAFE_API_KEY` del entorno o `.env`,
y si no existe, el fichero `jev-api-key` de la raíz. Ese fichero no se borra,
no se imprime y está ignorado por git. El modelo se fija por defecto a
`jev-1.13.0`; `TYPESAFE_MODEL` o `--model` pueden cambiarlo.

El script es reanudable. Cada lote se guarda en
`content/editorial/jev-audit/<modelo>/<ámbito>/` y los informes en
`content/editorial/jev-audit/`, ambos ignorados por git. Repetir el comando
solo pide los lotes que falten.

## Qué responde

- **Valor propuesto**: un `Score` de cinco niveles, mapeado en código a
  -100..+100. El margen se calcula desde la distribución de probabilidades.
- **Evidencia**: un `Noul` que mide si el material disponible aborda ese eje
  con hechos concretos. Es la puerta principal: una `confidence` alta con
  evidencia baja no basta.
- **Justificación**: dos `Choice` (una por idioma) sobre si el texto se sostiene
  con la evidencia, más un `Noul` sobre si respeta el polo asignado. Jev verifica
  afirmaciones; no reescribe el texto.

## Primera pasada completa

Ejecutada el 17 de septiembre de 2026 con `jev-1.13.0`:

| Métrica | Valor |
| --- | ---: |
| Filas previstas | 201.421 |
| Filas auditadas | 153.808 (76,4 %) |
| Valores existentes | 93.774 |
| Propuestas para valores ausentes | 60.034 |
| Lotes | 6.499 |
| Lotes con respuesta | 4.963 |

Entre las filas con valor existente y evidencia suficiente (4.033):

| Veredicto | Filas |
| --- | ---: |
| `agree` | 2.573 |
| `review` | 595 |
| `magnitude_conflict` | 591 |
| `direction_conflict` | 274 |

Es decir, el 74,8 % de los casos auditables con evidencia suficiente coincide
con el catálogo y el 25,2 % queda marcado como conflicto o revisión. Entre las
propuestas para valores ausentes solo 435 tienen evidencia suficiente; el resto
necesita investigación documental antes de publicarse.

La verificación de textos cubrió 95.239 justificaciones: 772 `supported`,
11.291 `partial`, 80.867 `unsupported` y 2.089 `pole_conflict`. El altísimo
`unsupported` es en parte un artefacto del recorte de evidencia: el informe
señala candidatos a revisión, no dictamina que el texto sea falso.

## Bloqueo pendiente

Los 1.536 lotes restantes (47.613 filas) quedaron
sin respuesta. Repetir el mismo comando
completa la cobertura reutilizando los 4.963 lotes ya guardados.

## Lectura de los conflictos

Los conflictos con evidencia alta son la lista de trabajo prioritaria. Algunos
apuntan a errores del catálogo, no a errores de Jev: por ejemplo, Pinochet
aparece con `-100` en «Forced unionization vs Abolition of unions» cuando su
registro documental es la abolición de los sindicatos, y Nasser aparece con
valor positivo en «Immediate expulsion of the monarch vs Waiting for the
monarch's retirement» cuando derrocó a la monarquía. Cada fila marcada debe
revisarse contra sus fuentes antes de mover cualquier valor.

## Aplicación al catálogo

`backend/scripts/apply_jev_audit.py` es el paso de escritura. Por defecto hace
`dry-run`; con `--apply`:

- rellena las posiciones que faltaban en los perfiles auditados;
- actualiza los valores existentes marcados como `direction_conflict` o
  `magnitude_conflict` con evidencia igual o superior a 0,60;
- calcula los márgenes por separado a cada lado de la distribución;
- elimina los ejes retirados que sobran para mantener el invariante de 280
  posiciones por perfil;
- guarda una copia de los dos fixtures y un `changes.jsonl` con el valor
  anterior, el nuevo, la evidencia y el veredicto de cada fila.

Resultado de la primera aplicación (17 de septiembre de 2026):

| Cambio | Filas |
| --- | ---: |
| Posiciones ausentes rellenadas | 58.569 |
| Valores actualizados por conflicto | 865 |
| Ejes retirados eliminados | 7.824 |
| Entradas de justificación actualizadas | 843 |
| Posiciones totales tras la aplicación | 189.591 |

La copia de seguridad y el changelog están en
`content/editorial/jev-audit/apply-backup-*/` (ignorado por git). Las
posiciones nuevas y actualizadas citan la fuente `jev-audit-2026-09-17` y
llevan una explicación bilingüe mecánica; las que no tenían evidencia
suficiente son estimaciones explícitas, no valores documentados, y el
changelog conserva su probabilidad de evidencia.

Quedan 43 perfiles sin ninguna posición y 137 perfiles publicados con menos de
279 ejes activos porque sus lotes cayeron en la parte no auditada. Hay que repetir la auditoría completa y volver a ejecutar el
aplicador: solo tocará lo que siga pendiente.
