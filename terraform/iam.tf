resource "google_service_account" "accounts" {
  for_each = toset([
    "frontend",
    "analyzer",
    "warehouse",
    "scheduler",
    "builder"
  ])

  account_id   = "${var.prefix}-${each.key}-sa"
  display_name = "COMM034 A6 ${each.key} service account"

  depends_on = [google_project_service.apis]
}

# Allow the deployment user to use A6 service accounts

resource "google_service_account_iam_member" "deployer" {
  for_each = google_service_account.accounts

  service_account_id = each.value.name
  role               = "roles/iam.serviceAccountUser"
  member             = "user:${var.deployer_email}"
}

# Frontend: Firestore read/write access

resource "google_project_iam_member" "frontend_firestore" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.accounts["frontend"].email}"

  condition {
    title      = "A6FrontendDatabase"
    expression = "resource.name == 'projects/${var.project_id}/databases/${google_firestore_database.cache.name}'"
  }
}

# Warehouse: Firestore read access

resource "google_project_iam_member" "warehouse_firestore" {
  project = var.project_id
  role    = "roles/datastore.viewer"
  member  = "serviceAccount:${google_service_account.accounts["warehouse"].email}"

  condition {
    title      = "A6WarehouseDatabase"
    expression = "resource.name == 'projects/${var.project_id}/databases/${google_firestore_database.cache.name}'"
  }
}

# BigQuery query execution permissions

resource "google_project_iam_member" "bigquery_job_user" {
  for_each = toset(["frontend", "warehouse"])

  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.accounts[each.key].email}"
}

# Frontend: Read reporting data

resource "google_bigquery_dataset_iam_member" "frontend_reader" {
  dataset_id = google_bigquery_dataset.warehouse.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.accounts["frontend"].email}"
}

# Warehouse: Write reporting data

resource "google_bigquery_dataset_iam_member" "warehouse_writer" {
  dataset_id = google_bigquery_dataset.warehouse.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.accounts["warehouse"].email}"
}

# Cloud Build: Access to the A6 build bucket

resource "google_storage_bucket_iam_member" "builder_storage" {
  bucket = google_storage_bucket.build_storage.name
  role   = "roles/storage.admin"
  member = "serviceAccount:${google_service_account.accounts["builder"].email}"
}

# Cloud Build: Push container images

resource "google_artifact_registry_repository_iam_member" "builder_writer" {
  location   = var.region
  repository = google_artifact_registry_repository.images.repository_id
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.accounts["builder"].email}"
}