from html import escape
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, redirect, request, send_from_directory
from werkzeug.routing import BaseConverter

from config import BASE_URL, DIST_DIR
from db import _is_expired, get_link, save_link
from validation import parse_url

app = Flask(__name__, static_folder=str(DIST_DIR), static_url_path="")


class ShortCodeConverter(BaseConverter):
    regex = r"[A-Za-z0-9]{6}"


app.url_map.converters["shortcode"] = ShortCodeConverter
app.url_map.converters["code"] = ShortCodeConverter


def bad_request(message):
    return jsonify({"error": "bad_request", "message": message}), 400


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
