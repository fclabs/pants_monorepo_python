# Composite stack — composes other infra via modules or remote state.

terraform {
  required_version = ">= 1.5"
}

# Example: reference the network stack
# module "network" {
#   source = "../network"
# }
#
# Or use terraform_remote_state to read another stack's outputs.
