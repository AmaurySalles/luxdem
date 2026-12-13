"""
Stage 1 of the monthly flow (#104): scrape chd.lu, then check every document the monthly run
will parse, so Darius can upload by hand what failed before the run (Stop 1).
"""
import hashlib
import time
from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from enum import Enum
from pathlib import Path
from urllib.parse import urljoin

import pypdfium2
import requests
from bs4 import BeautifulSoup
from ecodev_core import logger_get
from sqlmodel import Session
from sqlmodel import select

from app.db_model.retrievers.manual_upload_retriever import retrieve_manual_uploads
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_page import DossierDocument
from app.db_model.tables.manual_upload import ManualUpload
from app.db_model.tables.onh_publication import OnhPublication
from app.methodo.chd_accountability import scrape_dossier_pages
from app.methodo.chd_document_pipeline import documents_to_embed
from app.methodo.chd_document_pipeline import parse_job
from app.methodo.chd_document_pipeline import with_doc_refs
from app.methodo.onh_paths import DOWNLOADS_DIR
from app.methodo.parse_cache import PARSE_CACHE_DIR
from app.methodo.parse_cache import ParseJob
from app.methodo.parse_cache import cache_path
from app.methodo.scraper import scrape_chd_lu_for_dossiers
from app.methodo.stale_chunk_migration import collect_targets

log = logger_get(__name__)

ONH_BASE = "https://logement.public.lu"
ONH_LISTING_URL = f"{ONH_BASE}/fr/observatoire-habitat/publications.html"
MANUAL_DIR = DOWNLOADS_DIR / "manual"
CHD_DOWNLOADS_DIR = DOWNLOADS_DIR / "chd"
USER_AGENT = "luxdem-monthly-scrape (+https://github.com/AmaurySalles/luxdem)"
_TIMEOUT_S = (10, 60)
# chd.lu is a public service: one request per second.
_DELAY_S = 1.0
# Fewer characters than this over the whole file: no text layer (a scan without OCR).
_MIN_TEXT_CHARS = 50


class Suspicion(str, Enum):
    NOT_PDF = "not a PDF"
    NO_PAGES = "0 pages or unreadable"
    NO_TEXT = "no text layer (scanned?)"


class ManualUploadError(Exception):
    """A manual upload that cannot be registered."""


class FileOutsideManualDirError(ManualUploadError):
    def __init__(self, file: Path, manual_dir: Path) -> None:
        self.file = file
        self.manual_dir = manual_dir
        super().__init__(f"{file} is not in {manual_dir}: move it there first")


class UnknownDocumentError(ManualUploadError):
    def __init__(self, url: str) -> None:
        self.url = url
        super().__init__(f"{url} is no document of a scraped dossier page (dossier_document)")


@dataclass(frozen=True)
class PendingDocument:
    """A document the next monthly run will parse: not in the parse cache yet."""
    url: str  # the chd.lu URL: key of the parse cache, the chunks and any manual upload
    label: str


@dataclass
class DocumentCheck:
    """
    Outcome per pending document; `is_clean` once nothing failed or looks suspicious.

    Purpose: the 'documents' half of the scrape report, re-run after each manual upload.
    """
    checked: list[str] = field(default_factory=list)
    manual: list[str] = field(default_factory=list)  # checked on their manual upload
    failed: dict[str, str] = field(default_factory=dict)  # download error per URL
    suspicious: dict[str, list[Suspicion]] = field(default_factory=dict)

    @property
    def is_clean(self) -> bool:
        return not self.failed and not self.suspicious


def check_pdf(path: Path) -> list[Suspicion]:
    """
    What makes a downloaded document unfit to parse; empty when it looks fine.

    Purpose: the scrape report's 'suspicious' list, checked again on a manual upload.

    NOTE: Docling parses a scan to no chunks at all (no OCR in the pipeline), so a file
    without a text layer is caught here, before the paid run.
    """
    with path.open("rb") as file:
        if file.read(5) != b"%PDF-":
            return [Suspicion.NOT_PDF]
    try:
        pdf = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError as error:  # PDFium refuses a PDF with 0 pages
        log.info(f"{path.name}: {error}")
        return [Suspicion.NO_PAGES]
    with pdf:
        if len(pdf) == 0:
            return [Suspicion.NO_PAGES]
        chars = sum(len(page.get_textpage().get_text_range().strip()) for page in pdf)
    return [Suspicion.NO_TEXT] if chars < _MIN_TEXT_CHARS else []


