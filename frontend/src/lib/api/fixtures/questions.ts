/** The état des lieux regression case (eval/questions/etat_des_lieux.yaml), as a published answer. */
import type { QuestionDetail } from "../types";
import { LAW_PASSAGES } from "./passages";

const pick = (...ids: string[]) => ids.map((id) => LAW_PASSAGES.find((p) => p.id === id)!);

export const QUESTIONS: QuestionDetail[] = [
  {
    id: "etat-des-lieux",
    category: "Bail d’habitation",
    question:
      "Que se passe-t-il si aucun état des lieux d’entrée n’a été fait ? La Chambre a-t-elle déjà discuté de renverser la présomption de bon état en faveur du locataire ?",
    published_at: "10 décembre 2026",
    parts: [
      {
        heading: "Sans état des lieux d’entrée",
        answer:
          "Le locataire est présumé avoir reçu le logement en bon état [code-civil-1731]. La loi sur le bail prévoit pourtant qu’un constat écrit et contradictoire soit signé au plus tard le jour de l’entrée dans les lieux [bail-2006-art5]. La loi du 23 juillet 2024 a ajouté une règle sur la comparaison des états des lieux en fin de bail [loi-2024-07-23] [8535-edl].",
      },
      { heading: "Renverser la présomption en faveur du locataire", answer: null },
    ],
    passages: pick("code-civil-1731", "bail-2006-art5", "loi-2024-07-23", "8535-edl"),
  },
];

/** Questions not answered yet, shown as examples on the home page. */
export const EXAMPLE_QUESTIONS = [
  { label: "Pas d’état des lieux d’entrée : que se passe-t-il ?", href: "/questions/etat-des-lieux" },
  { label: "Où en sont les logements abordables ?", href: "/chapitres/logement" },
];
