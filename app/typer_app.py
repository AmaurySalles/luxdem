"""
Module with typer commands
"""
import json
from collections.abc import Callable
from enum import Enum
from concurrent.futures import as_completed
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from time import time
from typing import TYPE_CHECKING

import typer
from ecodev_core import engine
from ecodev_core import logger_get
from ecodev_core import safe_clt
from sqlmodel import Session
from sqlmodel import SQLModel
from sqlmodel import select

from app.domain_model.batch_run import RunTrigger
from app.methodo.scraper import BASE_URL, scrape_chd_lu_for_dossiers, scrape_dossier
from app.methodo.main_pipeline import dossier_pipeline, OLLAMA_EMBEDDING_MODEL
from app.constants import DATA_DIR

import logging

if TYPE_CHECKING:
    from langchain_chroma import Chroma
    from ollama import Client
    from sqlalchemy.sql.elements import ColumnElement

logging.getLogger('docling').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)

typer_app = typer.Typer()
log = logger_get(__name__)


@safe_clt
@typer_app.command()
def scrape_chd_lu_for_dossier_command() -> None:
    """
    Scrape chd.lu for dossiers metadata
    """
    with Session(engine) as session:
        scrape_chd_lu_for_dossiers(session)


@safe_clt
@typer_app.command()
def insert_dossier_embedings_command(
    limit: int = typer.Option(None, help="Max number of resources to embed (default: all)"),
    numbers: list[str] = typer.Argument(None, help="Dossier numbers (default: all dossiers)"),
) -> None:
    """
    Insert dossier embedings into the database
    """
    with Session(engine) as session:
        dossier_pipeline(session, limit=limit, dossier_numbers=numbers)


@safe_clt
@typer_app.command()
def scrape_dossiers_command(
    numbers: list[str] = typer.Argument(..., help="Dossier numbers, e.g. 7642"),
) -> None:
    """
    Scrape and store the given dossiers, including numbers below 8000 (#141). Then run
    scrape-dossier-pages-command, insert-dossier-embedings-command, ingest-published-laws-command
    and embed-chd-documents-command with the same numbers.
    """
    from app.methodo.scraper import scrape_dossiers_by_number

    with Session(engine) as session:
        failed = scrape_dossiers_by_number(session, numbers)
    typer.echo(f"Dossiers: {len(numbers)}, failed: {failed}")


@safe_clt
@typer_app.command()
def scrape_onh_command() -> None:
    """
    Scrape ONH (logement.public.lu) publications index and store metadata in DB.
    Falls back gracefully if the site blocks automated access.
    """
    from app.methodo.onh_scraper import scrape_onh_publications
    with Session(engine) as session:
        pubs = scrape_onh_publications(session)
    typer.echo(f"Scraped {len(pubs)} ONH publications.")


@safe_clt
@typer_app.command()
def ingest_onh_from_dir_command(
    pdf_dir: Path = typer.Argument(..., help="Directory containing ONH PDF files"),
) -> None:
    """
    Manual fallback: ingest ONH PDFs placed in a local directory.
    Use when scrape_onh_command fails due to site restrictions.
    """
    from app.methodo.onh_scraper import ingest_onh_pdfs_from_dir
    with Session(engine) as session:
        pubs = ingest_onh_pdfs_from_dir(session, pdf_dir)
    typer.echo(f"Ingested {len(pubs)} ONH publications from {pdf_dir}.")


@safe_clt
@typer_app.command()
def embed_onh_command(
    limit: int = typer.Option(None, help="Max number of publications to embed"),
) -> None:
    """
    Download and embed ONH PDFs into the Chroma vector store.
    Run scrape_onh_command (or ingest_onh_from_dir_command) first.
    """
    from app.methodo.onh_pipeline import onh_pipeline
    with Session(engine) as session:
        onh_pipeline(session, limit=limit)


@safe_clt
@typer_app.command()
def relativize_onh_urls_command(
    commit: bool = typer.Option(False, "--commit", help="Apply the rewrite (default: dry-run)"),
) -> None:
    """
    One-off (#55): rewrite legacy `file://.../<file>` onh_publication urls to `onh/<file>`,
    relative to data/downloads. Rows whose file is missing there are refused (left as-is).
    Back up the onh_publication table before --commit.
    """
    from app.db_model.inserters import update_onh_publication_urls
    from app.db_model.retrievers import retrieve_onh_publications
    from app.methodo.onh_paths import ONH_DOWNLOADS_DIR
    from app.methodo.onh_paths import plan_onh_url_rewrites

    with Session(engine) as session:
        rewrites = sorted(plan_onh_url_rewrites(retrieve_onh_publications(session)),
                          key=lambda r: r.id)
        typer.echo(f"{'id':>4}  {'found':<5}  before -> after")
        for r in rewrites:
            typer.echo(f"{r.id:>4}  {'yes' if r.file_found else 'NO':<5}  "
                       f"{r.old_url} -> {r.new_url}")
        ok = {r.id: r.new_url for r in rewrites if r.file_found}
        missing = len(rewrites) - len(ok)
        typer.echo(f"\n{len(rewrites)} legacy rows, {len(ok)} files found under "
                   f"{ONH_DOWNLOADS_DIR}, {missing} refused (file missing)")
        if not commit:
            if ok:
                typer.echo("DRY-RUN: re-run with --commit (back up onh_publication first).")
            return
        typer.echo(f"COMMIT: updated {update_onh_publication_urls(session, ok)} rows.")


@safe_clt
@typer_app.command()
def ingest_coalition_agreement_command(
    pdf_path: Path = typer.Argument(DATA_DIR / "downloads" / "accord_coalition_2023_2028.pdf",
                                    help="Coalition agreement PDF"),
    cache_dir: Path = typer.Option(None, help="Parse cache dir (default: data/parse_cache)"),
) -> None:
    """
    Embed the coalition agreement 2023-2028 PDF into Chroma (run once), from the parse
    cache when the parse box already parsed it. It provides the KPI baseline for policy
    analysis.
    """
    from app.methodo.onh_pipeline import coalition_agreement_pipeline
    from app.methodo.parse_cache import PARSE_CACHE_DIR
    coalition_agreement_pipeline(pdf_path, cache_dir=cache_dir or PARSE_CACHE_DIR)
    typer.echo("Coalition agreement ingested successfully.")


