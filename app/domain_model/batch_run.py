"""
One monthly run (#106): its three stages (scrape, run, publish), the manual uploads and the
reviews between them. Pure records: `db_model.tables.batch_run` stores them, `run_audit`
renders them.
"""
from dataclasses import dataclass
from dataclasses import field
from datetime import datetime
from decimal import Decimal
from enum import Enum

from app.domain_model.beta import ReviewDecision


class RunTrigger(str, Enum):
    MONTHLY = "monthly"
    MANUAL = "manual"  # a big event between two monthly runs


class StageKind(str, Enum):
    SCRAPE = "scrape"
    RUN = "run"
    PUBLISH = "publish"


class RunOutputKind(str, Enum):
    """A row kind a run writes, linked to the run in `run_output`."""
    DOSSIER_SUMMARY = "dossier_summary"
    ONH_SUMMARY = "onh_summary"
    DOSSIER_VERDICT = "dossier_verdict"
    STATEMENT_VERDICT = "statement_verdict"


@dataclass(frozen=True)
class ScrapeDetails:
    """Stage 1, from `monthly-scrape-command` (and each re-check after manual uploads)."""
    new_dossiers: list[str]
    new_documents: int
    failed_pages: dict[str, str]
    failed_downloads: dict[str, str]
    suspicious: dict[str, list[str]]

    kind = StageKind.SCRAPE

    def lines(self) -> list[str]:
        return [f"New dossiers: {len(self.new_dossiers)} ({', '.join(self.new_dossiers)})",
                f"New documents on dossier pages: {self.new_documents}",
                f"Dossier pages failed: {len(self.failed_pages)}",
                *[f"- {number}: {error}" for number, error in self.failed_pages.items()],
                f"Failed downloads: {len(self.failed_downloads)}",
                *[f"- {url}: {error}" for url, error in self.failed_downloads.items()],
                f"Suspicious: {len(self.suspicious)}",
                *[f"- {url}: {', '.join(why)}" for url, why in self.suspicious.items()]]


@dataclass(frozen=True)
class RunDetails:
    """Stage 2, from `monthly-run`: what makes its outputs reproducible, and what it cost."""
    parse_env: str
    embed_model: str
    embed_digest: str
    chat_model: str
    chat_digest: str
    prompt_versions: dict[str, str]
    docs_summarized: int
    dossiers_analysed: list[str]
    errors: list[str]
    pod_seconds: int
    pod_cost: Decimal  # USD

    kind = StageKind.RUN

    def __post_init__(self) -> None:
        # stored as JSON: the cost comes back as a string
        object.__setattr__(self, "pod_cost", Decimal(self.pod_cost))

    def lines(self) -> list[str]:
        prompts = ", ".join(f"{name} v{v}" for name, v in self.prompt_versions.items())
        return [f"Parse env: {self.parse_env}",
                f"Embed model: {self.embed_model} @ {self.embed_digest}",
                f"Chat model: {self.chat_model} @ {self.chat_digest}",
                f"Prompts: {prompts}",
                f"Docs summarized: {self.docs_summarized}",
                f"Dossiers analysed: {len(self.dossiers_analysed)} "
                f"({', '.join(self.dossiers_analysed)})",
                f"Errors: {len(self.errors)}",
                *[f"- {error}" for error in self.errors],
                f"Pod time: {self.pod_seconds // 60} min, cost ${self.pod_cost}"]


@dataclass(frozen=True)
class PublishDetails:
    """Stage 3, from `publish`: what went to the server, and where the backup is."""
    published: list[str]
    backup_location: str

    kind = StageKind.PUBLISH

    def lines(self) -> list[str]:
        return [*[f"- {item}" for item in self.published], f"Backup: {self.backup_location}"]


StageDetails = ScrapeDetails | RunDetails | PublishDetails
DETAILS_OF_KIND: dict[StageKind, type[StageDetails]] = {
    StageKind.SCRAPE: ScrapeDetails, StageKind.RUN: RunDetails, StageKind.PUBLISH: PublishDetails}


@dataclass(frozen=True)
class StageRecord:
    started_at: datetime
    finished_at: datetime
    details: StageDetails


@dataclass(frozen=True)
class UploadRecord:
    url: str
    file: str
    sha256: str
    reason: str
    uploaded_by: str
    uploaded_at: datetime


@dataclass(frozen=True)
class ReviewRecord:
    """A verdict's review (`verdict_review`, #108), as the run report shows it."""
    label: str  # what was reviewed, for humans: '#8577'
    decision: ReviewDecision
    reviewer: str
    decided_at: datetime
    note: str | None
    edited: bool


@dataclass(frozen=True)
class RunRecord:
    id: int
    month: str  # 'YYYY-MM'
    trigger: RunTrigger
    started_at: datetime
    stages: list[StageRecord] = field(default_factory=list)
    uploads: list[UploadRecord] = field(default_factory=list)
    reviews: list[ReviewRecord] = field(default_factory=list)
