from flask import Flask, request, jsonify
import sqlite3
import secrets
import string
import os

app = Flask(__name__)


def init_db():
    os.makedirs("data", exist_ok=True)

    conn = sqlite3.connect("data/links.db")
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

    for i in range(6):
        code_array.append(secrets.choice(allowed))

    return "".join(code_array)


@app.route("/")
def home():
    return "hello"


@app.route("/api/links", methods=["POST"])
def create_link():
    data = request.get_json(silent=True)
    if not data:
        return jsonify(
            {"error": "bad_request", "message": "Request body cannot be empty."}
        ), 400

    # MOCK DATA
    response = {"code": "aB3xYz", "shortUrl": "https://url.himc29.dev/aB3xYz"}

    return jsonify(response), 201
