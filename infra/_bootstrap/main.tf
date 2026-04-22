# Bootstrap stack — org-level resources with no app coupling.
# Example: Terraform state bucket, CI runner IAM, etc.
#
# Implementation details (state backend, provider config) are out of scope
# for the monorepo spec — document in your infra runbook.

terraform {
  required_version = ">= 1.5"
}
