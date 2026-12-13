"""
The monthly run's work list (#105): the parse manifest of every pending document, pointing at
the local copies the scrape downloaded (or the manual uploads), and the dossiers they touch.
Written on the laptop by `export-monthly-manifest-command`, read by `monthly_batch` on the host.
"""
import json
from collections.abc import Collection
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from enum import Enum
from pathlib import Path

from sqlmodel import Session

from app.constants import DATA_DIR
from app.db_model.retrievers.manual_upload_retriever import retrieve_manual_uploads
from app.methodo.monthly_scrape import download_path
from app.methodo.monthly_scrape import pending_jobs
from app.methodo.onh_paths import DOWNLOADS_DIR
from app.methodo.parse_manifest import ManifestFilesMissingError
from app.methodo.parse_manifest import ManifestRow
from app.methodo.parse_manifest import manifest_row
from app.methodo.parse_manifest import write_manifest

MANIFEST_FILE = "manifest.jsonl"
DOSSIERS_FILE = "dossiers.json"
FILES_FILE = "files.txt"


class MissingFiles(str, Enum):
    """What to do with pending documents that have no local copy."""
    REFUSE = "refuse"  # default: fix them at Stop 1 first
    SKIP = "skip"  # Darius accepts the gap this month (e.g. a 404 nobody can supply)


@dataclass(frozen=True)
class MonthlyManifest:
    rows: list[ManifestRow]
    dossier_numbers: list[str]  # dossiers with a document to parse: embedded and analysed
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (label, expected path)


def build_monthly_manifest(session: Session, data_dir: Path = DATA_DIR, *,
                           missing_files: MissingFiles = MissingFiles.REFUSE,
                           dossier_numbers: Collection[str] | None = None,
                           ) -> MonthlyManifest:
    """
    Manifest rows of every pending document, read from its local copy.

    Purpose: `export-monthly-manifest-command`, first step of `monthly-run`.

    NOTE: `dossier_numbers` limits the run to those dossiers (Darius, 2026-12-13: the first
    run parses the housing dossiers only, not the whole backlog). The list is given by hand:
    the code has no single housing selection of dossiers yet.

    Raises:
        ManifestFilesMissingError: a document has no local copy (with `MissingFiles.REFUSE`);
            run `monthly-scrape-report-command` until it is clean first.
    """
    manual = {url: DOWNLOADS_DIR / upload.file
              for url, upload in retrieve_manual_uploads(session).items()}
    pending = [p for p in pending_jobs(session)
               if dossier_numbers is None or p.dossier_number in dossier_numbers]
    local = {p.job.source_url: manual.get(p.job.source_url) or download_path(p.job.source_url)
             for p in pending}
    missing = [(p.job.label, str(local[p.job.source_url])) for p in pending
               if not local[p.job.source_url].is_file()]
    if missing and missing_files is MissingFiles.REFUSE:
        raise ManifestFilesMissingError(missing)
    pending = [p for p in pending if local[p.job.source_url].is_file()]
    rows = [manifest_row(replace(p.job, source=str(local[p.job.source_url])), data_dir)
            for p in pending]
    return MonthlyManifest(rows, sorted({p.dossier_number for p in pending}), missing)


def write_monthly_manifest(manifest: MonthlyManifest, out_dir: Path) -> None:
    """
    `manifest.jsonl` for the pod's parse worker, `files.txt` (data-relative paths, for
    `rsync --files-from`) and `dossiers.json` for the later steps.
    """
    write_manifest(manifest.rows, out_dir / MANIFEST_FILE)
    (out_dir / FILES_FILE).write_text("".join(f"{f}\n" for f in
                                              sorted({row.file for row in manifest.rows})))
    (out_dir / DOSSIERS_FILE).write_text(json.dumps(manifest.dossier_numbers))
