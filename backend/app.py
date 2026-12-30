"""Flask API server and static file host for ClearChart."""

from __future__ import annotations

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from backend.chatbot import answer_question
from backend.medical_knowledge import JARGON_DICTIONARY_SORTED, LAB_DATABASE
from backend.parser import extract_text_from_upload, parse_and_translate_report
from backend.sample_reports import SAMPLE_REPORTS

FRONTEND_DIR = BASE_DIR / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload
CORS(app)


@app.route("/api/health", methods=["GET"])
def health() -> tuple:
    return jsonify(
        {
            "status": "ok",
            "app": "ClearChart",
            "labs_indexed": len(LAB_DATABASE),
            "terms_indexed": len(JARGON_DICTIONARY_SORTED),
            "llm_env_configured": bool(
                os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY") or os.getenv("CLEARCHART_LLM_PROVIDER")
            ),
        }
    ), 200


@app.route("/api/samples", methods=["GET"])
def samples() -> tuple:
    return jsonify({"samples": SAMPLE_REPORTS}), 200


@app.route("/api/translate", methods=["POST"])
def translate() -> tuple:
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    reading_level = data.get("reading_level", "simple")
    try:
        result = parse_and_translate_report(text, reading_level=reading_level)
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Failed to parse report: {exc}"}), 500


@app.route("/api/upload", methods=["POST"])
def upload() -> tuple:
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded."}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"error": "Empty filename."}), 400

    raw_bytes = f.read()
    text, warning = extract_text_from_upload(f.filename, raw_bytes)
    if not text.strip():
        return jsonify({"error": warning or "Could not extract readable text from this file."}), 400

    reading_level = request.form.get("reading_level", "simple")
    try:
        result = parse_and_translate_report(text, reading_level=reading_level)
        result["filename"] = f.filename
        if warning:
            result["upload_warning"] = warning
        return jsonify(result), 200
    except Exception as exc:
        return jsonify({"error": f"Failed to parse uploaded file: {exc}"}), 500


@app.route("/api/chat", methods=["POST"])
def chat() -> tuple:
    data = request.get_json(silent=True) or {}
    question = data.get("question", "")
    report_data = data.get("report", {})
    history = data.get("history", [])
    llm_config = data.get("llm_config")

    if not report_data or not report_data.get("raw_text"):
        return jsonify({"error": "Please translate a report first before asking the chatbot."}), 400
    try:
        reply = answer_question(question, report_data, history=history, llm_config=llm_config)
        return jsonify(reply), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Chatbot error: {exc}"}), 500


@app.route("/api/glossary", methods=["GET"])
def glossary() -> tuple:
    terms = sorted(JARGON_DICTIONARY_SORTED, key=lambda x: x["term"].lower())
    labs = [
        {
            "id": k,
            "name": v["name"],
            "category": v["category"],
            "unit": v["unit"],
            "low": v.get("low"),
            "high": v.get("high"),
            "simple": v["simple"],
            "standard": v["standard"],
            "high_meaning": v.get("high_meaning", ""),
            "low_meaning": v.get("low_meaning", ""),
        }
        for k, v in sorted(LAB_DATABASE.items(), key=lambda kv: kv[1]["name"])
    ]
    return jsonify({"terms": terms, "labs": labs}), 200


@app.route("/", methods=["GET"])
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.errorhandler(404)
def not_found(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": f"API endpoint '{request.path}' not found."}), 404
    return send_from_directory(FRONTEND_DIR, "index.html"), 200


@app.route("/<path:path>", methods=["GET"])
def static_proxy(path: str):
    if path.startswith("api/"):
        return jsonify({"error": f"API endpoint '/{path}' not found."}), 404
    target = FRONTEND_DIR / path
    if target.exists() and target.is_file():
        return send_from_directory(FRONTEND_DIR, path)
    return send_from_directory(FRONTEND_DIR, "index.html")


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    print(f"ClearChart running at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
