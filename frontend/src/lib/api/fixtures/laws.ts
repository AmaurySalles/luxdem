/** Demo laws: real dossier numbers, illustrative stages, dates and votes. */
import type { LawDetail, LawStep, TextStage, VoteRow } from "../types";
import { TEXT_STAGES } from "../types";

/** Seats per political group in the Chamber elected in October 2023. */
const GROUPS: [string, number][] = [
  ["CSV", 21],
  ["DP", 14],
  ["LSAP", 11],
  ["ADR", 5],
  ["déi gréng", 4],
  ["Piraten", 3],
  ["déi Lénk", 2],
];

type Vote = VoteRow["vote"];

function votes(byGroup: Record<string, Vote>): LawDetail["votes"] {
  const by_party: VoteRow[] = GROUPS.map(([g, seats]) => ({
    name: g,
    vote: byGroup[g],
    detail: `${seats} sur ${seats} sièges`,
  }));
  const count = (v: Vote) =>
    GROUPS.filter(([g]) => byGroup[g] === v).reduce((n, [, s]) => n + s, 0);
  const by_deputy: VoteRow[] = [
    { name: "Siège 1 · CSV", vote: byGroup.CSV, detail: "Présent" },
    { name: "Siège 2 · CSV", vote: byGroup.CSV, detail: "Par procuration (titulaire : Siège 1 · CSV)" },
    { name: "Siège 22 · DP", vote: byGroup.DP, detail: "Présent" },
    { name: "Siège 36 · LSAP", vote: byGroup.LSAP, detail: "Présent" },
    { name: "Siège 47 · ADR", vote: byGroup.ADR, detail: "Présent" },
    { name: "Siège 52 · déi gréng", vote: byGroup["déi gréng"], detail: "Procuration : titulaire inconnu" },
    { name: "Siège 56 · Piraten", vote: byGroup.Piraten, detail: "Présent" },
    { name: "Siège 59 · déi Lénk", vote: byGroup["déi Lénk"], detail: "Présent" },
  ];
  return { for: count("Pour"), against: count("Contre"), abstain: count("Abstention"), by_party, by_deputy };
}

const COALITION_FOR = { CSV: "Pour", DP: "Pour" } as const;

function steps(stage: TextStage, dates: Partial<Record<TextStage, string>>, details: Partial<Record<TextStage, string>>): LawStep[] {
  const reached = TEXT_STAGES.indexOf(stage);
  return TEXT_STAGES.map((s, i) => ({
    stage: s,
    done: i <= reached,
    date: i <= reached ? dates[s] ?? null : null,
    detail: i <= reached ? details[s] ?? "" : "Pas encore",
  }));
}

const MINISTER = "Ministre du Logement et de l’Aménagement du territoire · DP";
const COMMISSION = "Commission du Logement et de l’Aménagement du territoire";

type LawSeed = Omit<LawDetail, "steps" | "statements" | "official_url"> & {
  dates: Partial<Record<TextStage, string>>;
  amendments?: number;
};

