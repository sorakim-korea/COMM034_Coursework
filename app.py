import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, render_template, request

from analyzer import analyse_text

app = Flask(__name__)

# Environment configuration
WORKER_URL = os.environ.get("WORKER_URL", "").strip()
USE_FIRESTORE = os.environ.get("USE_FIRESTORE", "true").lower() == "true"
BQ_DATASET = os.environ.get("BQ_DATASET", "comm034_dw")
BQ_TABLE = os.environ.get("BQ_TABLE", "analysis_results")
DEFAULT_MAX_WORKERS = int(os.environ.get("MAX_WORKERS", "5"))

_firestore_client = None
_bigquery_client = None


def get_firestore_client():
    global _firestore_client
    if not USE_FIRESTORE:
        return None
    if _firestore_client is None:
        try:
            from google.cloud import firestore

            _firestore_client = firestore.Client()
        except Exception as exc:
            app.logger.warning("Firestore unavailable (%s); running without cache.", exc)
            return None
    return _firestore_client


def get_bigquery_client():
    global _bigquery_client
    if _bigquery_client is None:
        from google.cloud import bigquery

        _bigquery_client = bigquery.Client()
    return _bigquery_client


def _pairs_to_dicts(pairs):
    """Convert [[word, count], ...] to [{"word": w, "count": c}, ...] for Firestore."""
    return [{"word": item[0], "count": item[1]} for item in pairs]


def _dicts_to_pairs(items):
    """Convert [{"word": w, "count": c}, ...] back to [[w, c], ...] for display."""
    if not items:
        return []
    if isinstance(items[0], dict):
        return [[d.get("word", ""), d.get("count", 0)] for d in items]
    return items


def run_worker(text: str, selected_tasks: list[str]) -> dict:
    """Call external Cloud Run A2 worker if WORKER_URL is set, otherwise run locally."""
    if WORKER_URL:
        resp = requests.post(
            WORKER_URL,
            json={"text": text, "tasks": selected_tasks},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    return analyse_text(text, selected_tasks)


def process_single_file(file_item: tuple[str, bytes], selected_tasks: list[str]) -> dict:
    """Task A4: SHA-256 hash lookup in Firestore cache -> compute on miss."""
    filename, file_bytes = file_item
    start = time.perf_counter()
    file_hash = hashlib.sha256(file_bytes).hexdigest()

    db = get_firestore_client()
    doc_ref = db.collection("analysis_cache").document(file_hash) if db else None

    if doc_ref is not None:
        doc = doc_ref.get()
        if doc.exists:
            cached = doc.to_dict()
            filtered = {}
            if "word_freq" in selected_tasks:
                filtered["word_freq"] = _dicts_to_pairs(cached.get("word_freq", []))
            if "sentence_start" in selected_tasks:
                filtered["sentence_start"] = _dicts_to_pairs(cached.get("sentence_start", []))
            if "sentence_length" in selected_tasks:
                filtered["sentence_length"] = cached.get("sentence_length", {})
            return {
                "filename": filename,
                "hash": file_hash,
                "from_cache": True,
                "elapsed_sec": round(time.perf_counter() - start, 4),
                "result": filtered,
            }

    # Cache Miss -> run analysis (via A2 worker or local analyzer)
    text = file_bytes.decode("utf-8", errors="ignore")
    # Compute all 3 metrics when caching so subsequent requests with different task combos hit cache
    tasks_to_run = ["word_freq", "sentence_start", "sentence_length"] if doc_ref is not None else selected_tasks
    full_result = run_worker(text, tasks_to_run)

    if doc_ref is not None:
        from google.cloud import firestore

        doc_ref.set(
            {
                "file_hash": file_hash,
                "filename": filename,
                "timestamp": firestore.SERVER_TIMESTAMP,
                "word_freq": _pairs_to_dicts(full_result.get("word_freq", [])),
                "sentence_start": _pairs_to_dicts(full_result.get("sentence_start", [])),
                "sentence_length": full_result.get("sentence_length", {}),
            }
        )

    filtered_result = {k: v for k, v in full_result.items() if k in selected_tasks}
    return {
        "filename": filename,
        "hash": file_hash,
        "from_cache": False,
        "elapsed_sec": round(time.perf_counter() - start, 4),
        "result": filtered_result,
    }


# --- Task A2: Event-driven JSON endpoint ---

@app.route("/analyse", methods=["POST"])
def analyse_endpoint():
    """Execute selected text analysis tasks via HTTP request."""

    # 1. Parse and validate JSON request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON request."}), 400

    # 2. Extract text and selected analysis tasks
    text = data.get("text", "")

    # If the tasks parameter is omitted, execute all three tasks by default.
    # An explicitly empty task list is treated as an invalid selection.
    tasks = data.get(
        "tasks",
        ["word_freq", "sentence_start", "sentence_length"]
    )

    # 3. Validate input text
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Text must be a non-empty string."}), 400

    # 4. Execute selected analysis tasks
    try:
        result = analyse_text(text, tasks)

    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    # 5. Return analysis results as JSON
    return jsonify(result), 200


# --- Task A3 & A4: Parallel multi-file upload + caching UI ---

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template("index.html")

    uploaded_files = request.files.getlist("files")
    selected_tasks = request.form.getlist("tasks")
    if not selected_tasks:
        selected_tasks = ["word_freq", "sentence_start", "sentence_length"]

    mode = request.form.get("mode", "parallel")
    workers = 1 if mode == "sequential" else DEFAULT_MAX_WORKERS

    file_items = [
        (f.filename, f.read())
        for f in uploaded_files
        if f and f.filename
    ]
    if not file_items:
        return render_template("index.html", error="Please select at least one .txt file.")

    total_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(lambda item: process_single_file(item, selected_tasks), file_items))
    total_elapsed = round(time.perf_counter() - total_start, 4)

    return render_template(
        "results.html",
        results=results,
        total_elapsed=total_elapsed,
        mode=mode,
        workers=workers,
        selected_tasks=selected_tasks,
    )