@safe_clt
@typer_app.command()
def export_parse_manifest_command(
    out: Path = typer.Option(DATA_DIR / "parse_manifest.jsonl", help="Manifest to write"),
    dossier_dir: Path = typer.Option(DATA_DIR / "_pilot_a" / "all",
                                     help="Local dossier PDFs, named <dossier number>.pdf"),
) -> None:
    """
    Write the parse box's manifest (#80): every ONH + dossier doc and the coalition
    agreement, with file paths relative to data/. Fails if any doc has no local PDF.
    """
    from app.methodo.parse_manifest import build_manifest
    from app.methodo.parse_manifest import ManifestFilesMissingError
    from app.methodo.parse_manifest import write_manifest
    from app.methodo.parse_worker import LONG_DOC_PAGES
    with Session(engine) as session:
        try:
            rows = build_manifest(session, dossier_dir=dossier_dir)
        except ManifestFilesMissingError as e:
            typer.echo(str(e), err=True)
            raise typer.Exit(1) from e
    write_manifest(rows, out)
    long_docs = [r for r in rows if r.page_count > LONG_DOC_PAGES]
    typer.echo(f"{len(rows)} docs ({sum(r.page_count for r in rows)} pages) -> {out}")
    typer.echo(f"long lane (> {LONG_DOC_PAGES} pages): {len(long_docs)}")


@safe_clt
@typer_app.command()
def embed_parity_command(
    remote_host: str = typer.Argument(..., help="Tunnelled GPU Ollama, e.g. "
                                                "http://host.docker.internal:11435"),
    local_host: str = typer.Option("http://host.docker.internal:11434",
                                   help="Laptop Ollama that embeds queries at search time"),
    model: str = typer.Option(OLLAMA_EMBEDDING_MODEL, help="Embedding model"),
    out: Path = typer.Option(DATA_DIR / "embed_parity.json", help="Report to write"),
) -> None:
    """
    Gate before the bulk embed (#47): the GPU box must give the laptop's vectors (min cosine
    >= 0.999, same prompt_eval_count, pinned Ollama version and model digest on both sides).
    """
    from app.methodo.embed_parity import check_parity
    from app.methodo.embed_parity import load_parity_sample
    report = check_parity(model, local_host, remote_host, load_parity_sample())
    summary = json.dumps(report.summary(), indent=1)
    out.write_text(summary)
    typer.echo(summary)
    # safe_clt swallows typer.Exit, so the verdict is printed rather than an exit code
    typer.echo("PARITY PASSED" if report.passed else f"PARITY FAILED: {report.problems}")


@safe_clt
@typer_app.command()
def time_embedding_command(
    host: str = typer.Argument(..., help="Ollama to time, e.g. http://host.docker.internal:11435"),
    model: str = typer.Option(OLLAMA_EMBEDDING_MODEL, help="Embedding model"),
    n_chunks: int = typer.Option(1000, help="Chunks from the fixed timing sample"),
) -> None:
    """Embed a fixed sample of post-fix chunks with production batching, to size the bulk run."""
    from app.methodo.embed_parity import load_timing_sample
    from app.methodo.embed_parity import time_embedding
    result = time_embedding(model, host, load_timing_sample()[:n_chunks])
    typer.echo(json.dumps(result.summary(), indent=1))


MAC_OLLAMA = "http://host.docker.internal:11434"


@safe_clt
@typer_app.command()
def pilot_b_embed_command(
    model: str = typer.Option("snowflake-arctic-embed2", help="Embedding model"),
    host: str = typer.Option(MAC_OLLAMA, help="Ollama that embeds (Mac native, #47)"),
) -> None:
    """Pilot B (#73): embed the pilot batch from the parse cache into a throwaway collection."""
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo.pilot_b import embed_pilot, PILOT_CHROMA_DIR, PILOT_COLLECTION
    vectorstore = get_create_chroma_vectorstore(model, PILOT_CHROMA_DIR, PILOT_COLLECTION, host)
    n_chunks = embed_pilot(vectorstore)
    typer.echo(f"{n_chunks} chunks in {PILOT_CHROMA_DIR}/{PILOT_COLLECTION}")


@safe_clt
@typer_app.command()
def pilot_b_score_command(
    model: str = typer.Option("snowflake-arctic-embed2", help="Pilot embedding model"),
    baseline_model: str = typer.Option("nomic-embed-text", help="Live collection's model"),
    host: str = typer.Option(MAC_OLLAMA, help="Ollama that embeds the queries"),
    out: Path = typer.Option(DATA_DIR / "pilot_b_report.json", help="Report to write"),
) -> None:
    """
    Pilot B (#73): score the pilot collection and the live pre-fix one on the gold set, run the
    chunk checks on the parse cache, and print the #72 pass-bar verdict.
    """
    from dataclasses import asdict
    from app.constants import CHROMA_COLLECTION, CHROMA_DIR
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo import pilot_b as pb
    queries = pb.load_gold()
    pilot = pb.score(get_create_chroma_vectorstore(
        model, pb.PILOT_CHROMA_DIR, pb.PILOT_COLLECTION, host), queries)
    live = get_create_chroma_vectorstore(baseline_model, CHROMA_DIR, CHROMA_COLLECTION, host)
    baseline = pb.score(live, queries)
    flipped = pb.flips(baseline, pilot, pb.findable_queries(live, queries))
    checks = pb.check_parse_cache()
    problems = pb.pass_bar_problems(pilot, flipped, checks)
    report = {"pilot": pilot.summary(), "baseline": baseline.summary(), "flips": asdict(flipped),
              "chunk_checks": asdict(checks), "problems": problems}
    summary = json.dumps(report, indent=1, ensure_ascii=False)
    out.write_text(summary)
    typer.echo(summary)
    typer.echo("PILOT B PASSED" if not problems else f"PILOT B FAILED: {problems}")


class SearchMode(str, Enum):
    DENSE = "dense"
    HYBRID = "hybrid"  # dense + keyword (#139)


@safe_clt
@typer_app.command()
def score_questions_command(
    k: int = typer.Option(10, help="Rank cutoff for hit@k"),
    depth: int = typer.Option(100, help="Chunks searched per question part"),
    search: SearchMode = typer.Option(SearchMode.HYBRID, help="Retrieval to score"),
    host: str = typer.Option(MAC_OLLAMA, help="Ollama that embeds the queries"),
    bundle: Path = typer.Option(None, help="Score a beta bundle (#107), opened read-only, "
                                           "instead of the live collection"),
    out: Path = typer.Option(DATA_DIR / "question_eval_report.json", help="Report to write"),
) -> None:
    """
    Citizen-question regression (#136): rank each expected source of `eval/questions/*.yaml`
    in a search of the live collection, and print hit@k. Sources not yet ingested are
    listed as pending.
    """
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo.evidence import HybridRetriever
    from app.methodo.evidence import KeywordIndex
    from app.methodo.question_eval import load_questions
    from app.methodo.question_eval import score_questions
    if bundle:
        from app.methodo.beta_bundle import open_bundle_search
        from app.methodo.ollama import get_ollama_embeddings
        retriever = open_bundle_search(bundle, get_ollama_embeddings(host=host))
        if search is SearchMode.DENSE:
            retriever = retriever.vectorstore
    else:
        vectorstore = get_create_chroma_vectorstore(OLLAMA_EMBEDDING_MODEL, host=host)
        retriever = (HybridRetriever(vectorstore, KeywordIndex.from_vectorstore(vectorstore))
                     if search is SearchMode.HYBRID else vectorstore)
    summary = json.dumps(score_questions(retriever, load_questions(), depth).summary(k),
                         indent=1, ensure_ascii=False)
    out.write_text(summary)
    typer.echo(summary)


