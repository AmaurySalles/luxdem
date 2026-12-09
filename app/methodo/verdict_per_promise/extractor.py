"""
Cuts a Topic of the coalition agreement into Statements and scores each one: how binding it
is (engagement), how checkable (verifiability) and by what means it would be carried out
(instrument).
"""
from typing import Any  # the model's JSON

from ecodev_core import logger_get
from ollama import Client
from pydantic import BaseModel

from app.domain_model import Instrument
from app.methodo.cited_verdict import format_passages
from app.methodo.cited_verdict import parse_verdict_json
from app.methodo.local_llm import chat_completion
from app.methodo.verdict_per_promise.topics import TopicSource

log = logger_get(__name__)

# Bumped with each change to the extraction prompt, so stored Statements are regenerated
STATEMENT_PROMPT_VERSION = 1

_INSTRUMENTS = "\n".join(f'- "{instrument.value}": {covers}' for instrument, covers in {
    Instrument.Legislation: "creating, amending or repealing a law, tax rules included",
    Instrument.Regulation: "a règlement grand-ducal, a procedure or an administrative change",
    Instrument.Funding: "a subsidy, an aid, a guarantee or a budget line",
    Instrument.Investment: "the State building, buying or developing something itself",
    Instrument.Study: "an analysis, an evaluation, a consultation or a reflection",
    Instrument.Institution: "creating or reorganising a body, an agency or a register",
    Instrument.Other: "none of the above; say which in instrument_detail",
}.items())

_EXTRACTION_SYSTEM_PROMPT = f"""You are an analyst of the Luxembourg coalition agreement 2023-2028.
You will receive one sub-section of the agreement as verbatim passages, each starting with an
id in square brackets, e.g. [coalition#120].

Cut the sub-section into statements: one statement per distinct action or claim. A sentence
that holds several actions gives several statements. Leave nothing out: context and general
aims are statements too, they simply score low on engagement.

For each statement give:
- "quote": the sentence of the agreement it comes from, copied word for word from one passage.
- "passage_id": the id of that passage.
- "text": the statement reworded in French so that it reads on its own, without the rest of
  the sub-section: name the actor, the action and its object. Add nothing the agreement
  does not say.
- "engagement": a number from 0 to 1, how far the Government binds itself to act.
    0   = context only: a fact, a principle or a conclusion, no concrete action.
    0.5 = a direction or an intention, without a specific action to carry out
          ("veillera à", "s'engagera en faveur de", "souhaite", "il convient de").
    1   = a concrete promise to implement a specific action ("sera introduit",
          "le Gouvernement augmentera", "une loi sera adoptée").
- "verifiability": a number from 0 to 1, how well one could check that it was done.
    0   = vague: what would count as done is unclear.
    0.5 = the action is named, but not its scope or its end state.
    1   = precise: numbered, dated, named or otherwise identified, so that it can be verified.
  Engagement and verifiability are independent: a firm promise can be vague, and a mere
  intention can be precise.
- "instrument": the means by which it would be carried out, one of:
{_INSTRUMENTS}
  For a statement that promises no action, give the instrument an action on it would need.
- "instrument_detail": empty, unless the instrument is "{Instrument.Other.value}".

Write "text" and "instrument_detail" in French.

Return ONLY a valid JSON object with this exact field:
{{
  "statements": [{{"quote": "...", "passage_id": "coalition#...", "text": "...",
                   "engagement": 0.0, "verifiability": 0.0,
                   "instrument": "one of the instruments above", "instrument_detail": ""}}, ...]
}}"""  # noqa: E501


class ExtractedStatement(BaseModel):
    """A Statement as the model returned it, checked against the Topic's passages."""
    text: str
    quote: str
    passage_id: str
    quote_verified: bool  # the quote is verbatim in the passage of `passage_id`
    engagement: float
    verifiability: float
    instrument: Instrument | None  # None: the model gave none of the known instruments
    instrument_detail: str = ""


def extract_statements(client: Client, topic: TopicSource) -> list[ExtractedStatement]:
    """
    The Statements of one Topic, in the order the model gave them.

    Purpose: the one model call of `pipeline.statement_extraction_pipeline`.

    NOTE: malformed entries (no text, no quote, a score that is not a number) are dropped and
    logged, so a Topic can come back with fewer Statements than the model wrote, or none.
    """
    user_msg = f"## {topic.heading_path}\n\n{format_passages(topic.passages)}"
    parsed = parse_verdict_json(chat_completion(client, _EXTRACTION_SYSTEM_PROMPT, user_msg,
                                                json_mode=True))
    raw_statements = parsed.get("statements")
    if not isinstance(raw_statements, list):
        log.warning(f"No statements for '{topic.heading_path}': {str(parsed)[:200]}")
        return []
    statements = [_checked_statement(raw, topic) for raw in raw_statements]
    kept = [statement for statement in statements if statement is not None]
    unverified = sum(not statement.quote_verified for statement in kept)
    if unverified or len(kept) < len(statements):
        log.warning(f"'{topic.heading_path}': {len(statements) - len(kept)} malformed statements "
                    f"dropped, {unverified} quotes not found verbatim")
    return kept


def _checked_statement(raw: Any, topic: TopicSource) -> ExtractedStatement | None:
    """The model's entry as a Statement, or None (logged) when it cannot be used."""
    if not (isinstance(raw, dict) and isinstance(raw.get("text"), str) and raw["text"].strip()
            and isinstance(raw.get("quote"), str) and raw["quote"].strip()):
        log.warning(f"Malformed statement dropped: {raw!r}")
        return None
    scores = [_score(raw.get("engagement")), _score(raw.get("verifiability"))]
    if None in scores:
        log.warning(f"Statement without usable scores dropped: {raw!r}")
        return None
    passage_id, verified = _locate_quote(raw["quote"], raw.get("passage_id"), topic)
    instruments = {instrument.value: instrument for instrument in Instrument}
    return ExtractedStatement(
        text=raw["text"].strip(), quote=raw["quote"].strip(), passage_id=passage_id,
        quote_verified=verified, engagement=scores[0], verifiability=scores[1],
        instrument=instruments.get(raw.get("instrument")),
        instrument_detail=str(raw.get("instrument_detail") or ""))


def _score(value: Any) -> float | None:
    """A score clamped to [0, 1]; None when the model gave no number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return min(1.0, max(0.0, float(value)))


def _locate_quote(quote: str, claimed_id: Any, topic: TopicSource) -> tuple[str, bool]:
    """
    The passage holding the quote and whether it was found verbatim.

    The passage that contains the quote wins over the id the model gave. When none contains
    it, the model's id is kept if it is one of the Topic's, else the Topic's first passage.
    """
    wanted = _squash(quote)
    for passage in topic.passages:
        if wanted in _squash(passage.text):
            return passage.id, True
    known = {passage.id for passage in topic.passages}
    return (claimed_id if claimed_id in known else topic.passages[0].id), False


def _squash(text: str) -> str:
    """Text without the PDF's irregular spacing, case and closing punctuation."""
    return " ".join(text.split()).casefold().rstrip(" .;:")
