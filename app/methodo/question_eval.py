"""
Citizen-question regression harness (#136): score retrieval for the questions in
`eval/questions/*.yaml` before any answer path exists, so each fix shows its effect.

- A question splits into parts, each searched as its own query over all documents consulted.
- An expected source is a doc key plus a verbatim quote, matched as in the gold set
  (`pilot_b.is_gold_hit`). Its rank is that of the first chunk holding the quote.
- Sources due later (`due: "#140"`) are listed, not scored, until their ticket brings them in.
- `abstain: true` marks a part the documents consulted cannot support. `score_answer` checks a
  stored answer (#137): which expected sources it cites, and how many of its parts abstain.
"""
from dataclasses import asdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from langchain_core.documents import Document

from app.methodo.evidence import Retriever
from app.methodo.consulted_documents import SCOPE_PREFIX
from app.methodo.question_answer import CitedAnswer
from app.methodo.pilot_b import EVAL_DIR
from app.methodo.pilot_b import GoldPassage
from app.methodo.pilot_b import is_gold_hit

QUESTIONS_DIR = EVAL_DIR / "questions"


@dataclass(frozen=True)
class ExpectedSource:
    source: str  # doc key
    quote: str | None  # None only while due
    due: str | None  # ticket that brings the source into the documents consulted


@dataclass(frozen=True)
class QuestionPart:
    pid: str
    query: str
    expected: tuple[ExpectedSource, ...]
    abstain: bool


@dataclass(frozen=True)
class Question:
    qid: str
    lang: str
    text: str
    parts: tuple[QuestionPart, ...]


@dataclass(frozen=True)
class SourceRank:
    source: str
    rank: int | None  # 1-based, None when not in the searched depth


@dataclass(frozen=True)
class PartResult:
    part: QuestionPart
    sources: list[SourceRank]  # expected sources among the documents consulted only

    def summary(self, k: int) -> dict[str, Any]:
        return {"query": self.part.query, "abstain": self.part.abstain,
                "ranks": {s.source: s.rank for s in self.sources},
                f"hit@{k}": [s.source for s in self.sources if s.rank and s.rank <= k],
                "pending": [{"source": e.source, "due": e.due}
                            for e in self.part.expected if e.due is not None]}


@dataclass(frozen=True)
class QuestionReport:
    parts: dict[str, PartResult]  # by `<question id>/<part id>`
    depth: int

    def hit_rate(self, k: int) -> float | None:
        ranks = [s.rank for p in self.parts.values() for s in p.sources]
        return sum(r is not None and r <= k for r in ranks) / len(ranks) if ranks else None

    def summary(self, k: int) -> dict[str, Any]:
        return {"depth": self.depth, f"hit@{k}": self.hit_rate(k),
                "parts": {pid: p.summary(k) for pid, p in self.parts.items()}}


class MissingQuoteError(ValueError):
    """An expected source among the documents consulted has no quote, so it could never match."""

    def __init__(self, part: str, source: str) -> None:
        self.part = part
        self.source = source
        super().__init__(f"part {part}: {source} needs a quote (or `due:` if not consulted yet)")


def _expected_source(pid: str, raw: dict[str, Any]) -> ExpectedSource:
    expected = ExpectedSource(raw["source"], raw["quote"], raw.get("due"))
    if expected.due is None and not expected.quote:
        raise MissingQuoteError(pid, expected.source)
    return expected


def load_question(path: Path) -> Question:
    raw = yaml.safe_load(path.read_text())
    parts = tuple(
        QuestionPart(pid=p["id"], query=p["query"], abstain=p.get("abstain", False),
                     expected=tuple(_expected_source(p["id"], e) for e in p["expected"]))
        for p in raw["parts"])
    return Question(qid=raw["id"], lang=raw["lang"], text=raw["question"], parts=parts)


def load_questions(directory: Path = QUESTIONS_DIR) -> list[Question]:
    return [load_question(path) for path in sorted(directory.glob("*.yaml"))]


def _rank(chunks: list[Document], expected: ExpectedSource) -> int | None:
    gold = (GoldPassage(expected.source, expected.quote),)
    return next((i for i, c in enumerate(chunks, 1)
                 if is_gold_hit(c.metadata, c.page_content, gold)), None)


def score_questions(retriever: Retriever, questions: list[Question],
                    depth: int = 100) -> QuestionReport:
    parts = {}
    for q in questions:
        for p in q.parts:
            chunks = retriever.similarity_search(p.query, k=depth)
            parts[f"{q.qid}/{p.pid}"] = PartResult(
                p, [SourceRank(e.source, _rank(chunks, e)) for e in p.expected if e.due is None])
    return QuestionReport(parts, depth)


@dataclass(frozen=True)
class AnswerScore:
    """
    How a stored answer meets its question file.

    NOTE: the model splits the question itself, so its parts are not matched one to one with
    the file's: sources are checked over the whole answer, abstentions as counts.
    """
    cited_sources: list[str]  # expected consulted sources the answer cites
    uncited_sources: list[str]  # expected consulted sources it doesn't
    abstaining_parts: int
    abstentions_stating_scope: int  # abstaining parts that say what was searched (#138)
    expected_abstentions: int  # parts marked `abstain: true`
    dropped_sentences: int  # uncited claims removed before display

    def summary(self) -> dict[str, Any]:
        return asdict(self)


def score_answer(answer: CitedAnswer, question: Question) -> AnswerScore:
    """
    Score an answer to `question` against its expected sources and abstentions.

    Purpose: `score-answers-command`, the before/after check of each answer change (#137).
    """
    cited_docs = {cid.split("#")[0] for cid in answer.cited_ids()}
    expected = list(dict.fromkeys(e.source for p in question.parts for e in p.expected
                                  if e.due is None))
    return AnswerScore(
        cited_sources=[s for s in expected if s in cited_docs],
        uncited_sources=[s for s in expected if s not in cited_docs],
        abstaining_parts=sum(p.abstains for p in answer.parts),
        abstentions_stating_scope=sum(p.abstains and SCOPE_PREFIX in p.answer
                                      for p in answer.parts),
        expected_abstentions=sum(p.abstain for p in question.parts),
        dropped_sentences=sum(len(p.dropped_sentences) for p in answer.parts))