@safe_clt
@typer_app.command()
def answer_question_command(
    questions: list[str] = typer.Argument(
        None, help="French questions (default: those of eval/questions/*.yaml)"),
    host: str = typer.Option(MAC_OLLAMA, help="Ollama that embeds the queries"),
) -> None:
    """
    Cited answers to citizen questions (#137): every claim cites a passage. Needs the
    chat model on the rented GPU. An answer stored by the same model and prompt is kept.
    """
    from app.db_model.retrievers.question_answer_retriever import persist_question_answer
    from app.db_model.retrievers.question_answer_retriever import retrieve_question_answer
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo.consulted_documents import load_consulted_documents
    from app.methodo.evidence import HybridRetriever
    from app.methodo.evidence import KeywordIndex
    from app.methodo.local_llm import get_local_llm_client
    from app.methodo.question_answer import answer_question
    from app.methodo.question_answer import ANSWER_VERSION
    from app.methodo.question_eval import load_questions

    _create_missing_tables()
    client = get_local_llm_client()
    questions = questions or [q.text for q in load_questions()]
    vectorstore = get_create_chroma_vectorstore(OLLAMA_EMBEDDING_MODEL, host=host)
    retriever = HybridRetriever(vectorstore, KeywordIndex.from_vectorstore(vectorstore))
    scope = load_consulted_documents(vectorstore)
    typer.echo(scope.describe())
    with Session(engine) as session:
        for question in questions:
            stored = retrieve_question_answer(session, question)
            if stored and stored.model_used == ANSWER_VERSION:
                log.info(f"Keeping the stored answer to '{question[:60]}'")
                continue
            answer = answer_question(client, retriever, question, scope)
            persist_question_answer(session, question, answer.model_dump_json(), ANSWER_VERSION)
            typer.echo(answer.model_dump_json(indent=1, include={"question", "parts"}))


@safe_clt
@typer_app.command()
def build_beta_bundle_command(
    db_dump: Path = typer.Argument(..., help="pg_dump -Fc of the published tables"),
    out: Path = typer.Argument(..., help="New bundle directory, e.g. data/beta_bundles/<ts>"),
) -> None:
    """
    Beta server (#107): copy the Chroma store and `db_dump` into a new bundle, build its
    keyword index and manifest. The first step of `publish` (#105), on the laptop.
    """
    from dataclasses import asdict
    from app.constants import CHROMA_COLLECTION, CHROMA_DIR
    from app.methodo.beta_bundle import build_bundle
    manifest = build_bundle(CHROMA_DIR, CHROMA_COLLECTION, out, db_dump)
    typer.echo(json.dumps({k: v for k, v in asdict(manifest).items() if k != "files"}))
    typer.echo(f"BUNDLE BUILT: {out} ({len(manifest.files)} files)")


@safe_clt
@typer_app.command()
def score_answers_command(
    out: Path = typer.Option(DATA_DIR / "answer_eval_report.json", help="Report to write"),
) -> None:
    """
    Score the stored answers to the questions of eval/questions/*.yaml (#137): expected
    sources cited, parts abstaining. No model call: run answer-question-command first.
    """
    from app.db_model.retrievers.question_answer_retriever import retrieve_question_answer
    from app.methodo.question_answer import CitedAnswer
    from app.methodo.question_eval import load_questions
    from app.methodo.question_eval import score_answer

    report = {}
    with Session(engine) as session:
        for question in load_questions():
            stored = retrieve_question_answer(session, question.text)
            if stored is None:
                log.warning(f"No stored answer to {question.qid}")
                continue
            answer = CitedAnswer.model_validate_json(stored.result_json)
            report[question.qid] = {"model_used": stored.model_used,
                                    **score_answer(answer, question).summary()}
    summary = json.dumps(report, indent=1, ensure_ascii=False)
    out.write_text(summary)
    typer.echo(summary)


@safe_clt
@typer_app.command()
def verify_beta_bundle_command(
    bundle: Path = typer.Argument(..., help="Bundle directory to check"),
) -> None:
    """
    Beta server (#107): check a received bundle against its manifest before activating it.
    Prints BUNDLE OK or BUNDLE BAD (safe_clt swallows exit codes).
    """
    from app.methodo.beta_bundle import BundleError
    from app.methodo.beta_bundle import verify_bundle
    try:
        manifest = verify_bundle(bundle)
    except BundleError as e:
        typer.echo(f"BUNDLE BAD: {e}")
        return
    typer.echo(f"BUNDLE OK: {manifest.chunk_count} chunks, {manifest.embedding_model} "
               f"{manifest.model_digest}")


@safe_clt
@typer_app.command()
def cleanup_stale_chunks_command(
    commit: bool = typer.Option(False, "--commit", help="Embed from cache (default: dry-run)"),
    onh_dir: Path = typer.Option(None, help="Fallback dir for ONH PDFs missing in data/downloads"),
    onh: bool = typer.Option(True, help="Include ONH publications"),
    dossiers: bool = typer.Option(True, help="Include dossiers"),
    limit: int = typer.Option(None, help="Max number of docs per source"),
    cache_dir: Path = typer.Option(None, help="Parse cache dir (default: data/parse_cache)"),
) -> None:
    """
    One-off migration (#29, #46). Dry-run (default): parse ONH + dossier docs into the
    parse cache and report vs Chroma, no Chroma writes. --commit: embed-only from the
    cache (no parsing): delete + re-embed changed docs, embed never-embedded ones.
    Back up the Chroma store (config `chroma`) before --commit.
    Coalition is not covered: re-run ingest-coalition-agreement-command instead.
    """
    from app.methodo.parse_cache import PARSE_CACHE_DIR
    from app.methodo.stale_chunk_migration import stale_chunk_migration
    with Session(engine) as session:
        report = stale_chunk_migration(session, commit=commit, onh_dir=onh_dir,
                                       include_onh=onh, include_dossiers=dossiers, limit=limit,
                                       cache_dir=cache_dir or PARSE_CACHE_DIR)

    typer.echo(f"\n{'COMMIT' if commit else 'DRY-RUN'} REPORT")
    if not commit:
        typer.echo(f"  cache hits:   {report.cache_hits} (not reparsed)")
        for env, n in report.cache_envs.most_common():
            typer.echo(f"    {n:>5} parsed with {env}")
        if len(report.cache_envs) > 1:
            typer.echo("  WARNING: cache entries come from more than one parse environment")
    typer.echo(f"  unchanged:    {len(report.unchanged)}")
    typer.echo(f"  not embedded: {len(report.not_embedded)}"
               f" ({sum(new for _, new in report.not_embedded)} chunks to embed)")
    typer.echo(f"  affected:     {len(report.affected)}"
               f" ({sum(old - new for _, old, new in report.affected)} net chunks removed)")
    for label, old, new in report.affected:
        typer.echo(f"    {old:>5} -> {new:<5} {label}")
    for title, rows in (("SUSPICIOUS (0 chunks after parse, untouched)", report.suspicious),
                        ("FAILED TO PARSE (not cached)", report.failed),
                        ("NOT CACHED (skipped, re-run dry run)", report.uncached),
                        ("COUNT MISMATCH AFTER COMMIT", report.count_mismatch)):
        if rows:
            typer.echo(f"  {title}: {len(rows)}")
            for row in rows:
                typer.echo(f"    {row}")
    if not commit and (report.affected or report.not_embedded):
        typer.echo("\nRe-run with --commit to embed from cache (back up the Chroma store first).")


