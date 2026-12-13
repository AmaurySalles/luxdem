"""Hybrid keyword + dense search (#139): keyword index, rank fusion, retriever."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from app.methodo.evidence import Chunk
from app.methodo.evidence import FETCH_K
from app.methodo.evidence import fuse_rankings
from app.methodo.evidence import HybridRetriever
from app.methodo.evidence import KeywordIndex


def _chunk(cid: str, text: str) -> Chunk:
    return Chunk(cid, text, {"doc_type": "dossier", "number": cid})


CHUNKS = [
    _chunk("a", "Le bail est conclu par écrit entre le bailleur et le locataire."),
    _chunk("b", "À défaut d'état des lieux, le preneur est présumé avoir reçu le bien en bon "
                "état, conformément à l'article 1731 du Code civil."),
    _chunk("c", "L'état des lieux de la politique du logement montre une pénurie."),
    _chunk("d", "La garantie locative ne peut dépasser deux mois de loyer."),
]


class KeywordIndexTest(unittest.TestCase):
    def setUp(self) -> None:
        self.index = KeywordIndex.build(CHUNKS)

    def test_exact_article_number(self) -> None:
        self.assertEqual(["b"], [c.id for c in self.index.search("article 1731", k=10)])

    def test_accents_folded(self) -> None:
        self.assertEqual("b", self.index.search("a defaut d'etat des lieux", k=10)[0].id)

    def test_matches_words_not_stems(self) -> None:
        # "locataire" in a is not "locative"
        self.assertEqual(["d"], [c.id for c in self.index.search("garantie locative", k=10)])

    def test_query_syntax_is_not_interpreted(self) -> None:
        self.assertEqual([], self.index.search('NOT "OR ( * :', k=10))

    def test_returns_metadata(self) -> None:
        self.assertEqual("d", self.index.search("garantie", k=1)[0].metadata["number"])


class KeywordIndexFileTest(unittest.TestCase):
    """Built once at publish into a file shipped with the collection (#107)."""

    def test_reopened_file_searches_like_the_built_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "keyword_index.sqlite"
            KeywordIndex.build(CHUNKS, path)
            reopened = KeywordIndex.open(path)
            self.assertEqual(["b"], [c.id for c in reopened.search("article 1731", k=10)])
            self.assertEqual(4, reopened.chunk_count())

    def test_build_replaces_an_existing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "keyword_index.sqlite"
            KeywordIndex.build(CHUNKS, path)
            KeywordIndex.build(CHUNKS[:1], path)
            self.assertEqual(1, KeywordIndex.open(path).chunk_count())

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            KeywordIndex.open(Path("/nonexistent/keyword_index.sqlite"))


class FuseRankingsTest(unittest.TestCase):
    def test_reciprocal_rank_fusion(self) -> None:
        # x: 1/61 + 1/62; y: 1/62 + 1/61 (tie, first ranking wins); z only in one
        self.assertEqual(["x", "y", "z"], fuse_rankings([["x", "y", "z"], ["y", "x"]]))

    def test_found_by_both_beats_top_of_one(self) -> None:
        self.assertEqual(["b", "a", "c"], fuse_rankings([["a", "b"], ["c", "b"]]))


class HybridRetrieverTest(unittest.TestCase):
    def test_fuses_dense_and_keyword_hits(self) -> None:
        vectorstore = MagicMock()
        vectorstore.embeddings.embed_query.return_value = [0.1]
        # dense finds a then b; keyword finds b only: b is found by both and comes first
        vectorstore._collection.query.return_value = {
            "ids": [["a", "b"]],
            "documents": [[CHUNKS[0].text, CHUNKS[1].text]],
            "metadatas": [[CHUNKS[0].metadata, CHUNKS[1].metadata]]}
        retriever = HybridRetriever(vectorstore, KeywordIndex.build(CHUNKS))
        docs = retriever.similarity_search("article 1731", k=2)
        self.assertEqual(["b", "a"], [d.metadata["number"] for d in docs])
        self.assertEqual(CHUNKS[1].text, docs[0].page_content)

    def test_order_does_not_depend_on_k(self) -> None:
        vectorstore = MagicMock()
        vectorstore.embeddings.embed_query.return_value = [0.1]
        vectorstore._collection.query.return_value = {"ids": [[]], "documents": [[]],
                                                      "metadatas": [[]]}
        HybridRetriever(vectorstore, KeywordIndex.build(CHUNKS)).similarity_search("bail", k=2)
        vectorstore._collection.query.assert_called_once_with(
            query_embeddings=[[0.1]], n_results=FETCH_K, include=["documents", "metadatas"])


if __name__ == "__main__":
    unittest.main()
