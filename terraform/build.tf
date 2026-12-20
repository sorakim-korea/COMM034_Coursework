locals {
  source_dir = abspath("${path.module}/..")

  build_files = sort(concat(
    [
      "app.py",
      "analyzer.py",
      "cache.py",
      "warehouse_transfer.py",
      "requirements.txt",
      "Dockerfile",
      "Dockerfile.warehouse",
      "terraform/cloudbuild.yaml",
      "terraform/build.gcloudignore"
    ],
    tolist(fileset(local.source_dir, "templates/**")),
    tolist(fileset(local.source_dir, "static/**"))
  ))

  image_tag = substr(
    sha256(join("", [
      for file in local.build_files :
      filesha256("${local.source_dir}/${file}")
    ])),
    0,
    16
  )

  registry_url = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"

  application_image = "${local.registry_url}/application:${local.image_tag}"
  warehouse_image   = "${local.registry_url}/warehouse:${local.image_tag}"
}

resource "terraform_data" "build_images" {
  triggers_replace = [
    local.image_tag,
    google_artifact_registry_repository.images.id,
    google_storage_bucket.build_storage.name
  ]

  provisioner "local-exec" {
    working_dir = local.source_dir

    command = "gcloud builds submit . --project=${var.project_id} --region=${var.region} --config=terraform/cloudbuild.yaml --ignore-file=terraform/build.gcloudignore --service-account=${google_service_account.accounts["builder"].name} --gcs-source-staging-dir=gs://${google_storage_bucket.build_storage.name}/source --gcs-log-dir=gs://${google_storage_bucket.build_storage.name}/logs --substitutions=_REGION=${var.region},_REPOSITORY=${google_artifact_registry_repository.images.repository_id},_TAG=${local.image_tag}"
  }

  depends_on = [
    google_storage_bucket_iam_member.builder_storage,
    google_artifact_registry_repository_iam_member.builder_writer,
    google_service_account_iam_member.deployer
  ]
}