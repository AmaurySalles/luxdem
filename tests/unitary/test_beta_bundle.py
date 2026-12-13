"""Beta bundle (#107): the published copy the laptop ships to the beta server."""
import tempfile
import unittest
from pathlib import Path

import chromadb

from app.methodo.beta_bundle import build_bundle
from app.methodo.beta_bundle import BundleError
from app.methodo.beta_bundle import EmbedderMismatchError
from app.methodo.beta_bundle import KEYWORD_INDEX_FILE
from app.methodo.beta_bundle import open_bundle_search
from app.methodo.beta_bundle import open_keyword_index
from app.methodo.beta_bundle import verify_bundle

COLLECTION = "docs"
METADATA = {"embedding_model": "snowflake-arctic-embed2", "ollama_version": "0.40.13",
            "model_digest": "30685f516da4"}


class _FakeEmbeddings:
    """Stands in for the server's Ollama: reports a digest and embeds every query alike."""

    def __init__(self, model_digest: str) -> None:
        self.model_digest = model_digest

    def server_info(self) -> dict[str, str]:
        return {"ollama_version": "0.40.13", "model_digest": self.model_digest}

    def embed_query(self, text: str) -> list[float]:
        return [0.3, 0.4]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]


def _make_collection(chroma_dir: Path) -> None:
    client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = client.create_collection(COLLECTION, metadata=METADATA)
    collection.add(ids=["a", "b"], embeddings=[[0.1, 0.2], [0.3, 0.4]],
                   documents=["Le bail est conclu par écrit.",
                              "À défaut d'état des lieux, article 1731 du Code civil."],
                   metadatas=[{"doc_type": "dossier", "number": "1"},
                              {"doc_type": "dossier", "number": "8535"}])


class BetaBundleTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.chroma_dir = self.tmp / "embeddings_v2"
        _make_collection(self.chroma_dir)
        self.dump = self.tmp / "db.dump"
        self.dump.write_bytes(b"pg_dump custom format")
        self.out = self.tmp / "bundle"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_manifest_records_collection_and_model(self) -> None:
        manifest = build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)
        self.assertEqual(2, manifest.chunk_count)
        self.assertEqual("snowflake-arctic-embed2", manifest.embedding_model)
        self.assertEqual("30685f516da4", manifest.model_digest)
        self.assertEqual("0.40.13", manifest.ollama_version)

    def test_built_bundle_verifies(self) -> None:
        built = build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)
        self.assertEqual(built, verify_bundle(self.out))

    def test_keyword_index_ships_in_the_bundle(self) -> None:
        build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)
        hits = open_keyword_index(self.out).search("article 1731", k=10)
        self.assertEqual(["b"], [hit.id for hit in hits])

    def test_tampered_file_fails_verification(self) -> None:
        build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)
        (self.out / "db.dump").write_bytes(b"something else")
        with self.assertRaises(BundleError) as caught:
            verify_bundle(self.out)
        self.assertEqual(["db.dump"], caught.exception.bad_files)

    def test_missing_file_fails_verification(self) -> None:
        build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)
        (self.out / KEYWORD_INDEX_FILE).unlink()
        with self.assertRaises(BundleError) as caught:
            verify_bundle(self.out)
        self.assertEqual([KEYWORD_INDEX_FILE], caught.exception.bad_files)

    def test_source_collection_is_not_modified(self) -> None:
        before = {p: p.stat().st_mtime_ns for p in self.chroma_dir.rglob("*") if p.is_file()}
        build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)
        after = {p: p.stat().st_mtime_ns for p in self.chroma_dir.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_existing_bundle_dir_is_refused(self) -> None:
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            build_bundle(self.chroma_dir, COLLECTION, self.out, self.dump)


class OpenBundleSearchTest(unittest.TestCase):
    """How the beta site loads a bundle (#107): read-only files, pinned embedder."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        _make_collection(tmp / "embeddings_v2")
        (tmp / "db.dump").write_bytes(b"dump")
        self.bundle = tmp / "bundle"
        build_bundle(tmp / "embeddings_v2", COLLECTION, self.bundle, tmp / "db.dump")
        self._make_read_only(self.bundle)

    def tearDown(self) -> None:
        for path in [self.bundle, *self.bundle.rglob("*")]:
            path.chmod(0o755 if path.is_dir() else 0o644)
        self._tmp.cleanup()

    @staticmethod
    def _make_read_only(root: Path) -> None:
        for path in [*root.rglob("*"), root]:
            path.chmod(0o555 if path.is_dir() else 0o444)

    def test_searches_a_read_only_bundle(self) -> None:
        search = open_bundle_search(self.bundle, _FakeEmbeddings("30685f516da4"))
        docs = search.similarity_search("article 1731", k=2)
        self.assertEqual("8535", docs[0].metadata["number"])

    def test_refuses_an_embedder_at_another_digest(self) -> None:
        with self.assertRaises(EmbedderMismatchError) as caught:
            open_bundle_search(self.bundle, _FakeEmbeddings("5de93a000000"))
        self.assertEqual("30685f516da4", caught.exception.expected_digest)
        self.assertEqual("5de93a000000", caught.exception.found_digest)


if __name__ == "__main__":
    unittest.main()
