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


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# Link-creation throttling (per client IP). RATE_LIMIT_MAX <= 0 disables it.
RATE_LIMIT_MAX = _env_int("RATE_LIMIT_MAX", 20)
RATE_LIMIT_WINDOW_SECONDS = _env_int("RATE_LIMIT_WINDOW_SECONDS", 3600)

# Cloudflare Turnstile: when a secret is set, POST /api/links requires a
# valid captcha token. Empty = captcha off (dev/self-hosted use).
TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "").strip()

# Only trust X-Forwarded-For when a reverse proxy you control sets it
# (e.g. Caddy/nginx on the same host); never enable this when Flask is
# reachable directly, or clients can spoof their IP and dodge limits.
TRUST_PROXY_HEADERS = os.environ.get("TRUST_PROXY_HEADERS", "").strip().lower() in (
    "1",
    "true",
    "yes",
)

RISKY_EXTENSIONS = (".exe", ".apk", ".dmg", ".zip", ".msi")
