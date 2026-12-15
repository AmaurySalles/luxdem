/**
 * Passages of the demo data. Law, ONH and Legilux quotes are verbatim, copied from the repo's
 * eval sets (eval/gold_set.json, eval/questions/etat_des_lieux.yaml). Coalition passages
 * restate the promise in LuxDem's words, except `coal-119` (quoted in bill 8463).
 */
import type { Passage } from "../types";

const chd = (n: string) => `https://www.chd.lu/fr/dossier/${n}`;
const ONH_URL = "https://logement.public.lu/fr/observatoire-habitat.html";
const LEGILUX = "https://legilux.public.lu";

const dossier = (id: string, n: string, quote: string, page: number | null = null): Passage => ({
  id,
  kind: "dossier",
  document_title: `Projet de loi n° ${n}, document de dépôt`,
  official_url: chd(n),
  page,
  quote,
});

const onh = (id: string, title: string, quote: string, page: number | null = null): Passage => ({
  id,
  kind: "onh",
  document_title: `Observatoire de l’habitat · ${title}`,
  official_url: ONH_URL,
  page,
  quote,
});

export const LAW_PASSAGES: Passage[] = [
  dossier("8535-utilite", "8535", "Il est retenu dorénavant que le logement abordable est d'utilité publique.", 4),
  dossier("8535-concepts", "8535", "En même temps, les auteurs de la Loi ont introduit des concepts nouveaux, dont inter alia ceux de bailleur social, de bail abordable, de la compensation de service public et de registre national des logements abordables (ci-après le « RENLA »).", 3),
  dossier("8535-participation", "8535", "(1) Une participation financière est accordée au promoteur social pour la réalisation de logements destinés à la location abordable, sous réserve des crédits budgétaires disponibles.", 18),
  dossier("8535-vente", "8535", "(1) Une participation financière est accordée au promoteur public pour la réalisation de logements destinés à la vente abordable, sous réserve des crédits budgétaires disponibles.", 21),
  dossier("8535-resilient", "8535", "- 2° la participation financière de l'État à la réalisation de logements innovateurs destinés à la location abordable et de logements abordables résilients au changement climatique ;", 9),
  dossier("8535-attribution", "8535", "Il est rappelé que dans ces cas, lors de l'attribution du logement, le bailleur social est autorisé - pour le pourcentage indiqué des logements de son parc - à prendre en considération uniquement les critères de revenu de la communauté domestique et de correspondance typologique du logement.", 12),
  dossier("8535-capital", "8535", "Toutefois, en cas d'aliénation à titre onéreux, le prix d'acquisition indiqué dans l'acte authentique translatif de propriété, et les frais de l'acte, sont présumés correspondre au jour de la signature de l'acte au capital investi, réévalué et décoté.", 31),
  dossier("8535-objectif", "8535", "La présente loi a pour objectif la réalisation du droit au logement en promouvant :", 8),
  dossier("8535-edl", "8535", "Lorsque à la fin du bail, l'état des lieux de sortie est conforme à l'état des lieux d'entrée, sauf usure et vétusté normale, et que le bailleur n'a pas de revendication", 34),
  dossier("8589-pacte", "8589", "(1) Il est instauré un programme de coopération, ci-après « Pacte logement », entre l'État et les communes ayant comme objectifs : a) d'augmenter l'offre de logements abordables et durables ; b) de mobiliser le potentiel foncier et résidentiel existant ; c) d'améliorer la qualité résidentielle.", 2),
  dossier("8589-2037", "8589", "Le nouveau Pacte logement fixe les objectifs à l’horizon 2037 et oriente les moyens financiers afin de mieux soutenir le développement de logements abordables et durables à long terme.", 14),
  dossier("8532-simple", "8532", "D'une manière générale, le législateur de 2023 a voulu rendre la législation en matière d'aides individuelles au logement plus claire et moins complexe.", 5),
  dossier("8532-loyer", "8532", "Pour les personnes à faible revenu qui louent un logement sur le marché locatif privé, le ministre est autorisé à accorder une subvention de loyer si les conditions suivantes sont remplies :", 3),
  dossier("8532-recette", "8532", "Pour l'année 2024, les demandes de remboursement d'aides indûment touchées en relation avec de tels changements ont généré une recette d'environ 500 000 euros.", 7),
  dossier("8548-admin", "8548", "Il est institué une Administration des aides individuelles au logement, dénommé ci-après « Administration », qui est placée sous l'autorité du ministre ayant le Logement dans ses attributions, dénommé ci-après « ministre ».", 2),
  dossier("8548-436", "8548", "Dans les grandes lignes, le Service des aides au logement a liquidé au cours des dix exercices budgétaires précédents (2015 à 2024) pas moins de 436 millions euros sous forme d'aides individuelles au logement.", 9),
  dossier("8716-cvc", "8716", "Il vise à instituer un nouveau « complément vie chère », une aide financière destinée à soutenir les ménages à revenus modestes face à l'augmentation continue du coût de la vie.", 6),
  dossier("8716-filet", "8716", "En créant un complément vie chère ciblé, doté d'un barème dégressif, il renforce le filet de sécurité sociale pour les ménages à revenus modestes.", 7),
  dossier("8585-renovation", "8585", "À cette fin, il est créé un régime d'aides financières pour la réalisation de projets d'investissement qui ont pour but la rénovation énergétique durable de logements existants et la mise en valeur des sources d'énergie renouvelables.", 3),
  dossier("8481-pap", "8481", "Toutefois, à la demande de l'initiateur d'une proposition de modification ponctuelle d'un plan d'aménagement particulier, le collège des bourgmestre et échevins peut décider d'entamer la procédure de modification ponctuelle prévue à l'article 30 bis .", 11),
  dossier("8463-prefinancement", "8463", "Dans ce contexte, le Gouvernement s'assurera également que les entreprises concernées reçoivent les subventions étatiques endéans un délai bref. » (p.53) En premier lieu, ce préfinancement sera accordé pour les installations photovoltaïques, y inclus les batteries.", 2),
  dossier("8463-handicap", "8463", "(1) Le ministre est autorisé à accorder une prime pour aménagements spéciaux de constructions nouvelles ou de logements existants qui ne sont pas pris en charge par l'assurance dépendance et qui répondent aux besoins spécifiques de personnes en situation de handicap.", 6),
  onh("onh-14", "Logement en chiffres n° 14", "Au deuxième trimestre 2023, les prix des logements (appartements et maisons confondus) diminuent de 6.4% par rapport au deuxième trimestre 2022, et donc la baisse des prix observée au premier trimestre de l'année s'accélère.", 2),
  onh("onh-16", "Logement en chiffres n° 16", "Après cinq trimestres de baisses consécutives, la tendance sur le marché immobilier résidentiel s'est inversée au deuxième trimestre 2024 et les prix des logements (appartements et maisons confondus) reprennent 1.0% en variation trimestrielle.", 3),
  onh("onh-ra12", "Rapport d’analyse n° 12", "L'activité sur les marchés immobiliers pour des biens existants poursuit sa progression au 3e trimestre 2024, ce qui confirme une reprise après une année 2023 très difficile, marquée par un nombre de transactions limité.", 1),
  onh("onh-17", "Logement en chiffres n° 17", "Sur le marché des logements existants, le nombre de transactions revient même à des niveaux supérieurs (pour les appartements existants) ou proches (pour les maisons existantes) comparativement aux standards des années d'avant-crise (2017-2021).", 7),
  {
    id: "code-civil-1731",
    kind: "consolidated_law",
    document_title: "Code civil, art. 1731 (version consolidée Legilux)",
    official_url: LEGILUX,
    page: null,
    quote: "S'il n'a pas été fait d'état des lieux, le preneur est présumé les avoir reçus en bon état de réparations locatives",
  },
  {
    id: "bail-2006-art5",
    kind: "consolidated_law",
    document_title: "Loi du 21 septembre 2006 sur le bail à usage d’habitation, art. 5 (2)",
    official_url: LEGILUX,
    page: null,
    quote: "un constat écrit et contradictoire des lieux doit être signé au plus tard le jour de l’entrée en jouissance des lieux par le locataire",
  },
  {
    id: "loi-2024-07-23",
    kind: "law",
    document_title: "Loi du 23 juillet 2024, art. 5, 3°",
    official_url: LEGILUX,
    page: null,
    quote: "Un nouveau paragraphe 2bis est inséré à la suite du paragraphe 2, libellé comme suit",
  },
];

/** Official PDF of the coalition agreement 2023-2028, as linked from gouvernement.lu. */
export const COALITION_PDF =
  "https://gouvernement.lu/dam-assets/documents/dossier/formation-gouvernement-2023/accord-coalition.pdf";

/**
 * The agreement's passage behind a promise. Its quote is LuxDem's restatement in the demo,
 * and its page is approximate.
 */
export function coalitionPassage(id: number, quote: string, page: number): Passage {
  return {
    id: `coal-${id}`,
    kind: "coalition",
    document_title: "Accord de coalition 2023-2028 · Logement",
    official_url: COALITION_PDF,
    page,
    quote,
  };
}
