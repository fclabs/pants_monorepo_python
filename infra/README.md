# Infrastructure

Terraform stacks live under `infra/`. Implementation details (state backend, provider config, apply workflow) are **out of scope** for the monorepo spec — document those in your infra/platform runbook.

## Layout

```
infra/
├── _bootstrap/       Org-level resources (state bucket, CI IAM, etc.)
├── network/          Independent infra (VPC, subnets, NAT)
├── apps/
│   ├── api-gateway/  Service-coupled infra (receives image tag from CI)
│   └── worker/
└── composite/        Composes other stacks via modules or remote state
```

## Adding a new stack

1. Choose a path: `infra/apps/<service>/` for service-coupled, `infra/<name>/` for independent.
2. Add `main.tf` (and `variables.tf`, `outputs.tf` as needed).
3. Add a `BUILD` file (placeholder or Pants shell/terraform targets).
4. If service-coupled, accept `container_image` as an input variable — CI passes the image URI + tag after `pants package`.

## Relationship to services

Infra does **not** import Python. It receives **strings** (image tag, region) from CI. The image tag is produced by `pants package services/<name>:<name>-image` followed by `docker push`.
