"""
Module creating / instantiating the dash app
"""
import logging
import traceback

import dash
from dash import Dash
from ecodev_core import create_db_and_tables
from ecodev_core import engine
from ecodev_core import logger_get
from ecodev_core import SETTINGS
from ecodev_core import upsert_app_users
from app.methodo.main_pipeline import dossier_pipeline
from ecodev_front import dash_base_layout
from flask import Flask
from sqlmodel import Session

import app.db_model as db_model
from app.constants import ASSETS_DIR
from app.constants import BETA_ENABLED
from app.constants import BETA_SECURE_COOKIE
from app.constants import DATA_DIR
from app.domain_model.dmc_theme import DMC_THEME
from app.pages.common.stores import STORES
from app.pages.modules import MODULES
from app.pages.page_forbidden.page_forbidden_403 import PAGE_403
from app.pages.page_main.page_main import PAGE_MAIN
from app.pages.page_not_found.page_not_found_404 import PAGE_404
from app.pages.page_depute.page_depute import PAGE_DEPUTE
from app.pages.page_dossier.page_dossier import PAGE_DOSSIER
from app.pages.page_recherche.page_recherche import PAGE_RECHERCHE
from app.pages.page_verdict.page_verdict import PAGE_VERDICT
from app.pages.page_verdicts.page_verdicts import PAGE_VERDICTS
from app.pages.page_ministre.page_ministre import PAGE_MINISTRE
from app.pages.page_topic_analysis.page_topic_analysis import PAGE_TOPIC_ANALYSIS
from app.pages.registry import add_modules_to_registry
from app.pages.common.beta_gate import install_beta_gate
from app.pages.registry import add_pages_to_registry

logging.getLogger('asyncio').setLevel(logging.WARNING)
logging.getLogger('docling').setLevel(logging.WARNING)
logging.getLogger('chromadb').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)

log = logger_get(__name__)


def global_error_handler(error):
    logging.critical('Exception occurred:\n%s', traceback.format_exc())


log = logger_get(__name__)


def init_dash_app() -> Dash:
    """
    Initialize the dash application, running all what need to be run before startup.
    """
    log.info('Initializing dash app')
    create_db_and_tables(db_model.AppUser)

    if (file_path := DATA_DIR / 'users.json').exists():
        with Session(engine) as session:
            upsert_app_users(file_path, session)

    dash._dash_renderer._set_react_version('18.2.0')

    server = Flask(__name__)
    if BETA_ENABLED:
        _install_beta_gate(server)

    dash_app = Dash(
        __name__,
        server=server,
        use_pages=True,
        assets_folder=ASSETS_DIR,
        suppress_callback_exceptions=True,
        on_error=global_error_handler,
        meta_tags=[{'name': 'robots', 'content': 'noindex, nofollow'}] if BETA_ENABLED else [],
    )

    dash_app.layout = dash_base_layout(stores=STORES, theme=DMC_THEME)

    _register_dash_pages()
    if BETA_ENABLED:
        _warm_up_search()

    return dash_app


def _install_beta_gate(server: Flask) -> None:
    """
    Invite login and noindex on the beta server (#108), checked against the app_user table.

    Purpose: config `beta.enabled`; see app/pages/common/beta_gate.py.
    """
    from app.methodo.beta_access import authenticate_tester

    def authenticate(email: str, password: str) -> bool:
        with Session(engine) as session:
            return authenticate_tester(session, email, password)

    install_beta_gate(server, SETTINGS.authentication.secret_key, authenticate,
                      secure_cookie=BETA_SECURE_COOKIE, home_path=PAGE_VERDICTS.url)


def _warm_up_search() -> None:
    """
    Open the published bundle and embed one query at startup (#108).

    Purpose: the first visitor search otherwise waits for Chroma and the CPU embedder to load
    (85 s in the Docker dry run), and a wrong embedder digest fails the boot, not a visitor.
    """
    from app.constants import BETA_BUNDLE_DIR
    from app.constants import COALITION_URL
    from app.methodo.beta_search import site_retriever
    from app.methodo.passage_sources import source_documents
    from app.methodo.verdict_review import published_law_verdicts
    retriever = site_retriever(BETA_BUNDLE_DIR)
    retriever.similarity_search('logement abordable', k=1)
    with Session(engine) as session:
        for published in published_law_verdicts(session):
            # caches the source lookups (~25 s per verdict on a cold bundle)
            source_documents(session, retriever.vectorstore,
                             [p.id for p in published.verdict.cited_passages()], COALITION_URL)


def _register_dash_pages() -> None:
    """
    Function instantiating / registering all pages in our app with Dash.
    To be called only once post app initialisation (in dash_app.py).

    NOTE: the beta server (config `beta.enabled`) registers only the beta pages (#108): the
    demo pages show verdicts nobody reviewed.
    """
    beta_pages = [PAGE_VERDICTS, PAGE_VERDICT, PAGE_RECHERCHE, PAGE_404, PAGE_403]
    pages = beta_pages if BETA_ENABLED else [
        PAGE_MAIN,
        PAGE_404,
        PAGE_403,
        PAGE_TOPIC_ANALYSIS,
        PAGE_MINISTRE,
        PAGE_DOSSIER,
        PAGE_DEPUTE,
        PAGE_VERDICTS,
        PAGE_VERDICT,
        PAGE_RECHERCHE,
    ] + [page for module in MODULES for page in module.pages]

    # Add pages and modules to registry
    add_pages_to_registry(pages)
    add_modules_to_registry(MODULES)

    # Register all pages with Dash
    for page in pages:
        page.register()

    log.info('The following pages have been registered:')
    log.info([x['path'] for x in dash.page_registry.values()])


DASH_APP = init_dash_app()

# Required for gunicorn setup
server = DASH_APP.server

if not SETTINGS.dash_settings.gunicorn_setup:
    DASH_APP.run(
        host='0.0.0.0',
        port=80,
        debug=SETTINGS.dash_settings.debug,
        use_reloader=debug if (debug := SETTINGS.dash_settings.debug) is None else False,
    )


if __name__ == '__main__':
    DASH_APP.run(host='0.0.0.0', port=80)
