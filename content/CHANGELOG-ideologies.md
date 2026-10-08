# Catálogo de ideologías: estado y anexo de cambios

Actualizado el 2026-09-14. Resume las tres fases de trabajo sobre el contenido.

## Connected-atlas migration

- Replaced the generic editorial plates for the active organisations and regimes with reviewed
  monochrome adaptations of each identity's primary real mark or period emblem. These assets
  use `adapted-symbol`, keep their categorical background and are registered in
  `content/editorial/symbol-decisions.json`; official files are referenced but not redistributed.
- Added 323 unique full-bleed pictograms for thoughts and movements, completed all reviewed
  portrait silhouettes and assigned each figure an editorial party or ideological colour. Silhouette
  backgrounds are transparent while black contours and white interior details remain intact.
  Historical regimes that shared a symbol now carry a visible period cartouche.
- Added `entity_type`, stage/period metadata, editorial profile status, image provenance and
  verified `wikipedia_urls` to all 276 entries while retaining their UUIDs.
- Added `content/fixtures/media-manifest.json` with explicit media roles; figures are marked for
  recognisable silhouette review instead of receiving an anonymous generated symbol silently.
- Replaced the user-supplied Adolf Hitler silhouette (head-only profile, neckline insignia) with a
  reviewed bust rebuilt from the supplied 1938 profile print: the figure is separated from the black
  paper by threshold, the contour is smoothed, the head is centred at the width of the other
  silhouettes, the shoulders are widened to the card framing and the shirt collar keeps the white cut
  of the rest of the atlas. Exported as a transparent silhouette for the coloured card treatment; the
  stored reference has the tie emblem retouched out, so the repository keeps no insignia.
  Reproducible with `backend/scripts/build_derived_silhouette.py`.
- Added `12_entity_relations.json`, preserving the 216 legacy lineages as explicit `member_of`
  relations without copying their profiles.
- Added the archive hash manifest at `content/archive/2026-09-14-fixtures-manifest.json`.
- Existing generated positions remain provisional until their entity, stage and evidence are
  reviewed; the migration does not claim that generated values are historical facts.

## Resumen

- Ideologías en el catálogo: **276** (antes 126, +150 nuevas).
- Definiciones de eje: **77280** (antes 16942).
- Valores informados: 75414; indiferentes: 1866.
- Múltiplos de 5: 53.8%; media de |valor| 69.1; en ±100 5.0%.
- Tipos: {'doctrina': 20, 'corriente': 142, 'escuela': 32, 'movimiento': 36, 'partido': 4, 'figura': 33, 'régimen': 9}.
- Épocas: {'clásica': 39, 'moderna': 91, 'contemporánea': 139, 'transhistórica': 7}.
- Alcances: {'universal': 184, 'nacional': 70, 'sectorial': 15, 'regional': 7}.

## Fases

1. **Revisión y corrección del contenido original**: contradicciones entre ejes gemelos, condicionadores rotos, huecos de cobertura e indiferencia excesiva.
2. **Taxonomía**: campos `tipo`, `alcance`, `epoca`, `estado` y `parent_uuid` en las 126 ideologías, con filtros en la API y en la enciclopedia y edición en el panel.
3. **Catálogo ampliado**: 150 ideologías nuevas con textos en ES/EN y perfil completo de 280 ejes, heredando del perfil afín y con valores firma propios.
4. **Banderas**: las 200 ideologías que no tenían imagen reciben una bandera generada con `backend/scripts/generate_flags.py`; las 276 quedan con bandera enlazada por uuid.
5. **Descripciones**: revisión editorial de los seis campos textuales de las 276 ideologías (neutral, a favor y en contra, en español e inglés). Las 66 fichas que ya tenían dos párrafos desarrollados se conservaron; los 1.260 campos restantes se ampliaron con contexto doctrinal y argumentos específicos de cada perspectiva.
6. **Auditoría semántica de valores**: comprobación estructural de las 77.280 definiciones y revisión semántica de los perfiles troncales y de los casos con señales explícitas de orientación. Se corrigieron 245 valores que cruzaban polos incompatibles o conservaban extremos heredados, incluyendo Riverismo-Ciudadanos, Oteguismo, Centrismo, Sionismo laborista, Kemalismo, Tradicionalismo católico, Antifascismo, Populismo y las fichas sionistas relacionadas. Se añadieron regresiones para evitar que estos casos reaparezcan.

## Criterio de las descripciones

