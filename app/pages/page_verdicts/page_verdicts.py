"""
Beta home (#108): the published housing verdicts, by topic, and the citizen-question answers
(behind config `beta.answers_enabled` until #137 and #138 land). French only.
"""
import dash_mantine_components as dmc
from dash import callback
from dash import Input
from dash import Output
from ecodev_core import engine
from ecodev_front import basic_layout
from ecodev_front import CHILDREN
from ecodev_front import Page
from ecodev_front import PATHNAME
from ecodev_front import URL
from sqlmodel import Session

from app.domain_model import BetaTopic
from app.methodo.evidence import split_citations
from app.methodo.verdict_review import published_law_verdicts
from app.methodo.verdict_review import PublishedLawVerdict
from app.pages.common import display_app_header
from app.pages.common import main_footer
from app.pages.common.c_accountability import assessment_badge
from app.pages.common.c_beta import beta_nav
from app.pages.common.c_beta import review_badge
from app.pages.common.c_beta import SEARCH_PATH
from app.pages.common.c_beta import verdict_url
from app.pages.common.c_beta import VERDICTS_PATH

PAGE_VERDICTS = Page(
    module=__name__,
    name='verdicts',
    icon='iconoir:check-circle',
    title='Verdicts',
    description='Les verdicts publiés sur le logement',
    layout=basic_layout,
)
assert PAGE_VERDICTS.url == VERDICTS_PATH


def _verdict_card(published: PublishedLawVerdict) -> dmc.Anchor:
    conclusion = ''.join(part for part in split_citations(published.verdict.conclusion)
                         if isinstance(part, str))
    return dmc.Anchor(dmc.Card([
        dmc.Group([dmc.Text(f'Projet de loi n° {published.dossier_number}', fw=600, fz=14),
                   assessment_badge(published.verdict.assessment)], justify='space-between'),
        dmc.Text(published.dossier_title, fz=13, lineClamp=2),
        dmc.Text(conclusion, fz=13, c='dimmed', lineClamp=3, mt=4),
        review_badge(published),
    ], withBorder=True, radius='md', p='md', h='100%'),
        href=verdict_url(published.dossier_number), underline='never')


def _topic_section(topic: BetaTopic, verdicts: list[PublishedLawVerdict]) -> dmc.Stack:
    filed = [v for v in verdicts if topic in v.topics]
    return dmc.Stack([
        dmc.Title(topic.value.capitalize(), order=4, mt='md'),
        dmc.SimpleGrid([_verdict_card(v) for v in filed], cols={'base': 1, 'sm': 2})
        if filed else dmc.Text('Aucun verdict publié pour ce thème.', fz=13, c='dimmed'),
    ], gap='xs')


def _answers_section() -> dmc.Card:
    """
    Precomputed answers to citizen questions: a placeholder.

    NOTE: replaced once answers are reviewed and published like verdicts (#137, #138).
    """
    return dmc.Card(dmc.Text('Bientôt : des réponses sourcées à des questions de citoyens '
                             '(par exemple sur l’état des lieux d’un bail).', fz=13, c='dimmed'),
                    withBorder=True, radius='md', p='md', mt='md')


def _layout(verdicts: list[PublishedLawVerdict]) -> dmc.Stack:
    unfiled = [v for v in verdicts if not v.topics]
    return dmc.Stack([
        dmc.Title('Le logement : ce que les lois font des promesses', order=2),
        dmc.Text("Chaque verdict compare un projet de loi aux engagements de l'accord de "
                 "coalition 2023-2028 et aux études de l'Observatoire de l'habitat. Chaque "
                 'affirmation renvoie au passage exact qui la fonde ; chaque verdict a été '
                 'relu avant publication.', fz=14),
        dmc.Anchor('Chercher dans les textes →', href=SEARCH_PATH, fz=14),
        *[_topic_section(topic, verdicts) for topic in BetaTopic],
        _topic_section_unfiled(unfiled) if unfiled else dmc.Box(),
        dmc.Title('Questions des citoyens', order=4, mt='lg'),
        _answers_section(),
    ], gap='xs')


def _topic_section_unfiled(verdicts: list[PublishedLawVerdict]) -> dmc.Stack:
    return dmc.Stack([dmc.Title('Autres verdicts', order=4, mt='md'),
                      dmc.SimpleGrid([_verdict_card(v) for v in verdicts],
                                     cols={'base': 1, 'sm': 2})], gap='xs')


@callback(Output(PAGE_VERDICTS.id, CHILDREN), Input(URL, PATHNAME))
def render_verdicts_page(pathname: str) -> dmc.Stack | list:
    if pathname != PAGE_VERDICTS.url:
        return []
    with Session(engine) as session:
        verdicts = published_law_verdicts(session)
    return dmc.Stack([display_app_header(), beta_nav(),
                      dmc.Container(_layout(verdicts), size='lg', py='lg'),
                      main_footer()])
