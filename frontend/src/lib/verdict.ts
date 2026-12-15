import type { Assessment, MaybeAssessment, Review, TextStage } from "@/lib/api/types";

interface VerdictStyle {
  label: string;
  short: string;
  /** Square colour in the tracker grids. */
  square: string;
  /** Lighter square, halfway between `square` and `bg`: every tracker grid and its legend. */
  mid: string;
  bg: string;
  fg: string;
  /** White fill: needs an ink ring to show on a white page. */
  ring: boolean;
  meaning: string;
}

export const INK = "#13202F";

/** Inset ring that outlines a white square or chip. */
export function ringShadow(a: MaybeAssessment): string | undefined {
  if (a === null) return `inset 0 0 0 1.5px ${PENDING_RING}`;
  return VERDICT[a].ring ? `inset 0 0 0 1.5px ${INK}` : undefined;
}

const PENDING_RING = "#9AA3AF";

/** A promise listed without a verdict: no verdict has passed the automatic source check yet. */
export const PENDING: VerdictStyle = {
  label: "Verdict à venir", short: "À venir", square: "#FFFFFF", mid: "#FFFFFF", bg: "#F3F4F6", fg: "#4B5563", ring: true,
  meaning: "Le verdict n’a pas encore passé la vérification automatique des sources.",
};

/** The style of a verdict, or of its absence. */
export function verdictStyle(a: MaybeAssessment): VerdictStyle {
  return a === null ? PENDING : VERDICT[a];
}

/** "l’ONH" before a vowel, else the name as it is. */
function withArticle(org: string): string {
  return /^[aeiouyhéèêâîôû]/i.test(org) ? `l’${org}` : org;
}

/** How a verdict was checked, in the words the site shows. */
export function reviewLabel(review: Review): string {
  if (review.level === "expert") {
    return review.organisation ? `Revu par ${withArticle(review.organisation)}` : "Revu par un expert";
  }
  return "Vérifié automatiquement — revue d’expert en attente";
}

/** Colours and wording from the approved prototype. */
export const VERDICT: Record<Assessment, VerdictStyle> = {
  tenu: {
    label: "Tenu", short: "Tenu", square: "#2F8F5B", mid: "#86C1A0", bg: "#DDF3E6", fg: "#135C33", ring: false,
    meaning: "Un texte voté ou publié réalise la promesse.",
  },
  "partiellement tenu": {
    label: "Partiellement tenu", short: "Partiel", square: "#E0A526", mid: "#EEC877", bg: "#FDEBC8", fg: "#7A4A00", ring: false,
    meaning: "Une partie seulement est réalisée.",
  },
  "en cours": {
    label: "En cours", short: "En cours", square: "#3B6FE0", mid: "#8BABEE", bg: "#DCE8FD", fg: "#1E3A8A", ring: false,
    meaning: "Un projet de loi est déposé mais pas encore voté.",
  },
  "sans suite": {
    label: "Sans suite", short: "Sans suite", square: "#9B2C2C", mid: "#CB8383", bg: "#FBDADA", fg: "#8A1C1C", ring: false,
    meaning: "Promesse législative, aucune loi déposée.",
  },
  "non vérifiable": {
    label: "Non vérifiable", short: "Non vérifiable", square: "#C3C9D2", mid: "#C3C9D2", bg: "#E7E9ED", fg: "#3B4452", ring: false,
    meaning: "Les documents consultés ne permettent pas de trancher.",
  },
};

export const STAGE_LABEL: Record<TextStage, string> = {
  "déposé": "Déposé",
  "amendé": "Amendé",
  "voté": "Voté",
  "publié": "Publié au Journal officiel",
};

export const STAGE_SHORT: Record<TextStage, string> = {
  "déposé": "Déposé",
  "amendé": "Amendé",
  "voté": "Voté",
  "publié": "Publié",
};
