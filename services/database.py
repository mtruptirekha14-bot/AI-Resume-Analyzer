"""
database.py
-----------
Handles SQLite storage for resume analysis history.
Only metadata and analysis results are stored — uploaded PDF files are never
saved permanently on disk.
"""

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional


def _get_connection(db_path: str) -> sqlite3.Connection:
    """Create a SQLite connection with dictionary-like row access."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> None:
    """Initialize the SQLite database table if it does not already exist."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                job_title TEXT NOT NULL,
                job_description_preview TEXT NOT NULL,
                match_percentage REAL NOT NULL,
                text_similarity REAL NOT NULL,
                matched_skills TEXT NOT NULL,
                missing_skills TEXT NOT NULL,
                extra_skills TEXT NOT NULL,
                category_breakdown TEXT NOT NULL,
                sections_detected TEXT NOT NULL DEFAULT '{}',
                suggestions TEXT NOT NULL,
                summary TEXT NOT NULL,
                resume_word_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_analysis(db_path: str, result: Dict[str, Any]) -> int:
    """
    Save an analysis summary into SQLite and return the newly created row ID.
    Lists and dictionaries are serialized as JSON strings.
    """
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    jd_preview = (result.get("job_description_preview") or "").strip()

    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO analysis_history (
                filename,
                job_title,
                job_description_preview,
                match_percentage,
                text_similarity,
                matched_skills,
                missing_skills,
                extra_skills,
                category_breakdown,
                sections_detected,
                suggestions,
                summary,
                resume_word_count,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result["filename"],
                result["job_title"],
                jd_preview,
                float(result["match_percentage"]),
                float(result["text_similarity"]),
                json.dumps(result["matched_skills"]),
                json.dumps(result["missing_skills"]),
                json.dumps(result["extra_skills"]),
                json.dumps(result["category_breakdown"]),
                json.dumps(result.get("sections_detected", {})),
                json.dumps(result["suggestions"]),
                result["summary"],
                int(result["resume_word_count"]),
                created_at,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert a SQLite Row object into a JSON-serializable Python dictionary."""
    return {
        "id": row["id"],
        "filename": row["filename"],
        "job_title": row["job_title"],
        "job_description_preview": row["job_description_preview"],
        "match_percentage": row["match_percentage"],
        "text_similarity": row["text_similarity"],
        "matched_skills": json.loads(row["matched_skills"]),
        "missing_skills": json.loads(row["missing_skills"]),
        "extra_skills": json.loads(row["extra_skills"]),
        "category_breakdown": json.loads(row["category_breakdown"]),
        "sections_detected": json.loads(row["sections_detected"]),
        "suggestions": json.loads(row["suggestions"]),
        "summary": row["summary"],
        "resume_word_count": row["resume_word_count"],
        "created_at": row["created_at"],
    }


def get_all_analyses(db_path: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Fetch recent resume analyses ordered from newest to oldest."""
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM analysis_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_analysis_by_id(db_path: str, analysis_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a single saved analysis by ID, or return None if not found."""
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM analysis_history WHERE id = ?",
            (analysis_id,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def delete_analysis(db_path: str, analysis_id: int) -> bool:
    """Delete a single analysis record by ID. Returns True if a row was removed."""
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM analysis_history WHERE id = ?",
            (analysis_id,),
        )
        conn.commit()
        return cursor.rowcount > 0


def clear_all_analyses(db_path: str) -> int:
    """Delete all saved analysis records and return the number of deleted rows."""
    with _get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM analysis_history")
        conn.commit()
        return cursor.rowcount
