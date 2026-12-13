"""
The model call of the per-law verdict: one law against the coalition excerpts closest to it
and against ONH research (demo of 2026-11-27).
"""
from dataclasses import dataclass
from typing import Any  # the model's JSON

from ecodev_core import logger_get
from ollama import Client
from pydantic import BaseModel

from app.domain_model import ChangeKind
from app.domain_model import ChangeStage
from app.domain_model import LawAssessment
from app.domain_model import OnhStance
from app.domain_model import TextStage
from app.methodo.cited_verdict import CitedVerdict
from app.methodo.cited_verdict import format_passages
from app.methodo.cited_verdict import generate_cited_verdict
from app.methodo.cited_verdict import SOURCE_RULES
from app.methodo.evidence import DocEvidence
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
    text_stage: TextStage


class OnhFinding(BaseModel):
    finding: str  # an ONH finding or recommendation, with its citation
    stance: OnhStance | None = None  # None: the model gave none of the three


class KeyChange(BaseModel):
    """One provision that changed between the dépôt and the enacted text (#86)."""
    provision: str  # the article or measure, as the model names it
    change: ChangeKind | None = None  # None: the model gave none of the four
    stage: ChangeStage | None = None  # None: not given, or no amendment passage shows it
    explanation: str  # what changed and why, with its citations


class LawVerdict(CitedVerdict):
    """
    One law against the coalition agreement and against ONH research (demo of 2026-11-27),
    and how its text changed from the dépôt to the enacted text (#86).

    Defaults keep verdicts stored before the ONH leg (prompt version 2) and before intent vs
    enacted (prompt version 6) loadable.
    """
    dossier_number: str
    assessment: LawAssessment | None = None  # None: the model gave none of the three
    onh_findings: list[OnhFinding] = []
    onh_conclusion: str = ""
    text_stage: TextStage | None = None
    intent_summary: str = ""
    enacted_summary: str = ""  # empty while the text is neither voted nor published
    key_changes: list[KeyChange] = []

    def claim_texts(self) -> list[str]:
        """
        Every text field that may cite passages.

        Purpose: the beta site shows the passages these cite (#108); a reviewer's edit may only
        cite passages the verdict saw.
        """
        return [self.analysis_text, self.conclusion, *self.coalition_commitments,
                *self.gaps_identified, *(f.finding for f in self.onh_findings),
                self.onh_conclusion, self.intent_summary, self.enacted_summary,
                *(c.explanation for c in self.key_changes)]

    def cited_passages(self) -> list[Passage]:
        """The passages the verdict cites, in the order it saw them."""
        cited = {pid for text in self.claim_texts() for pid in find_citations(text)}
        return [p for p in self.passages if p.id in cited]


# Bumped with each change to the per-law prompt, so stored verdicts are regenerated
# 5: enacted text of published laws (#112); 6: intent vs enacted, CHD documents (#86, #87)
LAW_VERDICT_PROMPT_VERSION = 6
_DOSSIER_SYSTEM_PROMPT = f"""You are an expert in Luxembourg housing policy and
legislative analysis.
You will receive:
1. One law or legislative proposal, with its status and text stage: a summary for orientation,
   then verbatim passages of the bill as tabled (document de dépôt, the intent); for a
   published law, verbatim articles of the published law, cited [law/<number>#<article>]; for
   a law voted but not yet published, verbatim passages of the texte voté, cited
   [law/<number>#<n>]
2. Passages of the documents of the legislative process, grouped by document under its title:
   amendments of the government or of the Chambre [amendment/...], avis of the Conseil d'État,
   the chambres professionnelles and other bodies [avis/...], the rapport de la commission
   [committee_report/...] and prises de position du Gouvernement [government_position/...]
3. Excerpts from the coalition agreement 2023-2028 (government promises / KPIs)
4. ONH (Observatoire National de l'Habitat) research reports: verbatim passages with their
   findings and recommendations

{SOURCE_RULES}

Sources of the legislative process:
- The rapport de la commission states what the commission intended and why it changed the
  text. Its rapporteur usually belongs to the majority: report it as the commission's view,
  never as a neutral judgment.
- For what the Conseil d'État, a chambre or another body said, cite its own avis, never the
  rapport's summary of it. Cite the rapport only for the commission's own reasons.

Your task has three parts.

Part 1: intent vs enacted text.
- "intent_summary": 2-3 sentences on what the dépôt set out to do, citing dépôt passages.
- "enacted_summary": 2-3 sentences on what the published law or the texte voté does, citing
  its passages. For a texte voté, say it is not yet published. Leave it empty when you were
  given no enacted text.
- "key_changes": the provisions the passages show changed between the dépôt and the enacted
  text (or, with no enacted text, the changes the amendments propose so far). For each, give
  the provision, the change, the amendments that brought it and an explanation of what changed
  and why, citing both versions or the amendment, and the avis or rapport that gives the reason.
  Only list a change a passage states. A provision missing from your passages is not removed:
  you see only some passages. If the passages show no change, return an empty list.
  Changes, by these definitions:
  - "{ChangeKind.Added.value}": a provision the dépôt did not have;
  - "{ChangeKind.Removed.value}": a provision of the dépôt that a passage says is deleted;
  - "{ChangeKind.Strengthened.value}" / "{ChangeKind.Weakened.value}": the provision goes
    further, or less far, than in the dépôt (amounts, scope, who it covers, obligations).
  Stages: "{ChangeStage.GovernmentAmendment.value}" or
  "{ChangeStage.ParliamentaryAmendment.value}", from the title of the amendment that brought it;
  leave it empty when no amendment passage shows it.

Part 2: assess which coalition commitments this law delivers on, how far, and what those
commitments still need that this law leaves out.

- List only the commitments this law acts on; if it acts on none of the excerpts, say so.
- Judge delivery on the enacted text only: the published law, else the texte voté. The dépôt
  is what was proposed; where the enacted text differs from it, follow the enacted text.
- For an enacted law: assess its impact against ONH data.
- For a law not yet voted: treat it as pending intent
- Call the coalition agreement "l'accord de coalition 2023-2028"; write no English words.

Choose one assessment, by these definitions:
- "{LawAssessment.Delivers.value}": the law does what the commitments it acts on promise.
- "{LawAssessment.Partial.value}": the law acts on a commitment but leaves out a specific part
  of it; name that part as a gap, with the citation of the commitment.
- "{LawAssessment.Unrelated.value}": the law acts on none of the commitments given.
A law that does what it set out to do is not partial because other commitments remain open.

Part 3: compare the law with the ONH research. List each constat or recommendation of the ONH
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
  "onh_conclusion": "1-2 sentences: does the law follow the ONH research, and where not",
  "intent_summary": "2-3 sentences [dossier/...#...]",
  "enacted_summary": "2-3 sentences [law/...#...], or empty",
  "key_changes": [{{"provision": "the article or measure",
                    "change": "one of the four changes above",
                    "stage": "one of the two stages above, or empty",
                    "explanation": "what changed and why [ids]"}}, ...]
}}"""


