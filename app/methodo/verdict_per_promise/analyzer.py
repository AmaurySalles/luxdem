"""
The model call of the per-promise verdict: one Statement of the coalition agreement against
the dossiers closest to it, and the rules that settle its assessment.
"""
from typing import Any  # the model's JSON

from ecodev_core import logger_get
from ollama import Client
from pydantic import BaseModel

from app.domain_model import Instrument
from app.domain_model import StatementAssessment
from app.domain_model import TextStage
from app.methodo.cited_verdict import CitedVerdict
from app.methodo.cited_verdict import format_passages
from app.methodo.cited_verdict import generate_cited_verdict
from app.methodo.cited_verdict import SOURCE_RULES
from app.methodo.evidence import find_citations
from app.methodo.evidence import find_overcited_sentences
from app.methodo.evidence import Passage
from app.methodo.verdict_per_promise.candidates import CandidateDossier

log = logger_get(__name__)

# Bumped with each change to the per-statement prompt, so stored verdicts are regenerated
STATEMENT_VERDICT_PROMPT_VERSION = 2  # 2: candidates read in their enacted text (#86)
_PUBLISHED = "Publié"
_NOT_PUBLISHED = "Non publié"
_STATEMENT_SYSTEM_PROMPT = f"""You are an expert in Luxembourg legislative analysis.
You will receive:
1. One statement of the coalition agreement 2023-2028 (a government promise), with the
   passage of the agreement it comes from
2. Candidate laws, bills and draft regulations filed since the Government took office, each
   marked "{_PUBLISHED}" or "{_NOT_PUBLISHED}": a summary for orientation, then verbatim passages
   of its enacted text when it has one (the published law [law/<number>#<article>], else the
   texte voté [law/<number>#<n>]), else of the bill as tabled [dossier/...].
   They were found by similarity: some, or all, may have nothing to do with the statement.

{SOURCE_RULES}

Your task: say which candidates act on the statement, and how far the statement is delivered.

A candidate acts on the statement only if one of its passages shows a provision that does
what the statement promises, or part of it. Dealing with the same subject is not enough.
List only the candidates that act on it, each with what it does for the statement and the
citation of the passage that shows it. If none does, return an empty list.

Choose one assessment, by these definitions:
- "{StatementAssessment.Delivered.value}": "{_PUBLISHED}" candidates, taken together, do everything
  the statement promises.
- "{StatementAssessment.Partial.value}": "{_PUBLISHED}" candidates do part of it; name the
  missing part as a gap, with the citation of the statement's passage.
- "{StatementAssessment.InProgress.value}": candidates act on it, but none of them is "{_PUBLISHED}".
- "{StatementAssessment.NoAction.value}": no candidate acts on it.
Only "{_PUBLISHED}" candidates deliver; a "{_NOT_PUBLISHED}" one is an intent.
When "{_PUBLISHED}" candidates do part of the statement and a "{_NOT_PUBLISHED}" one would do the
rest, the assessment is "{StatementAssessment.Partial.value}".
When no candidate acts on the statement, say so in one sentence citing the statement's passage.
Call the coalition agreement "l'accord de coalition 2023-2028"; write no English words.

Return ONLY a valid JSON object with these exact fields:
{{
  "dossiers": [{{"number": "the candidate's number", "contribution": "what it does [ids]"}}, ...],
  "assessment": "one of the four assessments above",
  "analysis_text": "prose analysis, each paragraph ending with its citations",
  "gaps_identified": ["what the statement promises that no published candidate does [ids]", ...],
  "conclusion": "1-2 sentence judgment explaining the assessment"
}}"""  # noqa: E501


class StatementUnderReview(BaseModel):
    """A Statement as the verdict needs it."""
    text: str
    topic: str  # its Topic's heading path
    instrument: Instrument | None
    passage: Passage  # the chunk of the agreement holding its quote


class DossierContribution(BaseModel):
    """A dossier found to act on the Statement."""
    number: str
    title: str
    published: bool
    text_stage: TextStage | None = None  # None: stored before prompt version 2
    contribution: str  # what it does for the Statement, with its citations


class StatementVerdictResult(CitedVerdict):
    """
    One Statement of the coalition agreement against the dossiers filed since the Government
    took office.

    NOTE: `coalition_commitments` (inherited) stays empty: the Statement is the commitment.
    """
    coalition_commitments: list[str] = []
    statement: str
    assessment: StatementAssessment | None = None  # None: the model's answer fits no rule
    model_assessment: str = ""  # what the model answered, kept when the rules overrule it
    dossiers: list[DossierContribution] = []
    candidates_considered: list[str] = []  # dossier numbers shown to the model


