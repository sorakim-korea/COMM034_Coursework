output "frontend_url" {
  description = "Frontend application URL"
  value       = module.frontend.url
}

output "analyzer_url" {
  description = "Analyzer service URL"
  value       = module.analyzer.url
}

output "report_url" {
  description = "Data warehouse reporting URL"
  value       = "${module.frontend.url}/report"
}

output "firestore_database" {
  value = google_firestore_database.cache.name
}

output "bigquery_table" {
  value = "${var.project_id}.${google_bigquery_dataset.warehouse.dataset_id}.${google_bigquery_table.analysis_results.table_id}"
}

output "warehouse_job" {
  value = google_cloud_run_v2_job.warehouse.name
}

output "scheduler_job" {
  value = google_cloud_scheduler_job.warehouse_scheduler.name
}

output "artifact_registry" {
  value = google_artifact_registry_repository.images.repository_id
}

output "build_bucket" {
  value = google_storage_bucket.build_storage.name
}