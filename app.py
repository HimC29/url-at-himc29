from flask import Flask, request, jsonify

app = Flask(__name__)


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
