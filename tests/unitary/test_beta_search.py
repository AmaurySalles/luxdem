"""Search on the beta site (#108): hybrid search, filtered by document type."""
import unittest

from langchain_core.documents import Document

from app.methodo.beta_search import search_documents
from app.methodo.evidence import DocType


class _FakeRetriever:
    def __init__(self, docs: list[Document]) -> None:
        self.docs = docs
        self.asked_k: int | None = None

    def similarity_search(self, query: str, k: int) -> list[Document]:
        self.asked_k = k
        return self.docs[:k]


def _doc(doc_type: str, number: str, index: int) -> Document:
    return Document(page_content=f"{doc_type} {number} {index}",
                    metadata={"doc_type": doc_type, "number": number, "chunk_index": index,
                              "doc_ref": f"{number}-01", "source_url": "x"})


DOCS = [_doc("dossier", "8535", 1), _doc("avis", "8535", 2), _doc("dossier", "8000", 3),
        _doc("law", "8197", 4)]


class SearchDocumentsTest(unittest.TestCase):
    def test_hits_keep_rank_order_with_passage_ids(self) -> None:
        hits = search_documents(_FakeRetriever(DOCS), "bail", doc_types=None, k=3)
        self.assertEqual(["dossier/8535#1", "avis/8535-01#2", "dossier/8000#3"],
                         [hit.passage.id for hit in hits])

    def test_filter_keeps_only_the_chosen_doc_types(self) -> None:
        hits = search_documents(_FakeRetriever(DOCS), "bail", doc_types={DocType.LAW}, k=3)
        self.assertEqual(["law/8197#4"], [hit.passage.id for hit in hits])

    def test_filtered_search_reads_deeper_than_k(self) -> None:
        retriever = _FakeRetriever(DOCS)
        search_documents(retriever, "bail", doc_types={DocType.LAW}, k=3)
        self.assertGreaterEqual(retriever.asked_k, 100)

    def test_blank_query_finds_nothing(self) -> None:
        self.assertEqual([], search_documents(_FakeRetriever(DOCS), "  ", doc_types=None, k=3))


if __name__ == "__main__":
    unittest.main()
