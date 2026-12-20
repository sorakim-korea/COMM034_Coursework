resource "google_cloud_run_v2_job_iam_member" "scheduler_invoker" {
  location = var.region
  name     = google_cloud_run_v2_job.warehouse.name
  role     = "roles/run.invoker"

  member = "serviceAccount:${google_service_account.accounts["scheduler"].email}"
}

resource "google_cloud_scheduler_job" "warehouse_scheduler" {
  name             = "${var.prefix}-scheduler"
  description      = "Scheduled Firestore to BigQuery transfer"
  region           = var.region
  schedule         = var.scheduler_cron
  time_zone        = "Etc/UTC"
  attempt_deadline = "180s"


  http_target {
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.region}/jobs/${google_cloud_run_v2_job.warehouse.name}:run"
    http_method = "POST"
    body        = base64encode("{}")

    headers = {
      "Content-Type" = "application/json"
    }

    oauth_token {
      service_account_email = google_service_account.accounts["scheduler"].email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }

  depends_on = [
    google_cloud_run_v2_job_iam_member.scheduler_invoker,
    google_service_account_iam_member.deployer,
    google_project_service.apis
  ]
}