import type { Assessment, TextStage } from "@/lib/api/types";

interface VerdictStyle {
  label: string;
  short: string;
  /** Square colour in the tracker grids. */
  square: string;
  bg: string;
  fg: string;
  meaning: string;
}

/** Colours and wording from the approved prototype. */
export const VERDICT: Record<Assessment, VerdictStyle> = {
  tenu: {
    label: "Tenu", short: "Tenu", square: "#2F8F5B", bg: "#DDF3E6", fg: "#135C33",
    meaning: "Un texte voté ou publié réalise la promesse.",
  },
  "partiellement tenu": {
    label: "Partiellement tenu", short: "Partiel", square: "#E0A526", bg: "#FDEBC8", fg: "#7A4A00",
    meaning: "Une partie seulement est réalisée.",
  },
  "en cours": {
    label: "En cours", short: "En cours", square: "#3B6FE0", bg: "#DCE8FD", fg: "#1E3A8A",
    meaning: "Un projet de loi est déposé mais pas encore voté.",
  },
  "sans suite": {
    label: "Sans suite", short: "Sans suite", square: "#9B2C2C", bg: "#FBDADA", fg: "#8A1C1C",
    meaning: "Promesse législative, aucune loi déposée.",
  },
  "non vérifiable": {
    label: "Non vérifiable", short: "Non vérifiable", square: "#C3C9D2", bg: "#E7E9ED", fg: "#3B4452",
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
