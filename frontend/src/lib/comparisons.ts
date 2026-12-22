import type { Locale } from './seo';

/**
 * Comparisons with a page of their own. Only these are built and listed in the sitemap: the
 * catalogue has a quarter of a million possible pairs and almost nobody looks for most of them.
 */
interface ComparedEntity extends Record<Locale, string> {
  uuid: string;
}

export const COMPARISON_GROUPS = ['ideologias', 'partidos', 'figuras', 'regimenes'] as const;
export type ComparisonGroup = (typeof COMPARISON_GROUPS)[number];

export interface CuratedComparison {
  group: ComparisonGroup;
  a: ComparedEntity;
  b: ComparedEntity;
  slug: Record<Locale, string>;
}

/** Short names, the ones people type in a search engine. */
const ENTITIES = {
  comunismo: { uuid: '8efd5d831e3e4877be5a9ca2939d11c9', es: 'Comunismo', en: 'Communism' },
  socialismo: { uuid: '949cf24dded943b8916a3a64f634d122', es: 'Socialismo', en: 'Socialism' },
  socialdemocracia: { uuid: '71be5ab5a5db43b3a01fdf950e3c0343', es: 'Socialdemocracia', en: 'Social Democracy' },
  socialismoDemocratico: {
    uuid: '87ee37d5aa595d0e96139c3e80f68eca',
    es: 'Socialismo democrático',
    en: 'Democratic socialism',
  },
  liberalismo: { uuid: 'efeb4048855a4603bfd7b613836429b9', es: 'Liberalismo', en: 'Liberalism' },
  conservadurismo: { uuid: '593f77720afc492d9197e444fc250090', es: 'Conservadurismo', en: 'Conservatism' },
  liberalismoClasico: {
    uuid: '2163d169953f477dab185a9cd9c4dd16',
    es: 'Liberalismo clásico',
    en: 'Classical Liberalism',
  },
  neoliberalismo: { uuid: 'e0f7a5275dde45a5b3dd627bee5fa68d', es: 'Neoliberalismo', en: 'Neoliberalism' },
  libertarismo: { uuid: '178fa0e58cdc4a15a3ebd9fc4ba91e2a', es: 'Libertarismo', en: 'Libertarianism' },
  anarquismo: { uuid: 'c7b1104d9dee40b8bc2ffccf18c1895f', es: 'Anarquismo', en: 'Anarchism' },
  fascismo: { uuid: 'e45ea7c00edb4765847b8dbd27a8af68', es: 'Fascismo', en: 'Fascism' },
  nacionalsocialismo: { uuid: '7bcabb1f749756879a2bab64e8237938', es: 'Nacionalsocialismo', en: 'National Socialism' },
  falangismo: { uuid: '398bef77d1e14a7fa456333d6c664cd0', es: 'Falangismo', en: 'Falangism' },
  franquismo: { uuid: '400403eab0bb453c8bae55dcaeabf1c0', es: 'Franquismo', en: 'Francoism' },
  anarcocapitalismo: { uuid: 'c7db9a07c3e64a38939332a6559072a4', es: 'Anarcocapitalismo', en: 'Anarcho-capitalism' },
  minarquismo: { uuid: 'a7ebed17737d42d29bf3080bdeb69f62', es: 'Minarquismo', en: 'Minarchism' },
  anarcocomunismo: { uuid: '47ba56c7c24a5e5daf6504d649c5ba64', es: 'Anarcocomunismo', en: 'Anarcho-communism' },
  marxismo: { uuid: '9686b2abad784336b5cacb92590a89a8', es: 'Marxismo', en: 'Marxism' },
  leninismo: { uuid: '364a8aadf64d4e0d887f92bd659a9ec6', es: 'Leninismo', en: 'Leninism' },
  estalinismo: { uuid: '180d0dfb05804bec837ef74e151b8f46', es: 'Estalinismo', en: 'Stalinism' },
  trotskismo: { uuid: '6e81d1e9168045409d29c23c6f3bf505', es: 'Trotskismo', en: 'Trotskyism' },
  maoismo: { uuid: 'e1c8cc5ef8e44093866092724fd1daa3', es: 'Maoísmo', en: 'Maoism' },
  keynesianismo: { uuid: '8a0ed241d2994aac924852f2f80d2667', es: 'Keynesianismo', en: 'Keynesianism' },
  escuelaAustriaca: { uuid: '4220bec9c63055b69b2f7d25b8a4abb6', es: 'Escuela austriaca', en: 'Austrian School' },
  proteccionismo: { uuid: '1ebef8089b7155e1a02e595a68bc0402', es: 'Proteccionismo', en: 'Protectionism' },
  librecambismo: { uuid: '57c94aa2cc6e5aea90d105dbfdc5a39e', es: 'Librecambismo', en: 'Free trade' },
  federalismo: { uuid: 'b1239c81007c4391ae27bde40cd6f4eb', es: 'Federalismo', en: 'Federalism' },
  confederalismo: { uuid: '4da986c1a85d46d1932f09967d18f25c', es: 'Confederalismo', en: 'Confederalism' },
  monarquismo: { uuid: 'c1f680b16da84cf095f376a57909a06f', es: 'Monarquismo', en: 'Monarchism' },
  republicanismo: { uuid: '1900cc02e65c471daae3cc763ff3b684', es: 'Republicanismo', en: 'Republicanism' },
  nacionalismo: { uuid: '1b3ad437573c48099fe0857b27ba9f4e', es: 'Nacionalismo', en: 'Nationalism' },
  cosmopolitismo: { uuid: '38d8aa4513d14badaa8cb8f97673a8dd', es: 'Cosmopolitismo', en: 'Cosmopolitanism' },
  globalismo: { uuid: 'ce8d0824707147d792e5075f442897a1', es: 'Globalismo', en: 'Globalism' },
  soberanismo: { uuid: 'b58b413400f24af3a2406ec951180aff', es: 'Soberanismo', en: 'Sovereignism' },
  europeismo: { uuid: 'c8143d5a579446a4aed9886f967c5415', es: 'Europeísmo', en: 'Europeanism' },
  euroescepticismo: { uuid: 'e533e202f75a416384fb6390c183152a', es: 'Euroescepticismo', en: 'Euroscepticism' },
  democraciaCristiana: {
    uuid: '951a15cf38fe468da9e1ac9796cbea25',
    es: 'Democracia cristiana',
    en: 'Christian Democracy',
  },
  neoconservadurismo: { uuid: '439cd736ffb54b13a37294a825ffd6e2', es: 'Neoconservadurismo', en: 'Neoconservatism' },
  populismo: { uuid: 'dfc647438106484180154aa954e309ef', es: 'Populismo', en: 'Populism' },
  tecnocracia: { uuid: '5b4e7a102f8d4a1b9c3e8d5f6a7b8c9d', es: 'Tecnocracia', en: 'Technocracy' },
  psoe: { uuid: 'b30c1b751d5d55d5a0d86cf031087d01', es: 'PSOE', en: 'PSOE' },
  pp: { uuid: 'e0dd1e362c7554dfae9efb1342ccd3e7', es: 'PP', en: 'PP' },
  vox: { uuid: '8f5a107eae895c1989c418e57e6c8050', es: 'Vox', en: 'Vox' },
  sumar: { uuid: '13e07d977b425e8da780e8a7200b59f8', es: 'Sumar', en: 'Sumar' },
  podemos: { uuid: '417a1d06428a5f30840caf51d0ee5d20', es: 'Podemos', en: 'Podemos' },
  iu: { uuid: '37654dd84a685b1ea9389d1827bfc1ae', es: 'IU', en: 'IU' },
  salf: { uuid: '30b02e3126b25417bef19966f49a883f', es: 'SALF', en: 'SALF' },
  ciudadanos: { uuid: '95a9da84f2295095af981748201b836f', es: 'Ciudadanos', en: 'Ciudadanos' },
  erc: { uuid: 'f18034488c905c0587445b0a26ef1507', es: 'ERC', en: 'ERC' },
  junts: { uuid: 'f55c4bb5756855c4badaa6e90af5f4e8', es: 'Junts', en: 'Junts' },
  pnv: { uuid: 'b6dcb90701955ba3ac1d83532ef84e8f', es: 'PNV', en: 'PNV' },
  ehBildu: { uuid: '3a3342fc70a85c0e920f74846fefde05', es: 'EH Bildu', en: 'EH Bildu' },
  ccoo: { uuid: '3648f846b8365493b3b26540474ab3af', es: 'CCOO', en: 'CCOO' },
  ugt: { uuid: 'ca3f63a32ba05944a6e66dd9985d1a5e', es: 'UGT', en: 'UGT' },
  partidoDemocrata: { uuid: 'c2753aab2315577c97fc173e563d0df6', es: 'Partido Demócrata', en: 'Democratic Party' },
  partidoRepublicano: { uuid: '09af76b0031358ecabe25b0e1a953e90', es: 'Partido Republicano', en: 'Republican Party' },
  partidoLaborista: { uuid: '4aaca407a3445f19807c5198a45cc383', es: 'Partido Laborista', en: 'Labour Party' },
  partidoConservador: { uuid: '9db2b0824911595f8b346a9f8332b480', es: 'Partido Conservador', en: 'Conservative Party' },
  cdu: { uuid: '6997ce6bbf4e5495aee3ad9c4af98eb0', es: 'CDU', en: 'CDU' },
  spd: { uuid: 'e8650c81e3f0540eb4f8a8690faba213', es: 'SPD', en: 'SPD' },
  afd: { uuid: '8a3c26688cd158d2bb58fb8a127bdea9', es: 'AfD', en: 'AfD' },
  agrupacionNacional: { uuid: 'b4af9c018ea05b47bb9f8c09135b6a8c', es: 'Agrupación Nacional', en: 'National Rally' },
  laFranciaInsumisa: { uuid: '2740606f69a95c5581fb5b1da747015e', es: 'La Francia Insumisa', en: 'La France Insoumise' },
  pedroSanchez: { uuid: '832ae05bd3fb588da20fbd6f05448307', es: 'Pedro Sánchez', en: 'Pedro Sánchez' },
  feijoo: { uuid: 'd69f694d4d7956809fb9383164211e4e', es: 'Feijóo', en: 'Feijóo' },
  abascal: { uuid: 'd477972721af50d9b5909e55ea9b1574', es: 'Abascal', en: 'Abascal' },
  ayuso: { uuid: '7a73b59a4a395bd4988ab658a47f4af0', es: 'Ayuso', en: 'Ayuso' },
  yolandaDiaz: { uuid: 'ee9bbb99415a58058beadcb482b3f87b', es: 'Yolanda Díaz', en: 'Yolanda Díaz' },
  ireneMontero: { uuid: '9eb0fd94de955ccfb4cda0a8fba6b4cd', es: 'Irene Montero', en: 'Irene Montero' },
  pabloIglesias: { uuid: '375b04fc8bb75edaadc7965d33f8b682', es: 'Pablo Iglesias', en: 'Pablo Iglesias' },
  inigoErrejon: { uuid: 'ca31e74e9ccd5b6db5ed18c1d7131969', es: 'Íñigo Errejón', en: 'Íñigo Errejón' },
  felipeGonzalez: { uuid: '5fa9826273b55038a11a5fe21cb27f9a', es: 'Felipe González', en: 'Felipe González' },
  joseMariaAznar: { uuid: '11738c5292cd51b2a6db50942b053598', es: 'José María Aznar', en: 'José María Aznar' },
  zapatero: { uuid: 'e6400cdbe7e95f2fa2cddaf191e89bd4', es: 'Zapatero', en: 'Zapatero' },
  marianoRajoy: { uuid: 'f73a46a5c8be598e99f73a83fd4bf7b4', es: 'Mariano Rajoy', en: 'Mariano Rajoy' },
  margaretThatcher: { uuid: '81b2569c34a557b49aeb70f6790b15d8', es: 'Margaret Thatcher', en: 'Margaret Thatcher' },
  ronaldReagan: { uuid: '7e781f71084a54578b07643c2058d785', es: 'Ronald Reagan', en: 'Ronald Reagan' },
  vladimirLenin: { uuid: 'cfd527f4bf195f7fb1db794c37aa04b8', es: 'Vladímir Lenin', en: 'Vladimir Lenin' },
  josephStalin: { uuid: '75827532c5ee5e7a825711970eda22d9', es: 'Joseph Stalin', en: 'Joseph Stalin' },
  adolfHitler: { uuid: 'ceab605665615d1c9131432fcc4298b6', es: 'Adolf Hitler', en: 'Adolf Hitler' },
  hugoChavez: { uuid: '43edee0799b552388ca2e1941d91828a', es: 'Hugo Chávez', en: 'Hugo Chávez' },
  fidelCastro: { uuid: '24b17ffe9b415610b497504b5e33f4dc', es: 'Fidel Castro', en: 'Fidel Castro' },
  alemaniaNazi: { uuid: '1b8bac10f22f5b8b99006e059dcee12d', es: 'Alemania nazi', en: 'Nazi Germany' },
  italiaFascista: { uuid: '64378487f31551759a252a85310b8986', es: 'Italia fascista', en: 'Fascist Italy' },
  urssDeStalin: { uuid: 'd7918f7472b85902b7861483c97b410d', es: 'URSS de Stalin', en: 'Stalin’s USSR' },
  dictaduraFranquista: {
    uuid: 'ccd9c76ed132513c98ad67217d77df26',
    es: 'Dictadura franquista',
    en: 'Francoist dictatorship',
  },
  segundaRepublica: {
    uuid: '6954176ef09454059eb0f961cd29f106',
    es: 'Segunda República',
    en: 'Second Spanish Republic',
  },
  estadoNovoPortugues: {
    uuid: '346f2d911ebd5e3aa3c45608c1909ab4',
    es: 'Estado Novo portugués',
    en: 'Portuguese Estado Novo',
  },
  cubaDeCastro: { uuid: 'f287f5458642584eb0b2c21982744f62', es: 'Cuba de Castro', en: 'Castro’s Cuba' },
  venezuelaDeChavez: { uuid: '177f360363f0553daeb6bc870d97324a', es: 'Venezuela de Chávez', en: 'Chávez’s Venezuela' },
  chinaDeMao: { uuid: '630744d7e50051518a8665c40120bf86', es: 'China de Mao', en: 'Mao’s China' },
  chinaDeDeng: { uuid: '7e87245dc91a5dc4942861e0c2fa5c2b', es: 'China de Deng', en: 'Deng’s China' },
  dictaduraDePinochet: {
    uuid: 'ea99664ec8f657a1895adfd5a36ece84',
    es: 'Dictadura de Pinochet',
    en: 'Pinochet’s dictatorship',
  },
  juntaMilitarArgentina: {
    uuid: 'f7e1c1dba1ec5f08b37a2649d7d9e906',
    es: 'Junta Militar argentina',
    en: 'Argentine military junta',
  },
} satisfies Record<string, ComparedEntity>;

