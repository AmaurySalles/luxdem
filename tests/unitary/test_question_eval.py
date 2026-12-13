"""Citizen-question regression harness (#136): question files and retrieval scoring."""
import tempfile
import unittest
from pathlib import Path

from langchain_core.documents import Document

from app.methodo.evidence import Passage
from app.methodo.question_answer import AnswerPart
from app.methodo.question_answer import CitedAnswer
from app.methodo.question_answer import NO_EVIDENCE
from app.methodo.question_answer import SubQuestion
from app.methodo.question_eval import load_question
from app.methodo.question_eval import Question
from app.methodo.question_eval import MissingQuoteError
from app.methodo.question_eval import score_answer
from app.methodo.question_eval import score_questions

QUESTION_YAML = """
id: bail
lang: fr
question: "Que se passe-t-il sans état des lieux ? Une réforme est-elle prévue ?"
parts:
  - id: sans_etat_des_lieux
    query: "Que se passe-t-il sans état des lieux ?"
    expected:
      - source: dossier/8535
        quote: "l'état des lieux de sortie est conforme"
      - source: dossier/7642
        quote: "constat écrit et contradictoire"
      - source: law/2006-09-21
        quote: null
        due: "#140"
  - id: reforme
    query: "Une réforme est-elle prévue ?"
    abstain: true
    expected: []
"""


def _chunk(number: str, text: str) -> Document:
    return Document(page_content=text, metadata={"doc_type": "dossier", "number": number})


class FakeVectorstore:
    """Returns the same ranked chunks for every query, like a collection with one answer."""

    def __init__(self, ranked: list[Document]) -> None:
        self.ranked = ranked

    def similarity_search(self, query: str, k: int) -> list[Document]:
        return self.ranked[:k]


RANKED = [
    _chunk("8000", "autre loi"),
    _chunk("8535", "garantie locative"),  # right doc, quote absent
    _chunk("8535", "Lorsque à la fin du bail, l'état des  lieux\nde sortie est conforme"),
]


def _load(text: str) -> Question:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bail.yaml"
        path.write_text(text)
        return load_question(path)


class QuestionEvalTest(unittest.TestCase):

    def setUp(self) -> None:
        self.question = _load(QUESTION_YAML)

    def test_rejects_consulted_source_without_quote(self) -> None:
        text = QUESTION_YAML.replace('quote: "constat écrit et contradictoire"', "quote: null")
        with self.assertRaises(MissingQuoteError) as raised:
            _load(text)
        self.assertEqual((raised.exception.part, raised.exception.source),
                         ("sans_etat_des_lieux", "dossier/7642"))

    def test_ranks_expected_source_by_first_chunk_holding_its_quote(self) -> None:
        report = score_questions(FakeVectorstore(RANKED), [self.question])
        ranks = {s.source: s.rank for s in report.parts["bail/sans_etat_des_lieux"].sources}
        self.assertEqual(ranks, {"dossier/8535": 3, "dossier/7642": None})

    def test_summary_scores_hit_at_k_and_lists_due_sources_as_pending(self) -> None:
        report = score_questions(FakeVectorstore(RANKED), [self.question])
        self.assertEqual(report.summary(k=2)["hit@2"], 0.0)
        summary = report.summary(k=3)
        self.assertEqual(summary["hit@3"], 0.5)
        part = summary["parts"]["bail/sans_etat_des_lieux"]
        self.assertEqual(part["pending"], [{"source": "law/2006-09-21", "due": "#140"}])
        self.assertTrue(summary["parts"]["bail/reforme"]["abstain"])

    def test_scores_answer_citations_and_abstentions(self) -> None:
        sq = SubQuestion(question="?", keywords="k")
        answer = CitedAnswer(question="?", passages=[Passage(id="dossier/8535#3", text="t")],
                             parts=[AnswerPart(sub_question=sq, abstains=False,
                                               answer="Présumé en bon état [dossier/8535#3].",
                                               dropped_sentences=["Sans source."]),
                                    AnswerPart(sub_question=sq, abstains=True,
                                               answer=f"{NO_EVIDENCE} Documents consultés : x.")])
        score = score_answer(answer, self.question)
        self.assertEqual(["dossier/8535"], score.cited_sources)
        self.assertEqual(["dossier/7642"], score.uncited_sources)
        self.assertEqual((1, 1), (score.abstaining_parts, score.expected_abstentions))
        self.assertEqual(1, score.abstentions_stating_scope)
        self.assertEqual(1, score.dropped_sentences)


    def test_scores_answer_citations_and_abstentions(self) -> None:
        sq = SubQuestion(question="?", keywords="k")
        answer = CitedAnswer(question="?", passages=[Passage(id="dossier/8535#3", text="t")],
                             parts=[AnswerPart(sub_question=sq, abstains=False,
                                               answer="Présumé en bon état [dossier/8535#3].",
                                               dropped_sentences=["Sans source."]),
                                    AnswerPart(sub_question=sq, abstains=True,
                                               answer=NO_EVIDENCE)])
        score = score_answer(answer, self.question)
        self.assertEqual(["dossier/8535"], score.cited_sources)
        self.assertEqual(["dossier/7642"], score.uncited_sources)
        self.assertEqual((1, 1), (score.abstaining_parts, score.expected_abstentions))
        self.assertEqual(1, score.dropped_sentences)


if __name__ == "__main__":
    unittest.main()