@safe_clt
@typer_app.command()
def summarize_laws_command(
    limit: int = typer.Option(None, help="Max number of dossiers to summarize"),
    workers: int = typer.Option(1, help="Summaries generated at once (pod: OLLAMA_NUM_PARALLEL)"),
    numbers: list[str] = typer.Argument(None, help="Dossier numbers (default: all dossiers)"),
) -> None:
    """
    Generate summaries for all dossiers lacking one from the pinned chat model (#98).
    Run this before analyze_topic_command to avoid on-demand generation delays.
    """
    from app.db_model.tables.dossier import Dossier
    from app.methodo.summarizer import get_or_generate_law_summary

    where = Dossier.number.in_(numbers) if numbers else None
    _summarize_all(Dossier, get_or_generate_law_summary, lambda d: f"#{d.number}", limit, workers,
                   where)


@safe_clt
@typer_app.command()
def summarize_onh_command(
    limit: int = typer.Option(None, help="Max number of ONH publications to summarize"),
    workers: int = typer.Option(1, help="Summaries generated at once (pod: OLLAMA_NUM_PARALLEL)"),
) -> None:
    """Generate summaries for all ONH publications lacking one from the pinned chat model (#98)."""
    from app.db_model.tables.onh_publication import OnhPublication
    from app.methodo.summarizer import get_or_generate_onh_summary

    _summarize_all(OnhPublication, get_or_generate_onh_summary, lambda p: p.title[:60], limit, workers)


class SummariesFailedError(Exception):
    """Documents whose summary failed; the others were saved, so a rerun only redoes these."""

    def __init__(self, failed: dict[str, str]) -> None:
        self.failed = failed  # label -> error
        lines = "\n".join(f"  {label}: {error}" for label, error in failed.items())
        super().__init__(f"{len(failed)} summaries failed:\n{lines}")


def _summarize_all(model: type[SQLModel],
                   generate: Callable[[Session, "Chroma", "Client", SQLModel], str],
                   label: Callable[[SQLModel], str],
                   limit: int | None,
                   workers: int,
                   where: "ColumnElement[bool] | None" = None,
                   ) -> None:
    """
    Summarize every `model` row (dossiers or ONH publications); cached summaries from the pinned model are kept.

    Purpose: shared loop of summarize_laws_command and summarize_onh_command.

    NOTE: `workers` requests run at once; the chat host's Ollama needs OLLAMA_NUM_PARALLEL
    of at least that, or they queue (#98). Each worker uses its own DB session.

    Raises:
        SummariesFailedError: after the run, if any document failed.
    """
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo.local_llm import CHAT_MODEL_ID, get_local_llm_client

    client = get_local_llm_client()
    vectorstore = get_create_chroma_vectorstore(model=OLLAMA_EMBEDDING_MODEL)
    with Session(engine) as session:
        query = select(model) if where is None else select(model).where(where)
        docs = {doc.id: label(doc) for doc in session.exec(query.limit(limit))}

    def summarize(doc_id: int) -> int:
        with Session(engine) as worker_session:
            return len(generate(worker_session, vectorstore, client, worker_session.get(model, doc_id)))

    typer.echo(f"Summarizing {len(docs)} documents with {CHAT_MODEL_ID}, {workers} at once...")
    failed: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(summarize, doc_id): doc_label for doc_id, doc_label in docs.items()}
        for i, future in enumerate(as_completed(futures), 1):
            try:
                typer.echo(f"[{i}/{len(docs)}] {futures[future]}: {future.result()} chars")
            except Exception as error:  # noqa: BLE001 — one bad doc must not stop a 3 h GPU run
                log.exception(f"Summary failed for {futures[future]}")
                failed[futures[future]] = repr(error)
    if failed:
        raise SummariesFailedError(failed)


@safe_clt
@typer_app.command()
def analyze_dossiers_command(
    numbers: list[str] = typer.Argument(..., help="Dossier numbers, e.g. 8357 8358"),
) -> None:
    """
    Per-law verdicts on coalition commitments, stored for the dossier pages.
    """
    from app.db_model.retrievers.dossier_retriever import retrieve_dossiers_by_numbers
    from app.methodo.verdict_per_law.pipeline import dossier_verdict_pipeline

    with Session(engine) as session:
        dossiers = retrieve_dossiers_by_numbers(session, numbers)
        missing = set(numbers) - {d.number for d in dossiers}
        if missing:
            typer.echo(f"Unknown dossiers: {sorted(missing)}")
            return
        dossier_verdict_pipeline(session, dossiers)


@safe_clt
@typer_app.command()
def extract_statements_command(
    chapters: list[str] = typer.Argument(
        ..., help="Chapter titles of the coalition agreement, e.g. Logement"),
) -> None:
    """
    Per-promise verdicts, step 1: cut each Topic (sub-section) of the given chapters of the
    coalition agreement into scored Statements.
    """
    from app.methodo.verdict_per_promise.pipeline import statement_extraction_pipeline

    _create_missing_tables()
    with Session(engine) as session:
        statement_extraction_pipeline(session, chapters)
        _echo_statement_scores(session, chapters)


@safe_clt
@typer_app.command()
def analyze_statements_command(
    chapters: list[str] = typer.Argument(
        ..., help="Chapter titles of the coalition agreement, e.g. Logement"),
) -> None:
    """
    Per-promise verdicts, step 2: judge each Statement of the given chapters that is engaged
    enough against the dossiers filed since the Government took office.
    Run extract-statements-command first.
    """
    from app.methodo.verdict_per_promise.pipeline import statement_verdict_pipeline
    from app.methodo.verdict_per_promise.pipeline import topic_verdict_distributions

    _create_missing_tables()
    with Session(engine) as session:
        statement_verdict_pipeline(session, chapters)
        for topic in topic_verdict_distributions(session, chapters):
            counts = ", ".join(f"{count} {assessment.value}"
                               for assessment, count in topic.assessments.items()) or "aucun verdict"
            typer.echo(f"{topic.heading_path}: {counts} | {topic.without_assessment} sans "
                       f"évaluation, {topic.awaiting_verdict} en attente, "
                       f"{topic.below_threshold} sous le seuil")


