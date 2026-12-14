"""
Cited answers to citizen questions (#137, map #109): French only, every claim cites a passage.

1. The chat model splits the question into sub-questions and rewrites each into the French
   legal keywords a law text would use: the question as asked found 1/10 chunks on topic,
   a keyword rewrite 10/10 (#136).
2. Each sub-question's keywords are searched over all documents consulted (hybrid, #139) and grouped
   per document, so one long law can't take every slot.
3. The model answers each sub-question from those passages only. A sentence with no citation,
   or citing a passage it wasn't given, is dropped; a sub-question left with nothing gets
   `NO_EVIDENCE` followed by the documents consulted (#138): what was searched, what is missing.

Answers are precomputed in the monthly GPU batch and reviewed like verdicts: each stores the
model digest, prompt version and passages it saw.
"""
from typing import Any  # the model's JSON

from ecodev_core import logger_get
from ollama import Client
from pydantic import BaseModel

from app.methodo.cited_verdict import format_passages
from app.methodo.cited_verdict import parse_verdict_json
from app.methodo.cited_verdict import SOURCE_RULES
from app.methodo.consulted_documents import ConsultedDocuments
from app.methodo.evidence import DocEvidence
from app.methodo.evidence import FETCH_K
from app.methodo.evidence import find_citations
from app.methodo.evidence import find_overcited_sentences
from app.methodo.evidence import group_by_document
from app.methodo.evidence import Passage
from app.methodo.evidence import Retriever
from app.methodo.evidence import split_sentences
from app.methodo.local_llm import chat_completion
from app.methodo.local_llm import CHAT_MODEL_ID

log = logger_get(__name__)

NO_EVIDENCE = "Aucune trace dans les documents consultés."
DOCS_PER_SUB_QUESTION = 6
PASSAGES_PER_DOC = 3  # 6 docs x 3 passages x up to 4 sub-questions fits the 32k context
DOCS_PER_DOSSIER = 2  # 7642's avis and amendments took the whole top 10 (#141)
MAX_SUB_QUESTIONS = 4
# Bumped with each change to the prompts, so stored answers are regenerated
# 2: documents consulted in the prompt and in abstentions (#138)
# 3: « documents consultés » replaces « corpus » in what the citizen reads (#153)
# 4: at most `DOCS_PER_DOSSIER` documents of one dossier per sub-question (#141)
ANSWER_PROMPT_VERSION = 4
ANSWER_VERSION = f"{CHAT_MODEL_ID}/answer-prompt-{ANSWER_PROMPT_VERSION}"


class SubQuestion(BaseModel):
    question: str
    keywords: str  # the search query: French legal terms, no question words


class AnswerPart(BaseModel):
    sub_question: SubQuestion
    answer: str
    abstains: bool  # no sentence of `answer` cites a passage; it then ends with the scope
    dropped_sentences: list[str] = []  # uncited, or citing a passage the model wasn't given


class CitedAnswer(BaseModel):
    """An answer to a citizen question, with the passages it saw and its citation checks."""
    question: str
    parts: list[AnswerPart]
    passages: list[Passage]
    consulted_documents: str = ""  # what was searched and what is missing, as shown (#138)
    overcited_sentences: list[str] = []

    def cited_ids(self) -> list[str]:
        return [cid for part in self.parts for cid in find_citations(part.answer)]


_PLAN_PROMPT = f"""You prepare a citizen's question about Luxembourg law for a search of
legislative documents (laws, bills, avis, amendments, parliamentary reports) in French.

Split the question into 1 to {MAX_SUB_QUESTIONS} self-contained sub-questions, one per
distinct thing asked, in the order asked. Keep the citizen's meaning; add nothing.

For each, give "keywords": a French search query made of the legal terms a law text or a
parliamentary document would use for it (legal concepts, the parties as the law names them,
e.g. "preneur", "bailleur", "présomption", "état des lieux d'entrée"). No question words, no
full sentence.

Answer in JSON: {{"sub_questions": [{{"question": "...", "keywords": "..."}}]}}"""

_ANSWER_PROMPT = f"""You answer a citizen's question about Luxembourg law, one sub-question
at a time, from verbatim passages of the documents consulted only.

You will receive the documents consulted and the sources not consulted yet, then each
sub-question with the passages found for it, grouped by document.

{SOURCE_RULES}

Answer rules:
- Answer only from the passages. Never use your own knowledge of the law, even when you are
  sure: a sentence without a citation is deleted before the citizen sees it.
- Write plain French for a citizen: 1 to 5 short sentences per sub-question. Name the text
  that says it (the law, the bill and its number).
- A passage on a nearby subject is no answer. If no passage answers a sub-question, its answer
  is exactly "{NO_EVIDENCE}". If passages answer only part of it, answer that part and end
  with one sentence starting "Aucune trace dans les documents consultés" saying what is not
  covered.
- When the documents consulted lack the kind of source that would answer (e.g. questions
  parlementaires, débats), say so in that sentence, naming the missing source as the scope lists it.

Answer in JSON, one entry per sub-question, in order: {{"parts": [{{"answer": "..."}}]}}"""


