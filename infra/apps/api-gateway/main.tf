# Service-coupled infra for api-gateway.
# Receives container_image URI + tag from CI (output of `pants package`).

terraform {
  required_version = ">= 1.5"
}

variable "container_image" {
  description = "Full container image URI including tag (e.g. registry/api-gateway:sha-abc123)"
  type        = string
}

# Example placeholder:
# resource "aws_ecs_service" "api_gateway" {
#   task_definition = aws_ecs_task_definition.api_gateway.arn
#   ...
# }