def _create_missing_tables() -> None:
    """
    Create the tables that do not exist yet.

    Purpose: the per-promise commands may run before the Dash app, which is what creates
    tables at startup, has been restarted with their new tables.
    """
    from app import db_model  # noqa: F401 — registers every table on SQLModel.metadata

    SQLModel.metadata.create_all(engine)


def _echo_statement_scores(session: Session, chapters: list[str]) -> None:
    """Print each Topic's Statements with their scores, to review an extraction run."""
    from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_statements
    from app.db_model.retrievers.verdict_per_promise.statement_retriever import retrieve_coalition_topics
    from app.methodo.verdict_per_promise.pipeline import ENGAGEMENT_THRESHOLD
    from app.methodo.verdict_per_promise.pipeline import normalised_engagement

    engagement = normalised_engagement(retrieve_coalition_statements(session))
    for topic in retrieve_coalition_topics(session, chapters):
        typer.echo(f"\n{topic.heading_path}")
        for statement in retrieve_coalition_statements(session, [topic.id]):
            judged = "x" if engagement[statement.id] >= ENGAGEMENT_THRESHOLD else " "
            instrument = statement.instrument.value if statement.instrument else "?"
            typer.echo(f"  [{judged}] eng {statement.engagement:.2f} | vér "
                       f"{statement.verifiability:.2f} | {instrument:<14} | {statement.text}")


@safe_clt
@typer_app.command()
def ingest_published_laws_command(
    numbers: list[str] = typer.Argument(None, help="Dossier numbers (default: all dossiers)"),
) -> None:
    """
    Link dossiers to their published law on Legilux and embed each law per article (#112).
    """
    from app.db_model import Dossier
    from app.methodo.law_pipeline import published_law_pipeline

    with Session(engine) as session:
        query = select(Dossier).order_by(Dossier.number)
        if numbers:
            query = query.where(Dossier.number.in_(numbers))
        dossiers = list(session.exec(query).all())
        failed = published_law_pipeline(session, dossiers)
        typer.echo(f"Dossiers checked: {len(dossiers)}, laws failed: {failed}")


@safe_clt
@typer_app.command()
def ingest_consolidated_laws_command(
    keys: list[str] = typer.Argument(None, help="Base law keys, e.g. code-civil (default: all)"),
    host: str = typer.Option(MAC_OLLAMA, help="Ollama that embeds the articles"),
) -> None:
    """
    Embed the current Legilux version of the housing base laws per article, replacing the
    previous version (#140). Re-run monthly.
    """
    from app.methodo.chroma import get_create_chroma_vectorstore
    from app.methodo.law_pipeline import consolidated_law_pipeline
    from app.methodo.legilux import HOUSING_BASE_LAWS

    bases = tuple(b for b in HOUSING_BASE_LAWS if not keys or b.key in keys)
    vectorstore = get_create_chroma_vectorstore(OLLAMA_EMBEDDING_MODEL, host=host)
    failed = consolidated_law_pipeline(vectorstore, bases)
    typer.echo(f"Base laws checked: {len(bases)}, failed: {failed}")


@safe_clt
@typer_app.command()
def build_actors_command() -> None:
    """
    Add new actors and rebuild their affiliations, document issuers and dossier roles (#90).
    Run after import-chd-opendata, import-government-command and scrape-dossier-pages-command.
    """
    from app.methodo.actor_registry import build_actors
    from app.methodo.actor_registry import fetch_current_deputies

    with Session(engine) as session:
        report = build_actors(session, fetch_current_deputies())
    created = {kind.value: n for kind, n in report.created.items()}
    typer.echo(f"Actors created: {created}")
    typer.echo(f"Affiliations: {report.affiliations}, document issuers: {report.issuers}, "
               f"dossier roles: {report.roles}")
    typer.echo(f"Unresolved persons: {report.unresolved_persons}")
    typer.echo(f"Documents without issuer: {report.documents_without_issuer}")


@safe_clt
@typer_app.command()
def embed_chd_documents_command(
    numbers: list[str] = typer.Argument(None, help="Dossier numbers (default: all dossiers)"),
) -> None:
    """
    Embed avis, amendments, prises de position, rapports de commission and unpublished textes
    votés (#87). Run scrape-dossier-pages-command and ingest-published-laws-command first.
    """
    from app.db_model import Dossier
    from app.methodo.chd_document_pipeline import chd_document_pipeline

    with Session(engine) as session:
        query = select(Dossier).order_by(Dossier.number)
        if numbers:
            query = query.where(Dossier.number.in_(numbers))
        report = chd_document_pipeline(session, list(session.exec(query).all()))
        typer.echo(f"Documents embedded: {len(report.embedded)}, "
                   f"stale chunks removed: {report.removed_chunks}, failed: {report.failed}")


@safe_clt
@typer_app.command()
def analyze_topic_command(
    topic: str = typer.Argument(..., help="Topic to analyze, e.g. 'logement abordable'"),
    k_laws: int = typer.Option(5, help="Number of top laws to include"),
    k_onh: int = typer.Option(3, help="Number of top ONH reports to include"),
    k_coalition: int = typer.Option(5, help="Number of coalition agreement excerpts to include"),
    output_json: bool = typer.Option(False, "--json", help="Output raw JSON"),
) -> None:
    """
    Analyze how Luxembourg laws address a topic, cross-referencing ONH research
    and coalition agreement promises.
    """
    from app.methodo.topic_analysis_pipeline import topic_analysis_pipeline

    with Session(engine) as session:
        result = topic_analysis_pipeline(
            topic=topic,
            session=session,
            k_laws=k_laws,
            k_onh=k_onh,
            k_coalition=k_coalition,
        )

    if output_json:
        typer.echo(result.model_dump_json(indent=2))
        return

    typer.echo(f"\n{'='*60}")
    typer.echo(f"TOPIC: {result.topic}")
    typer.echo(f"{'='*60}\n")

    if result.coalition_commitments:
        typer.echo("COALITION COMMITMENTS:")
        for c in result.coalition_commitments:
            typer.echo(f"  • {c}")

    typer.echo(f"\nMATCHED LAWS ({len(result.matched_laws)}):")
    for law in result.matched_laws:
        typer.echo(f"  [{law.status}] #{law.dossier_number} — {law.dossier_title} (score: {law.relevance_score:.2f})")

    typer.echo(f"\nMATCHED ONH REPORTS ({len(result.matched_onh_reports)}):")
    for r in result.matched_onh_reports:
        typer.echo(f"  {r.title} (score: {r.relevance_score:.2f})")

    typer.echo(f"\nANALYSIS:\n{result.analysis_text}")

    if result.gaps_identified:
        typer.echo("\nGAPS IDENTIFIED:")
        for g in result.gaps_identified:
            typer.echo(f"  ⚠ {g}")

    typer.echo(f"\nCONCLUSION:\n{result.conclusion}")


