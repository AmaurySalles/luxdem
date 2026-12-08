"""
Generates the topic analysis using a local LLM, cross-referencing:
- Coalition agreement promises (KPI baseline)
- Enacted/in-progress/rejected laws
- ONH empirical research findings

The per-law and per-promise verdicts live in `verdict_per_law/` and `verdict_per_promise/`;
what all three share is in `cited_verdict.py`.
"""
from dataclasses import dataclass

from ecodev_core import logger_get
from ollama import Client

from app.methodo.cited_verdict import CitedVerdict
from app.methodo.cited_verdict import format_passages
from app.methodo.cited_verdict import generate_cited_verdict
from app.methodo.cited_verdict import SOURCE_RULES
from app.methodo.evidence import Passage
from app.methodo.reranker import RankedLaw
from app.methodo.reranker import RankedOnh

log = logger_get(__name__)


class TopicAnalysisResult(CitedVerdict):
    topic: str
    matched_laws: list[RankedLaw]
    matched_onh_reports: list[RankedOnh]


@dataclass(frozen=True)
class VerdictEvidence:
    """Passages per source: coalition excerpts, laws by dossier number, ONH reports by id."""
    coalition: list[Passage]
    laws: dict[str, list[Passage]]
    onh: dict[int, list[Passage]]

    def all_passages(self) -> list[Passage]:
        return [*self.coalition, *(p for ps in self.laws.values() for p in ps),
                *(p for ps in self.onh.values() for p in ps)]


_JSON_FIELDS = """Return ONLY a valid JSON object with these exact fields:
{
  "coalition_commitments": ["commitment 1 [coalition#...]", ...],
  "analysis_text": "multi-paragraph prose analysis, each paragraph ending with its citations",
  "gaps_identified": ["gap 1 [ids]", ...],
  "conclusion": "2-3 sentence judgment on track/partially/failing"
}"""

_ANALYSIS_SYSTEM_PROMPT = f"""You are an expert in Luxembourg housing policy and legislative analysis.
You will receive:
1. A topic/issue to analyze
2. Excerpts from the coalition agreement 2023-2028 (government promises / KPIs)
3. Relevant laws and legislative proposals (with their status: enacted, in progress, or rejected):
   a summary for orientation, then verbatim passages
4. ONH (Observatoire National de l'Habitat) research reports: a summary, then verbatim passages

{SOURCE_RULES}

Your task: assess whether the government's legislative response is delivering on its coalition commitments for this topic.

- For enacted laws: assess actual impact based on ONH data
- For laws in progress: note them as pending intent
- For rejected/withdrawn laws: treat as failed attempts and flag the gap

{_JSON_FIELDS}"""  # noqa: E501


def generate_analysis(
    client: Client,
    topic: str,
    evidence: VerdictEvidence,
    ranked_laws: list[RankedLaw],
    ranked_onh: list[RankedOnh],
) -> TopicAnalysisResult:
    user_msg = _build_analysis_prompt(topic, evidence, ranked_laws, ranked_onh)
    verdict, _ = generate_cited_verdict(client, _ANALYSIS_SYSTEM_PROMPT, user_msg,
                                        evidence.all_passages(), label=f"'{topic}'")
    return TopicAnalysisResult(topic=topic, matched_laws=ranked_laws,
                               matched_onh_reports=ranked_onh, **verdict.model_dump())


def _build_analysis_prompt(
    topic: str,
    evidence: VerdictEvidence,
    ranked_laws: list[RankedLaw],
    ranked_onh: list[RankedOnh],
) -> str:
    parts = [f"## Topic\n{topic}\n"]

    if evidence.coalition:
        parts.append("## Coalition Agreement 2023–2028 (relevant excerpts)")
        parts.append(format_passages(evidence.coalition))

    if ranked_laws:
        parts.append("\n## Laws and Legislative Proposals")
        for law in ranked_laws:
            parts.append(
                f"### #{law.dossier_number} — {law.dossier_title}\n"
                f"**Status**: {law.status} | **Relevance**: {law.relevance_score:.2f}\n\n"
                f"Summary: {law.summary}\n\n"
                f"Passages:\n{format_passages(evidence.laws.get(law.dossier_number, []))}"
            )

    if ranked_onh:
        parts.append("\n## ONH Research Reports")
        for report in ranked_onh:
            parts.append(
                f"### {report.title} (Category: {report.category})\n"
                f"**Relevance**: {report.relevance_score:.2f}\n\n"
                f"Summary: {report.summary}\n\n"
                f"Passages:\n{format_passages(evidence.onh.get(report.onh_id, []))}"
            )

    return "\n\n".join(parts)