# --- Task A5: Firestore -> BigQuery Pipeline & Reporting ---

@app.route("/pipeline/run", methods=["POST"])
def run_pipeline():
    db = get_firestore_client()
    if db is None:
        return jsonify({"status": "error", "message": "Firestore is not configured."}), 500

    bq = get_bigquery_client()
    table_id = f"{bq.project}.{BQ_DATASET}.{BQ_TABLE}"

    rows = []
    for doc in db.collection("analysis_cache").stream():
        d = doc.to_dict()
        ts = d.get("timestamp")
        analysed_at = ts.isoformat() if hasattr(ts, "isoformat") else datetime.now(timezone.utc).isoformat()
        sl = d.get("sentence_length") or {}
        rows.append(
            {
                "file_hash": d.get("file_hash", doc.id),
                "filename": d.get("filename", "unknown"),
                "analysed_at": analysed_at,
                "mean_sentence_len": float(sl.get("mean", 0.0)),
                "median_sentence_len": float(sl.get("median", 0.0)),
                "stdev_sentence_len": float(sl.get("stdev", 0.0)),
                "top_words_json": json.dumps(d.get("word_freq", [])[:10]),
            }
        )

    if not rows:
        return jsonify({"status": "ok", "rows_loaded": 0, "message": "No cached records in Firestore."}), 200

    from google.cloud import bigquery

    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        schema=[
            bigquery.SchemaField("file_hash", "STRING"),
            bigquery.SchemaField("filename", "STRING"),
            bigquery.SchemaField("analysed_at", "TIMESTAMP"),
            bigquery.SchemaField("mean_sentence_len", "FLOAT"),
            bigquery.SchemaField("median_sentence_len", "FLOAT"),
            bigquery.SchemaField("stdev_sentence_len", "FLOAT"),
            bigquery.SchemaField("top_words_json", "STRING"),
        ],
    )
    job = bq.load_table_from_json(rows, table_id, job_config=job_config)
    job.result()

    return jsonify({"status": "ok", "rows_loaded": len(rows), "table": table_id}), 200


@app.route("/report", methods=["GET"])
def report():
    try:
        bq = get_bigquery_client()
        table_id = f"`{bq.project}.{BQ_DATASET}.{BQ_TABLE}`"

        summary_sql = f"""
            SELECT
                COUNT(*) AS total_files,
                ROUND(AVG(mean_sentence_len), 2) AS avg_sentence_len,
                ROUND(MAX(mean_sentence_len), 2) AS max_sentence_len
            FROM {table_id}
        """
        summary_row = list(bq.query(summary_sql).result())[0]

        recent_sql = f"""
            SELECT filename, mean_sentence_len, median_sentence_len, stdev_sentence_len, analysed_at
            FROM {table_id}
            ORDER BY analysed_at DESC
            LIMIT 10
        """
        recent_rows = [dict(row) for row in bq.query(recent_sql).result()]

        return render_template(
            "report.html",
            total_files=summary_row.total_files or 0,
            avg_sentence_len=summary_row.avg_sentence_len or 0.0,
            max_sentence_len=summary_row.max_sentence_len or 0.0,
            recent_rows=recent_rows,
            error=None,
        )
    except Exception as exc:
        return render_template(
            "report.html",
            total_files=0,
            avg_sentence_len=0.0,
            max_sentence_len=0.0,
            recent_rows=[],
            error=str(exc),
        )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=True)