def answer_question(client: Client, retriever: Retriever, question: str,
                    scope: ConsultedDocuments) -> CitedAnswer:
    """
    Answer a French citizen question from cited passages of the documents consulted only.

    Purpose: the model calls of `answer-question-command`, run in the monthly GPU batch.

    Args:
        client: Ollama client of the pinned chat model.
        retriever: hybrid search over the whole collection (`HybridRetriever`).
        question: the citizen's question, in French.
        scope: the collection's scope (`load_consulted_documents`), stated with every abstention.

    Returns:
        The answer per sub-question, with every passage shown to the model.
    """
    sub_questions = plan_question(client, question)
    evidence = [group_by_document(retriever.similarity_search(sq.keywords, k=FETCH_K),
                                  DOCS_PER_SUB_QUESTION, PASSAGES_PER_DOC,
                                  docs_per_dossier=DOCS_PER_DOSSIER)
                for sq in sub_questions]
    passages = list({p.id: p for docs in evidence for doc in docs
                     for p in doc.passages}.values())
    scope_text = scope.describe()
    user_msg = "\n\n".join([f"## Documents consultés\n{scope_text}",
                            *(_format_sub_question(i, sq, docs) for i, (sq, docs)
                              in enumerate(zip(sub_questions, evidence), 1))])
    raw = chat_completion(client, _ANSWER_PROMPT, user_msg, json_mode=True)
    replies = parse_verdict_json(raw).get("parts", [])
    known = {p.id for p in passages}
    parts = [_checked_part(sq, _reply_text(replies, i), known, scope_text)
             for i, sq in enumerate(sub_questions)]
    answer = CitedAnswer(question=question, parts=parts, passages=passages,
                         consulted_documents=scope_text,
                         overcited_sentences=[s for part in parts
                                              for s in find_overcited_sentences(part.answer)])
    dropped = sum(len(p.dropped_sentences) for p in parts)
    if dropped or answer.overcited_sentences:
        log.warning(f"Answer to '{question[:60]}': {dropped} sentences dropped, "
                    f"{len(answer.overcited_sentences)} citing over 3 ids")
    return answer


def plan_question(client: Client, question: str) -> list[SubQuestion]:
    """
    The question's sub-questions with their keyword queries; the question itself if the
    model gives none (logged).
    """
    raw = chat_completion(client, _PLAN_PROMPT, question, json_mode=True)
    planned = [SubQuestion(question=sq["question"], keywords=sq["keywords"])
               for sq in parse_verdict_json(raw).get("sub_questions", [])
               if sq.get("question") and sq.get("keywords")][:MAX_SUB_QUESTIONS]
    if not planned:
        log.warning(f"No sub-questions for '{question[:60]}': searching the question as asked")
        return [SubQuestion(question=question, keywords=question)]
    return planned


def _format_sub_question(position: int, sub_question: SubQuestion,
                         docs: list[DocEvidence]) -> str:
    sources = "\n\n".join(f"### {_doc_heading(doc)}\n{format_passages(doc.passages)}"
                          for doc in docs) or "(aucun passage)"
    return f"## Sous-question {position} : {sub_question.question}\n\n{sources}"


def _doc_heading(doc: DocEvidence) -> str:
    title = doc.metadata.get("label") or doc.metadata.get("title")
    return f"{doc.key} : {title}" if title else doc.key


def _reply_text(replies: list[Any], position: int) -> str:
    reply = replies[position] if position < len(replies) else {}
    return reply.get("answer", "") if isinstance(reply, dict) else ""


def _is_abstention(sentence: str) -> bool:
    return sentence.strip().startswith(NO_EVIDENCE.rstrip("."))


def _checked_part(sub_question: SubQuestion, text: str, known: set[str],
                  scope_text: str) -> AnswerPart:
    """
    The part with only its cited sentences (citing passages in `known`) and its abstentions;
    an abstaining part ends with `scope_text`.

    NOTE: a sentence citing one known and one unknown id is dropped whole: half its support
    cannot be checked.
    """
    kept, dropped = [], []
    for sentence in split_sentences(text):
        cited = find_citations(sentence)
        is_supported = bool(cited) and set(cited) <= known
        (kept if is_supported or _is_abstention(sentence) else dropped).append(sentence.strip())
    abstains = not any(find_citations(s) for s in kept)
    answer = " ".join([*(kept or [NO_EVIDENCE]), scope_text] if abstains else kept)
    return AnswerPart(sub_question=sub_question, answer=answer, abstains=abstains,
                      dropped_sentences=dropped)
