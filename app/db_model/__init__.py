"""
Module listing all public method from the db_model modules

Note: Add new tables to the database upon app initialisation by adding them here.
"""
from ecodev_core import AppActivity
from ecodev_core import AppRight
from ecodev_core import AppUser

from app.db_model.tables.actor import Actor
from app.db_model.tables.actor import ActorAlias
from app.db_model.tables.actor import Affiliation
from app.db_model.tables.actor import DocumentIssuer
from app.db_model.tables.actor import DossierRole
from app.db_model.tables.batch_run import BatchRun
from app.db_model.tables.batch_run import BatchStage
from app.db_model.tables.batch_run import RunOutput
from app.db_model.tables.chd_opendata import Ballot
from app.db_model.tables.chd_opendata import BallotDossier
from app.db_model.tables.chd_opendata import CommissionMembership
from app.db_model.tables.chd_opendata import Deputy
from app.db_model.tables.chd_opendata import OpenDataImport
from app.db_model.tables.chd_opendata import SeatVote
from app.db_model.tables.dossier import Dossier
from app.db_model.tables.dossier_law import DossierLaw
from app.db_model.tables.dossier_page import DossierActivity
from app.db_model.tables.dossier_page import DossierAuthor
from app.db_model.tables.dossier_page import DossierCommission
from app.db_model.tables.dossier_page import DossierDocument
from app.db_model.tables.dossier_page import DossierRapporteur
from app.db_model.tables.dossier_page import VoteBulletin
from app.db_model.tables.dossier_summary import DossierSummary
from app.db_model.tables.site_feedback import SiteFeedback
from app.db_model.tables.verdict_per_law.dossier_verdict import DossierVerdict
from app.db_model.tables.verdict_per_law.verdict_review import VerdictFeedback
from app.db_model.tables.verdict_per_law.verdict_review import VerdictReview
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionStatement
from app.db_model.tables.verdict_per_promise.coalition_statement import CoalitionTopic
from app.db_model.tables.verdict_per_promise.statement_verdict import StatementVerdict
from app.db_model.tables.verdict_per_promise.statement_verdict import StatementVerdictDossier
from app.db_model.tables.government import GovernmentMandate
from app.db_model.tables.government import PartyStatement
from app.db_model.tables.manual_upload import ManualUpload
from app.db_model.tables.onh_publication import OnhPublication
from app.db_model.tables.onh_summary import OnhSummary
from app.db_model.tables.question_answer import QuestionAnswer
from app.db_model.tables.resource import Resource
from app.db_model.tables.topic_analysis_run import TopicAnalysisRun


__all__ = [
    'AppUser',
    'AppRight',
    'AppActivity',
    'Actor',
    'ActorAlias',
    'Affiliation',
    'DocumentIssuer',
    'DossierRole',
    'Ballot',
    'BatchRun',
    'BatchStage',
    'RunOutput',
    'BallotDossier',
    'CoalitionStatement',
    'CoalitionTopic',
    'CommissionMembership',
    'Deputy',
    'Dossier',
    'DossierActivity',
    'DossierAuthor',
    'DossierCommission',
    'DossierDocument',
    'DossierLaw',
    'DossierRapporteur',
    'DossierSummary',
    'DossierVerdict',
    'GovernmentMandate',
    'ManualUpload',
    'OnhPublication',
    'OnhSummary',
    'OpenDataImport',
    'PartyStatement',
    'QuestionAnswer',
    'Resource',
    'SeatVote',
    'StatementVerdict',
    'StatementVerdictDossier',
    'TopicAnalysisRun',
    'VerdictFeedback',
    'SiteFeedback',
    'VerdictReview',
    'VoteBulletin',
]