def generate_dossier_verdict(client: Client, law: LawUnderReview, coalition: list[Passage],
                             law_passages: list[Passage], enacted_passages: list[Passage],
                             process_documents: list[DocEvidence],
                             onh: list[Passage]) -> LawVerdict:
    """
    Verdict on one law against the coalition excerpts closest to it, and how its text changed.

    NOTE: `enacted_passages` are articles of the published law (#112), else passages of the
    texte voté (#87); empty while the law is not voted. `process_documents` are its amendments,
    avis, rapport and prises de position, each with its best passages.
    """
    user_msg = "\n\n".join([
        f"## Law\n### #{law.number} — {law.title}\n**Status**: {law.status}\n"
        f"**Text stage**: {law.text_stage.value}\n\n"
        f"Summary: {law.summary}\n\nPassages of the dépôt:\n{format_passages(law_passages)}"
        f"{_enacted_section(law.text_stage, enacted_passages)}",
        f"## Legislative process\n{_format_documents(process_documents) or 'None'}",
        f"## Coalition Agreement 2023–2028 (relevant excerpts)\n{format_passages(coalition)}",
        f"## ONH Research Reports\n{format_passages(onh)}",
    ])
    process_passages = [p for doc in process_documents for p in doc.passages]
    verdict, parsed = generate_cited_verdict(client, _DOSSIER_SYSTEM_PROMPT, user_msg,
                                             [*coalition, *law_passages, *enacted_passages,
                                              *process_passages, *onh],
                                             label=f"#{law.number}")
    assessments = {a.value: a for a in LawAssessment}
    assessment = assessments.get(parsed.get("assessment", ""))
    if assessment is None:
        log.warning(f"Verdict for #{law.number}: no valid assessment {parsed.get('assessment')!r}")
    findings = _onh_findings(parsed.get("onh_findings", []))
    onh_conclusion = parsed.get("onh_conclusion", "")
    key_changes = _key_changes(parsed.get("key_changes", []))
    intent_summary = parsed.get("intent_summary", "")
    enacted_summary = parsed.get("enacted_summary", "")
    # the ONH leg and intent vs enacted go through the same citation checks as the coalition leg
    items = [*(f.finding for f in findings), *(c.explanation for c in key_changes)]
    known = {p.id for p in verdict.passages}
    cited = find_citations("\n".join([*items, onh_conclusion, intent_summary, enacted_summary]))
    checks = {
        "unknown_citations": sorted(set(verdict.unknown_citations) | (set(cited) - known)),
        "uncited_items": [*verdict.uncited_items,
                          *(item for item in items if not find_citations(item))],
        "overcited_sentences": [*verdict.overcited_sentences,
                                *(s for item in items for s in find_overcited_sentences(item))],
    }
    return LawVerdict(dossier_number=law.number, assessment=assessment, onh_findings=findings,
                      onh_conclusion=onh_conclusion, text_stage=law.text_stage,
                      intent_summary=intent_summary, enacted_summary=enacted_summary,
                      key_changes=key_changes, **(verdict.model_dump() | checks))


def _enacted_section(text_stage: TextStage, enacted_passages: list[Passage]) -> str:
    """The enacted text under a heading naming where it comes from; empty without passages."""
    if not enacted_passages:
        return ""
    source = ("published law" if text_stage is TextStage.Published
              else "texte voté: adopted, not yet published")
    return f"\n\nEnacted text ({source}):\n{format_passages(enacted_passages)}"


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


def _key_changes(raw: list[Any]) -> list[KeyChange]:
    """Key changes from the model's JSON; malformed entries are dropped and logged."""
    changes = {c.value: c for c in ChangeKind}
    stages = {s.value: s for s in ChangeStage}
    key_changes = []
    for item in raw:
        if not (isinstance(item, dict) and isinstance(item.get("provision"), str)
                and isinstance(item.get("explanation"), str)):
            log.warning(f"Malformed key change dropped: {item!r}")
            continue
        key_changes.append(KeyChange(provision=item["provision"],
                                     change=changes.get(item.get("change")),
                                     stage=stages.get(item.get("stage")),
                                     explanation=item["explanation"]))
    return key_changes


def _format_documents(documents: list[DocEvidence]) -> str:
    """Each document's title (chd.lu label), then its passages."""
    return "\n\n".join(f"### {doc.metadata['label']}\n{format_passages(doc.passages)}"
                       for doc in documents)
