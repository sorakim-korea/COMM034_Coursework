import os
import time
from concurrent.futures import ThreadPoolExecutor
from google.auth.transport.requests import Request
from google.oauth2 import id_token

import requests
from flask import Flask, jsonify, render_template, request

from analyzer import analyse_text

app = Flask(__name__)

# Environment configuration
WORKER_URL = os.environ.get("WORKER_URL", "").strip()
DEFAULT_MAX_WORKERS = int(os.environ.get("MAX_WORKERS", "5"))
WORKER_AUDIENCE = os.environ.get("WORKER_AUDIENCE", "").strip()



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


# --- Task A3: Single File Processing ---

def process_single_file(
    file_item: tuple[str, bytes],
    selected_tasks: list[str]
) -> dict:
    """Process a single text file and measure its execution time."""

    # 1. Extract filename and file content
    filename, file_bytes = file_item
    start = time.perf_counter()

    # 2. Decode file content
    text = file_bytes.decode("utf-8", errors="ignore")

    # 3. Execute selected analysis tasks
    result = run_worker(text, selected_tasks)

    # 4. Return analysis results and execution time
    return {
        "filename": filename,
        "elapsed_sec": round(time.perf_counter() - start, 4),
        "result": result,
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

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(
            executor.map(
                lambda item: process_single_file(item, selected_tasks),
                file_items
            )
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


# --- Application Entry Point ---

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=False)
