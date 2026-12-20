import os
import time
from concurrent.futures import ThreadPoolExecutor
from google.auth.transport.requests import Request
from google.oauth2 import id_token

import requests
from flask import Flask, jsonify, render_template, request

from analyzer import analyse_text, extract_words

from threading import Lock

from google.cloud import bigquery

from cache import (
    generate_file_hash,
    get_cached_result,
    save_cached_result,
    record_cache_hit
)

app = Flask(__name__)

# Environment configuration
WORKER_URL = os.environ.get("WORKER_URL", "").strip()
DEFAULT_MAX_WORKERS = int(os.environ.get("MAX_WORKERS", "5"))
WORKER_AUDIENCE = os.environ.get("WORKER_AUDIENCE", "").strip()
# Task A4: Cache configuration
USE_FIRESTORE = os.environ.get(
    "USE_FIRESTORE", "false"
).lower() == "true"

ALL_TASKS = [
    "word_freq",
    "sentence_start",
    "sentence_length"
]
# BigQuery configuration (A5/A6)
BQ_PROJECT = os.getenv(
    "GOOGLE_CLOUD_PROJECT",
    "comm034-coursework-517320"
)

BQ_DATASET = os.getenv(
    "BQ_DATASET",
    "comm034_coursework"
)

BQ_TABLE = os.getenv(
    "BQ_TABLE",
    "analysis_results"
)

BQ_LOCATION = os.getenv(
    "BQ_LOCATION",
    "europe-west2"
)

BQ_TABLE_ID = f"{BQ_PROJECT}.{BQ_DATASET}.{BQ_TABLE}"

def get_bq_client():
    return bigquery.Client(
        project=BQ_PROJECT,
        location=BQ_LOCATION
    )

# --- Task A3: Worker Communication ---
# --- Task A3: Authenticated Worker Communication ---
def run_worker(text: str, selected_tasks: list[str]) -> dict:
    """Execute text analysis locally or through Cloud Run."""

    # 1. Check remote worker configuration
    if WORKER_URL:

        headers = {}

        # 2. Obtain an identity token for Cloud Run authentication
        if WORKER_AUDIENCE:
            token = id_token.fetch_id_token(
                Request(),
                WORKER_AUDIENCE
            )

            headers["Authorization"] = f"Bearer {token}"

        # 3. Send an authenticated analysis request
        response = requests.post(
            WORKER_URL,
            json={
                "text": text,
                "tasks": selected_tasks
            },
            headers=headers,
            timeout=60
        )

        # 4. Validate and return the worker response
        response.raise_for_status()

        return response.json()

    # 5. Execute local analysis when no worker is configured
    return analyse_text(text, selected_tasks)


# --- Task A4-A5: Single File Processing with Caching ---

