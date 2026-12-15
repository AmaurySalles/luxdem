/**
 * The read API contract the front end needs (design doc, "Backend API the front end needs").
 *
 * NOTE: hand-written until the FastAPI routes exist. Once they do, run `npm run gen:api` and
 * replace these types by the ones generated in `schema.d.ts` from FastAPI's /openapi.json.
 * Enum values are copied from the backend: `StatementAssessment`, `TextStage`, `BetaTopic`.
 */

/** `StatementAssessment` (app/domain_model/verdict_per_promise/statement.py). */
export type Assessment =
  | "tenu"
  | "partiellement tenu"
  | "en cours"
  | "sans suite"
  | "non vérifiable";

export const ASSESSMENTS: Assessment[] = [
  "tenu",
  "partiellement tenu",
  "en cours",
  "sans suite",
  "non vérifiable",
];

/** `TextStage` (app/domain_model/verdict_per_law/law_assessment.py), in legislative order. */
export type TextStage = "déposé" | "amendé" | "voté" | "publié";

export const TEXT_STAGES: TextStage[] = ["déposé", "amendé", "voté", "publié"];

export type AssessmentCounts = Record<Assessment, number>;

export type PassageKind = "coalition" | "dossier" | "onh" | "consolidated_law" | "law";

/** One cited passage. The same shape on every screen, so one evidence panel serves them all. */
export interface Passage {
  id: string;
  kind: PassageKind;
  document_title: string;
  official_url: string;
  page: number | null;
  /** Verbatim text of the passage. */
  quote: string;
}

/**
 * Prose that cites passages with `[passage id]` markers, as the verdict pipelines write it
 * (see `app/methodo/evidence.find_citations`).
 */
export type CitedText = string;

/**
 * Who checked a verdict. For now every verdict is `auto` (the automatic source check),
 * shown as "vérifié automatiquement — revue d'expert en attente". `expert` means an
 * observatory such as the ONH reviewed it; `organisation` then names it.
 */
export interface Review {
  level: "auto" | "expert";
  /** Reviewing organisation, such as "ONH". null for `auto`. */
  organisation: string | null;
  /** ISO 8601 date, e.g. "2026-12-12". */
  reviewed_at: string;
}

/**
 * A verdict is shown only when it passes the automatic source check. Until then the
 * promise is still listed, with `assessment: null` ("verdict à venir").
 */
export type MaybeAssessment = Assessment | null;

/** One square of a tracker grid. */
export interface StatementSquare {
  id: number;
  assessment: MaybeAssessment;
  title: string;
}

/** GET /api/topics: one entry per coalition-agreement chapter. */
export interface ChapterSummary {
  slug: string;
  name: string;
  minister: string | null;
  /** False while the chapter has no published verdicts. */
  analysed: boolean;
  counts: AssessmentCounts | null;
  statements: StatementSquare[];
}

export interface StatementCard {
  id: number;
  title: string;
  text: string;
  assessment: MaybeAssessment;
  /** null when `assessment` is null. */
  review: Review | null;
  sub_topic: string;
  law_count: number;
}

export interface LawCard {
  number: string;
  title: string;
  stage: TextStage;
  stage_date: string | null;
}

export interface SubTopic {
  slug: string;
  /** `BetaTopic` value. */
  name: string;
  counts: AssessmentCounts;
  statements: StatementSquare[];
}

/** GET /api/topics/{slug} */
export interface ChapterDetail {
  slug: string;
  name: string;
  minister: string | null;
  updated_at: string;
  counts: AssessmentCounts;
  sub_topics: SubTopic[];
  statements: StatementCard[];
  laws: LawCard[];
  law_total: number;
}

export interface LawContribution extends LawCard {
  /** What the law does for the promise, with its citations. */
  contribution: CitedText;
}

/** GET /api/statements/{id} */
export interface StatementDetail {
  id: number;
  chapter: { slug: string; name: string };
  sub_topic: string;
  title: string;
  /** Self-contained wording of the promise (`CoalitionStatement.text`). */
  text: string;
  /**
   * Passage of the agreement the statement comes from. Its `official_url` is the
   * agreement's PDF on gouvernement.lu.
   */
  coalition_passage_id: string;
  /** `Instrument` value. */
  instrument: string;
  engagement: "fort" | "moyen" | "faible";
  verifiability: "forte" | "moyenne" | "faible";
  /** null while no verdict has passed the automatic source check. */
  assessment: MaybeAssessment;
  /** null when `assessment` is null. */
  review: Review | null;
  /** null when `assessment` is null; `analysis`, `gaps` and `laws` are then []. */
  conclusion: CitedText | null;
  analysis: CitedText[];
  gaps: CitedText[];
  laws: LawContribution[];
  passages: Passage[];
  model: string;
  documents_consulted: number;
}

export interface LawStep {
  stage: TextStage;
  done: boolean;
  date: string | null;
  detail: string;
}

export interface VoteRow {
  name: string;
  vote: "Pour" | "Contre" | "Abstention";
  detail: string;
}

/** GET /api/laws/{number} */
export interface LawDetail {
  number: string;
  title: string;
  summary: string;
  stage: TextStage;
  steps: LawStep[];
  author: string;
  rapporteur: string | null;
  commission: string;
  onh: { follows: number; contradicts: number; ignores: number } | null;
  statements: { id: number; title: string; chapter: string; sub_topic: string }[];
  votes: {
    for: number;
    against: number;
    abstain: number;
    by_party: VoteRow[];
    by_deputy: VoteRow[];
  } | null;
  official_url: string;
}

export interface QuestionSummary {
  id: string;
  question: string;
  category: string;
}

export interface QuestionPart {
  heading: string;
  /** null when the documents consulted hold no answer (an abstention). */
  answer: CitedText | null;
}

/** GET /api/questions/{id} */
export interface QuestionDetail extends QuestionSummary {
  parts: QuestionPart[];
  passages: Passage[];
  published_at: string;
}

export type SearchKind = "promesse" | "loi" | "question";

/** GET /api/search?q=&type= */
export interface SearchResult {
  kind: SearchKind;
  id: string;
  title: string;
  snippet: string;
  href: string;
}

/** POST /api/feedback */
export interface FeedbackInput {
  /** Page the feedback is about, such as "promesse/101". */
  target: string;
  /** `FeedbackKind` value. */
  kind: "erroné" | "incomplet" | "peu clair" | "autre";
  message: string;
}