@safe_clt
@typer_app.command()
def import_government_command() -> None:
    """
    Import government mandates and party statements from gouvernement.lu (#119).
    """
    from app.methodo.government import import_government

    with Session(engine) as session:
        mandates, statements = import_government(session)
    typer.echo(f"Mandates: {mandates}, party statements: {statements}")


@safe_clt
@typer_app.command()
def import_chd_opendata_command() -> None:
    """
    Import CHD open data (votes, commission memberships) from data.public.lu, replacing the
    previous import, then report what could not be linked (#119).
    """
    from collections import Counter

    from app.db_model import Dossier
    from app.methodo.chd_opendata import import_chd_opendata

    with Session(engine) as session:
        ballots, memberships = import_chd_opendata(session)
        our_numbers = set(session.exec(select(Dossier.number)).all())
        voted = {n for b in ballots if not b.is_ambiguous for n in b.dossier_numbers}
        seats = [s for b in ballots if not b.is_ambiguous for s in b.seats]
        typer.echo(f"Ballots: {len(ballots)} {dict(Counter(b.kind.value for b in ballots))}")
        typer.echo(f"Ambiguous (left out of records): "
                   f"{[b.label for b in ballots if b.is_ambiguous]}")
        typer.echo(f"Seats: {len(seats)}, proxy-holder seats awaiting bulletins: "
                   f"{sum(not s.is_own_vote for s in seats)}")
        typer.echo(f"Our dossiers with a ballot: {len(our_numbers & voted)}/{len(our_numbers)}")
        typer.echo(f"Commission memberships: {len(memberships)}")
        _report_proxies(session)


def _report_proxies(session: Session) -> None:
    from app.methodo.chd_accountability import resolve_proxies

    report = resolve_proxies(session)
    typer.echo(f"Bulletins resolved: {len(report.resolved)}, "
               f"seats attributed: {report.seats_attributed}")
    typer.echo(f"Bulletins without a matching ballot: {report.no_ballot}")
    typer.echo(f"Bulletins failed: {report.failed}")


@safe_clt
@typer_app.command()
def scrape_dossier_pages_command(
    limit: int = typer.Option(None, help="Max number of dossiers (default: all)"),
    numbers: list[str] = typer.Argument(None, help="Dossier numbers (default: all dossiers)"),
) -> None:
    """
    Scrape commissions, rapporteurs and vote bulletin links from our dossiers' chd.lu pages,
    then attribute proxy seats from the bulletins (#119).
    """
    from app.db_model import Dossier
    from app.methodo.chd_accountability import scrape_dossier_pages

    with Session(engine) as session:
        query = select(Dossier).order_by(Dossier.number).limit(limit)
        if numbers:
            query = query.where(Dossier.number.in_(numbers))
        dossiers = list(session.exec(query).all())
        failed = scrape_dossier_pages(session, dossiers)
        typer.echo(f"Pages scraped: {len(dossiers) - len(failed)}/{len(dossiers)}, "
                   f"failed: {failed}")
        _report_proxies(session)


@safe_clt
@typer_app.command()
def resolve_proxies_command() -> None:
    """Attribute proxy seats from the vote bulletins already scraped (#119)."""
    with Session(engine) as session:
        _report_proxies(session)


@safe_clt
@typer_app.command()
def review_queue_command() -> None:
    """Beta review (#108): verdicts nobody reviewed, and reviewed ones regenerated since."""
    from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_reviewed_verdicts  # noqa: E501
    from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_unreviewed_verdicts  # noqa: E501
    _create_missing_tables()
    with Session(engine) as session:
        for dossier, stored in retrieve_unreviewed_verdicts(session):
            typer.echo(f"{dossier.number}\tunreviewed\t{stored.generated_at:%Y-%m-%d}\t"
                       f"{dossier.title[:70]}")
        for dossier, stored, review in retrieve_reviewed_verdicts(session):
            state = (review.decision.name if review.verdict_generated_at == stored.generated_at
                     else "regenerated since review")
            typer.echo(f"{dossier.number}\t{review.level.name} {state}\t{review.reviewer}\t"
                       f"{dossier.title[:70]}")


@safe_clt
@typer_app.command()
def export_verdict_command(
    number: str = typer.Argument(..., help="Dossier number"),
    out: Path = typer.Argument(..., help="JSON file to edit, then pass to review-verdict --edited"),
) -> None:
    """Beta review (#108): write a dossier's stored verdict as JSON, for a reviewer to edit."""
    from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_dossier_verdict_by_number  # noqa: E501
    _create_missing_tables()
    with Session(engine) as session:
        found = retrieve_dossier_verdict_by_number(session, number)
    if found is None:
        typer.echo(f"no verdict for {number}")
        return
    out.write_text(json.dumps(json.loads(found[1].result_json), indent=1, ensure_ascii=False))
    typer.echo(f"verdict of {number} -> {out}")


@safe_clt
@typer_app.command()
def monthly_scrape_command(
    trigger: RunTrigger = typer.Option(RunTrigger.MONTHLY,
                                       help="'manual' for a big event between monthly runs"),
) -> None:
    """
    Stage 1 of the monthly flow (#104): new dossiers, every dossier page re-read, new ONH
    reports, then download and check every document the run will parse. Stop 1: fix what
    the report lists, by hand if need be, before monthly-run. Opens a run in the audit
    trail (#106).
    """
    from datetime import datetime
    from datetime import timezone

    from app.methodo.monthly_scrape import format_report
    from app.methodo.monthly_scrape import monthly_scrape
    from app.methodo.run_audit import open_run
    from app.methodo.run_audit import record_stage
    from app.methodo.run_audit import scrape_details

    _create_missing_tables()
    with Session(engine) as session:
        started_at = datetime.now(timezone.utc)
        run = open_run(session, trigger, started_at)
        report = monthly_scrape(session)
        record_stage(session, run, started_at, scrape_details(report))
        typer.echo(format_report(report))


