resource "google_storage_bucket" "build_storage" {
  name     = "${var.project_id}-${var.prefix}-build"
  location = var.region

  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  lifecycle_rule {
    condition {
      age = 7
    }

    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "${var.prefix}-images"
  description   = "COMM034 A6 container images"
  format        = "DOCKER"

  depends_on = [google_project_service.apis]
}