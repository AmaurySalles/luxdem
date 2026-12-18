/**
 * Demo promises of the Logement chapter, as the per-promise pipeline would publish them.
 * Verdicts are illustrative. `[id]` markers cite passages of passages.ts.
 */
import type { MaybeAssessment } from "../types";

export const SUB_TOPICS = [
  { slug: "logements-abordables", name: "Création de logements abordables" },
  { slug: "terrains-a-batir", name: "Terrains à bâtir et aménagement du territoire" },
  { slug: "aides-et-loyers", name: "Aides au logement et loyers" },
  { slug: "relance-construction", name: "Relance du secteur de la construction" },
] as const;

export interface StatementSeed {
  id: number;
  sub: 0 | 1 | 2 | 3;
  title: string;
  text: string;
  page: number;
  instrument: string;
  engagement: "fort" | "moyen" | "faible";
  verifiability: "forte" | "moyenne" | "faible";
  /** null: no verdict passed the automatic source check yet. */
  assessment: MaybeAssessment;
  conclusion: string;
  analysis: string[];
  gaps: string[];
  laws: { number: string; contribution: string }[];
}

export const STATEMENTS: StatementSeed[] = [
  {
    id: 101, sub: 0, page: 41,
    title: "Augmenter fortement le parc de logements abordables",
    text: "Le Gouvernement augmentera fortement l’offre de logements abordables, en location comme en vente, avec les promoteurs publics, les promoteurs sociaux et les communes.",
    instrument: "législation", engagement: "fort", verifiability: "moyenne",
    assessment: "partiellement tenu",
    conclusion: "Le cadre légal pour financer plus de logements abordables est voté [8535-participation], mais le nouveau Pacte logement avec les communes n’est pas encore voté [8589-pacte]. La promesse est donc tenue en partie [coal-101].",
    // One text with blank lines between paragraphs, "#<number>" for laws and grouped
    // citations, as the per-promise verdicts write their analysis
    analysis: [
      "Le projet de loi #8535, voté, fixe la participation financière de l’État aux logements destinés à la location et à la vente abordables [8535-participation; 8535-vente].\n\n" +
        "Le texte déclare aussi le logement abordable d’utilité publique [8535-utilite], ce qui facilite l’acquisition de terrains pour ces projets.\n\n" +
        "Le volet communal passe par le nouveau Pacte logement (#8589), qui fixe des objectifs à l’horizon 2037 [8589-2037]. Ce texte est amendé mais pas encore voté : il reste une intention [coal-101].",
    ],
    gaps: [
      "Aucun texte voté ne fixe de nombre de logements abordables à construire d’ici 2028 [coal-101].",
      "Le volet communal attend le vote du Pacte logement [8589-pacte].",
    ],
    laws: [
      { number: "8535", contribution: "Finance la location et la vente abordables des promoteurs publics et sociaux [8535-participation] [8535-vente]." },
      { number: "8589", contribution: "Fixe les objectifs communaux de logements abordables à l’horizon 2037 [8589-2037]." },
    ],
  },
  {
    id: 102, sub: 0, page: 41,
    title: "Reconnaître le logement abordable d’utilité publique",
    text: "Le Gouvernement fera reconnaître la création de logements abordables comme étant d’utilité publique.",
    instrument: "législation", engagement: "fort", verifiability: "forte",
    assessment: "tenu",
    conclusion: "Le texte voté du projet de loi n° 8535 reconnaît le logement abordable d’utilité publique, comme promis [8535-utilite] [coal-102].",
    analysis: ["La phrase du projet de loi reprend l’engagement presque mot pour mot [8535-utilite]."],
    gaps: [],
    laws: [{ number: "8535", contribution: "Déclare le logement abordable d’utilité publique [8535-utilite]." }],
  },
  {
    id: 103, sub: 0, page: 42,
    title: "Mieux cibler l’attribution des logements sociaux",
    text: "Le Gouvernement permettra aux bailleurs sociaux d’attribuer une part de leurs logements selon le seul revenu du ménage et la taille du logement.",
    instrument: "législation", engagement: "moyen", verifiability: "forte",
    assessment: "tenu",
    conclusion: "Le texte voté autorise les bailleurs sociaux à attribuer une part de leur parc selon le revenu du ménage et la typologie du logement [8535-attribution] [coal-103].",
    analysis: ["La règle s’applique à un pourcentage du parc de chaque bailleur social [8535-attribution]."],
    gaps: [],
    laws: [{ number: "8535", contribution: "Fixe les critères d’attribution d’une part du parc social [8535-attribution]." }],
  },
  {
    id: 104, sub: 0, page: 42,
    title: "Financer les projets des promoteurs sociaux",
    text: "L’État participera au financement des logements locatifs abordables réalisés par les promoteurs sociaux.",
    instrument: "financement", engagement: "fort", verifiability: "moyenne",
    assessment: "tenu",
    conclusion: "Le projet de loi n° 8535, voté, accorde une participation financière aux promoteurs sociaux pour la location abordable [8535-participation] [coal-104].",
    analysis: ["La participation reste soumise aux crédits budgétaires disponibles [8535-participation]."],
    gaps: [],
    laws: [{ number: "8535", contribution: "Crée la participation financière aux promoteurs sociaux [8535-participation]." }],
  },
  {
    id: 105, sub: 0, page: 43,
    title: "Rendre public le registre national des logements abordables",
    text: "Le Gouvernement rendra consultables les données du registre national des logements abordables.",
    instrument: "réglementation", engagement: "moyen", verifiability: "faible",
    assessment: "non vérifiable",
    conclusion: "Le registre existe depuis la loi de 2023 [8535-concepts], mais les documents consultés ne disent pas si ses données sont devenues publiques [coal-105].",
    analysis: ["Une publication des données peut passer par un règlement ou un site web, que LuxDem ne consulte pas encore."],
    gaps: [],
    laws: [],
  },
  {
    id: 106, sub: 0, page: 43,
    title: "Construire des logements abordables adaptés au climat",
    text: "Le Gouvernement soutiendra des logements abordables innovants et résilients au changement climatique.",
    instrument: "financement", engagement: "moyen", verifiability: "faible",
    assessment: "partiellement tenu",
    conclusion: "Le texte voté prévoit une aide de l’État pour les logements abordables résilients au changement climatique [8535-resilient], mais sans critère ni objectif chiffré [coal-106].",
    analysis: ["Le texte ouvre la participation financière aux logements innovants [8535-resilient]."],
    gaps: ["Aucun texte ne définit ce qu’est un logement « résilient » [coal-106]."],
    laws: [{ number: "8535", contribution: "Ouvre la participation financière aux logements résilients [8535-resilient]." }],
  },
  {
    id: 107, sub: 1, page: 44,
    title: "Renouveler le Pacte logement avec les communes",
    text: "Le Gouvernement renouvellera le Pacte logement pour aider les communes à créer des logements abordables et à mobiliser leurs terrains.",
    instrument: "législation", engagement: "fort", verifiability: "forte",
    assessment: "en cours",
    conclusion: "Le nouveau Pacte logement est déposé et amendé [8589-pacte], mais pas encore voté. La promesse est en cours [coal-107].",
    analysis: [
      "Le projet de loi n° 8589 crée un programme de coopération entre l’État et les communes, avec trois objectifs [8589-pacte].",
      "Il fixe des objectifs à l’horizon 2037 [8589-2037], au-delà de la fin du mandat en 2028.",
    ],
    gaps: ["Le texte doit encore être voté puis publié [8589-pacte]."],
    laws: [{ number: "8589", contribution: "Crée le nouveau Pacte logement État-communes [8589-pacte] [8589-2037]." }],
  },
  {
    id: 108, sub: 1, page: 44,
    title: "Mobiliser les terrains et logements inoccupés",
    text: "Le Gouvernement mobilisera le potentiel foncier et résidentiel existant, notamment les terrains constructibles et les logements vides.",
    instrument: "législation", engagement: "moyen", verifiability: "moyenne",
    assessment: "en cours",
    conclusion: "Seul le Pacte logement, pas encore voté, vise la mobilisation du potentiel foncier existant [8589-pacte] [coal-108].",
    analysis: ["La mobilisation du foncier est l’un des trois objectifs du Pacte [8589-pacte]."],
    gaps: ["Aucun texte voté ne traite des logements vides [coal-108]."],
    laws: [{ number: "8589", contribution: "Fait de la mobilisation du foncier un objectif du Pacte [8589-pacte]." }],
  },
  {
    id: 109, sub: 1, page: 45,
    title: "Simplifier les plans d’aménagement particulier",
    text: "Le Gouvernement simplifiera et accélérera les procédures d’aménagement communal, en particulier les plans d’aménagement particulier (PAP).",
    instrument: "législation", engagement: "fort", verifiability: "moyenne",
    assessment: "partiellement tenu",
    conclusion: "Le texte voté permet de modifier un PAP de façon ponctuelle [8481-pap], mais ne réduit pas les délais des autres procédures [coal-109].",
    analysis: ["La modification ponctuelle évite de refaire toute la procédure [8481-pap]."],
    gaps: ["Aucun délai maximal d’instruction n’est fixé [coal-109]."],
    laws: [{ number: "8481", contribution: "Crée la modification ponctuelle d’un PAP [8481-pap]." }],
  },
  {
    id: 110, sub: 1, page: 45,
    title: "Taxer les terrains constructibles non bâtis",
    text: "Le Gouvernement introduira un impôt national sur la mobilisation des terrains constructibles non bâtis.",
    instrument: "législation", engagement: "fort", verifiability: "forte",
    assessment: "sans suite",
    conclusion: "Aucun projet de loi déposé depuis l’entrée en fonction du Gouvernement ne crée cet impôt [coal-110].",
    analysis: [],
    gaps: ["Promesse législative sans texte déposé [coal-110]."],
    laws: [],
  },
  {
    id: 111, sub: 1, page: 46,
    title: "Accélérer les autorisations de bâtir",
    text: "Le Gouvernement accélérera la délivrance des autorisations de bâtir.",
    instrument: "législation", engagement: "moyen", verifiability: "moyenne",
    assessment: "en cours",
    conclusion: "La réforme de l’aménagement communal est votée [8481-pap], mais le texte sur les délais d’autorisation n’est pas encore publié [coal-111].",
    analysis: [],
    gaps: [],
    laws: [{ number: "8481", contribution: "Allège une partie de la procédure d’aménagement [8481-pap]." }],
  },
  {
    id: 112, sub: 1, page: 46,
    title: "Créer des zones prioritaires de logement",
    text: "Le Gouvernement désignera des zones prioritaires d’habitat dans le programme directeur d’aménagement du territoire.",
    instrument: "réglementation", engagement: "moyen", verifiability: "faible",
    assessment: null, // verdict à venir: its verdict has not passed the source check yet
    conclusion: "Les documents consultés ne permettent pas de dire si ces zones ont été désignées : cela passe par un plan sectoriel, pas par une loi [coal-112].",
    analysis: [],
    gaps: [],
    laws: [],
  },
  {
    id: 113, sub: 2, page: 47,
    title: "Simplifier les aides individuelles au logement",
    text: "Le Gouvernement rendra les aides individuelles au logement plus simples et plus accessibles.",
    instrument: "législation", engagement: "fort", verifiability: "moyenne",
    assessment: "tenu",
    conclusion: "Le projet de loi n° 8532, publié, simplifie les aides individuelles au logement [8532-simple] et limite les remboursements d’aides perçues à tort [8532-recette] [coal-113].",
    analysis: [
      "Le texte poursuit l’objectif de 2023 : une législation plus claire et moins complexe [8532-simple].",
      "Il réduit les cas où les ménages doivent rembourser une aide : ces remboursements ont rapporté environ 500 000 euros en 2024 [8532-recette].",
      "Le projet de loi n° 8548 doit ensuite créer une administration dédiée [8548-admin], mais il n’est que déposé.",
    ],
    gaps: [],
    laws: [
      { number: "8532", contribution: "Simplifie les aides et leurs remboursements [8532-simple] [8532-recette]." },
      { number: "8548", contribution: "Crée une administration dédiée aux aides [8548-admin]." },
    ],
  },
  {
    id: 114, sub: 2, page: 47,
    title: "Créer une administration des aides au logement",
    text: "Le Gouvernement transformera le Service des aides au logement en une administration à part entière.",
    instrument: "institution", engagement: "fort", verifiability: "forte",
    assessment: "en cours",
    conclusion: "Le projet de loi n° 8548 crée cette administration [8548-admin], mais il est seulement déposé [coal-114].",
    analysis: ["Le Service des aides au logement a versé 436 millions d’euros d’aides de 2015 à 2024 [8548-436]."],
    gaps: ["Le texte doit encore être amendé, voté et publié."],
    laws: [{ number: "8548", contribution: "Institue l’Administration des aides individuelles au logement [8548-admin]." }],
  },
  {
    id: 115, sub: 2, page: 48,
    title: "Élargir la subvention de loyer",
    text: "Le Gouvernement élargira la subvention de loyer à davantage de ménages à faible revenu.",
    instrument: "législation", engagement: "fort", verifiability: "moyenne",
    assessment: "partiellement tenu",
    conclusion: "Les textes publiés revoient les conditions de la subvention de loyer [8532-loyer], mais n’indiquent pas combien de ménages en plus y ont droit [coal-115].",
    analysis: ["La subvention vise les ménages à faible revenu qui louent sur le marché privé [8532-loyer]."],
    gaps: ["Aucun document consulté ne chiffre l’élargissement [coal-115]."],
    laws: [
      { number: "8532", contribution: "Revoit les conditions de la subvention de loyer [8532-loyer]." },
      { number: "8463", contribution: "Ajuste la subvention de loyer [8532-loyer]." },
    ],
  },
  {
    id: 116, sub: 2, page: 48,
    title: "Soutenir les ménages modestes face au coût de la vie",
    text: "Le Gouvernement renforcera le soutien aux ménages à revenus modestes face à la hausse du coût de la vie.",
    instrument: "législation", engagement: "fort", verifiability: "moyenne",
    assessment: "tenu",
    conclusion: "Le projet de loi n° 8716, voté, crée un complément vie chère ciblé [8716-cvc] avec un barème dégressif [8716-filet] [coal-116].",
    analysis: [],
    gaps: [],
    laws: [{ number: "8716", contribution: "Crée le complément vie chère [8716-cvc] [8716-filet]." }],
  },
  {
    id: 117, sub: 2, page: 49,
    title: "Mieux protéger les locataires à l’état des lieux",
    text: "Le Gouvernement clarifiera les règles de l’état des lieux et de la restitution de la garantie locative.",
    instrument: "législation", engagement: "moyen", verifiability: "forte",
    assessment: "tenu",
    conclusion: "La loi du 23 juillet 2024 ajoute une règle sur la comparaison des états des lieux en fin de bail [loi-2024-07-23] [8535-edl] [coal-117].",
    analysis: [
      "La loi sur le bail impose déjà un état des lieux écrit et contradictoire à l’entrée [bail-2006-art5].",
      "Sans état des lieux, le locataire reste présumé avoir reçu le logement en bon état [code-civil-1731]. Aucun texte ne change cette présomption.",
    ],
    gaps: [],
    laws: [{ number: "7642", contribution: "Insère le paragraphe 2bis sur les états des lieux [loi-2024-07-23]." }],
  },
  {
    id: 118, sub: 2, page: 49,
    title: "Mieux encadrer le niveau des loyers",
    text: "Le Gouvernement réformera le calcul du capital investi qui sert à plafonner les loyers.",
    instrument: "législation", engagement: "fort", verifiability: "moyenne",
    assessment: "partiellement tenu",
    conclusion: "Le texte voté précise le calcul du capital investi en cas de vente [8535-capital], mais pas le plafond de loyer lui-même [coal-118].",
    analysis: [],
    gaps: ["Le taux du plafond reste inchangé dans les textes consultés [coal-118]."],
    laws: [{ number: "8535", contribution: "Précise le capital investi réévalué et décoté [8535-capital]." }],
  },
  {
    id: 119, sub: 3, page: 53,
    title: "Verser plus vite les subventions aux entreprises",
    text: "Le Gouvernement s’assurera que les entreprises reçoivent les subventions de l’État dans un délai bref, en commençant par le photovoltaïque.",
    instrument: "législation", engagement: "moyen", verifiability: "moyenne",
    assessment: "en cours",
    conclusion: "Le préfinancement est prévu pour le photovoltaïque [8463-prefinancement], mais les autres subventions attendent encore un texte [coal-119].",
    analysis: [],
    gaps: [],
    laws: [{ number: "8463", contribution: "Crée le préfinancement des installations photovoltaïques [8463-prefinancement]." }],
  },
  {
    id: 120, sub: 3, page: 53,
    title: "Soutenir la rénovation énergétique des logements",
    text: "Le Gouvernement renforcera les aides à la rénovation énergétique des logements existants.",
    instrument: "financement", engagement: "fort", verifiability: "moyenne",
    assessment: "en cours",
    conclusion: "Le projet de loi n° 8585 crée un régime d’aides à la rénovation énergétique [8585-renovation], mais il est seulement déposé [coal-120].",
    analysis: ["Le régime couvre la rénovation durable et les énergies renouvelables [8585-renovation]."],
    gaps: [],
    laws: [{ number: "8585", contribution: "Crée le régime d’aides à la rénovation [8585-renovation]." }],
  },
  {
    id: 121, sub: 3, page: 54,
    title: "Relancer les ventes en l’état futur d’achèvement",
    text: "Le Gouvernement adaptera la loi pour relancer les ventes de logements en l’état futur d’achèvement.",
    instrument: "législation", engagement: "moyen", verifiability: "moyenne",
    assessment: "sans suite",
    conclusion: "Aucun projet de loi déposé depuis l’entrée en fonction du Gouvernement ne traite de la vente en l’état futur d’achèvement [coal-121].",
    analysis: [],
    gaps: ["Promesse législative sans texte déposé [coal-121]."],
    laws: [],
  },
  {
    id: 122, sub: 3, page: 54,
    title: "Réduire les frais d’achat d’un premier logement",
    text: "Le Gouvernement allègera les frais d’acquisition pour les personnes qui achètent leur premier logement.",
    instrument: "financement", engagement: "fort", verifiability: "moyenne",
    assessment: null, // verdict à venir: its verdict has not passed the source check yet
    conclusion: "Cette mesure passe par le budget et la fiscalité, que les documents consultés ne couvrent pas encore [coal-122].",
    analysis: [],
    gaps: [],
    laws: [],
  },
  {
    id: 123, sub: 3, page: 55,
    title: "Soutenir le secteur de la construction pendant la crise",
    text: "Le Gouvernement prendra des mesures pour soutenir le secteur de la construction face à la chute de l’activité.",
    instrument: "autre", engagement: "moyen", verifiability: "faible",
    assessment: "partiellement tenu",
    conclusion: "L’État finance des projets abordables [8535-participation] et le marché repart en 2024 [onh-16], mais aucune mesure votée ne vise directement les entreprises du secteur [coal-123].",
    analysis: [
      "Au deuxième trimestre 2023, les prix des logements baissent de 6,4 % sur un an [onh-14] ; la tendance s’inverse au deuxième trimestre 2024 [onh-16].",
      "L’activité sur les biens existants progresse encore au troisième trimestre 2024 [onh-ra12] et revient aux niveaux d’avant la crise [onh-17].",
      "Les participations de l’État aux logements abordables soutiennent indirectement la construction [8535-participation].",
    ],
    gaps: ["Aucun texte voté ne vise les entreprises de construction elles-mêmes [coal-123]."],
    laws: [{ number: "8535", contribution: "Finance des projets abordables, donc des chantiers [8535-participation]." }],
  },
  {
    id: 124, sub: 3, page: 55,
    title: "Créer une garantie locative publique",
    text: "Le Gouvernement créera une garantie locative de l’État pour les ménages qui ne peuvent pas avancer la caution.",
    instrument: "législation", engagement: "moyen", verifiability: "forte",
    assessment: "sans suite",
    conclusion: "Aucun projet de loi déposé ne crée de garantie locative publique [coal-124].",
    analysis: [],
    gaps: ["Promesse législative sans texte déposé [coal-124]."],
    laws: [],
  },
];
