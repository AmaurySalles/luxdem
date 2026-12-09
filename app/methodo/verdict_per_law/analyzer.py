"""
The model call of the per-law verdict: one law against the coalition excerpts closest to it
and against ONH research (demo of 2026-11-27).
"""
from dataclasses import dataclass
from typing import Any  # the model's JSON

from ecodev_core import logger_get
from ollama import Client
from pydantic import BaseModel

from app.domain_model import LawAssessment
from app.domain_model import OnhStance
from app.methodo.cited_verdict import CitedVerdict
from app.methodo.cited_verdict import format_passages
from app.methodo.cited_verdict import generate_cited_verdict
from app.methodo.cited_verdict import SOURCE_RULES
from app.methodo.evidence import find_citations
from app.methodo.evidence import find_overcited_sentences
from app.methodo.evidence import Passage

log = logger_get(__name__)


@dataclass(frozen=True)
class LawUnderReview:
    number: str
    title: str
    status: str
    summary: str


class OnhFinding(BaseModel):
    finding: str  # an ONH finding or recommendation, with its citation
    stance: OnhStance | None = None  # None: the model gave none of the three


class LawVerdict(CitedVerdict):
    """
    One law against the coalition agreement and against ONH research (demo of 2026-11-27).

    Defaults keep verdicts stored before the ONH leg (prompt version 2) loadable.
    """
    dossier_number: str
    assessment: LawAssessment | None = None  # None: the model gave none of the three
    onh_findings: list[OnhFinding] = []
    onh_conclusion: str = ""


# Bumped with each change to the per-law prompt, so stored verdicts are regenerated
LAW_VERDICT_PROMPT_VERSION = 5  # 5: enacted text of published laws (#112)
_DOSSIER_SYSTEM_PROMPT = f"""You are an expert in Luxembourg housing policy and
legislative analysis.
You will receive:
1. One law or legislative proposal, with its status: a summary for orientation, then verbatim
   passages of the bill as tabled (document de dépôt); for an enacted law, also verbatim
   articles of the published law, cited [law/<number>#<article>]
2. Excerpts from the coalition agreement 2023-2028 (government promises / KPIs)
3. ONH (Observatoire National de l'Habitat) research reports: verbatim passages with their
   findings and recommendations

{SOURCE_RULES}

Your task has two parts.

Part 1: assess which coalition commitments this law delivers on, how far, and what those
commitments still need that this law leaves out.

- List only the commitments this law acts on; if it acts on none of the excerpts, say so.
- For an enacted law: assess its impact against ONH data. The published law is what passed;
  the dépôt is what was proposed. Base what the law does on the published articles, and
  where they differ from the dépôt, follow the published law.
- For a law in progress: treat it as pending intent
- Call the coalition agreement "l'accord de coalition 2023-2028"; write no English words.

Choose one assessment, by these definitions:
- "{LawAssessment.Delivers.value}": the law does what the commitments it acts on promise.
- "{LawAssessment.Partial.value}": the law acts on a commitment but leaves out a specific part
  of it; name that part as a gap, with the citation of the commitment.
- "{LawAssessment.Unrelated.value}": the law acts on none of the commitments given.
A law that does what it set out to do is not partial because other commitments remain open.

Part 2: compare the law with the ONH research. List each constat or recommendation of the ONH
passages that bears on what this law does, with its citation. Only these count:
- a constat: a measured result, figure or observed trend (prices, shortages, who is excluded,
  how an aid is used);
- a recommendation: what the ONH says should be done.
Never list a description of a law, a policy, its history, a survey or its method: that is
context, not a constat. If no constat or recommendation bears on the law, return an empty list.
For each, say whether the law:
- "{OnhStance.Follows.value}": acts in the direction it points to;
- "{OnhStance.Contradicts.value}": acts against it;
- "{OnhStance.NotAddressed.value}": leaves aside a recommendation on the law's own subject
  (use it for recommendations only, never for a plain constat).
Write « constat », never "finding".

Return ONLY a valid JSON object with these exact fields:
{{
  "assessment": "one of the three assessments above",
  "coalition_commitments": ["commitment 1 [coalition#...]", ...],
  "analysis_text": "multi-paragraph prose analysis, each paragraph ending with its citations",
  "gaps_identified": ["gap 1 [ids]", ...],
  "conclusion": "2-3 sentence judgment explaining the assessment",
  "onh_findings": [{{"finding": "constat or recommendation [onh/...#...]",
                     "stance": "one of the three stances above"}}, ...],
  "onh_conclusion": "1-2 sentences: does the law follow the ONH research, and where not"
}}"""


def generate_dossier_verdict(client: Client, law: LawUnderReview, coalition: list[Passage],
                             law_passages: list[Passage], enacted_passages: list[Passage],
                             onh: list[Passage]) -> LawVerdict:
    """
    Verdict on one law against the coalition excerpts closest to it.

    NOTE: `enacted_passages` are articles of the published law (#112), empty while the law is
    not published; the prompt then shows the dépôt passages only.
    """
    enacted = (f"\n\nEnacted text (published law):\n{format_passages(enacted_passages)}"
               if enacted_passages else "")
    user_msg = "\n\n".join([
        f"## Law\n### #{law.number} — {law.title}\n**Status**: {law.status}\n\n"
        f"Summary: {law.summary}\n\nPassages of the dépôt:\n{format_passages(law_passages)}"
        f"{enacted}",
        f"## Coalition Agreement 2023–2028 (relevant excerpts)\n{format_passages(coalition)}",
        f"## ONH Research Reports\n{format_passages(onh)}",
    ])
    verdict, parsed = generate_cited_verdict(client, _DOSSIER_SYSTEM_PROMPT, user_msg,
                                             [*coalition, *law_passages, *enacted_passages,
                                              *onh],
                                             label=f"#{law.number}")
    assessments = {a.value: a for a in LawAssessment}
    assessment = assessments.get(parsed.get("assessment", ""))
    if assessment is None:
        log.warning(f"Verdict for #{law.number}: no valid assessment {parsed.get('assessment')!r}")
    findings = _onh_findings(parsed.get("onh_findings", []))
    onh_conclusion = parsed.get("onh_conclusion", "")
    # the ONH leg goes through the same citation checks as the coalition leg
    known = {p.id for p in verdict.passages}
    onh_cited = find_citations("\n".join([*(f.finding for f in findings), onh_conclusion]))
    checks = {
        "unknown_citations": sorted(set(verdict.unknown_citations) | (set(onh_cited) - known)),
        "uncited_items": [*verdict.uncited_items,
                          *(f.finding for f in findings if not find_citations(f.finding))],
        "overcited_sentences": [
            *verdict.overcited_sentences,
            *(s for f in findings for s in find_overcited_sentences(f.finding))],
    }
    return LawVerdict(dossier_number=law.number, assessment=assessment, onh_findings=findings,
                      onh_conclusion=onh_conclusion, **(verdict.model_dump() | checks))


def _onh_findings(raw: list[Any]) -> list[OnhFinding]:
    """Findings from the model's JSON; malformed entries are dropped and logged."""
    stances = {s.value: s for s in OnhStance}
    findings = []
    for item in raw:
        if not (isinstance(item, dict) and isinstance(item.get("finding"), str)):
            log.warning(f"Malformed ONH finding dropped: {item!r}")
            continue
        findings.append(OnhFinding(finding=item["finding"], stance=stances.get(item.get("stance"))))
    return findings
