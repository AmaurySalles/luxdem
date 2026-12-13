"""
Audit trail of each monthly run (#106): record its stages, then render a Markdown report per
run (`data/runs/<yyyy-mm>.md`) and a short public changelog extract.
"""
import json
from dataclasses import asdict
from dataclasses import replace
from datetime import datetime
from datetime import timezone
from pathlib import Path

from sqlmodel import Session
from sqlmodel import select

from app.constants import DATA_DIR
from app.db_model.tables.batch_run import BatchRun
from app.db_model.tables.batch_run import BatchStage
from app.db_model.tables.batch_run import RunOutput
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_summary import DossierSummary
from app.db_model.tables.manual_upload import ManualUpload
from app.db_model.tables.onh_summary import OnhSummary
from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict
from app.db_model.tables.verdict_per_law.verdict_review import VerdictReview
from app.db_model.tables.verdict_per_promise.statement_verdict import StatementVerdict
from app.domain_model import ReviewDecision
from app.domain_model.batch_run import DETAILS_OF_KIND
from app.domain_model.batch_run import ReviewRecord
from app.domain_model.batch_run import RunOutputKind
from app.domain_model.batch_run import RunRecord
from app.domain_model.batch_run import RunTrigger
from app.domain_model.batch_run import ScrapeDetails
from app.domain_model.batch_run import StageDetails
from app.domain_model.batch_run import StageKind
from app.domain_model.batch_run import StageRecord
from app.domain_model.batch_run import UploadRecord
from app.methodo.monthly_scrape import DocumentCheck
from app.methodo.monthly_scrape import ScrapeReport

RUNS_DIR = DATA_DIR / "runs"
MANUAL_SOURCE_LABEL = "source provided manually"
_STAGE_TITLES = {StageKind.SCRAPE: "Scrape", StageKind.RUN: "Run", StageKind.PUBLISH: "Publish"}


class NoRunError(Exception):
    """A stage was recorded before any run was opened."""

    def __init__(self) -> None:
        super().__init__("no batch run yet: run monthly-scrape-command first")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def open_run(session: Session, trigger: RunTrigger, started_at: datetime | None = None,
             ) -> BatchRun:
    """
    Start a run: every later stage, upload and output belongs to it until the next one.

    Purpose: `monthly-scrape-command`, the first stage of each run.
    """
    started_at = started_at or _now()
    run = BatchRun(month=f"{started_at:%Y-%m}", trigger=trigger, started_at=started_at)
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def latest_run(session: Session) -> BatchRun:
    """The run in progress. Raises NoRunError before the first run."""
    run = session.exec(select(BatchRun).order_by(BatchRun.started_at.desc())).first()
    if run is None:
        raise NoRunError()
    return run


def record_stage(session: Session, run: BatchRun, started_at: datetime,
                 details: StageDetails) -> None:
    """
    Add one stage row to the run's trail.

    Purpose: called by the stage commands: scrape (#104), run and publish (#105).
    """
    session.add(BatchStage(run_id=run.id, kind=details.kind, started_at=started_at,
                           details_json=json.dumps(asdict(details), default=str)))
    session.commit()


def record_outputs(session: Session, run: BatchRun, kind: RunOutputKind,
                   row_ids: list[int]) -> None:
    """Link the summaries or verdicts a run wrote to it (`monthly-run`, #105)."""
    for row_id in row_ids:
        session.merge(RunOutput(run_id=run.id, kind=kind, row_id=row_id))
    session.commit()


def scrape_details(report: ScrapeReport) -> ScrapeDetails:
    """The scrape report as stored in the trail."""
    return ScrapeDetails(
        new_dossiers=report.new_dossiers, new_documents=len(report.new_documents),
        failed_pages=report.failed_pages, failed_downloads=report.check.failed,
        suspicious={url: [s.value for s in why] for url, why in report.check.suspicious.items()})


def recheck_details(session: Session, run: BatchRun, check: DocumentCheck) -> ScrapeDetails:
    """
    The run's scrape details with the documents checked again (after manual uploads).

    Purpose: `monthly-scrape-report-command`: the new row replaces the scrape's document
    results and keeps what only the scrape knows (new dossiers and documents, failed pages).
    """
    stages = _stages(session, run)
    scrapes = [s.details for s in stages if isinstance(s.details, ScrapeDetails)]
    base = scrapes[-1] if scrapes else ScrapeDetails([], 0, {}, {}, {})
    return replace(base, failed_downloads=check.failed,
                   suspicious={url: [s.value for s in why]
                               for url, why in check.suspicious.items()})


def _stages(session: Session, run: BatchRun) -> list[StageRecord]:
    rows = session.exec(select(BatchStage).where(BatchStage.run_id == run.id)
                        .order_by(BatchStage.finished_at)).all()
    return [StageRecord(started_at=row.started_at, finished_at=row.finished_at,
                        details=DETAILS_OF_KIND[row.kind](**json.loads(row.details_json)))
            for row in rows]


