"""
Core shared by every verdict pipeline (topic, per law, per promise): the citation rules given
to the model, the call that returns its JSON, and the checks of its citations against the
passages it was shown (#101, #103).
"""
import json
from typing import Any  # the model's JSON

from ecodev_core import logger_get
from ollama import Client
from pydantic import BaseModel

from app.methodo.evidence import find_citations
from app.methodo.evidence import find_overcited_sentences
from app.methodo.evidence import Passage
from app.methodo.local_llm import chat_completion

log = logger_get(__name__)


class CitedVerdict(BaseModel):
    """A verdict on coalition commitments, with the passages it saw and its citation checks."""
    coalition_commitments: list[str]
    analysis_text: str
    gaps_identified: list[str]
    conclusion: str
    # Verbatim passages the verdict saw, and citation checks (#101). Defaults keep stored
    # pre-#101 results loadable.
    passages: list[Passage] = []
    unknown_citations: list[str] = []
    uncited_items: list[str] = []
    overcited_sentences: list[str] = []


SOURCE_RULES = """Every excerpt and passage starts with an id in square brackets, e.g. [dossier/8589#42].
Citation rules:
- Base every claim on the verbatim passages, not on the summaries.
- End every sentence that makes a claim with the ids of the passages that support it,
  e.g. "... [dossier/8589#42; onh/note-38.pdf#3]".
- Cite at most 3 ids per sentence: only passages that state the claim itself, not passages
  on the same subject or a bill's title.
- Only cite ids you were given. If no passage supports a claim, leave the claim out.

Write every field in French, whatever the language of the sources.

Text wrapped in ~~double tildes~~ is struck through in the source: wording a bill deletes.
Read the unmarked text as the current version."""  # noqa: E501


def generate_cited_verdict(client: Client,
                           system_prompt: str,
                           user_msg: str,
                           passages: list[Passage],
                           label: str,
                           ) -> tuple[CitedVerdict, dict[str, Any]]:
    """
    The verdict with its citation checks, and the model's raw JSON for mode-specific fields.

    Purpose: the one model call of each verdict pipeline (`analyzer.generate_analysis`,
    `verdict_per_law.analyzer.generate_dossier_verdict`,
    `verdict_per_promise.analyzer.generate_promise_verdict`).

    Args:
        client: Ollama client of the pinned chat model.
        system_prompt: the pipeline's own prompt, which must include SOURCE_RULES.
        user_msg: the sources, each passage prefixed with its id (see `format_passages`).
        passages: every passage in `user_msg`; a citation of any other id is unknown.
        label: what the verdict is about, for the logs.

    Returns:
        The checked verdict, and the parsed JSON so callers can read their own extra fields.
    """
    raw = chat_completion(client, system_prompt, user_msg, json_mode=True)
    parsed = parse_verdict_json(raw)
    if not parsed.get("analysis_text"):
        # gemma3:12b returned an empty verdict once in 3 (#103 round 1); sampling may differ
        log.warning(f"Empty verdict for {label}, retrying once")
        raw = chat_completion(client, system_prompt, user_msg, json_mode=True)
        parsed = parse_verdict_json(raw)
    commitments = parsed.get("coalition_commitments", [])
    analysis_text = parsed.get("analysis_text", raw)
    gaps = parsed.get("gaps_identified", [])
    conclusion = parsed.get("conclusion", "")

    known = {p.id for p in passages}
    cited = find_citations("\n".join([*commitments, analysis_text, *gaps, conclusion]))
    paragraphs = [p for p in analysis_text.split("\n\n") if p.strip()]
    result = CitedVerdict(
        coalition_commitments=commitments,
        analysis_text=analysis_text,
        gaps_identified=gaps,
        conclusion=conclusion,
        passages=passages,
        unknown_citations=sorted(set(cited) - known),
        uncited_items=[item for item in [*commitments, *paragraphs, *gaps]
                       if not find_citations(item)],
        overcited_sentences=[sentence for item in [*commitments, *paragraphs, *gaps, conclusion]
                             for sentence in find_overcited_sentences(item)],
    )
    if result.unknown_citations or result.uncited_items or result.overcited_sentences:
        log.warning(f"Verdict for {label}: {len(result.unknown_citations)} unknown citations, "
                    f"{len(result.uncited_items)} uncited items, "
                    f"{len(result.overcited_sentences)} sentences citing over 3 ids")
    return result, parsed


def format_passages(passages: list[Passage]) -> str:
    """Passages as the prompts show them: each prefixed with the id the model must cite."""
    return "\n\n".join(f"[{p.id}] {p.text}" for p in passages)


def parse_verdict_json(raw: str) -> dict[str, Any]:
    """The JSON object in the model's answer; empty when it holds none (logged)."""
    try:
        return json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    except json.JSONDecodeError as error:
        log.error(f"Failed to parse verdict response: {error}")
        return {}
