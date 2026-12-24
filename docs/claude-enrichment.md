# Rehacer descripciones y posiciones con Claude Sonnet 5.6

Este documento explica el estado del catálogo, cómo usar el generador, cuánto cuesta y qué efecto
tiene en la web dejar posiciones vacías. Las cifras son del 22 de diciembre de 2026.

- `backend/scripts/claude_enrich_catalogue.py`: generador principal, con la Batch API.
- `backend/scripts/claude_position_review.py`: reglas de la segunda lectura, la fase `review`.
- `backend/scripts/claude_enrich_subscription.py`: motor secundario para muestras pequeñas.
- `backend/scripts/claude_catalogue_diagnosis.py`: diagnóstico y descarga de artículos.

## Diagnóstico

El catálogo publicado tiene 723 fichas, 725 perfiles y 279 ejes públicos. Se puede repetir la
medición con `python backend/scripts/claude_catalogue_diagnosis.py`.

### Textos

Una ficha es «plantilla» si al menos la mitad del texto son frases que se repiten en tres o más
fichas, y «corta» si no llega a 200 caracteres (120 en la descripción).

| Texto | Plantilla | Corta | Propia |
| --- | ---: | ---: | ---: |
| Descripción | 0 | 173 | 550 |
| Visión neutral | 250 | 25 | 448 |
| A favor | 256 | 175 | 292 |
| En contra | 255 | 176 | 292 |

El problema se concentra en las corrientes de pensamiento: 169 de las 207 defensas y 168 de las 207
críticas son plantilla. En total, 495 fichas tienen algún texto que rehacer.

### Valores

| Tipo | Documentada | Estimación | Herencia | Mezcla | Sin evidencia | No aplicable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Figura | 5.350 | 23.707 | 11.323 | 5.034 | 261 | 128 |
| Movimiento | 2.216 | 7.588 | 9.351 | 12.771 | 74 | 428 |
| Organización | 9.857 | 22.344 | 1.523 | 13.751 | 264 | 12 |
| Pensamiento | 1.161 | 3.393 | 52.126 | 0 | 0 | 1.222 |
| Régimen | 927 | 2.402 | 2.501 | 12.841 | 4 | 61 |
| **Total** | **19.511** | **59.434** | **76.824** | **44.397** | **603** | **1.851** |

- **Documentada**: cita una fuente externa. Es el 9,6 % de las 202.620 posiciones.
- **Estimación**: valor asignado por la revisión automática de septiembre, sin fuente propia.
- **Herencia**: valor de los fixtures originales, sin fuente.
- **Mezcla**: media ponderada de otros perfiles. 307 perfiles comparten al menos la mitad de sus
  valores con otro.

### Justificaciones

De las 200.166 posiciones numéricas, el visitante ve 96.462 justificaciones mecánicas (repiten la
puntuación o un texto fijo), 10.085 que admiten que falta evidencia y aun así dan un valor, y 93.619
redactadas. Que una esté redactada no la hace fiable: muchas deducen una postura del silencio de la
entidad.

### Documentos

| Tipo | Lista en local | Descargable de Wikipedia | Sin enlace |
| --- | ---: | ---: | ---: |
| Figura | 160 | 1 | 1 |
| Movimiento | 91 | 22 | 3 |
| Organización | 161 | 9 | 1 |
| Pensamiento | 59 | 135 | 13 |
| Régimen | 61 | 5 | 1 |
| **Total** | **532** | **172** | **19** |

El generador salta las fichas sin documentos: sin ellos solo podría inventar. Faltan sobre todo en
las corrientes de pensamiento, que son las que peor están. `--fetch-evidence` descarga los artículos
descargables. Hazlo después del piloto, porque al haber más fichas disponibles cambia la muestra.
Las 19 sin enlace necesitan que alguien les asigne una fuente.

## Qué garantiza el generador

- **Puede no responder.** Cada eje va a `positions`, `no_evidence` o `not_applicable`. Las
  instrucciones dicen que el silencio no es evidencia y que un 0 es una postura intermedia
  documentada, no un hueco.