def generate_statement_verdict(client: Client,
                               statement: StatementUnderReview,
                               candidates: list[CandidateDossier],
                               summaries: dict[str, str],
                               ) -> StatementVerdictResult:
    """
    Verdict on one Statement against its candidate dossiers.

    Purpose: the one model call per Statement of `pipeline.statement_verdict_pipeline`.

    NOTE: with no candidate at all the model is not called: nothing could act on the Statement.

    Args:
        client: Ollama client of the pinned chat model.
        statement: the Statement judged.
        candidates: the eligible dossiers closest to it, each with its passages.
        summaries: summary per dossier number, for orientation.

    Returns:
        The verdict, its assessment settled by `settle_assessment`.
    """
    if not candidates:
        return StatementVerdictResult(
            statement=statement.text, analysis_text="", gaps_identified=[], conclusion="",
            passages=[statement.passage],
            assessment=settle_assessment("", has_action=False, has_published_action=False,
                                         instrument=statement.instrument))
    user_msg = "\n\n".join([
        f"## Statement of the coalition agreement ({statement.topic})\n{statement.text}\n\n"
        f"Passage:\n{format_passages([statement.passage])}",
        "## Candidates",
        *(f"### #{c.dossier.number} — {c.dossier.title}\n"
          f"**Type**: {c.dossier.type} | **Status**: "
          f"{_PUBLISHED if c.is_published else _NOT_PUBLISHED} | **Text stage**: "
          f"{c.text_stage.value}\n\n"
          f"Summary: {summaries.get(c.dossier.number, '')}\n\n"
          f"Passages:\n{format_passages(c.passages)}" for c in candidates),
    ])
    passages = [statement.passage, *(p for c in candidates for p in c.passages)]
    verdict, parsed = generate_cited_verdict(client, _STATEMENT_SYSTEM_PROMPT, user_msg, passages,
                                             label=f"statement '{statement.text[:60]}'")
    contributions = _contributions(parsed.get("dossiers", []), candidates)
    model_assessment = str(parsed.get("assessment", ""))
    assessment = settle_assessment(
        model_assessment, has_action=bool(contributions),
        has_published_action=any(c.published for c in contributions),
        instrument=statement.instrument)
    if assessment is None or assessment.value != model_assessment:
        log.warning(f"Statement '{statement.text[:60]}': model answered {model_assessment!r}, "
                    f"settled as {assessment.value if assessment else None!r}")
    # the contributions go through the same citation checks as the rest of the verdict
    known = {p.id for p in passages}
    cited = find_citations("\n".join(c.contribution for c in contributions))
    checks = {
        "unknown_citations": sorted(set(verdict.unknown_citations) | (set(cited) - known)),
        "uncited_items": [*verdict.uncited_items,
                          *(c.contribution for c in contributions
                            if not find_citations(c.contribution))],
        "overcited_sentences": [
            *verdict.overcited_sentences,
            *(s for c in contributions for s in find_overcited_sentences(c.contribution))],
    }
    return StatementVerdictResult(
        statement=statement.text, assessment=assessment, model_assessment=model_assessment,
        dossiers=contributions, candidates_considered=[c.dossier.number for c in candidates],
        **(verdict.model_dump() | checks))


def settle_assessment(model_assessment: str,
                      has_action: bool,
                      has_published_action: bool,
                      instrument: Instrument | None,
                      ) -> StatementAssessment | None:
    """
    The assessment the rules allow, given which dossiers the model found to act on the Statement.

    Purpose: keeps the parts of the verdict that are facts (is there a dossier, is it
    published, what instrument) out of the model's hands; it only chooses between
    delivered and partly delivered.

    Args:
        model_assessment: the assessment the model answered.
        has_action: a candidate acts on the Statement.
        has_published_action: one of those is published.
        instrument: the Statement's instrument.

    Returns:
        - no action: "sans suite" for a Legislation Statement, else "non vérifiable" (it may
          have been delivered by means the documents consulted do not hold);
        - action, none published: "en cours";
        - published action: the model's "tenu" or "partiellement tenu"; None if it answered
          anything else, which contradicts the dossiers it listed.
    """
    if not has_action:
        return (StatementAssessment.NoAction if instrument is Instrument.Legislation
                else StatementAssessment.Unverifiable)
    if not has_published_action:
        return StatementAssessment.InProgress
    delivered = {a.value: a for a in (StatementAssessment.Delivered, StatementAssessment.Partial)}
    return delivered.get(model_assessment)


def _contributions(raw: list[Any], candidates: list[CandidateDossier]) -> list[DossierContribution]:
    """Acting dossiers from the model's JSON; malformed or unknown ones are dropped and logged."""
    by_number = {c.dossier.number: c for c in candidates}
    contributions: dict[str, DossierContribution] = {}
    for item in raw if isinstance(raw, list) else []:
        number = str(item.get("number", "")).lstrip("#") if isinstance(item, dict) else ""
        if number not in by_number or not isinstance(item.get("contribution"), str):
            log.warning(f"Dossier contribution dropped (malformed or not a candidate): {item!r}")
            continue
        candidate = by_number[number]
        contributions[number] = DossierContribution(
            number=number, title=candidate.dossier.title, published=candidate.is_published,
            text_stage=candidate.text_stage,
            contribution=item["contribution"])
    return list(contributions.values())