def load_run(session: Session, run: BatchRun) -> RunRecord:
    """
    Everything the trail holds about one run.

    NOTE: manual uploads belong to the run they were made in (by time); reviews are those of
    the verdicts the run wrote (`run_output`), made after it started.
    """
    next_start = session.exec(select(BatchRun.started_at)
                              .where(BatchRun.started_at > run.started_at)
                              .order_by(BatchRun.started_at)).first()
    uploads_query = select(ManualUpload).where(ManualUpload.uploaded_at >= run.started_at)
    if next_start is not None:
        uploads_query = uploads_query.where(ManualUpload.uploaded_at < next_start)
    uploads = [UploadRecord(url=u.source_url, file=u.file, sha256=u.sha256, reason=u.reason,
                            uploaded_by=u.uploaded_by, uploaded_at=u.uploaded_at)
               for u in session.exec(uploads_query.order_by(ManualUpload.uploaded_at)).all()]
    reviews_query = (select(Dossier.number, VerdictReview)
                     .join(DossierVerdict, DossierVerdict.dossier_id == Dossier.id)
                     .join(VerdictReview, VerdictReview.dossier_verdict_id == DossierVerdict.id)
                     .join(RunOutput, RunOutput.row_id == DossierVerdict.id)
                     .where(RunOutput.run_id == run.id,
                            RunOutput.kind == RunOutputKind.DOSSIER_VERDICT,
                            VerdictReview.reviewed_at >= run.started_at)
                     .order_by(Dossier.number))
    reviews = [ReviewRecord(label=f"#{number}", decision=r.decision, reviewer=r.reviewer,
                            decided_at=r.reviewed_at, note=r.note or None,
                            edited=r.edited_result_json is not None)
               for number, r in session.exec(reviews_query).all()]
    return RunRecord(id=run.id, month=run.month, trigger=run.trigger,
                     started_at=run.started_at, stages=_stages(session, run),
                     uploads=uploads, reviews=reviews)


def _review_line(review: ReviewRecord) -> str:
    comment = (f" (edited: {review.note})" if review.edited and review.note
               else " (edited)" if review.edited
               else f" ({review.note})" if review.note else "")
    return (f"- {review.label}: {review.decision.name.lower()} by {review.reviewer} "
            f"on {review.decided_at:%Y-%m-%d}{comment}")


def render_run_report(run: RunRecord) -> str:
    """
    The run's Markdown report, one section per stage.

    Purpose: `run-report-command` writes it to `data/runs/`, for Darius and Amaury.

    NOTE: a stage recorded several times (scrape re-checks) shows its latest record.
    """
    latest = {stage.details.kind: stage for stage in run.stages}
    lines = [f"# Run {run.month} ({run.trigger.value}, #{run.id})", "",
             f"Started {run.started_at:%Y-%m-%d %H:%M}.", ""]
    for kind, title in _STAGE_TITLES.items():
        lines += [f"## {title}", ""]
        stage = latest.get(kind)
        lines += ([f"Finished {stage.finished_at:%Y-%m-%d %H:%M}.", "", *stage.details.lines()]
                  if stage else ["Not run yet."])
        lines.append("")
        if kind is StageKind.SCRAPE:
            lines += ["## Manual uploads", ""]
            lines += [f"- {u.url}: `{u.file}` ({u.uploaded_by}, {u.reason}, sha256 {u.sha256})"
                      for u in run.uploads] or ["None."]
            lines.append("")
        if kind is StageKind.RUN:
            lines += ["## Review", ""]
            lines += [_review_line(r) for r in run.reviews] or ["None yet."]
            lines.append("")
    return "\n".join(lines)


def render_public_changelog(run: RunRecord) -> str:
    """
    The public extract: what changed, and which sources were provided manually (never who
    or why).

    Purpose: the beta's changelog page (should-have of #106).
    """
    scrapes = [s.details for s in run.stages if isinstance(s.details, ScrapeDetails)]
    approved = sum(r.decision is ReviewDecision.Approved for r in run.reviews)
    lines = [f"## {run.month}", ""]
    if scrapes:
        lines += [f"- New dossiers: {len(scrapes[-1].new_dossiers)}",
                  f"- New documents: {scrapes[-1].new_documents}"]
    lines.append(f"- Verdicts approved: {approved}")
    lines += [f"- {u.url}: {MANUAL_SOURCE_LABEL}" for u in run.uploads]
    return "\n".join(lines) + "\n"


def write_run_report(run: RunRecord, runs_dir: Path = RUNS_DIR) -> Path:
    """
    Write the report (`<yyyy-mm>.md`, or `<yyyy-mm>-manual-<id>.md`) and its public extract
    next to it (`…-public.md`). Returns the report's path.
    """
    stem = run.month if run.trigger is RunTrigger.MONTHLY else f"{run.month}-manual-{run.id}"
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / f"{stem}-public.md").write_text(render_public_changelog(run))
    path = runs_dir / f"{stem}.md"
    path.write_text(render_run_report(run))
    return path


def record_outputs_since(session: Session, run: BatchRun, since: datetime) -> dict[str, int]:
    """
    Link every summary and verdict written since `since` to the run; counts per kind.

    Purpose: `record-monthly-run-command`, after the run's chat steps (#105).

    NOTE: by time, since the pipelines replace these rows in place and return no ids.
    """
    tables = {RunOutputKind.DOSSIER_SUMMARY: DossierSummary,
              RunOutputKind.ONH_SUMMARY: OnhSummary,
              RunOutputKind.DOSSIER_VERDICT: DossierVerdict,
              RunOutputKind.STATEMENT_VERDICT: StatementVerdict}
    counts = {}
    for kind, table in tables.items():
        ids = list(session.exec(select(table.id).where(table.generated_at >= since)).all())
        record_outputs(session, run, kind, ids)
        counts[kind.value] = len(ids)
    return counts