- **Citas literales.** Cada posición lleva uno o dos fragmentos que deben aparecer tal cual en los
  documentos enviados. Si no aparecen, la posición pasa a `no_evidence`. La comprobación asegura que
  la cita existe, no que justifique el valor: eso exige revisión humana.
- **Personas vivas.** Solo se aceptan posturas explícitas. Una figura se considera viva salvo que la
  ficha o el artículo indiquen la fecha de fallecimiento.
- **Defensa y crítica van juntas.** Si falta una, se conservan los dos textos anteriores.
- **Perfiles revisados a mano.** Los `direct-evidence` y `documentary-` no se tocan por defecto.
- **Reanudable.** Cada petición tiene un identificador estable y no se envía dos veces. Los fallos
  temporales se repiten hasta tres veces; los rechazos del modelo (`refusal`) no se repiten.

## Uso

Los datos se guardan en `~/.local/share/ideological-atlas/claude`, fuera del repositorio. Hacen falta
Python 3.14 y el SDK `anthropic`, declarado en la cabecera del script y no en `pyproject.toml`, para
que no llegue a la Lambda. `uv run --script` lo instala solo.

```bash
S=backend/scripts/claude_enrich_catalogue.py

uv run --script $S --pilot 10 --phase all                                 # estimación, sin red
uv run --script $S --pilot 10 --phase all --submit --max-usd 5 --fill     # envío
uv run --script $S --collect                                              # recogida, repetible
uv run --script $S --report                                               # antes y después
uv run --script $S --status                                               # progreso y gasto
uv run --script $S --apply --unsupported estimate                         # copia de los fixtures
```

`--apply` escribe una copia en la carpeta de la ejecución. Para sustituir los fixtures hace falta
`--in-place --confirm <ejecución>`; guarda antes los originales. Cada cambio queda en
`changes-*.jsonl` con el valor anterior, el nuevo y las citas. Un perfil solo se aplica cuando han
llegado todos sus ejes.

Si un envío se corta, el siguiente se niega a continuar. Busca el lote en la consola y usa
`--adopt-batch ID`, o `--discard-intent` si no existe.

## Verificación antes de aplicar

La primera lectura puede apoyar un valor en un episodio aislado. La fase `review` hace una segunda
lectura de las posiciones numéricas que cumplen al menos una de estas condiciones:

- cambian de lado respecto al valor actual, con ambos a más de 10 puntos del centro;
- pertenecen a una persona viva;
- son una deducción (`inferred`).

El revisor recibe los mismos documentos, los dos extremos del eje, el valor propuesto, su
justificación y sus citas. No sabe que existe un valor anterior ni por qué se eligió esa fila. Primero
indica qué extremo apoyan los hechos y después da un veredicto:

| Veredicto | Significado | Al aplicar |
| --- | --- | --- |
| `keep` | Los hechos sostienen el lado y la intensidad | Se usa el valor propuesto |
| `adjust` | El lado es correcto, pero no la intensidad | Se usan el valor y los márgenes revisados |
| `reject` | La cita no sostiene el eje, es un episodio aislado, hay contradicción o el polo está invertido | El eje queda sin evidencia |

Si el revisor se contradice, por ejemplo al mantener un valor cuyo lado no apoya, cuenta como
`reject`. Un veredicto solo vale para la propuesta exacta que juzgó. `--apply` se niega si falta alguna
verificación, salvo con `--allow-unreviewed`.

```bash
uv run --script $S --phase review --effort medium                          # estimación
uv run --script $S --phase review --effort medium --submit --max-usd 35 --cycle-budget 75
uv run --script $S --collect
uv run --script $S --report                                                # veredictos y rechazos
```

La primera generación dejó 4.301 posiciones que verificar en 444 perfiles.

## Control del gasto

Antes de enviar se reserva el **peor coste posible** de cada petición: sin aciertos de caché y con
todos los tokens de salida agotados. La reserva cuenta contra `--max-usd` y contra el límite por
ciclo (`--cycle-budget`), común a todas las ejecuciones. Al recoger el lote se sustituye por el coste real,
calculado con el `usage` de cada respuesta. Por eso conviene enviar por tandas: `--fill` envía las
fichas completas que caben y el resto sale cuando se libera la reserva.

