# Docker Environment for Pants

Build the dev container:

```bash
docker build -t myorg/pants-env -f docker/pants-env/Dockerfile .
```

Run Pants inside the container:

```bash
docker run --rm -v "$PWD":/workspace -w /workspace myorg/pants-env pants test ::
```

This image provides the same Pants + Python + uv + Terraform environment used in CI.
It is separate from the runtime service images built under `services/*/`.
