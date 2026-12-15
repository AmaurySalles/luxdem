import type { LuxdemApi } from "./contract";
import { CHAPTER_NAMES, LOGEMENT_MINISTER, UPDATED_AT, slugify } from "./fixtures/chapters";
import { LAWS } from "./fixtures/laws";
import { LAW_PASSAGES, coalitionPassage } from "./fixtures/passages";
import { QUESTIONS } from "./fixtures/questions";
import { STATEMENTS, SUB_TOPICS, type StatementSeed } from "./fixtures/statements";
import type {
  AssessmentCounts,
  ChapterDetail,
  ChapterSummary,
  LawCard,
  LawDetail,
  SearchResult,
  StatementCard,
  StatementDetail,
  Review,
  StatementSquare,
} from "./types";
import { ASSESSMENTS } from "./types";

const LOGEMENT = "logement";
const REVIEWED_AT = "2026-12-12";
const CITATION = /\[([^\]\s]+)\]/g;

function counts(items: { assessment: StatementSquare["assessment"] }[]): AssessmentCounts {
  const c = Object.fromEntries(ASSESSMENTS.map((a) => [a, 0])) as AssessmentCounts;
  items.forEach((i) => {
    if (i.assessment !== null) c[i.assessment]++;
  });
  return c;
}

/** Verdict order; promises without a verdict come last. */
const rank = (a: StatementSeed["assessment"]) => (a === null ? ASSESSMENTS.length : ASSESSMENTS.indexOf(a));

/** Every fixture verdict passed the automatic source check; none has an expert review yet. */
function review(s: StatementSeed): Review | null {
  return s.assessment === null ? null : { level: "auto", organisation: null, reviewed_at: REVIEWED_AT };
}

/** Squares sorted by assessment, so a grid reads like a stacked bar. */
function squares(seeds: StatementSeed[]): StatementSquare[] {
  return [...seeds]
    .sort((a, b) => rank(a.assessment) - rank(b.assessment))
    .map((s) => ({ id: s.id, assessment: s.assessment, title: s.title }));
}

function card(s: StatementSeed): StatementCard {
  return {
    id: s.id,
    title: s.title,
    text: s.text,
    assessment: s.assessment,
    review: review(s),
    sub_topic: SUB_TOPICS[s.sub].name,
    law_count: s.laws.length,
  };
}

function lawCard(l: Omit<LawDetail, "statements">): LawCard {
  const reached = l.steps.filter((s) => s.done).at(-1);
  return { number: l.number, title: l.title, stage: l.stage, stage_date: reached?.date ?? null };
}

const byStage = (a: LawCard, b: LawCard) =>
  ["publié", "voté", "amendé", "déposé"].indexOf(a.stage) - ["publié", "voté", "amendé", "déposé"].indexOf(b.stage);

function lawsOfLogement(): LawCard[] {
  const used = new Set(STATEMENTS.flatMap((s) => s.laws.map((l) => l.number)));
  return LAWS.filter((l) => used.has(l.number)).map(lawCard).sort(byStage);
}

function citedIds(texts: string[]): string[] {
  const ids: string[] = [];
  texts.forEach((t) => {
    for (const m of t.matchAll(CITATION)) if (!ids.includes(m[1])) ids.push(m[1]);
  });
  return ids;
}

function statementDetail(s: StatementSeed): StatementDetail {
  const coal = coalitionPassage(s.id, s.text, s.page);
  const laws = s.laws.map(({ number, contribution }) => ({
    ...lawCard(LAWS.find((l) => l.number === number)!),
    contribution,
  }));
  const texts = s.assessment === null ? [`[${coal.id}]`] : [s.conclusion, ...s.analysis, ...s.gaps, ...laws.map((l) => l.contribution)];
  const passages = citedIds(texts)
    .map((id) => (id === coal.id ? coal : LAW_PASSAGES.find((p) => p.id === id)))
    .filter((p) => p !== undefined);
  return {
    id: s.id,
    chapter: { slug: LOGEMENT, name: "Logement" },
    sub_topic: SUB_TOPICS[s.sub].name,
    title: s.title,
    text: s.text,
    coalition_passage_id: coal.id,
    instrument: s.instrument,
    engagement: s.engagement,
    verifiability: s.verifiability,
    assessment: s.assessment,
    review: review(s),
    // No verdict: only the promise and its passage of the agreement.
    conclusion: s.assessment === null ? null : s.conclusion,
    analysis: s.assessment === null ? [] : s.analysis,
    gaps: s.assessment === null ? [] : s.gaps,
    laws: s.assessment === null ? [] : laws,
    passages,
    model: "mistral-small3.2:24b (version figée)",
    documents_consulted: new Set(passages.map((p) => p.document_title)).size + 9,
  };
}

