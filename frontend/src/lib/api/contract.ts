import type {
  ChapterDetail,
  ChapterSummary,
  FeedbackInput,
  LawCard,
  LawDetail,
  QuestionDetail,
  QuestionSummary,
  SearchResult,
  StatementDetail,
} from "./types";

/**
 * The data layer every page reads through. Two implementations: `mock.ts` (fixtures, used
 * until the backend routes exist) and `http.ts` (the FastAPI routes of the design doc).
 * Methods return null for an unknown id; pages turn that into a 404.
 */
export interface LuxdemApi {
  /** GET /api/topics */
  listChapters(): Promise<ChapterSummary[]>;
  /** GET /api/topics/{slug} */
  getChapter(slug: string): Promise<ChapterDetail | null>;
  /** GET /api/statements/{id} */
  getStatement(id: number): Promise<StatementDetail | null>;
  /** GET /api/laws */
  listLaws(): Promise<LawCard[]>;
  /** GET /api/laws/{number} */
  getLaw(number: string): Promise<LawDetail | null>;
  /** GET /api/questions */
  listQuestions(): Promise<QuestionSummary[]>;
  /** GET /api/questions/{id} */
  getQuestion(id: string): Promise<QuestionDetail | null>;
  /** GET /api/search?q= */
  search(q: string): Promise<SearchResult[]>;
  /** POST /api/feedback */
  sendFeedback(input: FeedbackInput): Promise<{ ok: boolean }>;
}
