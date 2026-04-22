# Monorepo (Pants + Python + Terraform + Docker)

A monorepo using [Pants](https://www.pantsbuild.org/) for build, test, and deploy orchestration.

## Layout

```
services/       Python services — each builds a Docker image
modules/        Shared Python libraries consumed by services
infra/          Terraform stacks (implementation out of scope for this repo)
docker/         Dev container (Pants + toolchain)
3rdparty/       Pants/Pex lockfiles
```

## Quick start

```bash
# Install Pants (if not already)
curl -fsSL https://static.pantsbuild.org/setup/get-pants.sh | bash

# Format, lint, typecheck, test
pants fmt ::
pants lint ::
pants check ::
pants test ::

# Build all service images
pants package services::

# Run a single service locally
cd services/api-gateway
uv sync
uv run uvicorn api_gateway.main:app --reload
```

## Documentation

- [Spec](specs/01-monorepo-pants.md) — architectural baseline
- [services/README.md](services/README.md) — adding new services
- [modules/README.md](modules/README.md) — adding new modules
- [infra/README.md](infra/README.md) — adding new infra stacks
- [docker/README.md](docker/README.md) — dev container usage
