resource "google_bigquery_dataset" "warehouse" {
  dataset_id  = "${replace(var.prefix, "-", "_")}_warehouse"
  description = "COMM034 A6 analysis metadata warehouse"
  location    = var.region

  delete_contents_on_destroy = true

  depends_on = [google_project_service.apis]
}

resource "google_bigquery_table" "analysis_results" {
  dataset_id = google_bigquery_dataset.warehouse.dataset_id
  table_id   = "analysis_results"

  deletion_protection = false

  schema = jsonencode([
    {
      name = "file_hash"
      type = "STRING"
      mode = "REQUIRED"
    },
    {
      name = "filename"
      type = "STRING"
      mode = "NULLABLE"
    },
    {
      name = "word_count"
      type = "INTEGER"
      mode = "NULLABLE"
    },
    {
      name = "analysis_time_ms"
      type = "FLOAT"
      mode = "NULLABLE"
    },
    {
      name = "created_at"
      type = "TIMESTAMP"
      mode = "NULLABLE"
    },
    {
      name = "updated_at"
      type = "TIMESTAMP"
      mode = "NULLABLE"
    },
    {
      name = "transferred_at"
      type = "TIMESTAMP"
      mode = "NULLABLE"
    }
  ])
}