@safe_clt
@typer_app.command()
def review_verdict_command(
    number: str = typer.Argument(..., help="Dossier number"),
    decision: str = typer.Argument(..., help="Approved or Rejected"),
    reviewer: str = typer.Option(..., help="Who decided, e.g. darius"),
    level: str = typer.Option("SourceCheck", help="SourceCheck (the team: claims vs sources) "
                                                  "or Expert (the observatory)"),
    organisation: str = typer.Option("", help="Shown with an expert review, e.g. "
                                              "\"Observatoire de l'Habitat\""),
    topic: list[str] = typer.Option(None, help="BetaTopic name, repeatable: AffordableSupply, "
                                               "BuildingLand, RentersAndBuyers, "
                                               "ConstructionCrisis"),
    edited: Path = typer.Option(None, help="Edited verdict JSON (from export-verdict-command)"),
    note: str = typer.Option("", help="Kept with the review"),
) -> None:
    """
    Beta review (#108): approve or reject a dossier's verdict at one level, optionally with an
    edit. A verdict approved at a level and rejected at none is published, labelled with the
    deepest level.
    """
    from app.domain_model import BetaTopic
    from app.domain_model import ReviewDecision
    from app.domain_model import ReviewLevel
    from app.methodo.verdict_per_law.analyzer import LawVerdict
    from app.methodo.verdict_review import review_law_verdict
    try:
        chosen = ReviewDecision[decision]
        chosen_level = ReviewLevel[level]
        topics = [BetaTopic[name] for name in topic or []]
    except KeyError as e:
        raise typer.BadParameter(f"unknown name {e}") from e
    edit = LawVerdict.model_validate_json(edited.read_text()) if edited else None
    _create_missing_tables()
    with Session(engine) as session:
        review = review_law_verdict(session, number, chosen, reviewer, topics, edit, note,
                                    level=chosen_level, organisation=organisation)
    typer.echo(f"{number}: {review.level.name} {review.decision.name} by {review.reviewer}"
               f"{' (edited)' if edit else ''}, topics: {review.topics or 'none'}")


@safe_clt
@typer_app.command()
def monthly_scrape_report_command() -> None:
    """
    Re-check the documents the run will parse, without scraping (after manual uploads).
    Recorded in the run's audit trail (#106).
    """
    from datetime import datetime
    from datetime import timezone

    from app.methodo.monthly_scrape import check_pending_documents
    from app.methodo.monthly_scrape import format_check
    from app.methodo.run_audit import latest_run
    from app.methodo.run_audit import recheck_details
    from app.methodo.run_audit import record_stage

    _create_missing_tables()
    with Session(engine) as session:
        started_at = datetime.now(timezone.utc)
        run = latest_run(session)
        check = check_pending_documents(session)
        record_stage(session, run, started_at, recheck_details(session, run, check))
        typer.echo(format_check(check))


@safe_clt
@typer_app.command()
def run_report_command(
    run_id: int = typer.Option(None, help="Batch run id (default: the latest run)"),
) -> None:
    """
    Write a run's Markdown report and public changelog extract to data/runs/ from the audit
    trail (#106).
    """
    from app.db_model.tables.batch_run import BatchRun
    from app.methodo.run_audit import latest_run
    from app.methodo.run_audit import load_run
    from app.methodo.run_audit import write_run_report

    _create_missing_tables()
    with Session(engine) as session:
        run = session.get(BatchRun, run_id) if run_id is not None else latest_run(session)
        if run is None:
            raise typer.BadParameter(f"no batch run {run_id}")
        path = write_run_report(load_run(session, run))
    typer.echo(f"Report: {path}")


@safe_clt
@typer_app.command()
def export_monthly_manifest_command(
    out_dir: Path = typer.Argument(..., help="e.g. data/monthly/2027-01"),
    missing_files: str = typer.Option("refuse", help="refuse, or skip documents with no "
                                                     "local copy (a gap Darius accepts)"),
    dossier: list[str] = typer.Option(None, help="Only these dossiers (repeatable)"),
) -> None:
    """
    Monthly run (#105), step 1: the parse manifest of every pending document (local copies),
    the file list for rsync, and the dossiers to embed and analyse. Run by `app.batch.monthly`.
    """
    from app.methodo.monthly_manifest import MissingFiles
    from app.methodo.monthly_manifest import build_monthly_manifest
    from app.methodo.monthly_manifest import write_monthly_manifest

    _create_missing_tables()
    with Session(engine) as session:
        manifest = build_monthly_manifest(session, missing_files=MissingFiles(missing_files),
                                          dossier_numbers=dossier or None)
    write_monthly_manifest(manifest, out_dir)
    for label, path in manifest.skipped:
        typer.echo(f"SKIPPED (no local copy): {label}: {path}")
    typer.echo(f"MANIFEST: {len(manifest.rows)} documents, "
               f"{len(manifest.dossier_numbers)} dossiers -> {out_dir}")


@safe_clt
@typer_app.command()
def record_monthly_run_command(
    manifest_dir: Path = typer.Argument(..., help="The run's data/monthly/<yyyy-mm>"),
    started_at: datetime = typer.Option(..., help="When the run stage started (UTC)"),
    pod_seconds: int = typer.Option(...),
    pod_cost: str = typer.Option(..., help="USD, e.g. 0.69"),
    analysed: list[str] = typer.Option(None, help="Dossier numbers analysed"),
    error: list[str] = typer.Option(None, help="One per failed step"),
) -> None:
    """
    Monthly run (#105), last step: record the run stage (models, digests, prompts, parse env,
    pod time and cost) and link the summaries and verdicts written since `started_at` (#106).
    """
    from collections import Counter
    from datetime import timezone
    from decimal import Decimal

    import chromadb

    from app.constants import CHROMA_COLLECTION
    from app.constants import CHROMA_DIR
    from app.domain_model.batch_run import RunDetails
    from app.methodo.local_llm import CHAT_MODEL_DIGEST
    from app.methodo.local_llm import LOCAL_LLM_MODEL
    from app.methodo.monthly_manifest import MANIFEST_FILE
    from app.methodo.parse_cache import PARSE_CACHE_DIR
    from app.methodo.parse_cache import cache_path
    from app.methodo.parse_cache import load_cache_env
    from app.methodo.parse_manifest import read_manifest
    from app.methodo.run_audit import latest_run
    from app.methodo.run_audit import record_outputs_since
    from app.methodo.run_audit import record_stage
    from app.methodo.verdict_per_law.analyzer import LAW_VERDICT_PROMPT_VERSION
    from app.methodo.verdict_per_promise.analyzer import STATEMENT_VERDICT_PROMPT_VERSION
    from app.methodo.verdict_per_promise.extractor import STATEMENT_PROMPT_VERSION

    started_at = started_at.replace(tzinfo=timezone.utc)
    rows = read_manifest(manifest_dir / MANIFEST_FILE)
    envs = Counter(load_cache_env(PARSE_CACHE_DIR, row.source_url) for row in rows
                   if cache_path(PARSE_CACHE_DIR, row.source_url).exists())
    collection = chromadb.PersistentClient(path=str(CHROMA_DIR)).get_collection(
        CHROMA_COLLECTION)  # read only: the embedder's digest
    _create_missing_tables()
    with Session(engine) as session:
        run = latest_run(session)
        outputs = record_outputs_since(session, run, started_at)
        record_stage(session, run, started_at, RunDetails(
            parse_env=", ".join(f"{env} ({n})" for env, n in envs.items()) or "nothing parsed",
            embed_model=OLLAMA_EMBEDDING_MODEL,
            embed_digest=str((collection.metadata or {}).get("model_digest")),
            chat_model=LOCAL_LLM_MODEL, chat_digest=CHAT_MODEL_DIGEST,
            prompt_versions={"law verdict": str(LAW_VERDICT_PROMPT_VERSION),
                             "statement": str(STATEMENT_PROMPT_VERSION),
                             "statement verdict": str(STATEMENT_VERDICT_PROMPT_VERSION)},
            docs_summarized=(outputs["dossier_summary"] + outputs["onh_summary"]),
            dossiers_analysed=analysed or [], errors=error or [], pod_seconds=pod_seconds,
            pod_cost=Decimal(pod_cost)))
    typer.echo(f"RUN RECORDED: outputs {outputs}")


