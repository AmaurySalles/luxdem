"""
Global useful constants
"""
import os
from pathlib import Path
from ecodev_core import SETTINGS


APP_NAME = SETTINGS.app_name

"""
PATH VARIABLES
"""
_base = Path(os.environ.get("base_path", "/app"))
DATA_DIR = _base / "data"
ASSETS_DIR = _base / "app" / "assets"
# Chroma store, from config `chroma` (defaults: the re-embedded arctic store, #32). Never write
# vectors from two clients/models to one collection.
_chroma = getattr(SETTINGS, "chroma", None)
CHROMA_DIR = DATA_DIR / str(getattr(_chroma, "directory", "embeddings_v2"))
CHROMA_COLLECTION = str(getattr(_chroma, "collection", "docs"))

"""
MAIN URL CONSTANTS
"""
MAIN_PAGE_URL = '/'
FASTAPI_URL = os.environ.get("FASTAPI_URL", "http://127.0.0.1:8025").rstrip("/")

"""
LINKS CONSTANTS
"""
COMM_CHANNEL_URL = 'https://ecosia.com'
FEEDBACK_URL = 'https://ecosia.com'
DOCUMENTATION_URL = 'https://ecosia.com'



"""
BETA SITE (#108), from config `beta`
"""
_beta = getattr(SETTINGS, "beta", None)
BETA_ENABLED = bool(getattr(_beta, "enabled", False))
_bundle = getattr(_beta, "bundle_dir", None)
BETA_BUNDLE_DIR = DATA_DIR / str(_bundle) if _bundle else None
COALITION_URL = getattr(_beta, "coalition_url", None)
BETA_SECURE_COOKIE = bool(getattr(_beta, "secure_cookie", False))
