"""
Beta verdict page (#108): one reviewed per-law verdict, every claim's citation opening its
verbatim passage and official source, the official facts of the dossier (authors, avis,
votes, #150), the model and run behind it, and a feedback form. French only.
"""
from urllib.parse import parse_qs
from urllib.parse import urlparse

import dash_mantine_components as dmc
from dash import callback
from dash import dcc
from dash import Input
from dash import Output
from dash import State
from ecodev_core import engine
from ecodev_front import basic_layout
from ecodev_front import CHILDREN
from ecodev_front import HREF
from ecodev_front import Page
from ecodev_front import URL
from sqlmodel import Session

from app.constants import BETA_BUNDLE_DIR
from app.constants import COALITION_URL
from app.db_model.retrievers.verdict_per_law.verdict_review_retriever import persist_verdict_feedback  # noqa: E501
from app.db_model.retrievers.dossier_retriever import retrieve_dossiers_by_numbers
from app.db_model.tables.verdict_per_law.verdict_review import VerdictFeedback
from app.domain_model import FeedbackKind
from app.methodo.beta_search import site_retriever
from app.methodo.dossier_facts import dossier_facts
from app.methodo.dossier_facts import DossierFacts
from app.methodo.dossier_record import CHD_DOSSIER_URL
from app.methodo.passage_sources import source_documents
from app.methodo.verdict_review import published_law_verdict
from app.methodo.verdict_review import PublishedLawVerdict
from app.pages.common import display_app_header
from app.pages.common import main_footer
from app.pages.common.beta_gate import current_tester
from app.pages.common.c_accountability import assessment_badge
from app.pages.common.c_accountability import change_badge
from app.pages.common.c_accountability import stance_badge
from app.pages.common.c_beta import beta_nav
from app.pages.common.c_beta import Citations
from app.pages.common.c_beta import passage_card
from app.pages.common.c_beta import review_label
from app.pages.common.c_beta import VERDICT_PATH
from app.pages.common.c_dossier_facts import dossier_facts_block

PAGE_VERDICT = Page(
    module=__name__,
    name='verdict',
    icon='iconoir:page',
    title='Verdict',
    description='Un verdict relu, chaque affirmation sourcée',
    layout=basic_layout,
)
assert PAGE_VERDICT.url == VERDICT_PATH

NUMBER_PARAM = 'numero'
FEEDBACK_NUMBER = 'verdict-feedback-number'
FEEDBACK_KIND = 'verdict-feedback-kind'
FEEDBACK_TEXT = 'verdict-feedback-text'
FEEDBACK_SEND = 'verdict-feedback-send'
FEEDBACK_STATUS = 'verdict-feedback-status'


def _list(citations: Citations, items: list[str], empty: str) -> dmc.List | dmc.Text:
    if not items:
        return dmc.Text(empty, fz=13, c='dimmed')
    return dmc.List([dmc.ListItem(citations.text(item, fz=13)) for item in items])


def _changes(citations: Citations, published: PublishedLawVerdict) -> dmc.Stack:
    verdict = published.verdict
    if not verdict.intent_summary:
        return dmc.Stack([])
    stage = f' (texte {verdict.text_stage.value})' if verdict.text_stage else ''
    changes = [dmc.Group([
        change_badge(c.change),
        dmc.Stack([dmc.Text(c.provision, fz=13, fw=500), citations.text(c.explanation, fz=13)],
                  gap=0, style={'flex': 1}),
    ], align='flex-start', wrap='nowrap') for c in verdict.key_changes]
    return dmc.Stack([
        dmc.Title(f'Du dépôt au texte adopté{stage}', order=5, mt='md'),
        citations.text(verdict.intent_summary, fz=13),
        citations.text(verdict.enacted_summary, fz=13) if verdict.enacted_summary else dmc.Box(),
        dmc.Stack(changes, gap='xs') if changes
        else dmc.Text('Aucune modification relevée dans les passages.', fz=13, c='dimmed'),
    ], gap=4)


def _onh(citations: Citations, published: PublishedLawVerdict) -> dmc.Stack:
    verdict = published.verdict
    findings = [dmc.Group([stance_badge(f.stance), citations.text(f.finding, fz=13,
                                                                  style={'flex': 1})],
                          align='flex-start', wrap='nowrap') for f in verdict.onh_findings]
    return dmc.Stack([
        dmc.Title("Ce que disent les études de l'Observatoire de l'habitat", order=5, mt='md'),
        citations.text(verdict.onh_conclusion, fz=13, fw=500) if verdict.onh_conclusion
        else dmc.Box(),
        dmc.Stack(findings, gap='xs') if findings
        else dmc.Text("Aucune conclusion de l'ONH ne porte sur ce texte.", fz=13, c='dimmed'),
    ], gap=4)


