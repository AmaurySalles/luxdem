"""
Beta bundle (#107): the read-only published copy the laptop ships to the beta server.

The laptop is the master copy; `publish` builds one bundle per release and the server only
activates verified bundles. A bundle directory holds:

- `chroma/`: a copy of the Chroma store (one collection, split by `doc_type`);
- `keyword_index.sqlite`: the FTS5 keyword index of that copy, built once here rather than at
  server startup (72 s over ~110k chunks);
- `db.dump`: a `pg_dump -Fc` of the published tables (see `deploy/beta/README.md`);
- `manifest.json`: chunk count, embedding model, Ollama version and digest of the collection,
  and the sha256 of every other file.
"""
import hashlib
import json
import shutil
from collections.abc import Iterator
from dataclasses import asdict
from dataclasses import dataclass
from datetime import datetime
from datetime import timezone
from pathlib import Path

import chromadb
from langchain_chroma import Chroma

from app.methodo.evidence import Chunk
from app.methodo.evidence import HybridRetriever
from app.methodo.evidence import KeywordIndex
from app.methodo.ollama_embeddings import OllamaEmbedEmbeddings

MANIFEST_FILE = "manifest.json"
KEYWORD_INDEX_FILE = "keyword_index.sqlite"
CHROMA_SUBDIR = "chroma"
DB_DUMP_FILE = "db.dump"
# Written on the beta server only (testers, sessions, feedback, #108): the publish dump
# leaves them out (`pg_dump --exclude-table`), so a restore never drops them.
SERVER_OWNED_TABLES = ("app_user", "app_right", "app_activity", "token_banlist",
                       "verdict_feedback", "site_feedback")
_HASH_BLOCK_BYTES = 1 << 20
_PAGE_SIZE = 5000  # chunks per Chroma read while indexing


@dataclass(frozen=True)
class BundleManifest:
    """What a bundle holds; the server checks it before switching to the bundle."""
    created_at: str  # ISO 8601, UTC
    collection: str
    chunk_count: int
    embedding_model: str
    ollama_version: str | None  # of the laptop Ollama that embedded the collection
    model_digest: str | None  # the server's Ollama must serve this digest (pinned arctic)
    files: dict[str, str]  # path relative to the bundle -> sha256


class BundleError(Exception):
    """A bundle that must not be activated: files missing, altered or inconsistent."""

    def __init__(self, bundle_dir: Path, bad_files: list[str], reason: str) -> None:
        self.bundle_dir = bundle_dir
        self.bad_files = bad_files
        self.reason = reason
        super().__init__(f"{bundle_dir}: {reason}: {', '.join(bad_files)}")


def build_bundle(chroma_dir: Path, collection: str, out_dir: Path,
                 db_dump: Path) -> BundleManifest:
    """
    Copy the Chroma store and the DB dump into a new bundle at `out_dir`, build its keyword
    index and write its manifest.

    Purpose: step one of `publish` (#105, #107), on the laptop. The keyword index is built from
    the copy, so it matches the shipped collection even if the live one changes meanwhile.

    NOTE: run it when no ingest writes to `chroma_dir`: copying a store mid-write can copy a
    torn SQLite file. The source store is only read.

    Args:
        chroma_dir: the live store (config `chroma.directory` under `data/`).
        collection: the collection to ship (config `chroma.collection`).
        out_dir: the new bundle directory; must not exist yet.
        db_dump: a `pg_dump -Fc` file of the published tables.

    Returns:
        The manifest written to `out_dir/manifest.json`.

    Raises:
        FileExistsError: `out_dir` exists (a bundle is never rebuilt in place).
    """
    out_dir.mkdir(parents=True)
    shipped_chroma = out_dir / CHROMA_SUBDIR
    shutil.copytree(chroma_dir, shipped_chroma)
    shutil.copy2(db_dump, out_dir / DB_DUMP_FILE)

    client = chromadb.PersistentClient(path=str(shipped_chroma))
    shipped = client.get_collection(collection)
    metadata = dict(shipped.metadata or {})
    chunk_count = shipped.count()
    index = KeywordIndex.build(_iter_chunks(shipped), out_dir / KEYWORD_INDEX_FILE)
    if index.chunk_count() != chunk_count:
        raise BundleError(out_dir, [KEYWORD_INDEX_FILE],
                          f"indexed {index.chunk_count()} of {chunk_count} chunks")
    del client, shipped  # release the copy before hashing it

    manifest = BundleManifest(
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        collection=collection,
        chunk_count=chunk_count,
        embedding_model=str(metadata.get("embedding_model", "")),
        ollama_version=metadata.get("ollama_version"),
        model_digest=metadata.get("model_digest"),
        files=_hash_files(out_dir),
    )
    (out_dir / MANIFEST_FILE).write_text(json.dumps(asdict(manifest), indent=1))
    return manifest