def check_documents(documents: Iterable[PendingDocument],
                    manual_files: Mapping[str, Path],
                    fetch: Callable[[str], Path],
                    ) -> DocumentCheck:
    """
    Download each pending document (or take its manual upload) and check the file.

    Purpose: `monthly-scrape-command` and `monthly-scrape-report-command`: what Darius
    must upload by hand before the monthly run (Stop 1).

    Args:
        documents: documents the run will parse.
        manual_files: local file per URL, for documents uploaded by hand.
        fetch: downloads a URL to a local file (cached); raises `requests.RequestException`.

    Returns:
        Failed downloads and suspicious files; a manual upload replaces its download.
    """
    check = DocumentCheck()
    for document in documents:
        if (path := manual_files.get(document.url)) is not None:
            check.manual.append(document.url)
        else:
            try:
                path = fetch(document.url)
            except requests.RequestException as error:
                log.warning(f"{document.label}: {error}")
                check.failed[document.url] = str(error)
                continue
        check.checked.append(document.url)
        if suspicions := check_pdf(path):
            check.suspicious[document.url] = suspicions
    return check


def new_onh_files(listing_html: str, known_file_names: set[str]) -> list[str]:
    """
    PDF links of the ONH publications page whose file name no stored publication has.

    Purpose: the scrape report's 'new ONH reports'. They are downloaded by hand into
    `data/downloads/onh/` and registered with `ingest-onh-from-dir-command`.

    NOTE: matched by file name, since stored ONH URLs are local paths (`onh/Note-30.pdf`,
    #49); `scrape-onh-command` would store remote duplicates of them.
    """
    soup = BeautifulSoup(listing_html, "html.parser")
    urls = (urljoin(ONH_BASE, a["href"]) for a in soup.find_all("a", href=True)
            if a["href"].lower().endswith(".pdf"))
    return [url for url in dict.fromkeys(urls)
            if url.rsplit("/", 1)[-1] not in known_file_names]


def manual_upload_record(file: Path,
                         source_url: str,
                         reason: str,
                         uploaded_by: str,
                         known_urls: set[str],
                         manual_dir: Path,
                         ) -> ManualUpload:
    """
    The audit row of a PDF supplied by hand for a known document.

    Purpose: `register-manual-upload-command`; the row then replaces the download in the
    scrape report and in `embed-chd-documents-command`.

    Args:
        file: the PDF, inside `manual_dir`.
        source_url: the document's chd.lu URL, as scraped from its dossier page.
        reason: why it was uploaded by hand (e.g. '404 on chd.lu').
        uploaded_by: who supplied it.
        known_urls: every document URL of the scraped dossier pages.
        manual_dir: `data/downloads/manual`; the stored path is relative to its parent.

    Raises:
        FileOutsideManualDirError: the file is not in `manual_dir`.
        UnknownDocumentError: `source_url` is no scraped document (a typo, most likely).
    """
    if not file.resolve().is_relative_to(manual_dir.resolve()):
        raise FileOutsideManualDirError(file, manual_dir)
    if source_url not in known_urls:
        raise UnknownDocumentError(source_url)
    return ManualUpload(source_url=source_url,
                        file=file.resolve().relative_to(manual_dir.resolve().parent).as_posix(),
                        sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                        reason=reason, uploaded_by=uploaded_by)


@dataclass
class ScrapeReport:
    """What `monthly-scrape-command` found and what still needs a hand before the run."""
    new_dossiers: list[str]
    new_documents: list[str]  # URLs on dossier pages that were not there before
    failed_pages: dict[str, str]  # error per dossier number
    new_onh: list[str]  # ONH PDF URLs to download by hand
    onh_error: str | None
    check: DocumentCheck


@dataclass(frozen=True)
class PendingJob:
    """A parse job the next run needs, with the dossier it belongs to."""
    dossier_number: str
    job: ParseJob


def pending_jobs(session: Session, cache_dir: Path = PARSE_CACHE_DIR) -> list[PendingJob]:
    """
    Every document the next run will parse: in scope for embedding, without a parse cache
    entry (under any fingerprint), as the embedding pipelines will parse it.

    Purpose: the scrape report checks these documents; the monthly run's manifest (#105)
    sends them to the rented pod. Covers the dépôts of `insert-dossier-embedings-command`
    (`resource`) and the documents of `embed-chd-documents-command` (`dossier_document`).
    """
    pending: dict[str, PendingJob] = {}
    for job in collect_targets(session, include_onh=False):
        pending[job.source_url] = PendingJob(job.metadata["number"], job)
    for dossier in session.exec(select(Dossier).order_by(Dossier.number)).all():
        documents = documents_to_embed(session, dossier)
        for document, doc_ref in with_doc_refs(dossier.number, documents):
            job = parse_job(dossier, document, doc_ref, source=document.url)
            pending[document.url] = PendingJob(dossier.number, job)
    return [p for url, p in pending.items() if not cache_path(cache_dir, url).exists()]


def pending_documents(session: Session) -> list[PendingDocument]:
    """The pending jobs as the scrape report lists them."""
    return [PendingDocument(p.job.source_url, f"#{p.dossier_number} {p.job.label[:80]}")
            for p in pending_jobs(session)]


