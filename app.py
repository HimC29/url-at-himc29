import ipaddress
import os
import secrets
import sqlite3
import string
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, redirect, request, send_from_directory
from werkzeug.routing import BaseConverter

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "frontend" / "dist"
app = Flask(__name__, static_folder=str(DIST_DIR), static_url_path="")


class ShortCodeConverter(BaseConverter):
    regex = r"[A-Za-z0-9]{6}"


app.url_map.converters["shortcode"] = ShortCodeConverter
app.url_map.converters["code"] = ShortCodeConverter

load_dotenv()

_db_location = Path(os.environ.get("DB_LOCATION", "data/links.db"))
DB_LOCATION = str(
    _db_location if _db_location.is_absolute() else BASE_DIR / _db_location
)
BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000").rstrip("/")

RISKY_EXTENSIONS = (".exe", ".apk", ".dmg", ".zip", ".msi")


def get_conn():
    conn = sqlite3.connect(DB_LOCATION, timeout=10)
    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def _parse_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def init_db():
    Path(DB_LOCATION).parent.mkdir(parents=True, exist_ok=True)

    conn = get_conn()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS links (
                code TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS banned_domains (
                domain TEXT PRIMARY KEY
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(links)")}
        if "expires_at" not in columns:
            conn.execute(
                "ALTER TABLE links ADD COLUMN expires_at TEXT NOT NULL DEFAULT ''"
            )
        rows = conn.execute(
            "SELECT code, created_at FROM links "
            "WHERE expires_at IS NULL OR expires_at = ''"
        ).fetchall()
        for code, created_at in rows:
            created = _parse_datetime(created_at) or datetime.now(UTC)
            expires_at = (created + timedelta(days=30)).isoformat()
            conn.execute(
                "UPDATE links SET expires_at = ? WHERE code = ?",
                (expires_at, code),
            )
        conn.commit()
    finally:
        conn.close()


init_db()


def generate_code():
    allowed = string.ascii_letters + string.digits
    code_array = []

    for _ in range(6):
        code_array.append(secrets.choice(allowed))

    return "".join(code_array)


def save_link(url, max_attempts=10):
    conn = get_conn()
    now = datetime.now(UTC)
    created_at = now.isoformat()
    expires_at = (now + timedelta(days=30)).isoformat()

    try:
        for _ in range(max_attempts):
            code = generate_code()
            try:
                conn.execute(
                    "INSERT INTO links (code, url, created_at, expires_at) "
                    "VALUES (?, ?, ?, ?)",
                    (code, url, created_at, expires_at),
                )
                conn.commit()
                return code
            except sqlite3.IntegrityError:
                continue
    finally:
        conn.close()

    raise RuntimeError("Could not generate a unique short code.")


def bad_request(message):
    return jsonify({"error": "bad_request", "message": message}), 400


def _is_raw_ip_hostname(hostname):
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        pass

    parts = [part for part in hostname.rstrip(".").split(".") if part]
    if not parts or len(parts) > 4:
        return False

    def _is_numeric_part(part):
        if part.lower().startswith("0x"):
            digits = part[2:]
            return bool(digits) and all(ch in string.hexdigits for ch in digits)
        return part.isascii() and part.isdigit()

    return all(_is_numeric_part(part) for part in parts)


def _normalize_domain(domain):
    normalized = domain.strip().lower().rstrip(".")
    normalized = normalized.removeprefix("*.")
    return normalized.lstrip(".")


def _is_banned_domain(hostname):
    normalized = _normalize_domain(hostname)
    conn = get_conn()
    try:
        rows = conn.execute("SELECT domain FROM banned_domains").fetchall()
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()

    for (domain,) in rows:
        banned = _normalize_domain(domain)
        if banned and (normalized == banned or normalized.endswith("." + banned)):
            return True
    return False


def parse_url(data):
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    url = data.get("url")
    if not isinstance(url, str) or not url.strip():
        return None, "Url data cannot be empty."

    cleaned = url.strip()
    if len(cleaned) > 2048:
        return None, "Url is too long."

    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        return None, "Url must not contain whitespace or control characters."

    try:
        parsed = urlparse(cleaned)
        hostname = parsed.hostname
    except ValueError:
        return None, "Url must start with http:// or https://."

    if parsed.scheme not in ("http", "https") or not parsed.netloc or not hostname:
        return None, "Url must start with http:// or https://."

    try:
        _ = parsed.port
    except ValueError:
        return None, "Url has an invalid port."

    if _is_raw_ip_hostname(hostname):
        return None, "Url hostname must not be an IP address."

    if not hostname.isascii() or any(
        label.lower().startswith("xn--") for label in hostname.split(".")
    ):
        return None, "Url hostname is not allowed."

    if parsed.path.lower().endswith(RISKY_EXTENSIONS):
        return None, "Url file type is not allowed."

    if _is_banned_domain(hostname):
        return None, "Url domain is banned."

    return cleaned, None


def _is_expired(expires_at, created_at=None):
    expiry = _parse_datetime(expires_at)
    if expiry is None and created_at:
        created = _parse_datetime(created_at)
        if created is not None:
            expiry = created + timedelta(days=30)
    return expiry is not None and datetime.now(UTC) >= expiry


def get_link(code):
    conn = get_conn()
    try:
        return conn.execute(
            "SELECT url, created_at, expires_at FROM links WHERE code = ?",
            (code,),
        ).fetchone()
    finally:
        conn.close()


def get_url(code):
    link = get_link(code)
    return link[0] if link else None


@app.route("/")
def serve_frontend():
    return send_from_directory(DIST_DIR, "index.html")


@app.route("/api/links", methods=["POST"])
def create_link():
    url, error = parse_url(request.get_json(silent=True))
    if error:
        return bad_request(error)

    code = save_link(url)

    return jsonify(
        {
            "code": code,
            "shortUrl": BASE_URL + "/" + code,
        }
    ), 201


@app.route("/<shortcode:code>")
def follow_link(code):
    link = get_link(code)
    if not link:
        return jsonify({"error": "not_found", "message": "Short link not found."}), 404

    url, created_at, expires_at = link
    if _is_expired(expires_at, created_at):
        return jsonify({"error": "gone", "message": "Short link has expired."}), 410

    return redirect(url, code=302)


@app.route("/<code:code>+")
def preview_link(code):
    link = get_link(code)
    if not link:
        return jsonify({"error": "not_found", "message": "Short link not found."}), 404

    url, created_at, expires_at = link
    if _is_expired(expires_at, created_at):
        return jsonify({"error": "gone", "message": "Short link has expired."}), 410

    domain = urlparse(url).hostname or ""
    body = f"Domain: {escape(domain)}\nURL: {escape(url)}\n"
    return Response(body, mimetype="text/plain")