def verify_bundle(bundle_dir: Path) -> BundleManifest:
    """
    The bundle's manifest, once every file it lists is present and unaltered and the keyword
    index covers the collection.

    Purpose: run on the server before a release is activated (`deploy/beta/activate.sh`), so
    a torn rsync never goes live.

    Raises:
        BundleError: a file is missing, altered or unlisted, or the index count is off.
    """
    manifest = BundleManifest(**json.loads((bundle_dir / MANIFEST_FILE).read_text()))
    found = _hash_files(bundle_dir)
    bad = sorted(path for path in manifest.files.keys() | found.keys()
                 if manifest.files.get(path) != found.get(path))
    if bad:
        raise BundleError(bundle_dir, bad, "missing, altered or unlisted files")
    if open_keyword_index(bundle_dir).chunk_count() != manifest.chunk_count:
        raise BundleError(bundle_dir, [KEYWORD_INDEX_FILE], "chunk count differs from manifest")
    return manifest


class EmbedderMismatchError(Exception):
    """The server's embedder isn't the build that embedded the bundle: query vectors would drift."""

    def __init__(self, bundle_dir: Path, expected_digest: str | None,
                 found_digest: str | None) -> None:
        self.bundle_dir = bundle_dir
        self.expected_digest = expected_digest
        self.found_digest = found_digest
        super().__init__(f"{bundle_dir} was embedded at digest {expected_digest}, the server's "
                         f"Ollama serves {found_digest or 'no such model'}")


def open_bundle_search(bundle_dir: Path, embeddings: OllamaEmbedEmbeddings) -> HybridRetriever:
    """
    Hybrid search over a bundle, opened without writing to it, with queries embedded by
    `embeddings` (the server's CPU Ollama).

    Purpose: how the beta site (#108) loads its search on the server (#107): no index build at
    startup, and no search with an embedder other than the pinned build (the Linux pull of
    arctic gives another build, cosine 0.982, #47).

    Raises:
        EmbedderMismatchError: `embeddings` serves another digest than the bundle's manifest.
    """
    manifest = BundleManifest(**json.loads((bundle_dir / MANIFEST_FILE).read_text()))
    found = embeddings.server_info().get("model_digest")
    if found != manifest.model_digest:
        raise EmbedderMismatchError(bundle_dir, manifest.model_digest, found)
    client = chromadb.PersistentClient(path=str(bundle_dir / CHROMA_SUBDIR))
    vectorstore = Chroma(client=client, collection_name=manifest.collection,
                         embedding_function=embeddings)
    return HybridRetriever(vectorstore, open_keyword_index(bundle_dir))


def open_keyword_index(bundle_dir: Path) -> KeywordIndex:
    """The bundle's keyword index, read-only: what the beta site searches (#108)."""
    return KeywordIndex.open(bundle_dir / KEYWORD_INDEX_FILE)


def _iter_chunks(collection: chromadb.Collection) -> Iterator[Chunk]:
    # paged: one `get` of ~110k chunks peaked high enough to take down an 8 GB Docker VM
    for offset in range(0, collection.count(), _PAGE_SIZE):
        got = collection.get(include=["documents", "metadatas"], limit=_PAGE_SIZE,
                             offset=offset)
        yield from (Chunk(i, t, m) for i, t, m in
                    zip(got["ids"], got["documents"], got["metadatas"]))


def _hash_files(root: Path) -> dict[str, str]:
    return {str(path.relative_to(root)): _sha256(path)
            for path in sorted(root.rglob("*"))
            if path.is_file() and path.name != MANIFEST_FILE}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(_HASH_BLOCK_BYTES):
            digest.update(block)
    return digest.hexdigest()
