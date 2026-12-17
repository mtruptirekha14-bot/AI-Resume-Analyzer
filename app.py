"""
app.py
------
Flask entry point for the AI Resume Analyzer web application.
Provides the web UI route and JSON REST API endpoints for PDF resume analysis,
job description skill extraction, and SQLite analysis history management.
"""

import os
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from services.database import (
    clear_all_analyses,
    delete_analysis,
    get_all_analyses,
    get_analysis_by_id,
    init_db,
    save_analysis,
)
from services.resume_analyzer import analyze_resume, extract_skills, extract_top_keywords

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "analysis_history.db")
MAX_UPLOAD_MB = 5
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

# Ensure the SQLite database and table exist on startup
init_db(DB_PATH)


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(_error):
    """Return a clean JSON error if the uploaded PDF exceeds MAX_UPLOAD_MB."""
    return (
        jsonify({"error": f"Uploaded file is too large. Maximum allowed size is {MAX_UPLOAD_MB} MB."}),
        413,
    )


@app.route("/")
def index():
    """Serve the main single-page SaaS dashboard UI."""
    return render_template("index.html", max_upload_mb=MAX_UPLOAD_MB)


@app.route("/api/extract-jd-skills", methods=["POST"])
def api_extract_jd_skills():
    """Extract required skills and top NLP keywords from a job description."""
    payload = request.get_json(silent=True) or {}
    job_description = (payload.get("job_description") or "").strip()

    if len(job_description) < 10:
        return jsonify({"error": "Please enter a longer job description to extract skills."}), 400

    skills, by_category = extract_skills(job_description)
    top_keywords = extract_top_keywords(job_description, limit=10)

    return jsonify(
        {
            "skills": skills,
            "by_category": by_category,
            "top_keywords": top_keywords,
            "total_skills": len(skills),
        }
    )


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    """
    Accept a PDF resume upload and job description, run NLP + keyword analysis
    in memory (without saving the PDF file on disk), store metadata in SQLite,
    and return the complete analysis payload.
    """
    if "resume" not in request.files:
        return jsonify({"error": "No resume file was uploaded. Please choose a PDF file."}), 400

    uploaded_file = request.files["resume"]
    original_name = uploaded_file.filename or ""
    safe_name = secure_filename(original_name) or "resume.pdf"

    if not original_name:
        return jsonify({"error": "Please select a PDF resume file before analyzing."}), 400

    if not original_name.lower().endswith(".pdf"):
        return jsonify({"error": "Invalid file type. Only PDF (.pdf) resumes are supported."}), 400

    # Read file bytes directly into memory so we do not permanently store uploaded PDFs
    pdf_bytes = uploaded_file.read()
    if not pdf_bytes:
        return jsonify({"error": "The uploaded PDF file is empty."}), 400

    if len(pdf_bytes) > MAX_UPLOAD_BYTES:
        return (
            jsonify({"error": f"File size exceeds the {MAX_UPLOAD_MB} MB limit."}),
            413,
        )

    job_description = request.form.get("job_description", "")
    job_title = request.form.get("job_title", "")

    try:
        result = analyze_resume(
            pdf_bytes=pdf_bytes,
            filename=safe_name,
            job_description=job_description,
            job_title=job_title,
        )
        record_id = save_analysis(DB_PATH, result)
        result["id"] = record_id
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        app.logger.exception("Unexpected error during resume analysis: %s", exc)
        return jsonify({"error": "An unexpected error occurred while analyzing your resume."}), 500


@app.route("/api/history", methods=["GET"])
def api_get_history():
    """Return all saved resume analyses and summary statistics from SQLite."""
    records = get_all_analyses(DB_PATH, limit=50)
    total = len(records)
    avg_match = round(sum(r["match_percentage"] for r in records) / total, 1) if total else 0.0
    best_match = round(max((r["match_percentage"] for r in records), default=0.0), 1)

    return jsonify(
        {
            "history": records,
            "stats": {
                "total_analyses": total,
                "average_match": avg_match,
                "best_match": best_match,
            },
        }
    )


@app.route("/api/history/<int:analysis_id>", methods=["GET"])
def api_get_history_item(analysis_id: int):
    """Fetch one historical analysis by ID."""
    record = get_analysis_by_id(DB_PATH, analysis_id)
    if not record:
        return jsonify({"error": "Analysis record not found."}), 404
    return jsonify(record), 200


@app.route("/api/history/<int:analysis_id>", methods=["DELETE"])
def api_delete_history_item(analysis_id: int):
    """Delete a single analysis record from SQLite."""
    deleted = delete_analysis(DB_PATH, analysis_id)
    if not deleted:
        return jsonify({"error": "Analysis record not found."}), 404
    return jsonify({"message": "Analysis record deleted."}), 200


@app.route("/api/history", methods=["DELETE"])
def api_clear_history():
    """Clear all saved analysis history records."""
    removed_count = clear_all_analyses(DB_PATH)
    return jsonify({"message": f"Cleared {removed_count} record(s).", "deleted": removed_count}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
