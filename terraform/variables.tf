variable "project_id" {
  description = "Google Cloud project ID"
  type        = string
}

variable "region" {
  description = "Google Cloud deployment region"
  type        = string
  default     = "europe-west2"
}

variable "prefix" {
  description = "Resource naming prefix"
  type        = string
  default     = "comm034-a6"
}

variable "deployer_email" {
  description = "Email of the Google Cloud deployment user"
  type        = string
}

variable "scheduler_cron" {
  description = "Warehouse transfer schedule"
  type        = string
  default     = "0 * * * *"
}

variable "max_instances" {
  description = "Maximum Cloud Run instances per service"
  type        = number
  default     = 5
}

variable "frontend_public" {
  description = "Allow unauthenticated frontend access"
  type        = bool
  default     = false
}