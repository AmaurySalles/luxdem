"""Verdict review before publishing (#108): only approved, current verdicts reach the site."""
import unittest
from datetime import datetime
from datetime import timedelta
from datetime import timezone

from sqlmodel import create_engine
from sqlmodel import Session
from sqlmodel import SQLModel

from app.db_model import Dossier
from app.db_model import DossierVerdict
from app.db_model import VerdictReview
from app.domain_model import BetaTopic
from app.domain_model import ReviewDecision
from app.domain_model import ReviewLevel
from app.methodo.evidence import Passage
from app.methodo.verdict_per_law.analyzer import LawVerdict
from app.methodo.verdict_review import published_law_verdict
from app.methodo.verdict_review import published_law_verdicts
from app.methodo.verdict_review import ReviewError
from app.methodo.verdict_review import review_law_verdict
from app.methodo.verdict_review import VerdictNotFoundError

PASSAGES = [Passage(id="dossier/8535#4", text="Le bail est conclu par écrit."),
            Passage(id="coalition#120", text="Le Gouvernement réformera le bail.")]


def _verdict(conclusion: str = "Le projet réforme le bail [dossier/8535#4].") -> LawVerdict:
    return LawVerdict(dossier_number="8535",
                      coalition_commitments=["Réformer le bail [coalition#120]."],
                      analysis_text="Il impose l'écrit [dossier/8535#4].", gaps_identified=[],
                      conclusion=conclusion, passages=PASSAGES)


def _session() -> Session:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine, tables=[Dossier.__table__, DossierVerdict.__table__,
                                                 VerdictReview.__table__])
    session = Session(engine)
    dossier = Dossier(number="8535", title="Projet de loi sur le bail", type="Projet de loi")
    session.add(dossier)
    session.commit()
    session.add(DossierVerdict(dossier_id=dossier.id, result_json=_verdict().model_dump_json(),
                               model_used="mistral-small3.2:24b@5a408ab55df5/law-prompt-4"))
    session.commit()
    return session


class ReviewLawVerdictTest(unittest.TestCase):
    def setUp(self) -> None:
        self.session = _session()

    def tearDown(self) -> None:
        self.session.close()

    def test_unreviewed_verdict_is_not_published(self) -> None:
        self.assertEqual([], published_law_verdicts(self.session))
        self.assertIsNone(published_law_verdict(self.session, "8535"))

    def test_approved_verdict_is_published_under_its_topics(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius",
                           topics=[BetaTopic.RentersAndBuyers])
        [published] = published_law_verdicts(self.session)
        self.assertEqual("8535", published.dossier_number)
        self.assertEqual("Projet de loi sur le bail", published.dossier_title)
        self.assertEqual([BetaTopic.RentersAndBuyers], published.topics)
        self.assertEqual("darius", published.reviewer)
        self.assertEqual("mistral-small3.2:24b@5a408ab55df5/law-prompt-4", published.model_used)

    def test_rejected_verdict_is_not_published(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Rejected, "amaury")
        self.assertEqual([], published_law_verdicts(self.session))

    def test_later_decision_replaces_the_earlier_one(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius")
        review_law_verdict(self.session, "8535", ReviewDecision.Rejected, "amaury")
        self.assertEqual([], published_law_verdicts(self.session))

    def test_verdict_regenerated_after_review_is_dropped(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius")
        stored = self.session.get(DossierVerdict, 1)
        stored.generated_at = datetime.now(timezone.utc) + timedelta(minutes=1)
        self.session.add(stored)
        self.session.commit()
        self.assertEqual([], published_law_verdicts(self.session))

    def test_edited_verdict_is_published_instead_of_the_model_one(self) -> None:
        edited = _verdict("Le projet impose un bail écrit [dossier/8535#4].")
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius", edited=edited)
        self.assertEqual("Le projet impose un bail écrit [dossier/8535#4].",
                         published_law_verdict(self.session, "8535").verdict.conclusion)

    def test_edit_citing_a_passage_the_verdict_never_saw_is_refused(self) -> None:
        edited = _verdict("Le projet impose un bail écrit [dossier/8535#99].")
        with self.assertRaises(ReviewError) as caught:
            review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius",
                               edited=edited)
        self.assertEqual(["dossier/8535#99"], caught.exception.unknown_citations)

    def test_edit_adding_passages_is_refused(self) -> None:
        invented = Passage(id="x#1", text="inventé")
        edited = _verdict().model_copy(update={"passages": [*PASSAGES, invented]})
        with self.assertRaises(ReviewError):
            review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius",
                               edited=edited)

    def test_dossier_without_verdict_raises(self) -> None:
        with self.assertRaises(VerdictNotFoundError):
            review_law_verdict(self.session, "9999", ReviewDecision.Approved, "darius")

    def test_source_checked_verdict_is_published_at_that_level(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius")
        published = published_law_verdict(self.session, "8535")
        self.assertIs(ReviewLevel.SourceCheck, published.level)

    def test_expert_approval_raises_the_level_and_names_the_organisation(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius",
                           topics=[BetaTopic.RentersAndBuyers])
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "J. Expert",
                           level=ReviewLevel.Expert, organisation="Observatoire de l'Habitat")
        published = published_law_verdict(self.session, "8535")
        self.assertIs(ReviewLevel.Expert, published.level)
        self.assertEqual(("J. Expert", "Observatoire de l'Habitat"),
                         (published.reviewer, published.organisation))
        self.assertEqual([BetaTopic.RentersAndBuyers], published.topics)  # from the source check

    def test_expert_rejection_unpublishes_a_source_checked_verdict(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius")
        review_law_verdict(self.session, "8535", ReviewDecision.Rejected, "J. Expert",
                           level=ReviewLevel.Expert)
        self.assertEqual([], published_law_verdicts(self.session))

    def test_expert_edit_wins_over_the_source_check_edit(self) -> None:
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "darius",
                           edited=_verdict("Version de l'équipe [dossier/8535#4]."))
        review_law_verdict(self.session, "8535", ReviewDecision.Approved, "J. Expert",
                           edited=_verdict("Version de l'expert [dossier/8535#4]."),
                           level=ReviewLevel.Expert)
        self.assertEqual("Version de l'expert [dossier/8535#4].",
                         published_law_verdict(self.session, "8535").verdict.conclusion)


if __name__ == "__main__":
    unittest.main()