const SEEDS: LawSeed[] = [
  {
    number: "8535",
    title: "Projet de loi portant modification de la loi modifiée du 7 août 2023 relative au logement abordable",
    // Markdown, as the summary pipeline writes it
    summary: [
      "**Résumé du projet de loi**",
      "",
      "**1. Objectif principal et portée**",
      "Le texte déclare le logement abordable d’utilité publique et précise le rôle des bailleurs sociaux.",
      "",
      "**2. Dispositions clés et mesures**",
      "- **Participation financière** : l’État finance les projets de location et de vente abordables des promoteurs publics et sociaux.",
      "- **Loyers** : le texte touche au calcul du capital investi, qui sert à plafonner les loyers.",
      "- **État des lieux** : le texte précise l’état des lieux en fin de bail.",
    ].join("\n"),
    stage: "voté",
    dates: { "déposé": "12 mars 2025", "amendé": "3 octobre 2025", "voté": "26 novembre 2025" },
    amendments: 14,
    author: MINISTER,
    rapporteur: "Député·e de la majorité · CSV",
    commission: COMMISSION,
    onh: { follows: 3, contradicts: 1, ignores: 2 },
    votes: votes({ ...COALITION_FOR, LSAP: "Abstention", ADR: "Contre", "déi gréng": "Abstention", Piraten: "Abstention", "déi Lénk": "Contre" }),
  },
  {
    number: "8589",
    title: "Projet de loi relative au Pacte logement avec les communes",
    summary:
      "Le texte remplace le Pacte logement 2.0 de 2021 par un nouveau programme de coopération entre l’État et les communes. Il vise trois objectifs : plus de logements abordables et durables, la mobilisation des terrains et des logements existants, et une meilleure qualité résidentielle. Il fixe des objectifs à l’horizon 2037.",
    stage: "amendé",
    dates: { "déposé": "9 mai 2025", "amendé": "20 novembre 2025" },
    amendments: 6,
    author: MINISTER,
    rapporteur: null,
    commission: COMMISSION,
    onh: { follows: 2, contradicts: 0, ignores: 1 },
    votes: null,
  },
  {
    number: "8532",
    title: "Projet de loi portant modification de la loi modifiée du 7 août 2023 relative aux aides individuelles au logement",
    summary:
      "Le texte simplifie les aides individuelles au logement réformées en 2023. Il revoit les conditions de la subvention de loyer pour les ménages à faible revenu qui louent sur le marché privé, et limite les remboursements d’aides perçues à tort.",
    stage: "publié",
    dates: { "déposé": "4 mars 2025", "amendé": "2 juin 2025", "voté": "10 juillet 2025", "publié": "25 juillet 2025" },
    amendments: 4,
    author: MINISTER,
    rapporteur: "Député·e de la majorité · DP",
    commission: COMMISSION,
    onh: { follows: 1, contradicts: 0, ignores: 1 },
    votes: votes({ ...COALITION_FOR, LSAP: "Pour", ADR: "Abstention", "déi gréng": "Pour", Piraten: "Pour", "déi Lénk": "Abstention" }),
  },
  {
    number: "8548",
    title: "Projet de loi portant création d’une Administration des aides individuelles au logement",
    summary:
      "Le texte crée une administration dédiée aux aides individuelles au logement, placée sous l’autorité du ministre du Logement. Elle reprend les missions du Service des aides au logement, qui a versé 436 millions d’euros d’aides de 2015 à 2024, et doit informer et conseiller le public.",
    stage: "déposé",
    dates: { "déposé": "17 avril 2025" },
    author: MINISTER,
    rapporteur: null,
    commission: COMMISSION,
    onh: null,
    votes: null,
  },
  {
    number: "8716",
    title: "Projet de loi instituant un complément vie chère et modifiant la loi relative aux aides individuelles au logement",
    summary:
      "Le texte crée un « complément vie chère » ciblé sur les ménages à revenus modestes, avec un barème dégressif et un soutien supplémentaire pour les ménages avec enfants.",
    stage: "voté",
    dates: { "déposé": "15 janvier 2026", "amendé": "12 mai 2026", "voté": "9 juillet 2026" },
    amendments: 3,
    author: "Ministre de la Famille et des Solidarités · CSV",
    rapporteur: "Député·e de la majorité · CSV",
    commission: "Commission de la Famille et des Solidarités",
    onh: null,
    votes: votes({ ...COALITION_FOR, LSAP: "Pour", ADR: "Pour", "déi gréng": "Pour", Piraten: "Pour", "déi Lénk": "Abstention" }),
  },
  {
    number: "8585",
    title: "Projet de loi relative à un régime d’aides pour la rénovation énergétique durable des logements",
    summary:
      "Le texte crée un régime d’aides financières pour rénover les logements existants et y installer des énergies renouvelables, dans la ligne du plan national énergie et climat mis à jour en juillet 2024.",
    stage: "déposé",
    dates: { "déposé": "18 juillet 2025" },
    author: "Ministre de l’Environnement, du Climat et de la Biodiversité · CSV",
    rapporteur: null,
    commission: "Commission de l’Environnement, du Climat et de la Biodiversité",
    onh: null,
    votes: null,
  },
  {
    number: "8481",
    title: "Projet de loi portant modification de la loi modifiée du 19 juillet 2004 concernant l’aménagement communal et le développement urbain",
    summary:
      "Le texte assouplit la modification des plans d’aménagement particulier (PAP) : une commune peut lancer une modification ponctuelle à la demande de celui qui porte le projet, sans refaire toute la procédure.",
    stage: "voté",
    dates: { "déposé": "24 octobre 2024", "amendé": "6 mars 2025", "voté": "1er juillet 2025" },
    amendments: 9,
    author: "Ministre des Affaires intérieures · CSV",
    rapporteur: "Député·e de la majorité · CSV",
    commission: "Commission des Affaires intérieures",
    onh: { follows: 1, contradicts: 1, ignores: 0 },
    votes: votes({ ...COALITION_FOR, LSAP: "Abstention", ADR: "Pour", "déi gréng": "Contre", Piraten: "Abstention", "déi Lénk": "Contre" }),
  },
  {
    number: "8463",
    title: "Projet de loi modifiant plusieurs aides au logement et introduisant une procédure de préfinancement pour les installations solaires photovoltaïques",
    summary:
      "Le texte permet à l’État de préfinancer les installations photovoltaïques, batteries comprises, pour que les entreprises reçoivent vite les subventions. Il revoit aussi la subvention de loyer et la prime pour adapter un logement aux besoins d’une personne en situation de handicap.",
    stage: "publié",
    dates: { "déposé": "29 juillet 2024", "amendé": "14 novembre 2024", "voté": "19 décembre 2024", "publié": "30 décembre 2024" },
    amendments: 5,
    author: MINISTER,
    rapporteur: "Député·e de la majorité · DP",
    commission: COMMISSION,
    onh: null,
    votes: votes({ ...COALITION_FOR, LSAP: "Pour", ADR: "Abstention", "déi gréng": "Pour", Piraten: "Pour", "déi Lénk": "Pour" }),
  },
  {
    number: "7642",
    title: "Projet de loi portant modification de la loi modifiée du 21 septembre 2006 sur le bail à usage d’habitation",
    summary:
      "Devenue la loi du 23 juillet 2024, elle réforme le bail d’habitation. Elle ajoute notamment une règle sur la comparaison des états des lieux d’entrée et de sortie en fin de bail, pour la restitution de la garantie locative.",
    stage: "publié",
    dates: { "déposé": "6 août 2020", "amendé": "18 avril 2024", "voté": "4 juillet 2024", "publié": "23 juillet 2024" },
    amendments: 22,
    author: "Ministre du Logement (gouvernement précédent) · déi gréng",
    rapporteur: "Député·e · CSV",
    commission: COMMISSION,
    onh: { follows: 2, contradicts: 0, ignores: 1 },
    votes: votes({ ...COALITION_FOR, LSAP: "Pour", ADR: "Contre", "déi gréng": "Pour", Piraten: "Abstention", "déi Lénk": "Contre" }),
  },
];

export const LAWS: Omit<LawDetail, "statements">[] = SEEDS.map(({ dates, amendments, ...law }) => ({
  ...law,
  steps: steps(law.stage, dates, {
    "déposé": `${dates["déposé"]} · par ${law.author.split(" · ")[0]}`,
    "amendé": amendments ? `${amendments} amendements` : "",
    "voté": law.votes ? `${dates["voté"]} · ${law.votes.for} pour, ${law.votes.against} contre` : dates["voté"] ?? "",
    "publié": dates["publié"] ? `${dates["publié"]} · Journal officiel` : "",
  }).map((s) => ({ ...s, detail: s.done ? s.detail : "Pas encore" })),
  official_url: `https://www.chd.lu/fr/dossier/${law.number}`,
}));
