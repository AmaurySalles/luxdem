"""Audit trail and report of each monthly run (#106)."""
import unittest
from datetime import datetime
from decimal import Decimal

from app.domain_model.batch_run import PublishDetails
from app.domain_model.batch_run import ReviewDecision
from app.domain_model.batch_run import ReviewRecord
from app.domain_model.batch_run import ReviewSubject
from app.domain_model.batch_run import RunDetails
from app.domain_model.batch_run import RunRecord
from app.domain_model.batch_run import RunTrigger
from app.domain_model.batch_run import ScrapeDetails
from app.domain_model.batch_run import StageRecord
from app.domain_model.batch_run import UploadRecord
from app.methodo.run_audit import render_public_changelog
from app.methodo.run_audit import render_run_report

AT = datetime(2027, 1, 5, 9, 0)
UPLOAD = UploadRecord(url="https://wdocs-pub.chd.lu/8577/20260101_Avis.pdf",
                      file="manual/8577-02.pdf", sha256="ba7816bf8f01cfea",
                      reason="404 on chd.lu", uploaded_by="Darius", uploaded_at=AT)
SCRAPE = StageRecord(started_at=AT, finished_at=AT, details=ScrapeDetails(
    new_dossiers=["8801"], new_documents=12, failed_pages={},
    failed_downloads={"https://wdocs-pub.chd.lu/x.pdf": "404"}, suspicious={}))
RUN = StageRecord(started_at=AT, finished_at=AT, details=RunDetails(
    parse_env="2.14.1+cu128 on cuda:RTX 4090", embed_model="snowflake-arctic-embed2",
    embed_digest="30685f", chat_model="mistral-small3.2:24b", chat_digest="5a408a",
    prompt_versions={"law": "6"}, docs_summarized=14, dossiers_analysed=["8577"], errors=[],
    pod_seconds=3600, pod_cost=Decimal("0.69")))
PUBLISH = StageRecord(started_at=AT, finished_at=AT, details=PublishDetails(
    published=["2 verdicts", "310 chunks"], backup_location="hetzner:/backups/2027-01"))
REVIEW = ReviewRecord(subject=ReviewSubject.DOSSIER_VERDICT, subject_id=7, label="#8577",
                      decision=ReviewDecision.APPROVED, reviewer="Amaury", decided_at=AT,
                      note="wording of key change 2", edited=True)


def _run(*stages: StageRecord) -> RunRecord:
    return RunRecord(id=3, month="2027-01", trigger=RunTrigger.MONTHLY, started_at=AT,
                     stages=list(stages), uploads=[UPLOAD], reviews=[REVIEW])


class RunReportTest(unittest.TestCase):

    def test_report_covers_every_stage(self) -> None:
        report = render_run_report(_run(SCRAPE, RUN, PUBLISH))
        for expected in ["# Run 2027-01 (monthly, #3)",
                         "New dossiers: 1 (8801)",
                         "https://wdocs-pub.chd.lu/x.pdf: 404",
                         "Darius, 404 on chd.lu, sha256 ba7816bf8f01cfea",
                         "Chat model: mistral-small3.2:24b @ 5a408a",
                         "Pod time: 60 min, cost $0.69",
                         "#8577: approved by Amaury",
                         "edited: wording of key change 2",
                         "Backup: hetzner:/backups/2027-01"]:
            self.assertIn(expected, report)

    def test_stage_not_yet_run_is_marked_pending(self) -> None:
        self.assertIn("## Publish\n\nNot run yet.", render_run_report(_run(SCRAPE)))


class PublicChangelogTest(unittest.TestCase):

    def test_manual_uploads_are_labelled_without_who_or_why(self) -> None:
        changelog = render_public_changelog(_run(SCRAPE, RUN, PUBLISH))
        self.assertIn("source provided manually", changelog)
        self.assertIn(UPLOAD.url, changelog)
        self.assertNotIn("Darius", changelog)


if __name__ == "__main__":
    unittest.main()
