import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "frontend" / "dist"

load_dotenv()

_db_location = Path(os.environ.get("DB_LOCATION", "data/links.db"))
DB_LOCATION = str(
    _db_location if _db_location.is_absolute() else BASE_DIR / _db_location
)
BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000").rstrip("/")

RISKY_EXTENSIONS = (".exe", ".apk", ".dmg", ".zip", ".msi")
