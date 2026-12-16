import json
import sqlite3
from html import escape
from urllib.error import URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from flask import Flask, Response, jsonify, redirect, request, send_from_directory
from werkzeug.routing import BaseConverter

from config import (
    BASE_URL,
    DIST_DIR,
    RATE_LIMIT_MAX,
    RATE_LIMIT_WINDOW_SECONDS,
    TRUST_PROXY_HEADERS,
    TURNSTILE_SECRET_KEY,
)
from db import _is_expired, check_rate_limit, get_conn, get_link, save_link
from validation import parse_url

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"

app = Flask(__name__, static_folder=str(DIST_DIR), static_url_path="")


class ShortCodeConverter(BaseConverter):
    regex = r"[A-Za-z0-9]{6}"


app.url_map.converters["shortcode"] = ShortCodeConverter
app.url_map.converters["code"] = ShortCodeConverter


def bad_request(message):
    return jsonify({"error": "bad_request", "message": message}), 400


def _client_ip():
    if TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("X-Forwarded-For", "")
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.remote_addr or "unknown"


def _verify_turnstile(token, remote_ip):
    """Fail closed: any network/protocol problem counts as a failed check."""
    if not token:
        return False
    payload = urlencode(
        {
            "secret": TURNSTILE_SECRET_KEY,
            "response": token,
            "remoteip": remote_ip,
        }
    ).encode()
    req = Request(
        TURNSTILE_VERIFY_URL,
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=5) as resp:
            result = json.loads(resp.read().decode())
    except (URLError, TimeoutError, OSError, ValueError):
        return False
    return result.get("success") is True


def _wants_html():
    return "text/html" in request.accept_mimetypes


def _error_page(title, message, status):
    body = (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{escape(title)} — url@himc29</title></head>"
        "<body style=\"font-family: system-ui, sans-serif; text-align: center;"
        " padding: 4rem 1rem; color: #e7e5e4; background: #1c1917;\">"
        f"<h1>{escape(title)}</h1><p>{escape(message)}</p>"
        "<p><a href=\"/\" style=\"color: #c9a96a;\">Shorten a URL</a></p>"
        "</body></html>"
    )
    return Response(body, status=status, mimetype="text/html")


def _not_found():
    if _wants_html():
        return _error_page(
            "Link not found", "This short link does not exist.", 404
        )
    return jsonify({"error": "not_found", "message": "Short link not found."}), 404


def _gone():
    if _wants_html():
        return _error_page(
            "Link expired",
            "This short link has expired and is no longer available.",
            410,
        )
    return jsonify({"error": "gone", "message": "Short link has expired."}), 410


@app.route("/")
@app.route("/privacy")
@app.route("/privacy/")
def serve_frontend():
    return send_from_directory(DIST_DIR, "index.html")


@app.route("/api/health")
def health():
    try:
        conn = get_conn()
        try:
            conn.execute("SELECT 1").fetchone()
        finally:
            conn.close()
    except (sqlite3.Error, OSError):
        return jsonify({"status": "degraded", "db": False}), 503
    return jsonify({"status": "ok", "db": True})


@app.route("/api/links", methods=["POST"])
def create_link():
    data = request.get_json(silent=True)
    client_ip = _client_ip()

    allowed, retry_after = check_rate_limit(
        client_ip, RATE_LIMIT_MAX, RATE_LIMIT_WINDOW_SECONDS
    )
    if not allowed:
        response = jsonify(
            {
                "error": "rate_limited",
                "message": "Too many links created. Please try again later.",
            }
        )
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response

    if TURNSTILE_SECRET_KEY:
        token = data.get("turnstileToken") if isinstance(data, dict) else None
        if not isinstance(token, str) or not _verify_turnstile(token, client_ip):
            return (
                jsonify(
                    {
                        "error": "captcha_failed",
                        "message": "Please complete the captcha and try again.",
                    }
                ),
                403,
            )

    url, error = parse_url(data)
    if error:
        return bad_request(error)

    code = save_link(url)

    return jsonify(
        {
            "code": code,
            "shortUrl": BASE_URL + "/" + code,
        }
    ), 201


@app.after_request
def _noindex_short_link_responses(response):
    # Per-link pages (redirects, previews, and their 404/410 errors) must
    # stay out of the index; the homepage must not carry this header. Only
    # the header is added — status, Location, and cache headers are
    # untouched. Deliberately no robots.txt rule: crawlers have to fetch
    # these URLs to see the header.
    if request.endpoint in ("follow_link", "preview_link"):
        response.headers["X-Robots-Tag"] = "noindex"
    return response


@app.route("/<shortcode:code>")
def follow_link(code):
    link = get_link(code)
    if not link:
        return _not_found()

    url, created_at, expires_at = link
    if _is_expired(expires_at, created_at):
        return _gone()

    return redirect(url, code=302)


@app.route("/<code:code>+")
def preview_link(code):
    link = get_link(code)
    if not link:
        return _not_found()

    url, created_at, expires_at = link
    if _is_expired(expires_at, created_at):
        return _gone()

    domain = urlparse(url).hostname or ""
    body = f"Domain: {escape(domain)}\nURL: {escape(url)}\n"
    return Response(body, mimetype="text/plain")