@safe_clt
@typer_app.command()
def record_publish_command(
    published: list[str] = typer.Option(..., help="What went to the server, one per item"),
    backup: str = typer.Option(..., help="Where the backup is"),
    started_at: datetime = typer.Option(..., help="When publishing started (UTC)"),
) -> None:
    """Monthly run (#105): record the publish stage in the latest run's audit trail (#106)."""
    from datetime import timezone

    from app.domain_model.batch_run import PublishDetails
    from app.methodo.run_audit import latest_run
    from app.methodo.run_audit import record_stage

    _create_missing_tables()
    with Session(engine) as session:
        record_stage(session, latest_run(session), started_at.replace(tzinfo=timezone.utc),
                     PublishDetails(published=published, backup_location=backup))
    typer.echo("PUBLISH RECORDED")


@safe_clt
@typer_app.command()
def invite_tester_command(email: str = typer.Argument(..., help="Tester's email")) -> None:
    """
    Beta (#108), on the server: create a tester (or reset their password) and print the
    password to send them. Reviewers get an account the same way.
    """
    from app.methodo.beta_access import invite_tester
    _create_missing_tables()
    with Session(engine) as session:
        password = invite_tester(session, email)
    typer.echo(f"{email.strip().lower()}\t{password}")


@safe_clt
@typer_app.command()
def revoke_tester_command(email: str = typer.Argument(..., help="Tester's email")) -> None:
    """Beta (#108), on the server: close a tester's access; their feedback stays."""
    from app.methodo.beta_access import revoke_tester
    _create_missing_tables()
    with Session(engine) as session:
        revoke_tester(session, email)
    typer.echo(f"revoked {email}")


@safe_clt
@typer_app.command()
def list_feedback_command() -> None:
    """Beta (#108), on the server: testers' feedback on verdicts, oldest first."""
    from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import retrieve_verdict_feedback  # noqa: E501
    _create_missing_tables()
    with Session(engine) as session:
        for f in retrieve_verdict_feedback(session):
            typer.echo(f"{f.created_at:%Y-%m-%d}\t{f.dossier_number}\t{f.kind.name}\t"
                       f"{f.tester}\t{f.text}")


@safe_clt
@typer_app.command()
def register_manual_upload_command(
    file: Path = typer.Argument(..., help="PDF placed in data/downloads/manual/"),
    url: str = typer.Argument(..., help="The document's chd.lu URL, as in the report"),
    reason: str = typer.Option(..., help="Why by hand, e.g. '404 on chd.lu'"),
    uploaded_by: str = typer.Option(..., help="Who supplied the file"),
) -> None:
    """
    Use a PDF supplied by hand for a document chd.lu failed to serve (#104). Recorded in
    `manual_upload` (who, why, URL, sha256) and shown publicly as provided manually.
    """
    from app.db_model.inserters.manual_upload_inserters import insert_manual_upload
    from app.db_model.tables.dossier_page import DossierDocument
    from app.db_model.tables.resource import Resource
    from app.methodo.monthly_scrape import MANUAL_DIR
    from app.methodo.monthly_scrape import check_pdf
    from app.methodo.monthly_scrape import manual_upload_record

    _create_missing_tables()
    with Session(engine) as session:
        known = {*session.exec(select(DossierDocument.url)).all(),
                 *session.exec(select(Resource.url)).all()}
        upload = insert_manual_upload(session, manual_upload_record(
            file, url, reason=reason, uploaded_by=uploaded_by, known_urls=known,
            manual_dir=MANUAL_DIR))
    suspicions = check_pdf(file)
    typer.echo(f"Registered {upload.file} (sha256 {upload.sha256[:12]}) for {url}; "
               f"check: {[s.value for s in suspicions] or 'ok'}")


@safe_clt
@typer_app.command()
def check_read_api_command() -> None:
    """
    Call every route of the public read API in-process and print one line per route: status,
    time and size. Exits 1 if a route that must answer does not (the demo hand-over check).
    """
    from time import perf_counter

    from fastapi.testclient import TestClient

    from app.app import app

    with TestClient(app) as client:  # runs the app's startup (the feedback table)
        topics = client.get("/api/topics").json()
        logement = next((t for t in topics if t["analysed"]), None)
        first_statement = logement["statements"][0]["id"] if logement else 0
        questions = client.get("/api/questions").json()
        question = (f"/api/questions/{questions[0]['id']}", 200) if questions else (
            "/api/questions/etat-des-lieux", 404)  # no public answer: the page must be a 404
        calls = [("GET", "/api/topics", 200), ("GET", "/api/topics/logement", 200),
                 ("GET", f"/api/statements/{first_statement}", 200), ("GET", "/api/laws", 200),
                 ("GET", "/api/laws/8535", 200), ("GET", "/api/questions", 200),
                 ("GET", *question),
                 ("GET", "/api/search?q=état des lieux", 200), ("GET", "/api/search?q=", 200),
                 ("GET", "/api/laws/0000", 404),
                 ("POST", "/api/feedback", 400), ("GET", "/openapi.json", 200)]
        failed = 0
        for method, path, expected in calls:
            start = perf_counter()
            response = (client.post(path, json={"target": "x", "kind": "?", "message": "x"})
                        if method == "POST" else client.get(path))
            ok = response.status_code == expected
            failed += not ok
            body = response.json()
            size = f"{len(body)} items" if isinstance(body, list) else f"{len(body)} fields"
            typer.echo(f"{'OK  ' if ok else 'FAIL'} {method:4} {path:36} {response.status_code} "
                       f"{perf_counter() - start:5.1f}s {size}")
    typer.echo(f"{len(calls) - failed}/{len(calls)} routes as expected")
    if failed:
        raise typer.Exit(1)


if __name__ == '__main__':
    typer_app()
