"""Cited answers to citizen questions (#137): planning, retrieval, citation checks, scoring."""
import json
import unittest
from unittest.mock import MagicMock

from langchain_core.documents import Document

from app.methodo.consulted_documents import consulted_documents
from app.methodo.question_answer import answer_question
from app.methodo.question_answer import NO_EVIDENCE

QUESTION = ("Que se passe-t-il sans état des lieux d'entrée ? La Chambre a-t-elle discuté de "
            "renverser la présomption ?")
PLAN = {"sub_questions": [
    {"question": "Que se passe-t-il sans état des lieux d'entrée ?",
     "keywords": "absence état des lieux d'entrée présomption bon état preneur"},
    {"question": "La Chambre a-t-elle discuté de renverser la présomption ?",
     "keywords": "renversement présomption bon état locataire proposition de loi"},
]}


def _chunk(number: str, index: int, text: str) -> Document:
    return Document(page_content=text,
                    metadata={"doc_type": "dossier", "number": number, "chunk_index": index})


CHUNKS = [
    _chunk("8535", 3, "À défaut d'état des lieux, le preneur est présumé avoir reçu les lieux "
                      "en bon état."),
    _chunk("8535", 4, "L'état des lieux est établi contradictoirement."),
    _chunk("8082", 1, "Les terrains à bâtir sont mobilisés."),
]


SCOPE = consulted_documents([{"doc_type": "dossier", "number": "8535",
                              "deposit_date": "2025-04-01"}])


class FakeRetriever:
    """Returns the same ranked chunks for every query, and records the queries."""

    def __init__(self, chunks: list[Document]) -> None:
        self.chunks = chunks
        self.queries: list[str] = []

    def similarity_search(self, query: str, k: int) -> list[Document]:
        self.queries.append(query)
        return self.chunks[:k]


def _client(*replies: dict) -> MagicMock:
    """A chat client answering each call with the next JSON reply."""
    client = MagicMock()
    client.chat.side_effect = [{"message": {"content": json.dumps(r)}} for r in replies]
    return client


class AnswerQuestionTest(unittest.TestCase):
    def test_cited_part_kept_unsupported_part_abstains(self) -> None:
        reply = {"parts": [
            {"answer": "Le preneur est présumé avoir reçu les lieux en bon état "
                       "[dossier/8535#3]."},
            {"answer": NO_EVIDENCE},
        ]}
        answer = answer_question(_client(PLAN, reply), FakeRetriever(CHUNKS), QUESTION, SCOPE)
        self.assertEqual(["Le preneur est présumé avoir reçu les lieux en bon état "
                          "[dossier/8535#3].", f"{NO_EVIDENCE} {SCOPE.describe()}"],
                         [p.answer for p in answer.parts])
        self.assertEqual([False, True], [p.abstains for p in answer.parts])
        self.assertIn("dossier/8535#3", {p.id for p in answer.passages})

    def test_uncited_and_unknown_citations_dropped(self) -> None:
        reply = {"parts": [
            {"answer": "Le preneur est présumé avoir reçu les lieux en bon état "
                       "[dossier/8535#3]. Le Code civil le prévoit aussi. "
                       "La loi de 1987 le disait déjà [law/1987#5]."},
            {"answer": "La Chambre en a discuté en 2025."},
        ]}
        answer = answer_question(_client(PLAN, reply), FakeRetriever(CHUNKS), QUESTION, SCOPE)
        part1, part2 = answer.parts
        self.assertEqual("Le preneur est présumé avoir reçu les lieux en bon état "
                         "[dossier/8535#3].", part1.answer)
        self.assertEqual(["Le Code civil le prévoit aussi.",
                          "La loi de 1987 le disait déjà [law/1987#5]."], part1.dropped_sentences)
        # nothing left: the part abstains
        self.assertEqual((f"{NO_EVIDENCE} {SCOPE.describe()}", True),
                         (part2.answer, part2.abstains))

    def test_partial_answer_keeps_its_abstention_sentence(self) -> None:
        reply = {"parts": [
            {"answer": "L'état des lieux est établi contradictoirement [dossier/8535#4]. "
                       "Aucune trace dans les documents consultés sur les frais d'expert."},
            {"answer": NO_EVIDENCE},
        ]}
        answer = answer_question(_client(PLAN, reply), FakeRetriever(CHUNKS), QUESTION, SCOPE)
        part1 = answer.parts[0]
        self.assertIn("Aucune trace dans les documents consultés sur les frais d'expert.",
                      part1.answer)
        self.assertNotIn("Documents consultés", part1.answer)
        self.assertFalse(part1.abstains)

    def test_searches_keywords_grouped_by_document(self) -> None:
        retriever = FakeRetriever(CHUNKS)
        client = _client(PLAN, {"parts": []})
        answer = answer_question(client, retriever, QUESTION, SCOPE)
        self.assertEqual([sq["keywords"] for sq in PLAN["sub_questions"]], retriever.queries)
        prompt = client.chat.call_args.kwargs["messages"][1]["content"]
        # one heading per document, its passages under it
        self.assertEqual(2, prompt.count("### dossier/8535"))
        self.assertIn("[dossier/8535#3] À défaut", prompt)
        self.assertTrue(all(p.abstains for p in answer.parts))
        # the model is told the documents consulted and those not consulted yet (#138)
        self.assertIn(SCOPE.describe(), prompt)
        self.assertEqual(SCOPE.describe(), answer.consulted_documents)

    def test_unusable_plan_searches_the_question_as_asked(self) -> None:
        retriever = FakeRetriever(CHUNKS)
        answer_question(_client({"oops": 1}, {"parts": []}), retriever, QUESTION, SCOPE)
        self.assertEqual([QUESTION], retriever.queries)


if __name__ == "__main__":
    unittest.main()
