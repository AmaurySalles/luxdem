"""Audit trail of a monthly run, through the tables (#106), on an in-memory SQLite database."""
import unittest
from datetime import datetime
from datetime import timedelta
from datetime import timezone

from sqlmodel import Session
from sqlmodel import SQLModel
from sqlmodel import create_engine

from app import db_model  # noqa: F401 — registers every table on SQLModel.metadata
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.manual_upload import ManualUpload
from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict
from app.db_model.tables.verdict_per_law.verdict_review import VerdictReview
from app.domain_model import ReviewDecision
from app.domain_model.batch_run import RunOutputKind
from app.domain_model.batch_run import RunTrigger
from app.domain_model.batch_run import ScrapeDetails
from app.methodo.monthly_scrape import DocumentCheck
from app.methodo.run_audit import latest_run
from app.methodo.run_audit import load_run
from app.methodo.run_audit import open_run
from app.methodo.run_audit import recheck_details
from app.methodo.run_audit import record_outputs
from app.methodo.run_audit import record_stage
from app.methodo.run_audit import render_run_report

T0 = datetime(2027, 1, 5, 9, 0, tzinfo=timezone.utc)
PDF = "https://wdocs-pub.chd.lu/8577/20260101_Avis.pdf"


class RunAuditTrailTest(unittest.TestCase):

    def setUp(self) -> None:
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        self.session = Session(engine)
        self.run = open_run(self.session, RunTrigger.MONTHLY, T0)

    def test_recheck_keeps_scrape_facts_and_replaces_document_results(self) -> None:
        record_stage(self.session, self.run, T0, ScrapeDetails(
            ["8801"], 12, {}, failed_downloads={PDF: "404"}, suspicious={}))
        self.session.add(ManualUpload(source_url=PDF, file="manual/a.pdf", sha256="ab",
                                      reason="404", uploaded_by="Darius",
                                      uploaded_at=T0 + timedelta(hours=1)))
        self.session.commit()
        record_stage(self.session, self.run, T0 + timedelta(hours=2),
                     recheck_details(self.session, self.run, DocumentCheck(manual=[PDF])))

        report = render_run_report(load_run(self.session, latest_run(self.session)))
        self.assertIn("New dossiers: 1 (8801)", report)
        self.assertIn("Failed downloads: 0", report)
        self.assertIn(f"- {PDF}: `manual/a.pdf` (Darius, 404, sha256 ab)", report)

    def test_report_shows_reviews_of_the_verdicts_the_run_wrote(self) -> None:
        dossier = Dossier(number="8577", title="t", type="Projet de loi")
        self.session.add(dossier)
        self.session.commit()
        verdict = DossierVerdict(dossier_id=dossier.id, result_json="{}", model_used="m",
                                 generated_at=T0)
        self.session.add(verdict)
        self.session.commit()
        self.session.add(VerdictReview(dossier_verdict_id=verdict.id,
                                       decision=ReviewDecision.Rejected, reviewer="Darius",
                                       reviewed_at=T0 + timedelta(days=1),
                                       verdict_generated_at=T0, note="misses 8577/05"))
        self.session.commit()
        record_outputs(self.session, self.run, RunOutputKind.DOSSIER_VERDICT, [verdict.id])

        report = render_run_report(load_run(self.session, self.run))
        self.assertIn("- #8577: rejected by Darius on 2027-01-06 (misses 8577/05)", report)


if __name__ == "__main__":
    unittest.main()
