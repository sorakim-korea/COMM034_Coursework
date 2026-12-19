import os
from google.cloud import firestore, bigquery


# ============================================================
# 1. Configuration
# ============================================================

PROJECT_ID = os.getenv(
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

BQ_LOCATION = "europe-west2"
COLLECTION_NAME = "analysis_cache"

TABLE_ID = f"{PROJECT_ID}.{BQ_DATASET}.{BQ_TABLE}"


# ============================================================
# 2. Extract and Transform
# ============================================================

def extract_metadata(db):
    """Extract reporting metadata from Firestore."""

    records = []

    for document in db.collection(COLLECTION_NAME).stream():

        data = document.to_dict()

        records.append({
            "file_hash": document.id,
            "filename": data["filename"],
            "word_count": data.get("word_count"),
            "analysis_time_ms": data.get("analysis_time_ms"),
            "cache_hit_count": data.get("cache_hit_count"),
            "cache_time_total_ms": data.get("cache_time_total_ms"),
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at")
        })

    return records


# ============================================================
# 3. Load into BigQuery
# ============================================================

def load_metadata(client, records):
    """Insert new records and update changed records."""

    if not records:
        print("No records found in Firestore.")
        return

    query = f"""
        MERGE `{TABLE_ID}` AS target
        USING UNNEST(@records) AS source

        ON target.file_hash = source.file_hash

        WHEN MATCHED AND (
            source.updated_at > target.updated_at
            OR (
                target.updated_at IS NULL
                AND source.updated_at IS NOT NULL
            )
        )
        THEN UPDATE SET
            filename = source.filename,
            word_count = source.word_count,
            analysis_time_ms = source.analysis_time_ms,
            cache_hit_count = source.cache_hit_count,
            cache_time_total_ms = source.cache_time_total_ms,
            created_at = source.created_at,
            updated_at = source.updated_at,
            transferred_at = CURRENT_TIMESTAMP()

        WHEN NOT MATCHED THEN
        INSERT (
            file_hash,
            filename,
            word_count,
            analysis_time_ms,
            cache_hit_count,
            cache_time_total_ms,
            created_at,
            updated_at,
            transferred_at
        )
        VALUES (
            source.file_hash,
            source.filename,
            source.word_count,
            source.analysis_time_ms,
            source.cache_hit_count,
            source.cache_time_total_ms,
            source.created_at,
            source.updated_at,
            CURRENT_TIMESTAMP()
        )
    """

    field_types = {
        "file_hash": "STRING",
        "filename": "STRING",
        "word_count": "INT64",
        "analysis_time_ms": "FLOAT64",
        "cache_hit_count": "INT64",
        "cache_time_total_ms": "FLOAT64",
        "created_at": "TIMESTAMP",
        "updated_at": "TIMESTAMP"
    }

    parameters = [
        bigquery.StructQueryParameter(
            None,
            *[
                bigquery.ScalarQueryParameter(
                    name, field_type, record[name]
                )
                for name, field_type in field_types.items()
            ]
        )
        for record in records
    ]

    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter(
                "records", "STRUCT", parameters
            )
        ]
    )

    job = client.query(
        query,
        job_config=job_config,
        location=BQ_LOCATION
    )

    job.result()

    print(f"Source records: {len(records)}")
    print(f"Affected rows: {job.num_dml_affected_rows}")


# ============================================================
# 4. Pipeline Execution
# ============================================================

def main():
    """Execute the Firestore-to-BigQuery pipeline."""

    print("Starting data warehouse transfer...")

    db = firestore.Client(project=PROJECT_ID)
    client = bigquery.Client(project=PROJECT_ID)

    records = extract_metadata(db)

    load_metadata(client, records)

    print("Data warehouse transfer completed.")


if __name__ == "__main__":
    main()
