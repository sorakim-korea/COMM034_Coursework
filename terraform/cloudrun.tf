# ============================================================
# 1. Analyzer Service
# ============================================================

module "analyzer" {
  source = "./modules/cloud_run"

  name            = "${var.prefix}-analyzer"
  region          = var.region
  image           = local.application_image
  service_account = google_service_account.accounts["analyzer"].email

  concurrency   = 1
  max_instances = var.max_instances

  environment_variables = {
    USE_FIRESTORE = "false"
  }

  depends_on = [
    terraform_data.build_images,
    google_service_account_iam_member.deployer
  ]
}

# ============================================================
# 2. Frontend-to-Analyzer Authentication
# ============================================================

resource "google_cloud_run_v2_service_iam_member" "worker_invoker" {
  location = var.region
  name     = module.analyzer.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.accounts["frontend"].email}"
}

# ============================================================
# 3. Frontend Service
# ============================================================

module "frontend" {
  source = "./modules/cloud_run"

  name            = "${var.prefix}-frontend"
  region          = var.region
  image           = local.application_image
  service_account = google_service_account.accounts["frontend"].email

  concurrency   = 80
  max_instances = var.max_instances

  environment_variables = {
    WORKER_URL           = "${module.analyzer.url}/analyse"
    WORKER_AUDIENCE      = module.analyzer.url
    MAX_WORKERS          = "5"
    USE_FIRESTORE        = "true"
    GOOGLE_CLOUD_PROJECT = var.project_id
    FIRESTORE_DATABASE   = google_firestore_database.cache.name
    BQ_DATASET           = google_bigquery_dataset.warehouse.dataset_id
    BQ_TABLE             = google_bigquery_table.analysis_results.table_id
    BQ_LOCATION          = var.region
  }

  depends_on = [
    google_cloud_run_v2_service_iam_member.worker_invoker,
    google_project_iam_member.frontend_firestore,
    google_project_iam_member.bigquery_job_user,
    google_bigquery_dataset_iam_member.frontend_reader
  ]
}

# Allow the deployment user to access the frontend

resource "google_cloud_run_v2_service_iam_member" "frontend_user" {
  location = var.region
  name     = module.frontend.name
  role     = "roles/run.invoker"
  member   = "user:${var.deployer_email}"
}

# Optional public frontend access

resource "google_cloud_run_v2_service_iam_member" "frontend_public" {
  count = var.frontend_public ? 1 : 0

  location = var.region
  name     = module.frontend.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# ============================================================
# 4. Warehouse Transfer Job
# ============================================================

resource "google_cloud_run_v2_job" "warehouse" {
  name     = "${var.prefix}-transfer"
  location = var.region

  deletion_protection = false

  template {
    task_count  = 1
    parallelism = 1

    template {
      service_account = google_service_account.accounts["warehouse"].email
      timeout         = "600s"
      max_retries     = 3

      containers {
        image = local.warehouse_image

        resources {
          limits = {
            cpu    = "1"
            memory = "512Mi"
          }
        }

        env {
          name  = "GOOGLE_CLOUD_PROJECT"
          value = var.project_id
        }

        env {
          name  = "FIRESTORE_DATABASE"
          value = google_firestore_database.cache.name
        }

        env {
          name  = "BQ_DATASET"
          value = google_bigquery_dataset.warehouse.dataset_id
        }

        env {
          name  = "BQ_TABLE"
          value = google_bigquery_table.analysis_results.table_id
        }

        env {
          name  = "BQ_LOCATION"
          value = var.region
        }
      }
    }
  }

  depends_on = [
    terraform_data.build_images,
    google_service_account_iam_member.deployer,
    google_project_iam_member.warehouse_firestore,
    google_project_iam_member.bigquery_job_user,
    google_bigquery_dataset_iam_member.warehouse_writer
  ]
}