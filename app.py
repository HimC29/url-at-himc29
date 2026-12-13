import os
import secrets
import sqlite3
import string
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, request, send_from_directory

app = Flask(__name__)
DIST_DIR = Path(__file__).resolve().parent / "frontend" / "dist"
app = Flask(__name__, static_folder=str(DIST_DIR), static_url_path="")

load_dotenv()

DB_LOCATION = os.environ.get("DB_LOCATION", "data/links.db")
BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000")


def get_conn():
    return sqlite3.connect(DB_LOCATION)


def init_db():
    os.makedirs("data", exist_ok=True)

    conn = get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS links (
            code TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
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
    created_at = datetime.now(UTC).isoformat()

    try:
        for _ in range(max_attempts):
            code = generate_code()
            try:
                conn.execute(
                    "INSERT INTO links (code, url, created_at) VALUES (?, ?, ?)",
                    (code, url, created_at),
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


def parse_url(data):
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    url = data.get("url")
    if not isinstance(url, str) or not url.strip():
        return None, "Url data cannot be empty."

    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None, "Url must start with http:// or https://."

    return cleaned, None


def get_url(code):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT url FROM links WHERE code = ?",
            (code,),
        ).fetchone()
    finally:
        conn.close()
    return row[0] if row else None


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


@app.route("/<code>")
def follow_link(code):
    url = get_url(code)
    if not url:
        return jsonify({"error": "not_found", "message": "Short link not found."}), 404

    return redirect(url, code=302)