def download_path(url: str, downloads_dir: Path = CHD_DOWNLOADS_DIR) -> Path:
    """Where `fetch_politely` keeps a document: URL hash prefix, since file names repeat."""
    return downloads_dir / f"{hashlib.md5(url.encode()).hexdigest()[:8]}_{url.rsplit('/', 1)[-1]}"


def fetch_politely(url: str, downloads_dir: Path = CHD_DOWNLOADS_DIR) -> Path:
    """
    Download a document once into `downloads_dir`, one request per second.

    Purpose: `fetch` of `check_documents`; the files stay for the monthly run's manifest.

    NOTE: not `parsing.download.download_pdf`: changing any file in `parsing/` invalidates
    the whole parse cache, and that one saves under the working directory, not `data/`.
    """
    dest = download_path(url, downloads_dir)
    if dest.exists():
        return dest
    time.sleep(_DELAY_S)
    response = requests.get(url, timeout=_TIMEOUT_S, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    downloads_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")  # an interrupted download never looks complete
    tmp.write_bytes(response.content)
    tmp.rename(dest)
    return dest


def check_pending_documents(session: Session) -> DocumentCheck:
    """
    Download and check every pending document, manual uploads in place of their URL.

    Purpose: `monthly-scrape-report-command`, re-run after each manual upload until clean.
    """
    manual = {url: DOWNLOADS_DIR / upload.file
              for url, upload in retrieve_manual_uploads(session).items()}
    return check_documents(pending_documents(session), manual, fetch_politely)


def _new_onh(session: Session) -> tuple[list[str], str | None]:
    """New ONH PDFs, or the error that kept the listing from loading."""
    known = {Path(url).name for url in session.exec(select(OnhPublication.url)).all()}
    try:
        response = requests.get(ONH_LISTING_URL, timeout=_TIMEOUT_S,
                                headers={"User-Agent": USER_AGENT})
        response.raise_for_status()
    except requests.RequestException as error:
        log.warning(f"ONH listing: {error}")
        return [], str(error)
    return new_onh_files(response.text, known), None


def monthly_scrape(session: Session) -> ScrapeReport:
    """
    Stage 1 of the monthly flow: find new dossiers, re-read every dossier page (their
    document lists change for months after the dépôt, #89), list new ONH reports, then
    download and check every document the run will parse.

    Purpose: `monthly-scrape-command`, before Stop 1.

    NOTE: ~1 s per dossier page (chd.lu politeness), so ~15 min for 750 dossiers.
    """
    numbers_before = set(session.exec(select(Dossier.number)).all())
    urls_before = set(session.exec(select(DossierDocument.url)).all())
    scrape_chd_lu_for_dossiers(session)
    dossiers = list(session.exec(select(Dossier).order_by(Dossier.number)).all())
    failed_pages = scrape_dossier_pages(session, dossiers)
    urls_after = session.exec(select(DossierDocument.url).order_by(DossierDocument.url)).all()
    new_onh, onh_error = _new_onh(session)
    return ScrapeReport(
        new_dossiers=sorted({d.number for d in dossiers} - numbers_before),
        new_documents=[url for url in urls_after if url not in urls_before],
        failed_pages=failed_pages,
        new_onh=new_onh,
        onh_error=onh_error,
        check=check_pending_documents(session),
    )


def format_check(check: DocumentCheck) -> str:
    """The 'documents' part of the report, for Darius at Stop 1."""
    lines = [f"Documents to parse: {len(check.checked) + len(check.failed)} "
             f"({len(check.manual)} uploaded by hand)",
             f"Failed downloads: {len(check.failed)}"]
    lines += [f"  {url}: {error}" for url, error in check.failed.items()]
    lines.append(f"Suspicious: {len(check.suspicious)}")
    lines += [f"  {url}: {', '.join(s.value for s in suspicions)}"
              for url, suspicions in check.suspicious.items()]
    lines.append("CLEAN: ready for monthly-run" if check.is_clean else
                 f"NOT CLEAN: put a PDF into {MANUAL_DIR}, run register-manual-upload-command, "
                 "then monthly-scrape-report-command")
    return "\n".join(lines)


def format_report(report: ScrapeReport) -> str:
    """The full scrape report printed by `monthly-scrape-command`."""
    lines = [f"New dossiers: {len(report.new_dossiers)} {report.new_dossiers}",
             f"New documents on dossier pages: {len(report.new_documents)}",
             f"Dossier pages failed: {len(report.failed_pages)} {report.failed_pages}",
             f"New ONH reports (download into data/downloads/onh, then "
             f"ingest-onh-from-dir-command): {len(report.new_onh)}"]
    lines += [f"  {url}" for url in report.new_onh]
    if report.onh_error:
        lines.append(f"ONH listing failed: {report.onh_error}")
    return "\n".join(lines) + "\n" + format_check(report.check)