Cada uno de los 1.656 campos textuales del catálogo debe tener al menos dos párrafos y 300 caracteres. La versión neutral explica definición, origen, instituciones y variantes; las versiones a favor y en contra desarrollan, respectivamente, los argumentos propios y las objeciones principales. Los campos genéricos `description_neutral`, `description_supporter` y `description_detractor` mantienen una copia exacta de sus equivalentes en español.

## Ideologías añadidas

| Ideología | Tipo | Alcance | Época | Estado | Padre |
| --- | --- | --- | --- | --- | --- |
| Socialismo utópico | doctrina | universal | clásica | histórica | Socialismo |
| Owenismo | escuela | universal | clásica | histórica | Socialismo utópico |
| Fourierismo | escuela | universal | clásica | histórica | Socialismo utópico |
| Saint-Simonismo | escuela | universal | clásica | histórica | Socialismo utópico |
| Proudhonismo | escuela | universal | clásica | histórica | Mutualismo |
| Bakuninismo | escuela | universal | clásica | histórica | Anarquismo |
| Kropotkinismo | escuela | universal | clásica | histórica | Anarquismo |
| Comunismo de consejos | corriente | universal | moderna | histórica | Marxismo |
| Situacionismo | escuela | universal | moderna | histórica | Marxismo |
| Hoxhaísmo | corriente | universal | moderna | vigente | Marxismo |
| Eurocomunismo | corriente | universal | moderna | histórica | Marxismo |
| Guevarismo | corriente | universal | moderna | vigente | Marxismo |
| Castrismo | corriente | nacional | moderna | vigente | Marxismo |
| Sandinismo | corriente | nacional | moderna | vigente | Marxismo |
| Zapatismo | corriente | nacional | contemporánea | vigente | Indigenismo |
| Anarcofeminismo | corriente | universal | contemporánea | vigente | Feminismo |
| Insurreccionalismo | corriente | universal | moderna | vigente | Anarquismo |
| Plataformismo | corriente | universal | moderna | histórica | Anarquismo |
| Especifismo | corriente | universal | contemporánea | vigente | Anarquismo |
| Autonomismo | corriente | universal | contemporánea | vigente | Marxismo |
| Postanarquismo | corriente | universal | contemporánea | vigente | Anarquismo |
| Ordoliberalismo | escuela | universal | moderna | vigente | Liberalismo |
| Liberalismo igualitario | corriente | universal | contemporánea | vigente | Liberalismo social |
| Libertarismo de izquierda | corriente | universal | contemporánea | vigente | Libertarismo |
| Paleolibertarismo | corriente | universal | contemporánea | vigente | Libertarismo |
| Conservadurismo liberal | corriente | universal | moderna | vigente | Conservadurismo |
| Fusionismo | corriente | nacional | contemporánea | histórica | Neoconservadurismo |
| Democracia iliberal | corriente | universal | contemporánea | vigente | Autoritarismo |
| Tecnoautoritarismo | corriente | universal | contemporánea | vigente | Tecnocracia |
| Neorreaccionarismo | corriente | universal | contemporánea | vigente | Paleoconservadurismo |
| Nacionalsocialismo | régimen | nacional | moderna | histórica | — |
| Nacionalsindicalismo | corriente | nacional | moderna | histórica | Falangismo (ES) |
| Strasserismo | corriente | nacional | moderna | histórica | Fascismo |
| Salazarismo | régimen | nacional | moderna | histórica | — |
| Kemalismo | corriente | nacional | moderna | vigente | Nacionalismo |
| Bonapartismo | corriente | universal | moderna | histórica | Autoritarismo |
| Caudillismo | corriente | universal | moderna | vigente | Autoritarismo |
| Pinochetismo | régimen | nacional | moderna | histórica | — |
| Fujimorismo | régimen | nacional | contemporánea | vigente | — |
| Putinismo | régimen | nacional | contemporánea | vigente | — |
| Erdoğanismo | régimen | nacional | contemporánea | vigente | — |
| Nacionalbolchevismo | corriente | universal | contemporánea | vigente | Nacionalpopulismo |
| Eurasianismo | escuela | universal | contemporánea | vigente | Nacionalismo |
| Integralismo brasileño | movimiento | nacional | moderna | histórica | Fascismo |
| Ustachismo | movimiento | nacional | moderna | histórica | Fascismo |
| Rexismo | movimiento | nacional | moderna | histórica | Fascismo |
| Tradicionalismo católico | corriente | universal | moderna | vigente | Democracia cristiana |
| Sede-vacantismo | corriente | universal | contemporánea | vigente | Tradicionalismo católico |
| Teología de la liberación | corriente | universal | contemporánea | vigente | Democracia cristiana |
| Solidarismo | escuela | universal | moderna | vigente | Democracia cristiana |
| Jomeinismo | corriente | nacional | contemporánea | vigente | Islamismo Político |
| Salafismo | corriente | universal | moderna | vigente | Islamismo Político |
| Wahabismo | corriente | nacional | moderna | vigente | Salafismo |
| Hermanos Musulmanes | movimiento | universal | moderna | vigente | Islamismo Político |
| Islamismo moderado | corriente | universal | contemporánea | vigente | Islamismo Político |
| Sionismo religioso | corriente | nacional | contemporánea | vigente | Sionismo |
| Sionismo laborista | corriente | nacional | moderna | histórica | Sionismo |
| Hindutva | movimiento | nacional | contemporánea | vigente | Nacionalismo |
| Budismo político | corriente | nacional | contemporánea | vigente | Nacionalismo |
| Confucionismo político | corriente | nacional | clásica | vigente | Conservadurismo |
| Nacionalismo ortodoxo ruso | corriente | nacional | contemporánea | vigente | Nacionalismo |
| Evangelismo político | movimiento | universal | contemporánea | vigente | Conservadurismo |
| Paneslavismo | corriente | universal | clásica | histórica | Nacionalismo |
| Pangermanismo | corriente | universal | clásica | histórica | Nacionalismo |
| Panarabismo | corriente | universal | moderna | vigente | Nacionalismo |
| Panasianismo | corriente | universal | moderna | histórica | Nacionalismo |
| Panhispanismo | corriente | universal | moderna | vigente | Nacionalismo |
| Iberoamericanismo | corriente | universal | moderna | vigente | Panhispanismo |
| Panturquismo | corriente | universal | moderna | vigente | Nacionalismo |
| Nacionalismo blanco | corriente | universal | contemporánea | vigente | Nacionalismo |
| Afrocentrismo | corriente | universal | contemporánea | vigente | Postcolonialismo |
| Nacionalismo negro | movimiento | universal | moderna | vigente | Afrocentrismo |
| Antisionismo | corriente | universal | contemporánea | vigente | Nacionalismo |
| Regionalismo | corriente | regional | moderna | vigente | Federalismo |
| Localismo | corriente | regional | contemporánea | vigente | Regionalismo |
| Secesionismo | corriente | regional | clásica | vigente | Federalismo |
| Nacionalcomunismo | corriente | nacional | moderna | vigente | Comunismo |
| Ecología profunda | corriente | universal | contemporánea | vigente | Ecologismo |
| Ecología social | escuela | universal | contemporánea | vigente | Ecologismo |
| Bioregionalismo | corriente | regional | contemporánea | vigente | Ecología social |
| Decrecimiento | movimiento | universal | contemporánea | vigente | Ecologismo |
| Ecomodernismo | corriente | universal | contemporánea | vigente | Ecologismo |
| Ecologismo de mercado | corriente | universal | contemporánea | vigente | Ecologismo |
| Abolicionismo animal | movimiento | sectorial | contemporánea | vigente | Animalismo |
| Bienestarismo animal | movimiento | sectorial | contemporánea | vigente | Animalismo |
| Longtermismo | corriente | universal | contemporánea | vigente | Transhumanismo |
| Altruismo eficaz | movimiento | universal | contemporánea | vigente | Longtermismo |
| Extropianismo | corriente | universal | contemporánea | vigente | Transhumanismo |
| Feminismo liberal | corriente | universal | moderna | vigente | Feminismo |
| Feminismo radical | corriente | universal | moderna | vigente | Feminismo |
| Feminismo marxista | corriente | universal | moderna | vigente | Feminismo |
| Feminismo de la diferencia | corriente | universal | contemporánea | vigente | Feminismo |
| Feminismo interseccional | corriente | universal | contemporánea | vigente | Feminismo |
| Transfeminismo | corriente | universal | contemporánea | vigente | Feminismo |
| Feminismo postcolonial | corriente | universal | contemporánea | vigente | Feminismo |
| Masculinismo | movimiento | universal | contemporánea | vigente | Antifeminismo |
| Antifeminismo | corriente | universal | contemporánea | vigente | Conservadurismo |
| Feminismo crítico de género | corriente | universal | contemporánea | vigente | Feminismo |
| Abolicionismo | movimiento | universal | clásica | histórica | — |
| Sufragismo | movimiento | universal | moderna | histórica | Feminismo |
| Prohibicionismo | movimiento | sectorial | moderna | histórica | — |
| Antivacunismo | movimiento | sectorial | contemporánea | vigente | — |
| Derechos de las personas con discapacidad | movimiento | sectorial | contemporánea | vigente | — |
| Liberacionismo LGBTI | movimiento | sectorial | contemporánea | vigente | Feminismo |
| Okupación | movimiento | sectorial | contemporánea | vigente | Anarquismo |
| Movimiento por la vivienda | movimiento | sectorial | contemporánea | vigente | — |
| Cultura libre | movimiento | sectorial | contemporánea | vigente | Ciberlibertarismo |
| Democracia líquida | corriente | universal | contemporánea | vigente | Parlamentarismo |
| Democracia deliberativa | corriente | universal | contemporánea | vigente | Parlamentarismo |
| Democracia radical | corriente | universal | contemporánea | vigente | Democracia deliberativa |
| Mercantilismo | escuela | universal | clásica | histórica | — |
| Fisiocracia | escuela | universal | clásica | histórica | Liberalismo clásico |
| Proteccionismo | corriente | universal | clásica | vigente | — |
| Librecambismo | corriente | universal | clásica | vigente | Liberalismo clásico |
| Monetarismo | escuela | universal | moderna | vigente | Neoliberalismo |
| Economía de la oferta | corriente | universal | contemporánea | vigente | Neoliberalismo |
| Economía social de mercado | escuela | universal | moderna | vigente | Democracia cristiana |
| Economía planificada | corriente | universal | moderna | vigente | Socialismo |
| Economía mixta | corriente | universal | moderna | vigente | Socialdemocracia |
| Economía participativa | escuela | universal | contemporánea | vigente | Socialismo de Mercado |
| Economía del bien común | corriente | universal | contemporánea | vigente | Cooperativismo |
| Georgismo | escuela | universal | clásica | vigente | Mutualismo |
| Patrón oro | corriente | universal | clásica | histórica | Liberalismo clásico |
| Escuela austriaca | escuela | universal | moderna | vigente | Libertarismo |
| Elección pública | escuela | universal | moderna | vigente | Neoliberalismo |
| Neoinstitucionalismo | escuela | universal | contemporánea | vigente | Liberalismo social |
| Escuela de Frankfurt | escuela | universal | moderna | vigente | Marxismo |
| Neomarxismo | corriente | universal | contemporánea | vigente | Marxismo |
| Marxismo analítico | corriente | universal | contemporánea | vigente | Marxismo |
| Postestructuralismo político | corriente | universal | contemporánea | vigente | Neomarxismo |
| Postmodernismo político | corriente | universal | contemporánea | vigente | Postestructuralismo político |
| Neopragmatismo | corriente | universal | contemporánea | vigente | Liberalismo social |
| Republicanismo cívico | corriente | universal | clásica | vigente | Republicanismo |
| Realismo político | escuela | universal | clásica | vigente | — |
| Conservadurismo epistémico | corriente | universal | contemporánea | vigente | Conservadurismo |
| Ecología política | corriente | universal | contemporánea | vigente | Ecologismo |
| Socialismo democrático | corriente | universal | moderna | vigente | Socialismo |
| Comunismo de lujo | corriente | universal | contemporánea | vigente | Comunismo |
| Nueva Izquierda | corriente | universal | contemporánea | vigente | Socialismo |
| Democracia popular | corriente | universal | moderna | histórica | Comunismo |
| Partido-movimiento | corriente | universal | contemporánea | vigente | Populismo |
| Cartelización de partidos | corriente | universal | contemporánea | vigente | Parlamentarismo |
| Comunismo de consejos (histórico) | escuela | universal | moderna | histórica | Marxismo |
| Morenismo | figura | nacional | contemporánea | vigente | Peronismo |
| Peronismo | movimiento | nacional | moderna | vigente | — |
| Kirchnerismo | figura | nacional | contemporánea | vigente | Peronismo |
| Chavismo | régimen | nacional | contemporánea | vigente | — |
| Anarcocomunismo | escuela | universal | clásica | histórica | Anarquismo |
| Democracia económica | corriente | universal | contemporánea | vigente | Socialismo de Mercado |
| Abolicionismo penal | movimiento | sectorial | contemporánea | vigente | Anarquismo |

## Valores corregidos en las 126 ideologías originales

El detalle valor a valor está en el historial de cambios del fixture; esta fase corrigió 28 contradicciones de signo entre familias de ejes, 33 respuestas de condicionador inutilizables, 3.645 huecos de definición y bajó la indiferencia máxima del 78% al 25%.
