# Service-coupled infra for worker.

terraform {
  required_version = ">= 1.5"
}

variable "container_image" {
  description = "Full container image URI including tag"
  type        = string
}
