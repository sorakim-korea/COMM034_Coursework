"""
Task A4: Firestore Caching
Cache analysis results using SHA-256 content hashing.
"""

import hashlib
from functools import lru_cache

from google.cloud import firestore
from google.api_core.exceptions import Conflict


COLLECTION_NAME = "analysis_cache"


# ============================================================
# 1. Firestore Connection
# ============================================================

@lru_cache(maxsize=1)
def get_firestore_client():
    """Initialise and reuse the Firestore client."""
    return firestore.Client()


# ============================================================
# 2. File Content Hashing
# ============================================================

def generate_file_hash(file_bytes: bytes) -> str:
    """Generate a SHA-256 hash from the original file content."""
    return hashlib.sha256(file_bytes).hexdigest()


# ============================================================
# 3. Cache Lookup
# ============================================================

def get_cached_result(file_hash: str) -> dict | None:
    """Retrieve previously cached analysis results."""

    db = get_firestore_client()

    document = db.collection(COLLECTION_NAME).document(file_hash)
    snapshot = document.get()

    if not snapshot.exists:
        return None

    data = snapshot.to_dict()
    result = data["result"]

    # Restore the original analysis result format
    for task in ["word_freq", "sentence_start"]:
        result[task] = [
            [item["word"], item["count"]]
            for item in result[task]
        ]

    return result


# ============================================================
# 4. Cache Storage
# ============================================================

def save_cached_result(
    file_hash: str,
    filename: str,
    result: dict
) -> None:
    """Store analysis results in Firestore."""

    db = get_firestore_client()
    document = db.collection(COLLECTION_NAME).document(file_hash)

    # Convert nested lists into Firestore-compatible arrays
    stored_result = {
        "word_freq": [
            {"word": word, "count": count}
            for word, count in result["word_freq"]
        ],
        "sentence_start": [
            {"word": word, "count": count}
            for word, count in result["sentence_start"]
        ],
        "sentence_length": result["sentence_length"]
    }

    data = {
        "file_hash": file_hash,
        "filename": filename,
        "result": stored_result,
        "created_at": firestore.SERVER_TIMESTAMP
    }

    # Preserve the original filename and creation timestamp
    try:
        document.create(data)
    except Conflict:
        # Another request has already created the document
        pass