/** Lower-case and strip accents, so "etat" finds "état". */
const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

export const mockApi: LuxdemApi = {
  async listChapters(): Promise<ChapterSummary[]> {
    return CHAPTER_NAMES.map((name) => {
      const live = slugify(name) === LOGEMENT;
      return {
        slug: slugify(name),
        name,
        minister: live ? LOGEMENT_MINISTER : null,
        analysed: live,
        counts: live ? counts(STATEMENTS) : null,
        statements: live ? squares(STATEMENTS) : [],
      };
    });
  },

  async getChapter(slug): Promise<ChapterDetail | null> {
    if (slug !== LOGEMENT) return null;
    const laws = lawsOfLogement();
    return {
      slug,
      name: "Logement",
      minister: LOGEMENT_MINISTER,
      updated_at: UPDATED_AT,
      counts: counts(STATEMENTS),
      sub_topics: SUB_TOPICS.map((t, i) => {
        const seeds = STATEMENTS.filter((s) => s.sub === i);
        return { slug: t.slug, name: t.name, counts: counts(seeds), statements: squares(seeds) };
      }),
      statements: STATEMENTS.map(card),
      laws,
      law_total: laws.length,
    };
  },

  async getStatement(id) {
    const s = STATEMENTS.find((x) => x.id === id);
    return s ? statementDetail(s) : null;
  },

  async listLaws() {
    return LAWS.map(lawCard).sort(byStage);
  },

  async getLaw(number) {
    const law = LAWS.find((l) => l.number === number);
    if (!law) return null;
    const statements = STATEMENTS.filter((s) => s.laws.some((l) => l.number === number)).map((s) => ({
      id: s.id,
      title: s.title,
      chapter: "Logement",
      sub_topic: SUB_TOPICS[s.sub].name,
    }));
    return { ...law, statements };
  },

  async listQuestions() {
    return QUESTIONS.map(({ id, question, category }) => ({ id, question, category }));
  },

  async getQuestion(id) {
    return QUESTIONS.find((q) => q.id === id) ?? null;
  },

  async search(q) {
    const words = fold(q).split(/\s+/).filter((w) => w.length > 2);
    if (!words.length) return [];
    const hit = (text: string) => words.filter((w) => fold(text).includes(w)).length;
    const results: (SearchResult & { score: number })[] = [
      ...QUESTIONS.map((x) => ({
        kind: "question" as const, id: x.id, title: x.question, snippet: x.category,
        href: `/questions/${x.id}`, score: hit(x.question + " " + x.category) + 1,
      })),
      ...STATEMENTS.map((s) => ({
        kind: "promesse" as const, id: String(s.id), title: s.title, snippet: s.text,
        href: `/promesses/${s.id}`, score: hit(s.title + " " + s.text),
      })),
      ...LAWS.map((l) => ({
        kind: "loi" as const, id: l.number, title: `Projet de loi n° ${l.number}`, snippet: l.title,
        href: `/lois/${l.number}`, score: hit(l.title + " " + l.summary),
      })),
    ];
    return results
      .filter((r) => r.score > (r.kind === "question" ? 1 : 0))
      .sort((a, b) => b.score - a.score)
      .slice(0, 12)
      .map((r) => ({ kind: r.kind, id: r.id, title: r.title, snippet: r.snippet, href: r.href }));
  },

  async sendFeedback() {
    return { ok: true };
  },
};