def _provenance(published: PublishedLawVerdict) -> dmc.Text:
    """Model, digest, prompt version and run date (reproducibility), and who reviewed it."""
    model, _, rest = published.model_used.partition('@')
    digest, _, prompt = rest.partition('/')
    edited = ', modifié par le relecteur' if published.edited else ''
    return dmc.Text(f'Verdict généré le {published.generated_at:%d.%m.%Y} par le modèle ouvert '
                    f'{model} (empreinte {digest or "inconnue"}, consigne {prompt or "?"}), à '
                    f'partir des seuls passages cités. {review_label(published)}{edited}.',
                    fz=11, c='dimmed', mt='sm')


def _feedback_form(number: str) -> dmc.Card:
    return dmc.Card([
        dcc.Store(id=FEEDBACK_NUMBER, data=number),
        dmc.Title('Un problème avec ce verdict ?', order=5),
        dmc.Text('Votre retour est lu par les relecteurs avant la prochaine publication.',
                 fz=12, c='dimmed'),
        dmc.Select(id=FEEDBACK_KIND, data=[{'value': k.name, 'label': k.value.capitalize()}
                                           for k in FeedbackKind],
                   value=FeedbackKind.Wrong.name, w=220, mt='xs'),
        dmc.Textarea(id=FEEDBACK_TEXT, placeholder="Qu'est-ce qui est erroné ou manque ?",
                     autosize=True, minRows=3, mt='xs'),
        dmc.Group([dmc.Button('Envoyer', id=FEEDBACK_SEND, size='xs'),
                   dmc.Text(id=FEEDBACK_STATUS, fz=12)], mt='xs'),
    ], withBorder=True, radius='md', p='md', mt='lg')


def _layout(published: PublishedLawVerdict, citations: Citations,
            facts: DossierFacts) -> dmc.Stack:
    verdict = published.verdict
    # rendered first, so passages are numbered in reading order
    body = [
        citations.text(verdict.conclusion, mt='sm', fw=500),
        dmc.Title('Engagements de la coalition concernés', order=5, mt='md'),
        _list(citations, verdict.coalition_commitments, 'Aucun'),
        dmc.Title('Lacunes', order=5, mt='md'),
        _list(citations, verdict.gaps_identified, 'Aucune relevée'),
        _changes(citations, published),
        _onh(citations, published),
        dmc.Title('Analyse détaillée', order=5, mt='md'),
        *[citations.text(paragraph, fz=13) for paragraph in verdict.analysis_text.split('\n\n')
          if paragraph.strip()],
    ]
    cited = citations.cited_passages()
    return dmc.Stack([
        dmc.Anchor(f'Dossier parlementaire n° {published.dossier_number} sur chd.lu',
                   href=CHD_DOSSIER_URL.format(number=published.dossier_number),
                   target='_blank', fz=13),
        dmc.Group([dmc.Title(published.dossier_title, order=3, style={'flex': 1}),
                   assessment_badge(verdict.assessment)], align='flex-start'),
        dmc.Text('Cliquez sur un numéro pour lire le passage exact et ouvrir sa source.',
                 fz=12, c='dimmed'),
        *body,
        dossier_facts_block(facts),
        dmc.Title(f'Passages cités ({len(cited)})', order=5, mt='lg'),
        dmc.Stack([passage_card(n, p, citations.source(p.id)) for n, p in cited], gap='md'),
        _provenance(published),
        _feedback_form(published.dossier_number),
    ], gap='xs')


@callback(Output(PAGE_VERDICT.id, CHILDREN), Input(URL, HREF))
def render_verdict_page(href: str) -> dmc.Stack | list:
    if not href or urlparse(href).path != PAGE_VERDICT.url:
        return []
    number = parse_qs(urlparse(href).query).get(NUMBER_PARAM, [''])[0]
    with Session(engine) as session:
        published = published_law_verdict(session, number)
        if published is None:
            content = dmc.Alert(f"Pas de verdict publié pour le dossier {number!r}.",
                                color='gray')
        else:
            sources = source_documents(session, site_retriever(BETA_BUNDLE_DIR).vectorstore,
                                       [p.id for p in published.verdict.cited_passages()],
                                       COALITION_URL)
            [dossier] = retrieve_dossiers_by_numbers(session, [number])
            content = _layout(published, Citations(published.verdict.passages, sources),
                              dossier_facts(session, dossier))
    return dmc.Stack([display_app_header(), beta_nav(),
                      dmc.Container(content, size='md', py='lg'),
                      main_footer()])


@callback(Output(FEEDBACK_STATUS, CHILDREN),
          Input(FEEDBACK_SEND, 'n_clicks'),
          State(FEEDBACK_NUMBER, 'data'),
          State(FEEDBACK_KIND, 'value'),
          State(FEEDBACK_TEXT, 'value'),
          prevent_initial_call=True)
def send_feedback(n_clicks, number, kind, text) -> str:
    if not (text or '').strip():
        return 'Écrivez quelques mots avant d’envoyer.'
    with Session(engine) as session:
        persist_verdict_feedback(session, VerdictFeedback(
            dossier_number=number, tester=current_tester() or 'anonyme',
            kind=FeedbackKind[kind], text=text.strip()))
    return 'Merci, retour enregistré.'
