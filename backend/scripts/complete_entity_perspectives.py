"""Complete the three bilingual editorial perspectives for active entities."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = ROOT / "content/fixtures/13_connected_catalogue.json"
LONG_DASH = chr(0x2014)

# The catalogue deliberately keeps the three voices separate. These short
# editorial angles make the generated paragraphs specific to each identity;
# they are not presented as neutral claims about the entity.
ANGLES_ES: dict[str, tuple[str, str, str]] = {
    "Ada Colau": (
        "el municipalismo de izquierdas, la vivienda y la ampliación de los servicios públicos desde la ciudad",
        "una política cercana que pone las necesidades cotidianas, el alquiler y los derechos sociales por delante de los intereses inmobiliarios",
        "un activismo institucional que promete transformar la ciudad pero puede quedarse en gestos, confrontación y gestión irregular",
    ),
    "Adolf Hitler": (
        "el nacionalsocialismo alemán, la dictadura racial, el liderazgo plebiscitario y la movilización total de la sociedad",
        "la promesa de recuperar la unidad, la fuerza nacional y el empleo después de la crisis y la humillación de Weimar",
        "una ideología totalitaria que convirtió el racismo, el antisemitismo y la obediencia al líder en política de Estado, con guerra y exterminio como resultado",
    ),
    "Adolfo Suárez": (
        "la transición desde el franquismo hacia una monarquía parlamentaria basada en reformas, negociación y legalización del pluralismo",
        "la capacidad de abrir el sistema desde dentro, pactar con adversarios y hacer posible una democracia que parecía incompatible con las estructuras heredadas",
        "un reformismo condicionado por la Corona, las élites del régimen y una política de consenso que dejó límites y silencios sobre la ruptura con el pasado",
    ),
    "Albert Rivera": (
        "el liberalismo centrista, la regeneración institucional y una idea cívica de España contraria al nacionalismo secesionista",
        "la ruptura con el bipartidismo, la defensa de la ciudadanía común y una oposición firme a los privilegios territoriales y a la vieja política",
        "un proyecto muy dependiente del tacticismo electoral, de la polarización territorial y de una identidad política que no siempre mantuvo una línea estable",
    ),
    "Alberto Fujimori": (
        "el liderazgo tecnocrático, la lucha contra la insurgencia y las reformas de mercado aplicadas desde una presidencia fuertemente personalista",
        "la decisión de recuperar el control del Estado, derrotar a la violencia política y estabilizar una economía que sus defensores consideraban al borde del colapso",
        "la concentración de poder, la corrupción de las instituciones y la utilización de la seguridad y del éxito económico para justificar abusos autoritarios",
    ),
    "Alberto Núñez Feijóo": (
        "el conservadurismo pragmático, la gestión administrativa y una defensa de la unidad de España compatible con cierta descentralización",
        "la experiencia de gobierno, la moderación de las formas y la promesa de devolver previsibilidad a unas instituciones agotadas por la polarización",
        "una política de perfil bajo que puede confundirse con ambigüedad, dependencia de las inercias del partido y falta de respuestas claras ante conflictos culturales",
    ),
    "Alejandro Lerroux": (
        "el republicanismo radical, el anticlericalismo y una retórica popular dirigida contra las élites y las instituciones de la Restauración",
        "un tribuno capaz de llevar la voz de las clases populares a la política y de desafiar a una monarquía presentada como cerrada y oligárquica",
        "el populismo personalista, la demagogia y una práctica de poder que terminó mezclando radicalismo verbal, pactos oportunistas y desgaste institucional",
    ),
    "Alfonso Guerra": (
        "el socialismo de partido, la modernización del Estado y una concepción disciplinada de la mayoría parlamentaria",
        "la defensa de un proyecto socialista con ambición transformadora, capaz de consolidar derechos y servicios públicos frente a los poderes económicos",
        "la política entendida como combate permanente, el control interno del partido y una retórica que podía convertir al adversario en enemigo moral",
    ),
    "Alfredo Pérez Rubalcaba": (
        "la socialdemocracia de gobierno, la negociación institucional y una política de Estado marcada por la seguridad y la lucha contra el terrorismo",
        "la combinación de conocimiento técnico, capacidad de acuerdo y responsabilidad en momentos en los que la improvisación podía tener costes graves",
        "el secretismo, la comunicación opaca y una cultura de aparato que podía poner la razón de Estado por encima de la transparencia y del control ciudadano",
    ),
    "Antonio García-Trevijano": (
        "la crítica radical a la partitocracia y la defensa de una democracia representativa con separación real de poderes",
        "la denuncia de un sistema político cerrado y la exigencia de devolver al ciudadano instrumentos efectivos para controlar a sus representantes",
        "una lectura rígida y conspirativa de la política, con soluciones constitucionales presentadas como universales y poca tolerancia hacia el pluralismo práctico",
    ),
    "António de Oliveira Salazar": (
        "el corporativismo católico, la austeridad fiscal y el orden autoritario del Estado Novo portugués",
        "la restauración de la estabilidad, la disciplina administrativa y la defensa de una comunidad nacional protegida frente al caos partidista y revolucionario",
        "un régimen inmovilista que utilizó la censura, la policía política y la ausencia de competencia democrática para conservar privilegios y silenciar disidencias",
    ),
    "Arnaldo Otegi": (
        "el independentismo vasco de izquierdas, la negociación política y la evolución desde la confrontación hacia una estrategia institucional",
        "la defensa del derecho a decidir, de la memoria de los sectores excluidos y de una paz que incluya reconocimiento nacional y transformación social",
        "la dificultad de separar el liderazgo político de la herencia de ETA, junto con una visión nacional que puede subordinar el pluralismo interno a la causa soberanista",
    ),
    "Augusto Pinochet": (
        "la dictadura militar chilena, el anticomunismo y la implantación autoritaria de un programa económico liberal",
        "el restablecimiento del orden, la derrota de la amenaza revolucionaria y la creación de las bases de una economía más abierta y competitiva",
        "la represión sistemática, la desaparición de opositores y la imposición de reformas sin libertad política ni rendición de cuentas democrática",
    ),
    "Carles Puigdemont": (
        "el independentismo catalán, la legitimidad del referéndum y la internacionalización de un conflicto territorial",
        "la decisión de defender el mandato soberanista frente a un Estado que sus partidarios consideran incapaz de ofrecer una salida democrática",
        "la unilateralidad, la desobediencia institucional y una estrategia que trató como vinculante una mayoría insuficiente para resolver una ruptura constitucional",
    ),
    "Cristina Fernández de Kirchner": (
        "el peronismo de intervención estatal, la redistribución y una política de memoria, soberanía económica y confrontación con los poderes concentrados",
        "la recuperación de derechos sociales, la defensa de la industria nacional y una voz firme para quienes se sienten excluidos por el liberalismo económico",
        "el personalismo, el uso partidista del Estado y una polarización que puede convertir toda crítica en ataque oligárquico y toda lealtad en prueba política",
    ),
    "Esperanza Aguirre": (
        "el liberalismo conservador madrileño, la bajada de impuestos y la defensa de la elección individual en educación y servicios",
        "la convicción de que menos burocracia, más competencia y una administración exigente liberan energía social y reducen el poder de las élites sindicales",
        "la conversión de los servicios públicos en mercados, la tolerancia con redes clientelares y una idea de libertad que puede ignorar desigualdades de partida",
    ),
    "Felipe González": (
        "la socialdemocracia modernizadora, la integración europea y la transformación de España mediante un Estado de bienestar compatible con el mercado",
        "la capacidad de sacar al país del aislamiento, ampliar derechos y construir instituciones modernas sin romper la economía ni la convivencia",
        "el abandono de promesas igualitarias, la corrupción y el recurso a la guerra sucia como síntomas de una izquierda de gobierno demasiado cómoda con el poder",
    ),
    "Francisco Franco": (
        "el nacionalcatolicismo, la dictadura militar y la centralización de España bajo un poder personal sin competencia democrática",
        "la defensa del orden, la unidad nacional y la derrota de la revolución mediante un Estado fuerte dedicado a preservar la tradición y la estabilidad",
        "la represión política, la censura, la exclusión de los vencidos y la negación de libertades básicas en nombre de una paz impuesta por la fuerza",
    ),
    "Hugo Chávez": (
        "la Revolución Bolivariana, la redistribución de la renta petrolera y una democracia participativa enfrentada a las élites tradicionales",
        "la recuperación de la soberanía sobre los recursos, la inclusión de los barrios populares y el orgullo nacional frente a la tutela de Estados Unidos",
        "la concentración del poder presidencial, la dependencia del petróleo y una polarización que debilitó controles, economía productiva y convivencia democrática",
    ),
    "Isabel Díaz Ayuso": (
        "el liberalismo madrileño, la defensa de la actividad económica y una retórica de libertad individual frente a restricciones y tutelas estatales",
        "la reivindicación de una sociedad abierta, de los autónomos y de una administración que no decide cómo debe vivir cada ciudadano",
        "la reducción de problemas complejos a una batalla cultural, la presión sobre los servicios públicos y una política de confrontación permanente con el Gobierno central",
    ),
    "Jordi Pujol": (
        "el nacionalismo catalán autonomista, el pragmatismo democristiano y la construcción de una administración propia con identidad nacional",
        "la defensa de la lengua, el autogobierno y una forma de hacer política que convirtió a Cataluña en sujeto reconocido dentro de España",
        "el clientelismo, la confusión entre partido, administración y país y una red de poder cuya legitimidad quedó dañada por la corrupción familiar",
    ),
    "Joseph Stalin": (
        "la industrialización forzosa, el socialismo de Estado y la concentración absoluta del poder en el Partido Comunista soviético",
        "la transformación de una potencia atrasada en un Estado industrial capaz de resistir una invasión y derrotar al fascismo mediante sacrificio colectivo",
        "las purgas, las deportaciones, el terror burocrático y una economía sometida a objetivos políticos que convirtió a millones de personas en material prescindible",
    ),
    "José Luis Rodríguez Zapatero": (
        "la socialdemocracia progresista, la ampliación de derechos civiles y una política exterior orientada al multilateralismo y la paz",
        "la voluntad de modernizar la sociedad, reconocer a colectivos antes invisibles y hacer que la igualdad jurídica alcanzara la vida cotidiana",
        "la negación inicial de la crisis económica, el exceso de simbolismo y una política territorial que sus críticos juzgaron ingenua o divisiva",
    ),
    "José María Aznar": (
        "el conservadurismo liberal, la disciplina fiscal, la integración atlántica y una visión nacional firme del Estado español",
        "la recuperación de la confianza económica, la modernización productiva y una posición internacional que devolvió a España ambición y peso político",
        "el centralismo, la dureza frente a la pluralidad territorial y la participación en la guerra de Irak como ejemplos de una política demasiado confiada en su propia razón",
    ),
    "Juan José Ibarretxe": (
        "el nacionalismo vasco institucional, el derecho a decidir y una propuesta de relación confederal entre Euskadi y España",
        "la defensa de que una comunidad nacional pueda pactar libremente su estatus y resolver sus conflictos mediante vías democráticas y no por imposición",
        "un proyecto unilateral disfrazado de pacto, incapaz de integrar a quienes no comparten la identidad nacionalista y arriesgado para la estabilidad constitucional",
    ),
    "Julio Anguita": (
        "el comunismo democrático, el republicanismo y una ética pública enfrentada al bipartidismo, al neoliberalismo y a la política como carrera personal",
        "la coherencia de quien prefiere perder elecciones antes que renunciar a principios, defender servicios públicos y denunciar la subordinación de la política al dinero",
        "la rigidez doctrinal, la dificultad para pactar y una pureza política que podía dejar a la izquierda sin influencia cuando más necesitaba transformar las instituciones",
    ),
    "Manuel Azaña": (
        "el republicanismo laico, la reforma del Ejército, la educación pública y la construcción de un Estado civil frente a la monarquía y los privilegios",
        "la ambición de modernizar España, separar la religión del poder y convertir la ciudadanía ilustrada en fundamento de una democracia social",
        "el elitismo intelectual, la incapacidad para integrar a sus adversarios y una política reformista que subestimó la profundidad de los conflictos sociales y territoriales",
    ),
    "Margaret Thatcher": (
        "el liberalismo de mercado, la propiedad individual, la reforma sindical y la reducción del poder económico del Estado",
        "la defensa del individuo frente a la burocracia, la creación de una sociedad de propietarios y la convicción de que la competencia genera prosperidad y responsabilidad",
        "el coste social de la desindustrialización, el debilitamiento de comunidades obreras y una política económica que hizo recaer la transición sobre quienes tenían menos margen",
    ),
    "Mariano Rajoy": (
        "el conservadurismo gradualista, la estabilidad presupuestaria y la continuidad institucional en una España marcada por la crisis y el conflicto territorial",
        "la prudencia, la resistencia ante las turbulencias y una gestión que prioriza corregir poco a poco antes que prometer transformaciones espectaculares",
        "la pasividad, la austeridad y una respuesta tardía a la corrupción y al desafío catalán, como si administrar el problema bastara para resolverlo",
    ),
    "Miguel Ángel Revilla": (
        "el regionalismo cántabro, el pragmatismo de gobierno y una comunicación política apoyada en la proximidad y la identidad local",
        "la defensa de una tierra periférica que exige inversiones, reconocimiento y políticos capaces de hablar sin el lenguaje cerrado de Madrid",
        "la personalización extrema, el populismo televisivo y la dependencia de pactos que pueden convertir la reivindicación regional en espectáculo político",
    ),
    "Nelson Mandela": (
        "la lucha contra el apartheid, la igualdad jurídica y una estrategia de reconciliación nacional después de décadas de violencia y segregación",
        "la capacidad de convertir una victoria histórica en un proyecto común, evitando la venganza y ofreciendo dignidad política a una mayoría excluida",
        "el precio de una reconciliación que no transformó suficientemente la propiedad, la riqueza y las estructuras económicas que mantuvieron la desigualdad racial",
    ),
    "Néstor Kirchner": (
        "el kirchnerismo inicial, la recuperación del Estado y una política de derechos humanos combinada con intervención económica y soberanía nacional",
        "la reconstrucción de la autoridad pública después de la crisis, la recuperación del empleo y el rechazo a las recetas externas que habían empobrecido al país",
        "la concentración del poder, el uso partidista de la memoria y un modelo económico dependiente del gasto y de la confrontación con adversarios internos",
    ),
    "Oriol Junqueras": (
        "el republicanismo independentista catalán, la movilización cívica y una lectura social de la soberanía y del autogobierno",
        "la defensa de que votar y decidir sobre el propio futuro son actos democráticos irrenunciables, junto con una promesa de país más justo y participativo",
        "la subordinación del pluralismo social a la causa nacional y la aceptación de una ruptura institucional que no contaba con un consenso suficiente",
    ),
    "Pablo Iglesias Turrión": (
        "la izquierda populista, la impugnación de la austeridad y la recuperación de la política como conflicto entre mayoría social y élite económica",
        "la entrada de nuevas voces en las instituciones, la defensa de los servicios públicos y el valor de disputar el poder a partidos instalados",
        "el personalismo, la polarización y una estrategia que convirtió la denuncia de las élites en una lógica de bloques difícil de conciliar con el pluralismo",
    ),
    "Pedro Sánchez": (
        "la socialdemocracia de coalición, la ampliación de derechos y una política europea que combina protección social con pragmatismo parlamentario",
        "la capacidad de resistir a los aparatos, gobernar con una agenda progresista y ampliar derechos en un escenario de crisis y fragmentación",
        "el tacticismo, la dependencia de fuerzas territoriales y una política de pactos que sus críticos ven como cesión de principios a cambio de conservar el poder",
    ),
    "Recep Tayyip Erdoğan": (
        "el conservadurismo islámico, el nacionalismo turco y la concentración presidencial de un proyecto que promete desarrollo, soberanía y orden",
        "la voz de una mayoría religiosa y periférica antes excluida por el laicismo militar, junto con crecimiento, infraestructuras y orgullo nacional",
        "el debilitamiento de la prensa, la justicia y la oposición, además de una política exterior y económica personalista que castiga el pluralismo",
    ),
    "Santiago Abascal": (
        "el nacionalismo español, el centralismo, el control de fronteras y la batalla cultural contra el feminismo, el separatismo y la izquierda",
        "la única oposición que, según sus defensores, habla sin complejos de identidad, seguridad y familia frente a una clase política acomplejada",
        "un discurso excluyente que convierte inmigración, igualdad y pluralidad territorial en amenazas, con riesgos para los derechos civiles y la convivencia",
    ),
    "Santiago Carrillo": (
        "el comunismo español, el antifascismo y la evolución del PCE hacia el eurocomunismo y el compromiso constitucional",
        "la capacidad de abandonar la lógica de guerra civil, contribuir a la reconciliación y colocar a los trabajadores dentro de la democracia parlamentaria",
        "los compromisos con la Transición, la responsabilidad histórica de la represión y una trayectoria marcada por cambios tácticos difíciles de justificar",
    ),
    "Soraya Sáenz de Santamaría": (
        "el conservadurismo administrativo, la gestión técnica de crisis y la defensa de la continuidad institucional desde el Gobierno",
        "la preparación, la capacidad de trabajo y una política menos teatral, orientada a resolver expedientes y sostener el funcionamiento del Estado",
        "el centralismo burocrático, la distancia con la ciudadanía y una gestión que confía demasiado en el control administrativo para resolver conflictos políticos",
    ),
    "Susana Díaz": (
        "el socialismo andaluz, la defensa del Estado de bienestar y una cultura de partido construida alrededor de la gestión territorial",
        "la protección de la sanidad, la educación y los servicios sociales en una comunidad con desigualdades históricas y menor poder económico",
        "el aparato, el clientelismo y una política de redes internas que puede confundir la defensa de Andalucía con la conservación de una estructura partidista",
    ),
    "Vladimir Putin": (
        "el soberanismo ruso, la centralización del Estado, la seguridad y un capitalismo dirigido por el poder político",
        "la recuperación de la estabilidad, del orgullo nacional y de la capacidad de Rusia para actuar como potencia independiente frente a Occidente",
        "el autoritarismo, la represión de la oposición, la corrupción oligárquica y el uso de la fuerza exterior para sostener un poder sin alternancia real",
    ),
    "Xabier Arzalluz": (
        "el nacionalismo vasco del PNV, el autogobierno y una estrategia pragmática de negociación con el Estado",
        "la defensa perseverante de la identidad vasca y de unas instituciones propias capaces de proteger la lengua, la economía y la cohesión social",
        "la ambigüedad ante la violencia, el peso de las redes de partido y una identidad nacional que puede dejar en segundo plano a la mitad no nacionalista del país",
    ),
    "Yolanda Díaz": (
        "la izquierda laboral, el sindicalismo negociador y una agenda de derechos sociales, igualdad y transición ecológica dentro de la coalición",
        "la posibilidad de mejorar la vida material mediante salarios, protección laboral y acuerdos, sin resignarse ni a la austeridad ni a la política de trincheras",
        "la complejidad regulatoria, la fragmentación del espacio político y una imagen de moderación que puede ocultar decisiones poco sostenibles para empresas y empleo",
    ),
    "Íñigo Errejón": (
        "la izquierda transversal, el populismo democrático y la búsqueda de una mayoría popular más amplia que la identidad clásica de la izquierda",
        "la capacidad de hablar a sectores diversos, recuperar la emoción política y construir instituciones más cercanas sin abandonar la igualdad y los servicios públicos",
        "la ambigüedad ideológica, el tacticismo y una política de liderazgo que puede cambiar de lenguaje sin resolver las tensiones de fondo",
    ),
    "Chavismo": (
        "la Revolución Bolivariana, la soberanía petrolera, la movilización popular y la redistribución bajo un liderazgo presidencial fuerte",
        "la entrada de los sectores populares en el poder, la defensa de la independencia nacional y el uso de la renta para financiar derechos y reconocimiento social",
        "la dependencia del petróleo, la erosión de contrapesos y una polarización que convirtió la lealtad al proceso en criterio de ciudadanía política",
    ),
    "Kirchnerismo": (
        "el peronismo nacional-popular, la intervención del Estado, los derechos humanos y la redistribución frente a los mercados y las élites financieras",
        "la recuperación de la dignidad social, del empleo y de la soberanía económica después de las crisis provocadas por el ajuste y la dependencia externa",
        "el clientelismo, la concentración institucional y un modelo que puede confundir justicia social con gasto sin control y lealtad partidista",
    ),
    "Movimiento antiapartheid sudafricano": (
        "la resistencia colectiva contra la segregación racial, la igualdad política y la construcción de una ciudadanía común en Sudáfrica",
        "la lucha moral y organizada que desmontó un sistema legal de supremacía racial y devolvió voz y derechos a una mayoría excluida",
        "la negociación que dejó intactas grandes desigualdades económicas y una reconciliación que pudo proteger a responsables sin reparar plenamente a las víctimas",
    ),
    "Congreso Nacional Africano": (
        "el nacionalismo africano, la lucha contra el apartheid y la construcción de un Estado democrático orientado a la mayoría negra",
        "la organización histórica que convirtió la igualdad política en una realidad y sostuvo una promesa de dignidad, servicios y reparación nacional",
        "la burocratización, la corrupción y la distancia entre el legado de liberación y una gestión que no siempre redujo la desigualdad material",
    ),
    "Hermanos Musulmanes": (
        "el islamismo social, la organización comunitaria y la aspiración de que la moral islámica oriente la vida pública y la justicia social",
        "la solidaridad de una red que ofrece educación, ayuda y sentido de comunidad allí donde el Estado falla, frente a élites secularizadas y corruptas",
        "la dificultad para separar religión y poder, la ambigüedad ante el pluralismo y el riesgo de que una mayoría religiosa limite derechos de minorías y disidentes",
    ),
    "Partido Comunista de Gran Bretaña": (
        "el marxismo británico, la organización obrera y el antifascismo en un país donde el comunismo nunca dominó electoralmente",
        "la disciplina militante, la defensa del trabajo organizado y la voluntad de ofrecer una alternativa internacionalista a un capitalismo presentado como explotador",
        "la subordinación a líneas internacionales, la rigidez ideológica y la incapacidad para convertir influencia sindical e intelectual en una democracia comunista atractiva",
    ),
    "Partido Conservador (Reino Unido)": (
        "la tradición tory, el mercado, la soberanía parlamentaria y una idea gradualista de reforma, orden y responsabilidad nacional",
        "la experiencia para gobernar, proteger la propiedad y adaptar las instituciones sin entregarlas a experimentos revolucionarios ni a burocracias distantes",
        "la defensa de privilegios, el coste social de sus ajustes y una apelación al orden que puede encubrir desigualdad y exclusión de quienes parten peor",
    ),
    "Partido Laborista (Reino Unido)": (
        "la representación parlamentaria del trabajo, el socialismo democrático y la construcción de servicios públicos universales",
        "la entrada de la clase trabajadora en el poder y la posibilidad de corregir el mercado mediante derechos laborales, sanidad y educación públicas",
        "la dependencia de sindicatos y facciones, la burocratización y la tensión permanente entre reformar el capitalismo o superarlo",
    ),
    "Unión Británica de Fascistas": (
        "el fascismo británico, el nacionalismo imperial, el corporativismo y el rechazo de la democracia parlamentaria de los años treinta",
        "la promesa de disciplina, unidad y acción nacional frente a la crisis económica, el comunismo y la ineficacia de los partidos",
        "una organización autoritaria y violenta que convirtió el antisemitismo, la intimidación callejera y el culto al líder en sustitutos de la política democrática",
    ),
    "Comunismo británico": (
        "la adaptación británica del marxismo, la militancia sindical, el antifascismo y una tradición intelectual ligada a la historia social",
        "la idea de que la clase trabajadora puede organizar la producción y la cultura sin someterse a las élites económicas ni al imperialismo",
        "la dependencia de modelos soviéticos, el reduccionismo de clase y la incapacidad para responder convincentemente a libertades individuales y pluralismo político",
    ),
    "Erdoğanismo": (
        "el conservadurismo islámico nacional, el presidencialismo y una mezcla de desarrollo económico, soberanía y disciplina social",
        "la incorporación política de la Anatolia religiosa y popular, el crecimiento de infraestructuras y la recuperación de una voz turca independiente",
        "la concentración de poder, la presión sobre jueces y periodistas y una política exterior personalista que subordina las instituciones al líder",
    ),
    "Estalinismo": (
        "el socialismo de Estado, la planificación central, la industrialización acelerada y el monopolio político del partido",
        "la capacidad de movilizar recursos, derrotar amenazas militares y construir una potencia industrial donde antes había atraso y dependencia",
        "el terror como método de gobierno, la eliminación de toda autonomía social y una planificación que sacrificó vidas y verdad a objetivos productivos",
    ),
    "Fascismo británico Mosley": (
        "el intento de adaptar el fascismo al Reino Unido mediante nacionalismo imperial, corporativismo económico y liderazgo plebiscitario",
        "la promesa de superar el bloqueo parlamentario, unir a la nación y dirigir la economía con decisión frente a la crisis y al conflicto de clases",
        "el autoritarismo, el antisemitismo y la violencia política de una corriente que necesitaba enemigos internos para mantener su movilización",
    ),
    "Franquismo": (
        "el nacionalcatolicismo, el autoritarismo militar, la centralización y la continuidad del poder personal de Franco",
        "la defensa de la unidad, el orden y una identidad católica frente a la revolución, el separatismo y el pluralismo que sus partidarios consideraban disgregador",
        "la represión, la censura y la negación de derechos políticos, además de una memoria oficial construida sobre el silencio de los vencidos",
    ),
    "Fujimorismo": (
        "el liderazgo personalista, la tecnocracia, la lucha contra la insurgencia y las reformas de mercado aplicadas en el Perú de los noventa",
        "la imagen de eficacia con la que derrotó la violencia y estabilizó la economía frente a una clase política incapaz de responder a la crisis",
        "el autogolpe, la corrupción y la destrucción de controles democráticos, presentadas como el precio inaceptable de una eficacia sin límites",
    ),
    "Laborismo": (
        "la representación política del trabajo, la reforma social y la combinación británica de parlamentarismo, sindicalismo y socialdemocracia",
        "la posibilidad de que quienes viven de su trabajo tengan voz, derechos y servicios públicos sin depender de la benevolencia del mercado",
        "la rigidez sindical, la presión fiscal y la dificultad de sostener empresas competitivas cuando la organización laboral se convierte en poder de veto",
    ),
    "Lerrouxismo": (
        "el republicanismo radical, el anticlericalismo, el populismo urbano y el liderazgo personal de Alejandro Lerroux",
        "la ruptura con la política oligárquica y la defensa de una república popular capaz de desafiar privilegios de clase, Iglesia y monarquía",
        "la demagogia, el oportunismo y una movilización basada más en el enemigo de turno que en un programa institucional estable",
    ),
    "Nacionalsocialismo": (
        "el Estado racial, el nacionalismo total, el culto al líder y la movilización de la sociedad alemana contra enemigos definidos por raza y política",
        "la promesa de unidad, grandeza y recuperación nacional después de la derrota, la inflación y la crisis social",
        "una doctrina totalitaria que convirtió el antisemitismo, la guerra y el exterminio en consecuencias lógicas de su idea de comunidad nacional",
    ),
    "Pinochetismo": (
        "el anticomunismo militar, el orden autoritario y el liberalismo económico impuesto durante la dictadura chilena",
        "la defensa de la seguridad, de la propiedad y de una modernización económica que sus partidarios consideran imposible bajo la izquierda revolucionaria",
        "la justificación de la violencia de Estado y de la desigualdad como costes aceptables, junto con la subordinación de la sociedad a las Fuerzas Armadas",
    ),
    "Pujolismo": (
        "el nacionalismo catalán de gobierno, la construcción de autogobierno y una red política de inspiración democristiana y pragmática",
        "la defensa de la lengua, la identidad y unas instituciones propias capaces de modernizar Cataluña sin romper necesariamente con España",
        "el clientelismo, el control social de una comunidad política y la confusión entre patriotismo catalán, partido y patrimonio familiar",
    ),
    "Putinismo": (
        "el soberanismo ruso, la centralización presidencial, el conservadurismo social y un Estado fuerte frente a las potencias occidentales",
        "la recuperación del orgullo nacional, de la seguridad y de una política exterior independiente después de la debilidad y el caos de los años noventa",
        "el autoritarismo electoral, la corrupción y una visión imperial de la seguridad que convierte la disidencia interna y los países vecinos en amenazas permanentes",
    ),
    "Salazarismo": (
        "el Estado Novo, el corporativismo católico, la austeridad y una concepción orgánica y jerárquica de la nación portuguesa",
        "la estabilidad, la disciplina financiera y la protección de la tradición frente al liberalismo partidista, el comunismo y la descomposición social",
        "el inmovilismo, la censura y la policía política de un régimen que confundió orden con obediencia y estabilidad con ausencia de libertades",
    ),
    "Toryismo": (
        "el conservadurismo británico de tradición, pragmatismo, monarquía parlamentaria y responsabilidad social de las élites",
        "la defensa de instituciones que han sobrevivido al tiempo, de reformas graduales y de un deber de protección hacia quienes no pueden valerse por sí mismos",
        "la idealización de la jerarquía, la nostalgia imperial y una solidaridad paternalista que conserva privilegios en lugar de repartir poder",
    ),
    "Alemania nazi": (
        "la dictadura nacionalsocialista, el Estado racial y la movilización total de Alemania para la guerra y la expansión territorial",
        "la recuperación de la unidad y de la fuerza nacional después de la crisis de Weimar, convertida en obediencia absoluta al régimen",
        "el exterminio, la guerra de conquista y la destrucción completa de libertades e instituciones como resultado de una política basada en la raza y el enemigo",
    ),
    "Dictadura franquista": (
        "el nacionalcatolicismo, la autoridad militar, la centralización y la represión de la oposición entre 1939 y 1975",
        "la promesa de paz, unidad y estabilidad después de la Guerra Civil, junto con una modernización económica que sus defensores separan de la falta de libertades",
        "la victoria convertida en régimen permanente, con censura, presos políticos, desigualdad jurídica y una memoria pública impuesta por los vencedores",
    ),
    "Dictadura militar de Chile": (
        "el gobierno militar de Augusto Pinochet, el anticomunismo y la transformación económica liberal bajo suspensión de la democracia",
        "el restablecimiento del orden y la derrota de la amenaza revolucionaria, unidos a reformas que abrieron la economía y limitaron el poder sindical",
        "la tortura, las desapariciones y la imposición constitucional de una minoría armada que no aceptaba controles ni alternancia democrática",
    ),
    "Estado Novo (Portugal)": (
        "el corporativismo autoritario portugués, el catolicismo político, la censura y la estabilidad administrativa de Salazar y Caetano",
        "la austeridad, el orden y la defensa de la continuidad nacional frente a la inestabilidad republicana, el comunismo y la descolonización",
        "un régimen sin libertad de prensa ni competencia real, sostenido por la policía política y por guerras coloniales que prolongaron sufrimientos y aislamiento",
    ),
    "Gobierno de Alberto Fujimori": (
        "el presidencialismo de los años noventa, la lucha contra Sendero Luminoso y la liberalización económica después de una crisis profunda",
        "la eficacia de un poder ejecutivo capaz de recuperar seguridad, controlar la inflación y actuar donde el Parlamento y los partidos habían fracasado",
        "el autogolpe de 1992, la corrupción sistemática y el uso de los servicios de inteligencia para someter a las instituciones y perseguir a opositores",
    ),
    "Rusia durante las presidencias de Putin": (
        "la centralización del poder, el capitalismo de Estado, el nacionalismo soberanista y una política de seguridad orientada a recuperar influencia regional",
        "la estabilidad material y la recuperación de la capacidad internacional de Rusia frente a la humillación, la inseguridad y la debilidad de los años noventa",
        "la ausencia de alternancia real, la represión, la corrupción y una política exterior militarizada que convierte la fuerza en sustituto de la legitimidad",
    ),
    "Sudáfrica democrática": (
        "la democracia posterior al apartheid, la igualdad jurídica y el esfuerzo por reconciliar una sociedad separada por la raza y la violencia",
        "la posibilidad histórica de compartir ciudadanía sin venganza y de construir instituciones que reconozcan la dignidad de una mayoría antes excluida",
        "una transición política que no desmontó suficientemente la desigualdad económica, la segregación espacial y el poder heredado de las grandes empresas",
    ),
    "Turquía durante la presidencia de Erdoğan": (
        "el presidencialismo turco, el conservadurismo religioso y un proyecto de desarrollo nacional apoyado en infraestructuras y autoridad ejecutiva",
        "la representación de sectores religiosos y periféricos, la modernización visible y la defensa de una Turquía menos sometida a militares, jueces o potencias extranjeras",
        "la erosión del Estado de derecho, la persecución de opositores y una concentración de decisiones que deja poco espacio para la prensa y la alternancia",
    ),
    "Unión Soviética bajo Stalin": (
        "la planificación central, la colectivización, la industrialización forzosa y el monopolio político de Stalin sobre el Estado soviético",
        "la transformación acelerada de una potencia atrasada y la victoria militar que sus defensores presentan como prueba de la superioridad de la movilización socialista",
        "el hambre, las purgas, los campos y la destrucción de toda autonomía social como precio de un proyecto que trató a la población como recurso del Estado",
    ),
    "Venezuela durante la presidencia de Chávez": (
        "la Revolución Bolivariana, la redistribución petrolera, el presidencialismo y la confrontación con las élites económicas y con Estados Unidos",
        "la inclusión de sectores populares, la soberanía sobre los recursos y la expansión de derechos sociales que antes parecían reservados a una minoría",
        "la dependencia del petróleo, el debilitamiento de contrapesos y la polarización institucional que dejó una economía vulnerable y una oposición sin garantías suficientes",
    ),
}

ANGLES_EN: dict[str, tuple[str, str, str]] = {
    "Ada Colau": (
        "left-wing municipalism, housing and the expansion of public services from the city level",
        "close-to-home politics that puts everyday needs, rent and social rights before property interests",
        "institutional activism that promises to transform the city but may remain at the level of gestures, confrontation and uneven management",
    ),
    "Adolf Hitler": (
        "German National Socialism, racial dictatorship, plebiscitary leadership and the total mobilisation of society",
        "the promise of restoring national unity, strength and employment after the crisis and humiliation of Weimar",
        "a totalitarian ideology that turned racism, antisemitism and obedience to the leader into state policy, with war and extermination as its result",
    ),
    "Adolfo Suárez": (
        "the transition from Francoism to a parliamentary monarchy through reform, negotiation and the legalisation of pluralism",
        "the ability to open the system from within, negotiate with opponents and make democracy possible despite inherited structures",
        "a reformism constrained by the Crown, regime elites and a consensus politics that left limits and silences around the break with the past",
    ),
    "Albert Rivera": (
        "centrist liberalism, institutional renewal and a civic idea of Spain opposed to secessionist nationalism",
        "breaking the two-party system, defending common citizenship and firmly opposing territorial privileges and old-style politics",
        "a project heavily dependent on electoral tactics, territorial polarisation and a political identity that did not always maintain a stable line",
    ),
    "Alberto Fujimori": (
        "technocratic leadership, the fight against insurgency and market reforms imposed by a strongly personalist presidency",
        "the decision to regain control of the state, defeat political violence and stabilise an economy that seemed close to collapse",
        "the concentration of power, institutional corruption and the use of security and economic success to justify authoritarian abuses",
    ),
    "Alberto Núñez Feijóo": (
        "pragmatic conservatism, administrative management and a defence of Spanish unity compatible with some decentralisation",
        "government experience, moderate language and the promise of restoring predictability to institutions exhausted by polarisation",
        "low-profile politics that can look like ambiguity, dependence on party inertia and a lack of clear answers to cultural conflicts",
    ),
    "Alejandro Lerroux": (
        "radical republicanism, anticlericalism and popular rhetoric directed against Restoration elites and institutions",
        "a tribune able to bring popular classes into politics and challenge a monarchy presented as closed and oligarchic",
        "personalist populism, demagogy and a practice of power that mixed radical language, opportunistic alliances and institutional wear",
    ),
    "Alfonso Guerra": (
        "party socialism, state modernisation and a disciplined view of the parliamentary majority",
        "a transformative socialist project capable of consolidating rights and public services against economic power",
        "politics understood as permanent combat, internal party control and rhetoric that could turn opponents into moral enemies",
    ),
    "Alfredo Pérez Rubalcaba": (
        "governing social democracy, institutional negotiation and a statecraft shaped by security and the fight against terrorism",
        "the combination of technical knowledge, negotiating ability and responsibility when improvisation could have grave costs",
        "secrecy, opaque communication and an apparatus culture that could place reasons of state above transparency and public control",
    ),
    "Antonio García-Trevijano": (
        "a radical critique of party rule and the defence of representative democracy with a real separation of powers",
        "exposing a closed political system and demanding that citizens regain effective tools to control their representatives",
        "a rigid and conspiratorial reading of politics, with constitutional solutions presented as universal and little tolerance for practical pluralism",
    ),
    "António de Oliveira Salazar": (
        "Catholic corporatism, fiscal austerity and the authoritarian order of Portugal's Estado Novo",
        "restoring stability, administrative discipline and a protected national community against party chaos and revolutionary politics",
        "an immobile regime that used censorship, political policing and the absence of democratic competition to preserve privilege and silence dissent",
    ),
    "Arnaldo Otegi": (
        "left-wing Basque separatism, political negotiation and a move from confrontation towards an institutional strategy",
        "the defence of a right to decide, recognition for excluded sectors and a peace process that includes national recognition and social change",
        "the difficulty of separating political leadership from ETA's legacy, together with a national vision that may subordinate internal pluralism to the sovereignty cause",
    ),
    "Augusto Pinochet": (
        "Chile's military dictatorship, anti-communism and the authoritarian implementation of a liberal economic programme",
        "restoring order, defeating the revolutionary threat and laying the foundations for a more open and competitive economy",
        "systematic repression, the disappearance of opponents and the imposition of reforms without political freedom or democratic accountability",
    ),
    "Carles Puigdemont": (
        "Catalan independence, the legitimacy of a referendum and the internationalisation of a territorial conflict",
        "the decision to defend a sovereignty mandate against a state that supporters see as unable to offer a democratic solution",
        "unilateralism, institutional disobedience and a strategy that treated an insufficient majority as binding for resolving a constitutional rupture",
    ),
    "Cristina Fernández de Kirchner": (
        "state interventionist Peronism, redistribution and a politics of memory, economic sovereignty and confrontation with concentrated power",
        "the recovery of social rights, national industry and a firm voice for people excluded by economic liberalism",
        "personalism, partisan use of the state and polarisation that can turn every criticism into an oligarchic attack and every loyalty into a political test",
    ),
    "Esperanza Aguirre": (
        "Madrid's conservative liberalism, tax cuts and the defence of individual choice in education and services",
        "the belief that less bureaucracy, more competition and demanding administration release social energy and reduce the power of union elites",
        "turning public services into markets, tolerating client networks and defending a view of freedom that may ignore starting inequalities",
    ),
    "Felipe González": (
        "modernising social democracy, European integration and the transformation of Spain through a welfare state compatible with markets",
        "the ability to take the country out of isolation, expand rights and build modern institutions without breaking the economy or coexistence",
        "abandoning egalitarian promises, corruption and the use of dirty war as signs of a governing left too comfortable with power",
    ),
    "Francisco Franco": (
        "National Catholicism, military dictatorship and the centralisation of Spain under personal rule without democratic competition",
        "for his defenders, order, national unity and the defeat of revolution justified a strong state preserving tradition and stability",
        "political repression, censorship, the exclusion of the defeated and the denial of basic freedoms in the name of a peace imposed by force",
    ),
    "Hugo Chávez": (
        "the Bolivarian Revolution, redistribution of oil income and participatory democracy opposed to traditional elites",
        "recovering sovereignty over resources, including poor neighbourhoods and affirming national pride against United States tutelage",
        "the concentration of presidential power, dependence on oil and polarisation that weakened checks, productive capacity and democratic coexistence",
    ),
    "Isabel Díaz Ayuso": (
        "Madrid liberalism, the defence of economic activity and a rhetoric of individual freedom against restrictions and state tutelage",
        "an open society, support for the self-employed and an administration that does not decide how each citizen must live",
        "reducing complex problems to a culture war, putting pressure on public services and making permanent confrontation with central government a political method",
    ),
    "Jordi Pujol": (
        "Catalan autonomist nationalism, Christian-democratic pragmatism and the construction of a self-governing administration with national identity",
        "defending language, self-government and a way of doing politics that made Catalonia a recognised subject within Spain",
        "clientelism, the confusion of party, administration and country, and a power network damaged by family corruption",
    ),
    "Joseph Stalin": (
        "forced industrialisation, state socialism and the absolute concentration of power in the Soviet Communist Party",
        "turning an underdeveloped power into an industrial state able to resist invasion and defeat fascism through collective sacrifice",
        "purges, deportations, bureaucratic terror and an economy subjected to political targets that treated millions as expendable material",
    ),
    "José Luis Rodríguez Zapatero": (
        "progressive social democracy, expanded civil rights and a foreign policy oriented towards multilateralism and peace",
        "modernising society, recognising previously invisible groups and bringing legal equality into everyday life",
        "initial denial of the economic crisis, excessive symbolism and a territorial policy critics regarded as naive or divisive",
    ),
    "José María Aznar": (
        "liberal conservatism, fiscal discipline, Atlantic integration and a firm national vision of the Spanish state",
        "restoring economic confidence, modernising production and giving Spain greater international ambition and political weight",
        "centralism, hostility to territorial pluralism and participation in the Iraq War as signs of excessive confidence in one's own judgement",
    ),
    "Juan José Ibarretxe": (
        "institutional Basque nationalism, the right to decide and a proposed confederal relationship between Euskadi and Spain",
        "the belief that a national community should freely negotiate its status and resolve conflicts through democratic means rather than imposition",
        "a unilateral project presented as a pact, unable to include those who reject nationalism and risky for constitutional stability",
    ),
    "Julio Anguita": (
        "democratic communism, republicanism and public ethics opposed to two-party politics, neoliberalism and politics as a personal career",
        "the consistency of someone who would rather lose elections than abandon principles, public services and criticism of money's control over politics",
        "doctrinal rigidity, difficulty with agreements and a political purity that could leave the left without influence when institutions most needed changing",
    ),
    "Manuel Azaña": (
        "secular republicanism, army reform, public education and the construction of a civil state against monarchy and privilege",
        "the ambition to modernise Spain, separate religion from power and make an educated citizenry the foundation of a social democracy",
        "intellectual elitism, an inability to include opponents and reforms that underestimated the depth of social and territorial conflicts",
    ),
    "Margaret Thatcher": (
        "market liberalism, individual property, trade-union reform and reducing the state's economic power",
        "defending the individual against bureaucracy, creating a property-owning society and trusting competition to generate prosperity and responsibility",
        "the social cost of deindustrialisation, weakened working-class communities and an economic transition imposed on those with the least room to adapt",
    ),
    "Mariano Rajoy": (
        "gradualist conservatism, budgetary stability and institutional continuity in a Spain marked by crisis and territorial conflict",
        "prudence, endurance during turbulence and a form of management that corrects problems gradually rather than promising spectacular change",
        "passivity, austerity and a late response to corruption and the Catalan challenge, as if administering a problem were enough to solve it",
    ),
    "Miguel Ángel Revilla": (
        "Cantabrian regionalism, pragmatic government and political communication built on proximity and local identity",
        "defending a peripheral region that demands investment, recognition and politicians able to speak without Madrid's closed political language",
        "extreme personalisation, television populism and dependence on alliances that can turn regional demands into political spectacle",
    ),
    "Nelson Mandela": (
        "the struggle against apartheid, legal equality and national reconciliation after decades of violence and segregation",
        "turning a historic victory into a common project, avoiding revenge and giving political dignity to an excluded majority",
        "the price of a reconciliation that did not sufficiently transform property, wealth and the economic structures preserving racial inequality",
    ),
    "Néstor Kirchner": (
        "early Kirchnerism, state recovery and a human-rights policy combined with economic intervention and national sovereignty",
        "rebuilding public authority after crisis, recovering employment and rejecting external recipes that had impoverished the country",
        "concentrating power, partisan use of memory and an economic model dependent on spending and confrontation with domestic opponents",
    ),
    "Oriol Junqueras": (
        "Catalan republican independence, civic mobilisation and a social understanding of sovereignty and self-government",
        "the belief that voting and deciding one's future are non-negotiable democratic acts, alongside a promise of a fairer and more participatory country",
        "subordinating social pluralism to the national cause and accepting an institutional rupture without sufficient consensus",
    ),
    "Pablo Iglesias Turrión": (
        "left populism, opposition to austerity and the return of politics as a conflict between society's majority and the economic elite",
        "bringing new voices into institutions, defending public services and challenging established parties for power",
        "personalism, polarisation and a strategy that turned criticism of elites into opposing blocs difficult to reconcile with pluralism",
    ),
    "Pedro Sánchez": (
        "coalition social democracy, expanded rights and a European policy combining social protection with parliamentary pragmatism",
        "resisting party machines, governing with a progressive agenda and expanding rights in a crisis-ridden, fragmented environment",
        "tactical politics, dependence on territorial forces and a pact-making strategy critics see as trading principles for power",
    ),
    "Recep Tayyip Erdoğan": (
        "Islamic conservatism, Turkish nationalism and presidential concentration around a project promising development, sovereignty and order",
        "giving a political voice to a religious and peripheral majority previously excluded by military secularism, alongside growth, infrastructure and national pride",
        "weakening the press, courts and opposition, with a personalist foreign and economic policy that subordinates institutions to the leader",
    ),
    "Santiago Abascal": (
        "Spanish nationalism, centralism, border control and a culture war against feminism, separatism and the left",
        "the only opposition that, according to its defenders, speaks without complexes about identity, security and family against an embarrassed political class",
        "an exclusionary discourse that turns immigration, equality and territorial pluralism into threats, putting civil rights and coexistence at risk",
    ),
    "Santiago Carrillo": (
        "Spanish communism, antifascism and the PCE's evolution towards Eurocommunism and constitutional compromise",
        "abandoning civil-war logic, contributing to reconciliation and bringing workers into parliamentary democracy",
        "the compromises of the Transition, historical responsibility for repression and a trajectory marked by tactical shifts difficult to justify",
    ),
    "Soraya Sáenz de Santamaría": (
        "administrative conservatism, technical crisis management and the defence of institutional continuity from government",
        "preparation, hard work and less theatrical politics focused on solving files and keeping the state functioning",
        "bureaucratic centralism, distance from citizens and excessive faith in administrative control as a solution to political conflicts",
    ),
    "Susana Díaz": (
        "Andalusian socialism, the defence of the welfare state and a party culture built around territorial management",
        "protecting healthcare, education and social services in a region marked by historical inequality and less economic power",
        "party machinery, clientelism and networks that can confuse defending Andalusia with preserving a party structure",
    ),
    "Vladimir Putin": (
        "Russian sovereignism, state centralisation, security and a form of capitalism directed by political power",
        "recovering stability, national pride and Russia's capacity to act as an independent power against the West",
        "authoritarianism, repression of opposition, oligarchic corruption and the use of external force to sustain power without real alternation",
    ),
    "Xabier Arzalluz": (
        "PNV Basque nationalism, self-government and a pragmatic strategy of negotiation with the state",
        "a persistent defence of Basque identity and institutions able to protect language, the economy and social cohesion",
        "ambiguity towards violence, party networks and a national identity that can push the non-nationalist half of society into the background",
    ),
    "Yolanda Díaz": (
        "labour-oriented left politics, negotiated unionism and an agenda of social rights, equality and ecological transition within coalition government",
        "improving material life through wages, labour protection and agreements without accepting austerity or permanent political trench warfare",
        "regulatory complexity, fragmentation of the political space and a moderate image that can hide decisions unsustainable for business and employment",
    ),
    "Íñigo Errejón": (
        "transversal left politics, democratic populism and the search for a broader popular majority than the classic identity of the left",
        "speaking to diverse sectors, recovering political emotion and building closer institutions without abandoning equality and public services",
        "ideological ambiguity, tactical politics and a leadership style that can change its language without resolving underlying tensions",
    ),
    "Chavismo": (
        "the Bolivarian Revolution, oil sovereignty, popular mobilisation and redistribution under strong presidential leadership",
        "bringing popular sectors into power, defending national independence and using resource income to fund rights and social recognition",
        "oil dependence, eroded checks and polarisation that made loyalty to the process a condition of political citizenship",
    ),
    "Kirchnerismo": (
        "national-popular Peronism, state intervention, human rights and redistribution against markets and financial elites",
        "recovering social dignity, employment and economic sovereignty after crises caused by austerity and external dependence",
        "clientelism, institutional concentration and a model that can confuse social justice with uncontrolled spending and partisan loyalty",
    ),
    "Movimiento antiapartheid sudafricano": (
        "collective resistance to racial segregation, political equality and the construction of common citizenship in South Africa",
        "the moral and organised struggle that dismantled a legal system of racial supremacy and restored rights to an excluded majority",
        "a negotiation that left major economic inequalities intact and a reconciliation that may have protected perpetrators without fully repairing victims",
    ),
    "Congreso Nacional Africano": (
        "African nationalism, the fight against apartheid and the construction of a democratic state oriented towards the Black majority",
        "the historic organisation that made political equality real and sustained a promise of dignity, services and national repair",
        "bureaucratisation, corruption and the distance between a liberation legacy and management that did not always reduce material inequality",
    ),
    "Hermanos Musulmanes": (
        "social Islamism, community organisation and the aspiration for Islamic morality to guide public life and social justice",
        "a solidarity network offering education, aid and community where the state fails, against secularised and corrupt elites",
        "the difficulty of separating religion from power, ambiguity towards pluralism and the risk that a religious majority limits minority and dissenting rights",
    ),
    "Partido Comunista de Gran Bretaña": (
        "British Marxism, working-class organisation and antifascism in a country where communism never achieved electoral dominance",
        "militant discipline, the defence of organised labour and an internationalist alternative to an exploitative capitalism",
        "subordination to international lines, ideological rigidity and the inability to turn trade-union and intellectual influence into an attractive communist democracy",
    ),
    "Partido Conservador (Reino Unido)": (
        "the Tory tradition, markets, parliamentary sovereignty and a gradualist idea of reform, order and national responsibility",
        "experience in government, protection of property and institutional adaptation without surrendering to revolutionary experiments or distant bureaucracies",
        "defending privilege, the social cost of adjustments and an appeal to order that can conceal inequality and exclusion",
    ),
    "Partido Laborista (Reino Unido)": (
        "parliamentary representation of labour, democratic socialism and the construction of universal public services",
        "bringing the working class into power and correcting the market through labour rights, public healthcare and education",
        "dependence on unions and factions, bureaucratisation and the permanent tension between reforming capitalism and replacing it",
    ),
    "Unión Británica de Fascistas": (
        "British fascism, imperial nationalism, corporatism and rejection of parliamentary democracy in the 1930s",
        "the promise of discipline, unity and national action against economic crisis, communism and ineffective parties",
        "an authoritarian and violent organisation that made antisemitism, street intimidation and leader worship substitutes for democratic politics",
    ),
    "Comunismo británico": (
        "the British adaptation of Marxism, trade-union militancy, antifascism and an intellectual tradition linked to social history",
        "the belief that workers can organise production and culture without submitting to economic elites or imperialism",
        "dependence on Soviet models, class reductionism and the inability to answer convincingly to individual liberty and political pluralism",
    ),
    "Erdoğanismo": (
        "national Islamic conservatism, presidentialism and a blend of economic development, sovereignty and social discipline",
        "the political incorporation of religious and popular Anatolia, infrastructure growth and an independent Turkish voice",
        "concentrated power, pressure on judges and journalists and a personalist foreign policy subordinating institutions to the leader",
    ),
    "Estalinismo": (
        "state socialism, central planning, accelerated industrialisation and the party's political monopoly",
        "mobilising resources, defeating military threats and building an industrial power where there had been backwardness and dependence",
        "terror as a governing method, the elimination of social autonomy and planning that sacrificed lives and truth to productive targets",
    ),
    "Fascismo británico Mosley": (
        "the attempt to adapt fascism to the United Kingdom through imperial nationalism, economic corporatism and plebiscitary leadership",
        "the promise of overcoming parliamentary deadlock, uniting the nation and directing the economy decisively through crisis and class conflict",
        "authoritarianism, antisemitism and political violence in a current that needed internal enemies to sustain mobilisation",
    ),
    "Franquismo": (
        "National Catholicism, military authoritarianism, centralisation and the continuation of Franco's personal power",
        "defending unity, order and Catholic identity against revolution, separatism and pluralism regarded by supporters as disintegrating forces",
        "repression, censorship and the denial of political rights, with an official memory built on the silence of the defeated",
    ),
    "Fujimorismo": (
        "personalist leadership, technocracy, the fight against insurgency and market reforms in 1990s Peru",
        "the image of effectiveness with which it defeated violence and stabilised the economy against a political class unable to answer the crisis",
        "the self-coup, corruption and the destruction of democratic checks, treated as the unacceptable price of unlimited effectiveness",
    ),
    "Laborismo": (
        "political representation of labour, social reform and the British combination of parliamentarism, unionism and social democracy",
        "giving working people voice, rights and public services without depending on the market's benevolence",
        "union rigidity, fiscal pressure and difficulty sustaining competitive businesses when organised labour becomes a veto power",
    ),
    "Lerrouxismo": (
        "radical republicanism, anticlericalism, urban populism and Alejandro Lerroux's personal leadership",
        "breaking with oligarchic politics and defending a popular republic able to challenge class, Church and monarchical privilege",
        "demagogy, opportunism and mobilisation based more on the enemy of the moment than on a stable institutional programme",
    ),
    "Nacionalsocialismo": (
        "the racial state, total nationalism, leader worship and the mobilisation of German society against enemies defined by race and politics",
        "the promise of unity, greatness and national recovery after defeat, inflation and social crisis",
        "a totalitarian doctrine that made antisemitism, war and extermination logical consequences of its idea of national community",
    ),
    "Pinochetismo": (
        "military anti-communism, authoritarian order and the liberal economics imposed during Chile's dictatorship",
        "defending security, property and an economic modernisation considered impossible under the revolutionary left",
        "justifying state violence and inequality as acceptable costs while subordinating society to the armed forces",
    ),
    "Pujolismo": (
        "governing Catalan nationalism, the construction of self-government and a pragmatic, Christian-democratic political network",
        "defending language, identity and institutions able to modernise Catalonia without necessarily breaking with Spain",
        "clientelism, social control of a political community and the confusion of Catalan patriotism, party and family wealth",
    ),
    "Putinismo": (
        "Russian sovereignism, presidential centralisation, social conservatism and a strong state facing Western powers",
        "recovering national pride, security and an independent foreign policy after the weakness and chaos of the 1990s",
        "electoral authoritarianism, corruption and an imperial security vision that treats domestic dissent and neighbouring countries as permanent threats",
    ),
    "Salazarismo": (
        "Estado Novo, Catholic corporatism, austerity and an organic, hierarchical conception of the Portuguese nation",
        "stability, financial discipline and protection of tradition against party liberalism, communism and social disintegration",
        "immobility, censorship and political policing in a regime that confused order with obedience and stability with the absence of freedom",
    ),
    "Toryismo": (
        "British conservatism grounded in tradition, pragmatism, parliamentary monarchy and the social responsibility of elites",
        "defending institutions that have survived over time, gradual reform and a duty to protect those unable to protect themselves",
        "idealising hierarchy, imperial nostalgia and paternalistic solidarity that preserves privilege instead of distributing power",
    ),
    "Alemania nazi": (
        "the National Socialist dictatorship, racial state and total mobilisation of Germany for war and territorial expansion",
        "the recovery of national unity and strength after the Weimar crisis, turned into absolute obedience to the regime",
        "extermination, war of conquest and the complete destruction of freedoms and institutions by a politics based on race and enemies",
    ),
    "Dictadura franquista": (
        "National Catholicism, military authority, centralisation and the repression of opposition between 1939 and 1975",
        "the promise of peace, unity and stability after the Civil War, alongside an economic modernisation separated by supporters from the absence of freedom",
        "victory turned into permanent rule, with censorship, political prisoners, unequal rights and a public memory imposed by the victors",
    ),
    "Dictadura militar de Chile": (
        "Augusto Pinochet's military government, anti-communism and liberal economic transformation under suspended democracy",
        "restoring order and defeating the revolutionary threat while opening the economy and limiting union power",
        "torture, disappearances and the constitutional imposition of an armed minority that accepted neither controls nor democratic alternation",
    ),
    "Estado Novo (Portugal)": (
        "Portuguese authoritarian corporatism, political Catholicism, censorship and the administrative stability of Salazar and Caetano",
        "austerity, order and national continuity against republican instability, communism and decolonisation",
        "a regime without press freedom or real competition, sustained by political police and colonial wars that prolonged suffering and isolation",
    ),
    "Gobierno de Alberto Fujimori": (
        "1990s presidentialism, the fight against Sendero Luminoso and economic liberalisation after a profound crisis",
        "an executive able to restore security, control inflation and act where Parliament and parties had failed",
        "the 1992 self-coup, systematic corruption and the use of intelligence services to control institutions and persecute opponents",
    ),
    "Rusia durante las presidencias de Putin": (
        "power centralisation, state capitalism, sovereign nationalism and a security policy aimed at restoring regional influence",
        "material stability and the recovery of Russia's international capacity after the humiliation, insecurity and weakness of the 1990s",
        "the absence of real alternation, repression, corruption and a militarised foreign policy that replaces legitimacy with force",
    ),
    "Sudáfrica democrática": (
        "post-apartheid democracy, legal equality and the effort to reconcile a society divided by race and violence",
        "the historic possibility of sharing citizenship without revenge and building institutions that recognise the dignity of a formerly excluded majority",
        "a political transition that did not sufficiently dismantle economic inequality, spatial segregation and inherited corporate power",
    ),
    "Turquía durante la presidencia de Erdoğan": (
        "Turkish presidentialism, religious conservatism and a national development project based on infrastructure and executive authority",
        "the representation of religious and peripheral sectors, visible modernisation and a Turkey less subject to the military, courts or foreign powers",
        "the erosion of the rule of law, persecution of opponents and a concentration of decisions leaving little room for press freedom or alternation",
    ),
    "Unión Soviética bajo Stalin": (
        "central planning, collectivisation, forced industrialisation and Stalin's political monopoly over the Soviet state",
        "the accelerated transformation of an underdeveloped power and the military victory presented as proof of socialist mobilisation's superiority",
        "famine, purges, labour camps and the destruction of all social autonomy as the price of treating the population as a resource of the state",
    ),
    "Venezuela durante la presidencia de Chávez": (
        "the Bolivarian Revolution, oil redistribution, presidentialism and confrontation with economic elites and the United States",
        "the inclusion of popular sectors, sovereignty over resources and the expansion of social rights once reserved for a minority",
        "oil dependence, weakened checks and institutional polarisation that left a vulnerable economy and an opposition without sufficient guarantees",
    ),
}


def complete_entity(entity: dict) -> None:
    name_es = entity["name_es"]
    neutral_angle, supporter_angle, detractor_angle = ANGLES_ES[name_es]
    neutral_angle_en, supporter_angle_en, detractor_angle_en = ANGLES_EN[name_es]
    base_es = entity["description_es"].strip()
    name_en = entity["name_en"]
    base_en = entity["description_en"].strip()

    entity["description_neutral_es"] = (
        f"{base_es} Se define por {neutral_angle}. La entidad debe leerse dentro de su momento histórico y distinguirse de sus dirigentes, organizaciones próximas, etapas concretas o interpretaciones posteriores. Esa separación evita atribuir a todo el conjunto cada decisión de una persona, un partido o un grupo relacionado con la entidad.\n\n"
        f"En una descripción neutral conviene separar lo que {name_es} defendió o representó, la forma en que actuó o se articuló y los efectos que produjo. También hay que distinguir los objetivos declarados de sus resultados y de las valoraciones de contemporáneos y críticos. El objetivo es explicar su identidad y sus tensiones sin convertir la etiqueta en una conclusión automática sobre sus aciertos, errores o afinidades actuales."
    )
    entity["description_supporter_es"] = (
        f"Para sus defensores, {name_es} representa {supporter_angle}. No lo ven como una simple etiqueta, sino como una respuesta política a problemas que las instituciones tradicionales no supieron resolver. Su atractivo está en poner en primer plano prioridades concretas y en ofrecer un lenguaje claro para defender una comunidad, unos derechos, un orden social o una transformación que consideran necesarios.\n\n"
        f"Desde esta mirada, las contradicciones de {name_es} no borran su valor principal. Sus defensores creen que sus decisiones y propuestas deben juzgarse teniendo en cuenta el contexto, los obstáculos que afrontó y las alternativas disponibles. Presentan esta interpretación como la mejor defensa de la entidad, aunque no implique justificar cada actuación de sus miembros ni negar los costes que también pudo generar."
    )
    entity["description_detractor_es"] = (
        f"Para sus críticos, el principal problema de {name_es} es {detractor_angle}. Señalan que su lenguaje puede presentar como interés general lo que en realidad beneficia a un grupo concreto, y que sus promesas tienden a ocultar quién soporta los costes. Desde esta posición, la entidad no debe juzgarse solo por sus intenciones, sino también por las exclusiones, abusos o conflictos que puede producir.\n\n"
        f"La crítica también cuestiona la distancia entre el discurso de {name_es} y su aplicación práctica. Sus detractores advierten que la concentración de poder, la simplificación del adversario o la apelación constante a una identidad colectiva pueden debilitar los controles y el pluralismo. No sostienen necesariamente que todo lo asociado a la entidad carezca de valor, pero sí que sus límites deben quedar visibles antes de presentarla como una solución deseable."
    )

    entity["description_neutral_en"] = (
        f"{base_en} It is defined by {neutral_angle_en}. The entity should be read within its historical context and distinguished from its leaders, nearby organisations, specific stages and later interpretations. That separation prevents every decision by an associated person, party or group from being attributed to the entity as a whole.\n\n"
        f"A neutral description should separate what {name_en} defended or represented, how it acted or was organised and what effects it produced. It should also distinguish stated aims from outcomes and from the judgements of contemporaries and critics. The aim is to explain its identity and tensions without turning the label into an automatic conclusion about its merits, failures or present-day affinities."
    )
    entity["description_supporter_en"] = (
        f"For its defenders, {name_en} represents {supporter_angle_en}. They do not see it as a mere label, but as a political response to problems that traditional institutions failed to solve. Its appeal lies in putting concrete priorities first and offering clear language to defend a community, rights, a social order or a transformation they consider necessary.\n\n"
        f"From this perspective, the contradictions of {name_en} do not erase its central value. Its defenders believe that its decisions and proposals should be judged in light of the context, the obstacles it faced and the alternatives available at the time. They present this as the strongest defence of the entity, without having to justify every action by its members or deny the costs it may also have produced."
    )
    entity["description_detractor_en"] = (
        f"For its critics, the main problem with {name_en} is {detractor_angle_en}. They argue that its language can present a group's interest as the general interest and that its promises tend to hide who bears the costs. From this position, the entity should be judged not only by its intentions, but also by the exclusions, abuses and conflicts it can produce.\n\n"
        f"The criticism also questions the distance between {name_en}'s discourse and its practical application. Critics warn that concentrated power, simplification of opponents or constant appeals to collective identity can weaken checks and pluralism. They do not necessarily claim that everything associated with the entity lacks value, but they do insist that its limits must be visible before it is presented as a desirable solution."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, default=CATALOGUE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    data = json.loads(args.catalogue.read_text(encoding="utf-8"))
    generated_markers = ("This entry places ", "This entry treats ")
    targets = [
        entity
        for entity in data["entities"]
        if entity.get("status") != "retired"
        and (
            (
                not entity.get("description_supporter_es", "").strip()
                and not entity.get("description_detractor_es", "").strip()
            )
            or any(
                marker in entity.get("description_neutral_en", "") for marker in generated_markers
            )
        )
    ]
    missing_angles = sorted(
        entity["name_es"] for entity in targets if entity["name_es"] not in ANGLES_ES
    )
    if missing_angles:
        raise ValueError(f"No editorial angle defined for: {', '.join(missing_angles)}")
    for entity in targets:
        complete_entity(entity)

    perspective_keys = (
        "description_neutral_es",
        "description_supporter_es",
        "description_detractor_es",
        "description_neutral_en",
        "description_supporter_en",
        "description_detractor_en",
    )
    for entity in data["entities"]:
        for key in perspective_keys:
            entity[key] = entity.get(key, "").replace(LONG_DASH, ",")

    if not args.dry_run:
        args.catalogue.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Completed positioned Spanish perspectives for {len(targets)} active entities.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
