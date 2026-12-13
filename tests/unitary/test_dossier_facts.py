"""Official facts on verdict pages (#150): which vote bulletin documents which ballot."""
import unittest
from datetime import datetime
from datetime import timezone

from app.domain_model import BallotKind
from app.domain_model import VoteStage
from app.methodo.dossier_facts import BallotKey
from app.methodo.dossier_facts import match_bulletins

DOCS = "https://wdocs-pub.chd.lu/docs/Dossiers_parlementaires/8535/"


def _ballot(ballot_id: int, label: str, stage: VoteStage, kind: BallotKind = BallotKind.Dossier,
            day: int = 15) -> BallotKey:
    return BallotKey(ballot_id, label, datetime(2026, 7, day, 13, 24, tzinfo=timezone.utc),
                     stage, kind)


FIRST = _ballot(1, "PL 8535 - Logements abordables", VoteStage.PremierVote)
SEPARATE = _ballot(2, "PL 8535 - Logements abordables - Vote séparé (article 44)", VoteStage.Vote)


class MatchBulletinsTest(unittest.TestCase):
    def test_first_vote_and_separate_vote_on_the_same_day(self) -> None:
        matched = match_bulletins([FIRST, SEPARATE],
                                  [f"{DOCS}20260715_BulletinPremierVote.pdf",
                                   f"{DOCS}20260715_BulletinVoteSepare.pdf"])
        self.assertEqual({1: f"{DOCS}20260715_BulletinPremierVote.pdf",
                          2: f"{DOCS}20260715_BulletinVoteSepare.pdf"}, matched)

    def test_upload_date_may_differ_when_the_kind_is_unique(self) -> None:
        # the file name carries the upload date, not always the vote date
        self.assertEqual({1: f"{DOCS}20250515_BulletinPremierVote.pdf"},
                         match_bulletins([FIRST], [f"{DOCS}20250515_BulletinPremierVote.pdf"]))

    def test_other_day_is_not_matched_when_the_kind_repeats(self) -> None:
        later = _ballot(6, "PL 8535 - Logements abordables", VoteStage.PremierVote, day=20)
        self.assertEqual({1: f"{DOCS}20260715_BulletinPremierVote.pdf"},
                         match_bulletins([FIRST, later],
                                         [f"{DOCS}20260715_BulletinPremierVote.pdf",
                                          f"{DOCS}20260801_BulletinPremierVote.pdf"]))

    def test_two_ballots_one_kind_same_day_stay_unlinked(self) -> None:
        # two amendments, two numbered bulletins: which is which is not stated
        first = _ballot(3, "PL 8535 (Amendement n°1)", VoteStage.Vote, BallotKind.Amendement)
        second = _ballot(4, "PL 8535 (Amendement n°2)", VoteStage.Vote, BallotKind.Amendement)
        self.assertEqual({}, match_bulletins([first, second],
                                             [f"{DOCS}20260715_BulletinAmendement.pdf",
                                              f"{DOCS}20260715_BulletinAmendement_2.pdf"]))

    def test_single_vote(self) -> None:
        vote = _ballot(5, "PL 8535 - Logements abordables", VoteStage.Vote)
        self.assertEqual({5: f"{DOCS}20260715_BulletinVote.pdf"},
                         match_bulletins([vote], [f"{DOCS}20260715_BulletinVote.pdf"]))

    def test_older_bulletin_vote_documents_the_first_vote_not_a_motion(self) -> None:
        motion = _ballot(7, "MO 1 PL8535", VoteStage.Vote, BallotKind.Motion)
        self.assertEqual({1: f"{DOCS}20250515_BulletinVote.pdf"},
                         match_bulletins([FIRST, motion], [f"{DOCS}20250515_BulletinVote.pdf"]))

    def test_unknown_file_name_is_ignored(self) -> None:
        self.assertEqual({}, match_bulletins([FIRST], [f"{DOCS}Bulletin.pdf"]))


if __name__ == "__main__":
    unittest.main()
