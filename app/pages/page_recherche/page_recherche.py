"""
Beta search page (#108): hybrid keyword + semantic search over all documents consulted,
filtered by document type; each hit shows its verbatim passage and opens its official source.
French only.
"""
import dash_mantine_components as dmc
from dash import callback
from dash import Input
from dash import Output
from dash import State
from ecodev_core import engine
from ecodev_front import basic_layout
from ecodev_front import CHILDREN
from ecodev_front import Page
from ecodev_front import PATHNAME
from ecodev_front import URL
from sqlmodel import Session

from app.constants import BETA_BUNDLE_DIR
from app.constants import COALITION_URL
from app.methodo.beta_search import search_documents
from app.methodo.beta_search import SearchHit
from app.methodo.beta_search import site_retriever
from app.methodo.evidence import DocType
from app.methodo.passage_sources import source_documents
from app.methodo.passage_sources import SourceDocument
from app.pages.common import display_app_header
from app.pages.common import main_footer
from app.pages.common.c_beta import beta_nav
from app.pages.common.c_beta import passage_card
from app.pages.common.c_beta import SEARCH_PATH

PAGE_RECHERCHE = Page(
    module=__name__,
    name='recherche',
    icon='iconoir:search',
    title='Recherche',
    description='Chercher dans les lois, avis, études et l’accord de coalition',
    layout=basic_layout,
)
assert PAGE_RECHERCHE.url == SEARCH_PATH

QUERY = 'search-query'
DOC_TYPES = 'search-doc-types'
SUBMIT = 'search-submit'
RESULTS = 'search-results'

DOC_TYPE_LABELS = {
    DocType.DOSSIER: 'Projets de loi (dépôt)',
    DocType.LAW: 'Lois publiées et textes votés',
    DocType.AVIS: 'Avis',
    DocType.AMENDMENT: 'Amendements',
    DocType.GOVERNMENT_POSITION: 'Prises de position du Gouvernement',
    DocType.COMMITTEE_REPORT: 'Rapports de commission',
    DocType.ONH: "Études de l'Observatoire de l'habitat",
    DocType.COALITION: 'Accord de coalition 2023-2028',
}


def _layout() -> dmc.Stack:
    return dmc.Stack([
        dmc.Title('Chercher dans les textes', order=2),
        dmc.Text('Mots exacts (« garantie locative », « 1731 ») et sens proche, dans tous les '
                 'documents consultés.', fz=13, c='dimmed'),
        dmc.Group([
            dmc.TextInput(id=QUERY, placeholder='ex. état des lieux d’entrée', style={'flex': 1},
                          debounce=True),
            dmc.Button('Chercher', id=SUBMIT),
        ], align='flex-end'),
        dmc.MultiSelect(id=DOC_TYPES, placeholder='Tous les types de documents', clearable=True,
                        data=[{'value': t.value, 'label': label}
                              for t, label in DOC_TYPE_LABELS.items()]),
        dmc.Box(id=RESULTS, mt='md'),
    ], gap='xs')


def _hit(rank: int, hit: SearchHit, source: SourceDocument | None) -> dmc.Card:
    return dmc.Card([
        dmc.Badge(DOC_TYPE_LABELS.get(hit.doc_type, hit.doc_type.value), size='xs',
                  variant='light'),
        passage_card(rank, hit.passage, source),
    ], withBorder=True, radius='md', p='sm')


@callback(Output(PAGE_RECHERCHE.id, CHILDREN), Input(URL, PATHNAME))
def render_search_page(pathname: str) -> dmc.Stack | list:
    if pathname != PAGE_RECHERCHE.url:
        return []
    return dmc.Stack([display_app_header(), beta_nav(),
                      dmc.Container(_layout(), size='md', py='lg'),
                      main_footer()])


@callback(Output(RESULTS, CHILDREN),
          Input(SUBMIT, 'n_clicks'),
          Input(QUERY, 'value'),
          State(DOC_TYPES, 'value'),
          prevent_initial_call=True)
def run_search(n_clicks, query, doc_types) -> dmc.Stack | dmc.Text:
    retriever = site_retriever(BETA_BUNDLE_DIR)
    hits = search_documents(retriever, query or '',
                            {DocType(t) for t in doc_types} if doc_types else None)
    if not hits:
        return dmc.Text('Aucun passage trouvé.', fz=13, c='dimmed')
    with Session(engine) as session:
        sources = source_documents(session, retriever.vectorstore,
                                   [hit.passage.id for hit in hits], COALITION_URL,
                                   {hit.passage.id.split('#')[0]: hit.metadata for hit in hits})
    return dmc.Stack([dmc.Text(f'{len(hits)} passages', fz=12, c='dimmed')]
                     + [_hit(rank, hit, sources.get(hit.passage.id.split('#')[0]))
                        for rank, hit in enumerate(hits, 1)], gap='sm')
