"""
The automatic source check (Darius, 2026-12-15): a verdict reaches the public read API only
when every citation resolves, no item is empty, and every factual claim shares enough of its
words with the passages it cites. Judgments (conclusion, gaps) are left to the expert review.
"""
import re
import unicodedata
from dataclasses import dataclass

from app.methodo.evidence import find_citations
from app.methodo.evidence import Passage
from app.methodo.question_answer import CitedAnswer
from app.methodo.verdict_per_law.analyzer import LawVerdict
from app.methodo.verdict_per_promise.analyzer import StatementVerdictResult

MIN_OVERLAP = 0.35  # share of a claim's key words found in its cited passages (pre-check)
_CITATION = re.compile(r"\[[^\[\]]*\]")
_SENTENCE = re.compile(r"(?<=\])\s+")
_WORD = re.compile(r"[a-z0-9]{4,}")
_STOPWORDS = frozenset("""
le la les un une des du de d l et ou à au aux en dans par pour sur avec sans ce cet cette ces
qui que quoi dont où est sont été être a ont avait sera ne pas plus moins se sa son ses leur
leurs il elle ils elles on nous vous y comme mais si ainsi afin entre lors loi projet
proposition texte gouvernement article alinéa point notamment également aussi très tout tous
toute toutes""".split())


_FOLDED_STOPWORDS = frozenset(
    "".join(c for c in unicodedata.normalize("NFKD", w) if not unicodedata.combining(c))
    for w in _STOPWORDS)


@dataclass(frozen=True)
class CheckFailure:
    """Why a verdict does not pass, for the gate's report."""
    reason: str  # 'unknown citation', 'empty item' or 'claim not in its sources'
    detail: str  # the citation id or the start of the claim


def statement_check(result: StatementVerdictResult) -> list[CheckFailure]:
    """Failures of a per-promise verdict: its analysis and each law's contribution are facts."""
    items = [result.conclusion, result.analysis_text, *result.gaps_identified,
             *(d.contribution for d in result.dossiers)]
    claims = [*_sentences(result.analysis_text), *(d.contribution for d in result.dossiers)]
    return _check(result.passages, result.unknown_citations, items, claims)


def law_check(verdict: LawVerdict) -> list[CheckFailure]:
    """
    Failures of a per-law verdict: analysis, intent, key changes and ONH findings are facts
    (a finding reading only "constat [id]" shares no word with its passage).
    """
    items = [verdict.conclusion, verdict.analysis_text]
    claims = [*_sentences(verdict.analysis_text), verdict.intent_summary,
              *(c.explanation for c in verdict.key_changes),
              *(f.finding for f in verdict.onh_findings)]
    return _check(verdict.passages, verdict.unknown_citations, items, claims)


def answer_check(answer: CitedAnswer) -> list[CheckFailure]:
    """Failures of a cited answer: each sentence of a non-abstaining part is a fact."""
    answered = [part.answer for part in answer.parts if not part.abstains]
    claims = [sentence for text in answered for sentence in _sentences(text)]
    return _check(answer.passages, [], answered, claims)


def _check(passages: list[Passage], unknown: list[str], items: list[str],
           claims: list[str]) -> list[CheckFailure]:
    texts = {p.id: p.text for p in passages}
    cited = {pid for text in [*items, *claims] for pid in find_citations(text)}
    failures = [CheckFailure("unknown citation", pid)
                for pid in sorted(set(unknown) | (cited - texts.keys()))]
    failures += [CheckFailure("empty item", text[:80]) for text in items
                 if not _words(_CITATION.sub("", text))]
    for claim in claims:
        ids = find_citations(claim)
        claim_words = _words(_CITATION.sub("", claim))
        if not ids:
            continue
        source_words = set().union(*(_words(texts.get(pid, "")) for pid in ids))
        if len(claim_words & source_words) / max(1, len(claim_words)) < MIN_OVERLAP:
            failures.append(CheckFailure("claim not in its sources", claim[:80]))
    return failures


def _sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE.split(text) if s.strip()]


def _words(text: str) -> set[str]:
    folded = unicodedata.normalize("NFKD", text.lower())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return {w for w in _WORD.findall(folded) if w not in _FOLDED_STOPWORDS}
