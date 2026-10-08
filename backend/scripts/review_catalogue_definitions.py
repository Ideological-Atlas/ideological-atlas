"""Explicit bilingual corrections after reading every active catalogue description.

Identity review and numerical profile publication remain separate editorial decisions.
No text here supplies or changes an affinity score.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# name: (Spanish, English). Narrow an overclaim, distinguish variants, or replace placeholders.
CORRECTIONS = {
    "Liberalismo": (
        "Familia de pensamiento que da prioridad a la libertad individual, los derechos y la limitación del poder arbitrario. Sus variantes discrepan sobre propiedad, redistribución y funciones del Estado; no todas defienden un Estado mínimo.",
        "Family of thought prioritising individual liberty, rights and limits on arbitrary power. Its variants disagree about property, redistribution and the state's responsibilities; not all advocate a minimal state.",
    ),
    "Socialismo": (
        "Familia de propuestas que busca someter la producción y la distribución al control social y reducir las desigualdades de clase. Incluye modelos de propiedad pública, cooperativa o comunitaria, con diferencias sobre mercados, planificación y vías de transformación.",
        "Family of proposals seeking social control over production and distribution and reduced class inequalities. It includes public, cooperative and communal ownership, with disagreements over markets, planning and routes to change.",
    ),
    "Comunismo": (
        "Tradición que propone una sociedad sin clases y con propiedad común de los medios de producción. Incluye corrientes marxistas y no marxistas; el ideal, las organizaciones comunistas y los Estados gobernados por ellas son entidades distintas.",
        "Tradition proposing a classless society with common ownership of productive resources. It includes Marxist and non-Marxist currents; the ideal, communist organisations and states governed by them are distinct entities.",
    ),
    "Marxismo": (
        "Familia de teorías inspirada en Marx y Engels que estudia las relaciones de producción, la explotación y los conflictos de clase. Sus corrientes difieren sobre organización política y transición al socialismo; aquí el perfil de 1848 se limita al Manifiesto.",
        "Family of theories inspired by Marx and Engels examining production relations, exploitation and class conflict. Its currents differ on political organisation and transition to socialism; the 1848 profile here is limited to the Manifesto.",
    ),
    "Humanismo cristiano": (
        "Tradición intelectual que interpreta la dignidad y el desarrollo de las personas desde referencias cristianas. Ha influido en distintas propuestas sociales y políticas, pero no es el programa de un partido ni equivale a la democracia cristiana.",
        "Intellectual tradition interpreting human dignity and development through Christian ideas. It has influenced diverse social and political proposals, but is neither a party programme nor synonymous with Christian democracy.",
    ),
    "Antifascismo": (
        "Conjunto plural de movimientos y prácticas de oposición al fascismo. Reúne tradiciones políticas distintas y estrategias que van de la acción electoral y cívica a la resistencia; no implica un programa único ni un acuerdo general sobre el uso de la violencia.",
        "Plural set of movements and practices opposing fascism. It brings together different political traditions and electoral, civic and resistance strategies; it implies neither a single programme nor general agreement about violence.",
    ),
    "Colonialismo": (
        "Dominación de un territorio y de su población por una potencia externa, mediante asentamiento, administración política o explotación económica. Se estudia aquí como modelo de poder; cada dominio colonial concreto requeriría una ficha de régimen y un periodo propios.",
        "Domination of a territory and its population by an external power through settlement, political administration or economic exploitation. Treated here as a model of power; each particular colonial administration requires its own regime and period.",
    ),
    "Liberalismo clásico": (
        "Tradición liberal que destaca la libertad individual, la propiedad privada y los límites constitucionales al gobierno. Incluye autores y etapas diferentes; el perfil lockeano de 1689 no representa automáticamente a toda la tradición ni al liberalismo económico posterior.",
        "Liberal tradition emphasising individual liberty, private property and constitutional limits on government. It includes different authors and periods; the 1689 Lockean profile does not automatically represent the whole tradition or later economic liberalism.",
    ),
    "Laborismo": (
        "Tradición política vinculada a la representación del trabajo organizado y a la reforma social por medios parlamentarios. En Reino Unido influyó en el Partido Laborista, pero la tradición, el partido y sus sucesivos programas no son intercambiables.",
        "Political tradition linked to the representation of organised labour and parliamentary social reform. In Britain it influenced the Labour Party, but the tradition, party and successive programmes are not interchangeable.",
    ),
    "Socialismo británico": (
        "Conjunto de tradiciones socialistas desarrolladas en Gran Bretaña, entre ellas el fabianismo, el socialismo ético y distintas corrientes marxistas. No constituye una doctrina unificada ni puede reducirse al gradualismo o al programa del Partido Laborista.",
        "Range of socialist traditions developed in Britain, including Fabianism, ethical socialism and different Marxist currents. It is not a unified doctrine and cannot be reduced to gradualism or the Labour Party programme.",
    ),
    "Monarquismo": (
        "Defensa de una jefatura de Estado monárquica. Incluye posiciones absolutistas, constitucionales y parlamentarias, con diferencias decisivas sobre sucesión, legitimidad y poderes de la Corona.",
        "Support for a monarchical head of state. It includes absolutist, constitutional and parliamentary positions with major differences over succession, legitimacy and the powers of the Crown.",
    ),
    "Animalismo": (
        "Conjunto de posiciones y movimientos que cuestiona el trato de los animales y busca proteger sus intereses. Incluye perspectivas de bienestar y de derechos, que discrepan sobre los usos humanos admisibles y sobre su abolición.",
        "Range of positions and movements questioning the treatment of animals and seeking to protect their interests. Welfare and rights perspectives disagree over permissible human uses and their abolition.",
    ),
    "Pacifismo": (
        "Tradición de oposición a la guerra y de defensa de medios no violentos para resolver conflictos. Sus variantes difieren sobre defensa propia, resistencia y posibles excepciones; no toda preferencia por la diplomacia constituye pacifismo.",
        "Tradition opposing war and advocating non-violent means of resolving conflict. Its variants differ on self-defence, resistance and possible exceptions; not every preference for diplomacy constitutes pacifism.",
    ),
    "Antimilitarismo Insumisión": (
        "Movimientos de oposición al predominio de lo militar y, en particular, al servicio militar obligatorio. La insumisión española fue una campaña concreta de desobediencia a la conscripción; no agota todas las formas de antimilitarismo.",
        "Movements opposing the predominance of military power and, particularly, compulsory military service. Spanish insumisión was a specific campaign of disobedience to conscription, not the entirety of antimilitarism.",
    ),
    "Libertarismo": (
        "Familia de pensamiento centrada en la libertad y en limitar la coacción. El término tiene usos históricos de izquierda y de derecha; las corrientes favorables al mercado, al Estado mínimo y a su abolición deben distinguirse entre sí.",
        "Family of thought centred on liberty and limiting coercion. The term has historical left- and right-wing uses; pro-market currents, minimal-state proposals and advocacy of state abolition must be distinguished.",
    ),
    "Sindicalismo": (
        "Organización y acción colectiva de trabajadores mediante sindicatos para defender intereses laborales y sociales. Incluye estrategias reformistas y revolucionarias; el control sindical de toda la economía es una propuesta particular, no una condición de todo sindicalismo.",
        "Workers' collective organisation and action through trade unions to defend labour and social interests. It includes reformist and revolutionary strategies; union control of the whole economy is a particular proposal, not a defining condition of all unionism.",
    ),
    "Santiago Abascal": (
        "Político español vinculado a Vox y anteriormente al Partido Popular. La ficha identifica a la persona; cualquier comparación de sus posiciones requiere un programa o una etapa documentados.",
        "Spanish politician associated with Vox and previously with the People's Party. This entry identifies the person; comparison of his positions requires a documented programme or stage.",
    ),
    "Foralismo": (
        "Defensa de fueros y derechos históricos de determinados territorios. Abarca dimensiones institucionales y jurídicas además de los sistemas fiscales vasco y navarro; sus interpretaciones políticas no son uniformes.",
        "Support for the fueros and historical rights of particular territories. It encompasses institutional and legal dimensions beyond the Basque and Navarrese fiscal systems; its political interpretations are not uniform.",
    ),
    "Populismo": (
        "Enfoque político que contrapone un pueblo presentado como legítimo a una élite considerada ajena a sus intereses. Puede articularse con ideologías diferentes; no determina por sí solo una política económica ni requiere siempre un liderazgo personalista.",
        "Political approach contrasting a people presented as legitimate with an elite considered opposed to its interests. It can combine with different ideologies and does not alone determine economic policy or always require personalist leadership.",
    ),
    "Globalismo": (
        "Conjunto de perspectivas que concede importancia política a la interdependencia y a la organización a escala mundial. El término se usa con sentidos distintos, incluidos usos polémicos; no supone necesariamente libre mercado, fronteras abiertas ni un gobierno mundial.",
        "Range of perspectives assigning political importance to worldwide interdependence and organisation. The term has different, sometimes polemical uses; it does not necessarily imply free markets, open borders or world government.",
    ),
    "Socialismo de Mercado": (
        "Familia de modelos que combina propiedad social de empresas o recursos con mecanismos de mercado. Puede adoptar formas cooperativas o públicas y no exige un sistema de partido único; no equivale sin más a las economías contemporáneas de China o Vietnam.",
        "Family of models combining social ownership of enterprises or resources with market mechanisms. It may use cooperative or public ownership and does not require one-party rule; it is not simply equivalent to contemporary Chinese or Vietnamese economies.",
    ),
    "Geolibertarismo": (
        "Corriente que combina libertades individuales y autopropiedad con la idea de que el valor de los recursos naturales debe beneficiar a todos. Comparte argumentos con el georgismo, pero añade un marco libertario y no es sinónimo de toda la tradición georgista.",
        "Current combining individual liberty and self-ownership with the view that natural-resource value should benefit everyone. It shares arguments with Georgism but adds a libertarian framework and is not synonymous with the entire Georgist tradition.",
    ),
    "Castrismo": (
        "Corriente política asociada a Fidel Castro, la Revolución cubana y la construcción de un Estado socialista de partido único. Se distingue de Castro como persona y del régimen cubano en sus diferentes etapas.",
        "Political current associated with Fidel Castro, the Cuban Revolution and construction of a one-party socialist state. It is distinct from Castro as a person and from the Cuban regime in its different stages.",
    ),
    "Democracia iliberal": (
        "Concepto analítico para sistemas con elecciones pero garantías insuficientes de derechos, pluralismo o límites al poder. No designa una organización ni implica que quien describió el concepto lo defienda.",
        "Analytical concept for systems with elections but inadequate guarantees of rights, pluralism or limits on power. It names neither an organisation nor an endorsement by the authors who described it.",
    ),
    "Totalitarismo": (
        "Concepto que describe una pretensión de control político extensivo sobre la sociedad, mediante ideología oficial, movilización y represión del pluralismo. No es un régimen histórico concreto ni una doctrina con un programa económico único.",
        "Concept describing an ambition for extensive political control of society through official ideology, mobilisation and suppression of pluralism. It is neither a particular historical regime nor a doctrine with a single economic programme.",
    ),
    "Autoritarismo": (
        "Concepto político referido a la concentración del poder y a la limitación del pluralismo y la rendición de cuentas. Puede adoptar instituciones y políticas económicas distintas; una comparación histórica debe identificar el régimen y su etapa.",
        "Political concept concerning concentrated power and restricted pluralism and accountability. It can take different institutional and economic forms; historical comparison must identify the regime and its stage.",
    ),
    "Tradicionalismo católico": (
        "Familia de posiciones católicas que da especial valor a doctrinas, prácticas y formas litúrgicas tradicionales. Sus variantes discrepan sobre el Concilio Vaticano II y sobre autoridad eclesiástica; no todas rechazan su legitimidad.",
        "Family of Catholic positions placing particular value on traditional doctrines, practices and liturgical forms. Its variants disagree about the Second Vatican Council and ecclesiastical authority; not all reject their legitimacy.",
    ),
    "Sede-vacantismo": (
        "Posición religiosa que considera vacante la sede papal por negar la legitimidad de determinados papas posteriores al Concilio Vaticano II. Por sí sola no establece un programa político o económico completo.",
        "Religious position considering the papal see vacant because it rejects the legitimacy of certain popes after the Second Vatican Council. It does not by itself establish a complete political or economic programme.",
    ),
    "Solidarismo": (
        "Familia de doctrinas que destaca la interdependencia social y las obligaciones de solidaridad. Tiene formulaciones republicanas y católicas, entre otras, que no deben confundirse con un único programa religioso o económico.",
        "Family of doctrines emphasising social interdependence and obligations of solidarity. It has republican and Catholic formulations, among others, which should not be conflated with a single religious or economic programme.",
    ),
    "Budismo político": (
        "Etiqueta amplia para usos de ideas e instituciones budistas en la vida política. Incluye proyectos nacionalistas y otras orientaciones sociales; no permite atribuir una política de exclusión a todos los budistas ni a todas esas experiencias.",
        "Broad label for uses of Buddhist ideas and institutions in political life. It includes nationalist projects and other social orientations; it cannot justify attributing exclusionary policies to all Buddhists or all such experiences.",
    ),
    "Evangelismo político": (
        "Etiqueta para la participación política organizada desde comunidades evangélicas. Sus orientaciones dependen del país y la organización; la derecha cristiana es una manifestación particular, no una posición compartida por todos los evangélicos.",
        "Label for organised political participation from evangelical communities. Orientations depend on country and organisation; the Christian right is one manifestation, not a position shared by all evangelicals.",
    ),
    "Sionismo religioso": (
        "Familia de corrientes que articula el sionismo con creencias y prácticas religiosas judías. Sus posiciones sobre territorio, Estado y convivencia difieren entre organizaciones y periodos.",
        "Family of currents combining Zionism with Jewish religious beliefs and practices. Positions on territory, state and coexistence differ across organisations and periods.",
    ),
    "Antisionismo": (
        "Conjunto heterogéneo de posiciones contrarias al sionismo, por argumentos políticos, nacionales o religiosos. No implica una única solución territorial ni un mismo programa; sus formulaciones deben examinarse por separado.",
        "Heterogeneous set of positions opposing Zionism on political, national or religious grounds. It implies neither a single territorial solution nor a shared programme; individual formulations need separate examination.",
    ),
    "Bienestarismo animal": (
        "Posición que busca evitar sufrimiento y mejorar las condiciones de vida de los animales. Puede admitir usos humanos sometidos a límites, a diferencia de las propuestas que exigen abolirlos; no requiere necesariamente veganismo ni reducción del consumo.",
        "Position seeking to prevent suffering and improve animals' living conditions. It may permit human uses subject to limits, unlike proposals requiring their abolition; it does not necessarily require veganism or reduced consumption.",
    ),
    "Decrecimiento": (
        "Propuestas y movimientos que defienden reducir de forma planificada ciertos flujos de producción y consumo, especialmente en economías de alto impacto ambiental. Sus variantes difieren sobre instituciones y reparto; no equivale a una recesión involuntaria.",
        "Proposals and movements advocating planned reductions in certain production and consumption flows, particularly in environmentally high-impact economies. Variants differ on institutions and distribution; it is not equivalent to an involuntary recession.",
    ),
    "Masculinismo": (
        "Conjunto heterogéneo de discursos y movimientos centrados en intereses, derechos o experiencias de los hombres. Incluye orientaciones igualitarias y antifeministas, por lo que no se le atribuye un programa único.",
        "Heterogeneous set of discourses and movements centred on men's interests, rights or experiences. It includes egalitarian and anti-feminist orientations and is therefore not assigned a single programme.",
    ),
    "Antifeminismo": (
        "Oposición a movimientos, objetivos o teorías feministas. Abarca argumentos y proyectos diferentes; no puede definirse solo por el desacuerdo con una medida concreta de igualdad.",
        "Opposition to feminist movements, aims or theories. It encompasses different arguments and projects and cannot be defined solely by disagreement with a particular equality measure.",
    ),
    "Antivacunismo": (
        "Conjunto de movimientos de oposición o rechazo a la vacunación, con motivaciones y grados diferentes. Se estudia como fenómeno político y social; sus afirmaciones sanitarias no se presentan como evidencia médica.",
        "Range of movements opposing or rejecting vaccination for different reasons and to varying degrees. Examined as a political and social phenomenon; their health claims are not presented as medical evidence.",
    ),
    "Partido-movimiento": (
        "Modelo organizativo que combina la competición electoral de un partido con formas de participación y movilización de movimientos sociales. No identifica a una organización concreta ni exige liderazgo personalista o funcionamiento exclusivamente digital.",
        "Organisational model combining a party's electoral competition with social-movement participation and mobilisation. It identifies no particular organisation and requires neither personalist leadership nor exclusively digital operation.",
    ),
    "Cartelización de partidos": (
        "Concepto analítico sobre partidos establecidos que dependen de recursos estatales y limitan la competencia mediante cooperación institucional. Es una hipótesis sobre organizaciones, no una ideología que deba recibir puntuaciones como si tuviera un programa propio.",
        "Analytical concept concerning established parties that depend on state resources and limit competition through institutional cooperation. It is a hypothesis about organisations, not an ideology to be scored as if it had its own programme.",
    ),
    "Franquismo": (
        "Conjunto de ideas y apoyos políticos asociado a Franco, que combinó autoritarismo, nacionalismo español y catolicismo político. Sus componentes cambiaron con el tiempo; se distingue de la biografía de Franco y de las políticas efectivas de la dictadura.",
        "Set of political ideas and allegiances associated with Franco, combining authoritarianism, Spanish nationalism and political Catholicism. Its components changed over time; it is distinct from Franco's biography and the dictatorship's implemented policies.",
    ),
    "Estalinismo": (
        "Corriente comunista asociada a Stalin, al poder centralizado del partido y a la construcción del socialismo en un solo país. La corriente, la figura de Stalin y las instituciones soviéticas de cada periodo se documentan por separado.",
        "Communist current associated with Stalin, centralised party power and building socialism in one country. The current, Stalin as a figure and Soviet institutions in each period are documented separately.",
    ),
    "Nacionalsocialismo": (
        "Ideología nazi: ultranacionalismo alemán, jerarquía racial, antisemitismo y subordinación de la sociedad al liderazgo dictatorial. La ficha doctrinal se distingue de Hitler y del régimen responsable de la persecución y el genocidio.",
        "Nazi ideology: German ultranationalism, racial hierarchy, antisemitism and subordination of society to dictatorial leadership. This doctrinal entry is distinct from Hitler and the regime responsible for persecution and genocide.",
    ),
    "Salazarismo": (
        "Corriente asociada a Salazar y al autoritarismo corporativo portugués, con nacionalismo conservador y referencias católicas. Se diferencia de la persona y del Estado Novo, que continuó después de su salida del gobierno.",
        "Current associated with Salazar and Portuguese corporatist authoritarianism, with conservative nationalism and Catholic references. Distinct from the person and from the Estado Novo, which continued after he left government.",
    ),
    "Pinochetismo": (
        "Conjunto de apoyos e ideas asociado a Pinochet y a su dictadura, que combina anticomunismo, defensa del orden autoritario y respaldo a reformas de mercado. No sustituye el análisis de las instituciones y prácticas de cada etapa del régimen.",
        "Set of allegiances and ideas associated with Pinochet and his dictatorship, combining anti-communism, support for authoritarian order and market reforms. It does not replace analysis of institutions and practices in each stage of the regime.",
    ),
    "Fujimorismo": (
        "Corriente política peruana formada alrededor de Alberto Fujimori y continuada por organizaciones y dirigentes posteriores. Combina apoyos a su gestión económica y de seguridad con liderazgos personalistas; sus etapas y organizaciones no se confunden con la persona.",
        "Peruvian political current formed around Alberto Fujimori and continued by later organisations and leaders. It combines support for his economic and security record with personalist leadership; its stages and organisations are not conflated with the person.",
    ),
    "Putinismo": (
        "Etiqueta analítica para ideas y prácticas políticas asociadas al liderazgo de Putin, entre ellas la centralización del poder y la reivindicación de la soberanía rusa. No presupone un programa invariable desde 2000.",
        "Analytical label for ideas and political practices associated with Putin's leadership, including centralisation of power and assertions of Russian sovereignty. It does not imply an unchanged programme since 2000.",
    ),
    "Erdoğanismo": (
        "Etiqueta para el estilo político y las alianzas asociadas a Erdoğan, con referencias conservadoras, religiosas y nacionalistas. Su comparación exige distinguir los programas partidistas de las instituciones y actuaciones de cada etapa de gobierno.",
        "Label for the political style and alliances associated with Erdoğan, with conservative, religious and nationalist references. Comparison requires distinguishing party programmes from the institutions and actions of each governing stage.",
    ),
    "Chavismo": (
        "Movimiento político venezolano articulado alrededor de Chávez y de la Revolución Bolivariana. Combina movilización popular, nacionalismo y propuestas socialistas; continuó después de Chávez y no equivale a su biografía ni a un único periodo de gobierno.",
        "Venezuelan political movement organised around Chávez and the Bolivarian Revolution. It combines popular mobilisation, nationalism and socialist proposals; it continued after Chávez and is not equivalent to his biography or a single governing period.",
    ),
    "Hugo Chávez": (
        "Militar y político venezolano, presidente entre 1999 y 2013. Sus posiciones personales, el movimiento chavista y las instituciones de su gobierno se representan por separado.",
        "Venezuelan military officer and politician, president between 1999 and 2013. His personal positions, the Chavista movement and his government's institutions are represented separately.",
    ),
    "Dictadura franquista": (
        "Dictadura española encabezada por Franco entre 1939 y 1975, sin competencia democrática y con represión de la oposición. Sus instituciones económicas y políticas variaron; el perfil de 1945 documenta el Fuero y sus restricciones jurídicas, no todo el periodo.",
        "Spanish dictatorship led by Franco from 1939 to 1975, without democratic competition and with repression of opposition. Economic and political institutions varied; the 1945 profile documents the Fuero and its legal restrictions, not the entire period.",
    ),
    "Unión Soviética bajo Stalin": (
        "Etapa soviética de consolidación del poder de Stalin, aquí delimitada entre 1928 y 1953: partido único, planificación central, colectivización y represión política. No representa automáticamente toda la historia soviética ni todas las corrientes comunistas.",
        "Soviet period of consolidated Stalinist power, delimited here as 1928–1953: one-party rule, central planning, collectivisation and political repression. It does not automatically represent all Soviet history or all communist currents.",
    ),
    "Alemania nazi": (
        "Dictadura alemana de 1933–1945 bajo el partido nazi y Hitler. Su organización estatal implantó persecución racial, represión política, guerra de expansión y genocidio; se distingue de la doctrina nazi y de la ficha personal del dictador.",
        "German dictatorship of 1933–1945 under the Nazi Party and Hitler. Its state organisation implemented racial persecution, political repression, expansionary war and genocide; distinct from Nazi doctrine and the dictator's personal entry.",
    ),
    "Estado Novo (Portugal)": (
        "Régimen autoritario portugués de 1933–1974, dirigido por Salazar y posteriormente por Marcelo Caetano. Combinó instituciones corporativas, censura y policía política; el periodo no se limita a la trayectoria personal de Salazar.",
        "Portuguese authoritarian regime of 1933–1974, led by Salazar and later Marcelo Caetano. It combined corporatist institutions, censorship and political policing; the period is not limited to Salazar's personal career.",
    ),
    "Dictadura militar de Chile": (
        "Régimen chileno de 1973–1990 surgido del golpe militar, con Pinochet como figura central. Suspendió la competencia democrática, reprimió a la oposición y realizó reformas de mercado; las etapas deben separar medidas efectivas de justificaciones ideológicas.",
        "Chilean regime of 1973–1990 established by a military coup, with Pinochet as its central figure. It suspended democratic competition, repressed opposition and introduced market reforms; stages must distinguish implemented measures from ideological justifications.",
    ),
    "Gobierno de Alberto Fujimori": (
        "Gobierno peruano de 1990–2000, con una ruptura institucional decisiva en el autogolpe de 1992. La ficha agrupa el periodo para navegación, pero las etapas anterior y posterior al golpe requieren perfiles independientes.",
        "Peruvian government of 1990–2000, with a decisive institutional rupture in the 1992 self-coup. The entry groups the period for navigation, but stages before and after the coup require independent profiles.",
    ),
    "Rusia durante las presidencias de Putin": (
        "Ficha de referencia para las presidencias de Putin: 2000–2008 y desde 2012, separadas por la presidencia de Medvédev. No ofrece un perfil único de todo el periodo; las transformaciones institucionales requieren etapas documentadas.",
        "Reference entry for Putin's presidencies: 2000–2008 and from 2012, separated by Medvedev's presidency. It does not offer a single profile for the whole period; institutional changes require documented stages.",
    ),
    "Turquía durante la presidencia de Erdoğan": (
        "Ficha de referencia para la presidencia iniciada por Erdoğan en 2014. El cambio al sistema presidencial en 2018 constituye una separación institucional importante; no se transfieren automáticamente posiciones entre etapas.",
        "Reference entry for Erdoğan's presidency beginning in 2014. The transition to a presidential system in 2018 is an important institutional dividing point; positions are not automatically transferred between stages.",
    ),
    "Venezuela durante la presidencia de Chávez": (
        "Periodo venezolano de 1999–2013, con cambios constitucionales, económicos e institucionales bajo Chávez. No incluye los gobiernos posteriores de Maduro y no sustituye los perfiles de la persona o del movimiento chavista.",
        "Venezuelan period of 1999–2013, with constitutional, economic and institutional changes under Chávez. It excludes Maduro's subsequent governments and does not replace profiles of the person or the Chavista movement.",
    ),
    "Partido Conservador (Reino Unido)": (
        "Partido político británico de tradición conservadora. Sus programas electorales y gobiernos cambiaron con sus dirigentes y periodos; el perfil de 1979 describe aquel manifiesto, no todas sus actuaciones posteriores.",
        "British political party in the conservative tradition. Its electoral programmes and governments changed across leaders and periods; the 1979 profile describes that manifesto, not all subsequent actions.",
    ),
    "Partido Laborista (Reino Unido)": (
        "Partido británico surgido de la representación del trabajo organizado, con tradiciones socialistas y socialdemócratas. Se distingue del laborismo como tradición y de cada programa o gobierno laborista.",
        "British party originating in organised labour's representation, with socialist and social-democratic traditions. Distinct from labourism as a tradition and from each Labour programme or government.",
    ),
    "Partido Comunista de Gran Bretaña": (
        "Organización comunista británica que existió entre 1920 y 1991. Se distingue de las otras organizaciones comunistas británicas y de la tradición comunista en general; sus etapas requieren documentación propia.",
        "British communist organisation that existed from 1920 to 1991. Distinct from other British communist organisations and the broader communist tradition; its stages require their own documentation.",
    ),
    "Unión Británica de Fascistas": (
        "Organización fascista británica fundada por Oswald Mosley en 1932 y prohibida en 1940. La organización se distingue de Mosley como figura y de sus propuestas doctrinales o campañas concretas.",
        "British fascist organisation founded by Oswald Mosley in 1932 and banned in 1940. The organisation is distinct from Mosley as a figure and from specific doctrinal proposals or campaigns.",
    ),
}


def main():
    path = ROOT / "content/fixtures/13_connected_catalogue.json"
    data = json.loads(path.read_text())
    active = [e for e in data["entities"] if e["status"] != "retired"]
    names = {e["name_es"] for e in active}
    assert set(CORRECTIONS) <= names, set(CORRECTIONS) - names
    ledger = []
    for entity in active:
        correction = CORRECTIONS.get(entity["name_es"])
        if correction:
            entity["description_es"], entity["description_en"] = correction
        ledger.append(
            {
                "entity_uuid": entity["uuid"],
                "name_es": entity["name_es"],
                "decision": "rewrite" if correction else "retain",
                "review": "identity_scope_and_non_circular_definition",
                "score_publication": "Independent source-backed profile required; identity review supplies no numerical answers.",
            }
        )
        if entity["status"] == "draft":
            entity["status"] = "reviewed"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "content/editorial/definition-review.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Definition scope reviewed for {len(active)} identities; {len(CORRECTIONS)} bilingual rewrites, without changing scores"
    )


if __name__ == "__main__":
    main()