def process_single_file(
    file_item: tuple[str, bytes],
    selected_tasks: list[str]
) -> dict:
    """Process a text file and record reporting metadata."""

    # 1. Extract filename and file content
    filename, file_bytes = file_item
    start = time.perf_counter()

    cache_status = "DISABLED"

    # 2. Check whether Firestore caching is enabled
    if USE_FIRESTORE:

        # Generate a content-based hash
        file_hash = generate_file_hash(file_bytes)

        # Calculate the total word count
        text = file_bytes.decode("utf-8", errors="ignore")
        word_count = len(extract_words(text))

        # Retrieve previously cached results
        result = get_cached_result(file_hash)

        if result is not None:

            # Cache hit: skip worker execution
            cache_status = "HIT"

            # Record cache retrieval performance (Task A5)
            cache_time_ms = (
                time.perf_counter() - start
            ) * 1000

            record_cache_hit(
                file_hash,
                word_count,
                cache_time_ms
            )

        else:

            # Cache miss: execute all analyses
            cache_status = "MISS"

            result = run_worker(text, ALL_TASKS)

            # Record fresh analysis performance (Task A5)
            analysis_time_ms = (
                time.perf_counter() - start
            ) * 1000

            # Store analysis results and reporting metadata
            save_cached_result(
                file_hash,
                filename,
                result,
                word_count,
                analysis_time_ms
            )

    else:

        # Execute selected analyses without caching
        text = file_bytes.decode("utf-8", errors="ignore")
        result = run_worker(text, selected_tasks)

    # 3. Return only the selected analysis results
    filtered_result = {
        task: result[task]
        for task in selected_tasks
    }

    # 4. Return analysis results and execution time
    return {
        "filename": filename,
        "elapsed_sec": round(time.perf_counter() - start, 4),
        "cache_status": cache_status,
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



# --- Task A3: Parallel Multi-file Processing ---

@app.route("/", methods=["GET", "POST"])
def index():
    """Handle multiple file uploads and display analysis results."""

    # 1. Display the upload page
    if request.method == "GET":
        return render_template("index.html")

    # 2. Retrieve uploaded files and selected analysis tasks
    uploaded_files = request.files.getlist("files")
    selected_tasks = request.form.getlist("tasks")

    if not selected_tasks:
        return render_template(
            "index.html",
            error="Please select at least one analysis task."
        )

    if any(task not in ALL_TASKS for task in selected_tasks):
        return render_template(
            "index.html",
            error="Invalid analysis task selected."
        )

    # 3. Configure the processing mode
    mode = request.form.get("mode", "parallel")
    workers = 1 if mode == "sequential" else DEFAULT_MAX_WORKERS

    # 4. Prepare and validate uploaded files
    file_items = [
        (f.filename, f.read())
        for f in uploaded_files
        if f and f.filename
    ]

    if not file_items:
        return render_template(
            "index.html",
            error="Please select at least one .txt file."
        )

    if any(not filename.lower().endswith(".txt")
           for filename, _ in file_items):
        return render_template(
            "index.html",
            error="Only .txt files are supported."
        )

    # 5. Execute file analysis
    total_start = time.perf_counter()

    # Prevent duplicate analysis within the same upload batch
    file_locks = {}

    if USE_FIRESTORE:
        for _, file_bytes in file_items:
            file_hash = generate_file_hash(file_bytes)

            if file_hash not in file_locks:
                file_locks[file_hash] = Lock()

    def process_file(item):

        if USE_FIRESTORE:
            file_hash = generate_file_hash(item[1])

            with file_locks[file_hash]:
                return process_single_file(item, selected_tasks)

        return process_single_file(item, selected_tasks)

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(
            executor.map(process_file, file_items)
        )

    # 6. Calculate total processing time
    total_elapsed = round(time.perf_counter() - total_start, 4)

    # 7. Display analysis results
    return render_template(
        "results.html",
        results=results,
        total_elapsed=total_elapsed,
        mode=mode,
        workers=workers,
        selected_tasks=selected_tasks,
    )

# --- Task A5: Data Warehouse Reporting ---

@app.route("/report", methods=["GET"])
def report():
    client = get_bq_client()

    # Section 1: Analysis Overview
    total_query = f"""
        SELECT COUNT(DISTINCT file_hash) AS total_files
        FROM `{BQ_TABLE_ID}`
    """

    recent_query = f"""
        SELECT filename, created_at
        FROM `{BQ_TABLE_ID}`
        ORDER BY created_at DESC
        LIMIT 3
    """

    # Section 2: Word Count Statistics
    word_count_query = f"""
        SELECT
            ARRAY_AGG(
                STRUCT(filename, word_count)
                ORDER BY word_count DESC, filename
                LIMIT 1
            )[SAFE_OFFSET(0)] AS max_file,

            ARRAY_AGG(
                STRUCT(filename, word_count)
                ORDER BY word_count ASC, filename
                LIMIT 1
            )[SAFE_OFFSET(0)] AS min_file,

            ROUND(AVG(word_count), 2) AS avg_word_count

        FROM `{BQ_TABLE_ID}`
        WHERE word_count IS NOT NULL
    """

    # Section 3: Analysis Performance and Throughput
    performance_query = f"""
        SELECT
            filename,
            word_count,
            ROUND(analysis_time_ms, 2) AS analysis_time_ms,
            ROUND(
                SAFE_DIVIDE(word_count * 1000.0, analysis_time_ms),
                2
            ) AS throughput
        FROM `{BQ_TABLE_ID}`
        WHERE word_count IS NOT NULL
            AND analysis_time_ms > 0
        ORDER BY word_count ASC
    """

    # Execute BigQuery queries
    total_files = next(iter(client.query(total_query).result())).total_files

    recent_files = [
        dict(row) for row in client.query(recent_query).result()
    ]

    word_stats = dict(
        next(iter(client.query(word_count_query).result()))
    )

    performance = [
        dict(row) for row in client.query(performance_query).result()
    ]

    return render_template(
        "report.html",
        total_files=total_files,
        recent_files=recent_files,
        word_stats=word_stats,
        performance=performance
    )

# --- Application Entry Point ---

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=False)