Sin `--renewal-day` cuentan los últimos 32 días. Con el día de renovación del plan, el límite se
ajusta al ciclo real.

## Resultado del piloto

El piloto se envió el 22 de diciembre de 2026 en dos lotes: 10 descripciones y 20 respuestas de
posiciones. Las 30 superaron la validación a la primera.

- De 2.790 ejes, el modelo situó 190 (7 %), dejó 2.345 sin evidencia y marcó 255 como no aplicables.
  Los perfiles van de 0 ejes situados (Budismo político) a 50. Con solo Wikipedia no se completa el
  cuestionario: para situar más ejes hacen falta más fuentes, como programas, leyes o discursos.
- En 8 fichas rehízo los cuatro textos. En «Budismo político» y «Cooperativismo», las dos con un solo
  artículo, conservó la defensa y la crítica anteriores por falta de material.
- 100 de las 190 posiciones son deducciones (`inferred`).
- Todas las citas eran literales, pero algunas deducciones son flojas. Por ejemplo, situó al Partido
  Comunista de Gran Bretaña en propiedad colectiva solo por su identidad comunista. Conviene revisar
  una muestra de las filas marcadas `inferred` antes de aplicar.

## Efecto en la web de vaciar posiciones

> Desde el 24 de diciembre de 2026 el cuarto nivel exige solo el 30 % de cobertura y las 159 fichas con
> menos base ya no conservan estimaciones: lo que no tiene fuente queda como `no_evidence`. Lo que
> sigue describe la situación anterior.

`compare_profile` solo muestra un perfil si comparte al menos tres ejes con el visitante y cubre el
70 % de los que ha respondido. Si solo quedaran los valores documentados hoy y el visitante
respondiera todo, serían elegibles 61 perfiles en el nivel binario, 58 en el tridimensional, 59 en el
estructural y 59 en el complejo, de 725. Bajar la cobertura al 50 o al 30 % apenas cambia el resultado
(60 en los dos niveles largos), porque los demás perfiles casi no tienen valores documentados.

En el piloto solo tuvo evidencia el 7 % de los ejes, así que casi ningún perfil llegaría al 70 %. Hay dos
opciones al aplicar:

- `--unsupported estimate` conserva el valor anterior con la etiqueta «Estimación editorial sin
  evidencia documental suficiente». Discovery sigue funcionando y la ficha deja de presentar como
  razonado lo que no lo está. **Es la opción recomendada mientras no cambie discovery.**
- `--unsupported no_evidence` vacía esos ejes. Es lo más honesto, pero exige cambiar antes la regla:
  por ejemplo, un mínimo absoluto de ejes comunes y mostrar la cobertura junto al resultado.

En los dos casos se reescribe también el fixture 14, porque la web prefiere sus textos y una
justificación antigua no debe sobrevivir a su valor. En los 10
perfiles del piloto, los datos de los dos fixtures bajan de 4,8 a 1,3 MB con `estimate` y a 1,2 MB con
`no_evidence`, porque desaparecen las justificaciones largas.

## Motor de suscripción

`claude_enrich_subscription.py` hace lo mismo con `claude -p` y la sesión del plan. Es secundario:

- Consume el mismo límite de uso que tu trabajo diario con Claude Code. Cada petición de descripciones
  ronda los 15.000 tokens y cada una de posiciones, los 55.000. No se ha medido cuántas caben en una
  ventana de uso ni cuánto tardaría el catálogo.
- Procesa 4 peticiones por ejecución (`--max-items`) y se detiene al detectar un límite de uso, un
  problema de sesión o tres fallos seguidos. Lo hecho queda guardado.
- Comprueba que la sesión es de claude.ai y retira del entorno las claves de API, para que no se
  facture por otra vía.
- Las [condiciones de Claude Code](https://code.claude.com/docs/en/legal-and-compliance.md) describen
  la sesión del plan para el uso ordinario de Claude Code y recomiendan una clave de API para
  productos. Para procesar el catálogo, usa Batch.

```bash
python backend/scripts/claude_enrich_subscription.py --pilot 2              # solo cuenta
python backend/scripts/claude_enrich_subscription.py --pilot 2 --submit
uv run --script $S --run suscripcion --report
```