const slugPart = (name: string) =>
  name
    .replace('’s', '')
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

const pair = (group: ComparisonGroup, a: ComparedEntity, b: ComparedEntity): CuratedComparison => ({
  group,
  a,
  b,
  slug: { es: `${slugPart(a.es)}-vs-${slugPart(b.es)}`, en: `${slugPart(a.en)}-vs-${slugPart(b.en)}` },
});

export const COMPARISONS: CuratedComparison[] = [
  pair('ideologias', ENTITIES.comunismo, ENTITIES.socialismo),
  pair('ideologias', ENTITIES.socialismo, ENTITIES.socialdemocracia),
  pair('ideologias', ENTITIES.socialdemocracia, ENTITIES.socialismoDemocratico),
  pair('ideologias', ENTITIES.liberalismo, ENTITIES.conservadurismo),
  pair('ideologias', ENTITIES.liberalismo, ENTITIES.socialdemocracia),
  pair('ideologias', ENTITIES.liberalismoClasico, ENTITIES.neoliberalismo),
  pair('ideologias', ENTITIES.liberalismo, ENTITIES.libertarismo),
  pair('ideologias', ENTITIES.comunismo, ENTITIES.anarquismo),
  pair('ideologias', ENTITIES.comunismo, ENTITIES.fascismo),
  pair('ideologias', ENTITIES.fascismo, ENTITIES.nacionalsocialismo),
  pair('ideologias', ENTITIES.falangismo, ENTITIES.franquismo),
  pair('ideologias', ENTITIES.anarcocapitalismo, ENTITIES.minarquismo),
  pair('ideologias', ENTITIES.anarcocomunismo, ENTITIES.anarcocapitalismo),
  pair('ideologias', ENTITIES.marxismo, ENTITIES.leninismo),
  pair('ideologias', ENTITIES.estalinismo, ENTITIES.trotskismo),
  pair('ideologias', ENTITIES.maoismo, ENTITIES.estalinismo),
  pair('ideologias', ENTITIES.keynesianismo, ENTITIES.escuelaAustriaca),
  pair('ideologias', ENTITIES.proteccionismo, ENTITIES.librecambismo),
  pair('ideologias', ENTITIES.federalismo, ENTITIES.confederalismo),
  pair('ideologias', ENTITIES.monarquismo, ENTITIES.republicanismo),
  pair('ideologias', ENTITIES.nacionalismo, ENTITIES.cosmopolitismo),
  pair('ideologias', ENTITIES.globalismo, ENTITIES.soberanismo),
  pair('ideologias', ENTITIES.europeismo, ENTITIES.euroescepticismo),
  pair('ideologias', ENTITIES.democraciaCristiana, ENTITIES.socialdemocracia),
  pair('ideologias', ENTITIES.conservadurismo, ENTITIES.neoconservadurismo),
  pair('ideologias', ENTITIES.populismo, ENTITIES.tecnocracia),
  pair('partidos', ENTITIES.psoe, ENTITIES.pp),
  pair('partidos', ENTITIES.pp, ENTITIES.vox),
  pair('partidos', ENTITIES.psoe, ENTITIES.vox),
  pair('partidos', ENTITIES.psoe, ENTITIES.sumar),
  pair('partidos', ENTITIES.sumar, ENTITIES.podemos),
  pair('partidos', ENTITIES.podemos, ENTITIES.iu),
  pair('partidos', ENTITIES.vox, ENTITIES.salf),
  pair('partidos', ENTITIES.pp, ENTITIES.ciudadanos),
  pair('partidos', ENTITIES.erc, ENTITIES.junts),
  pair('partidos', ENTITIES.pnv, ENTITIES.ehBildu),
  pair('partidos', ENTITIES.ccoo, ENTITIES.ugt),
  pair('partidos', ENTITIES.partidoDemocrata, ENTITIES.partidoRepublicano),
  pair('partidos', ENTITIES.partidoLaborista, ENTITIES.partidoConservador),
  pair('partidos', ENTITIES.cdu, ENTITIES.spd),
  pair('partidos', ENTITIES.cdu, ENTITIES.afd),
  pair('partidos', ENTITIES.agrupacionNacional, ENTITIES.laFranciaInsumisa),
  pair('figuras', ENTITIES.pedroSanchez, ENTITIES.feijoo),
  pair('figuras', ENTITIES.pedroSanchez, ENTITIES.abascal),
  pair('figuras', ENTITIES.feijoo, ENTITIES.abascal),
  pair('figuras', ENTITIES.ayuso, ENTITIES.feijoo),
  pair('figuras', ENTITIES.yolandaDiaz, ENTITIES.ireneMontero),
  pair('figuras', ENTITIES.pabloIglesias, ENTITIES.inigoErrejon),
  pair('figuras', ENTITIES.felipeGonzalez, ENTITIES.joseMariaAznar),
  pair('figuras', ENTITIES.zapatero, ENTITIES.marianoRajoy),
  pair('figuras', ENTITIES.margaretThatcher, ENTITIES.ronaldReagan),
  pair('figuras', ENTITIES.vladimirLenin, ENTITIES.josephStalin),
  pair('figuras', ENTITIES.adolfHitler, ENTITIES.josephStalin),
  pair('figuras', ENTITIES.hugoChavez, ENTITIES.fidelCastro),
  pair('regimenes', ENTITIES.alemaniaNazi, ENTITIES.italiaFascista),
  pair('regimenes', ENTITIES.alemaniaNazi, ENTITIES.urssDeStalin),
  pair('regimenes', ENTITIES.dictaduraFranquista, ENTITIES.segundaRepublica),
  pair('regimenes', ENTITIES.dictaduraFranquista, ENTITIES.estadoNovoPortugues),
  pair('regimenes', ENTITIES.cubaDeCastro, ENTITIES.venezuelaDeChavez),
  pair('regimenes', ENTITIES.chinaDeMao, ENTITIES.chinaDeDeng),
  pair('regimenes', ENTITIES.dictaduraDePinochet, ENTITIES.juntaMilitarArgentina),
];

/** Finds a comparison by its address in either language. */
export const findComparison = (slug: string): CuratedComparison | undefined =>
  COMPARISONS.find(comparison => comparison.slug.es === slug || comparison.slug.en === slug);

export const comparisonsOf = (uuid: string): CuratedComparison[] =>
  COMPARISONS.filter(({ a, b }) => a.uuid === uuid || b.uuid === uuid);
