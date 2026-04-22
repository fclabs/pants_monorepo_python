FROM python:3.12-slim

ARG PANTS_VERSION=2.24.0
ARG UV_VERSION=0.6.0
ARG TERRAFORM_VERSION=1.9.8

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl git unzip ca-certificates \
  && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /usr/local/bin/uv

# Install Terraform (optional — remove if not needed)
RUN curl -fsSL "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_$(dpkg --print-architecture).zip" -o tf.zip \
  && unzip tf.zip -d /usr/local/bin \
  && rm tf.zip

# Install Pants via bootstrap
RUN curl -fsSL https://static.pantsbuild.org/setup/get-pants.sh | bash \
  && mv ~/bin/pants /usr/local/bin/pants

ENV PANTS_VERSION=${PANTS_VERSION}

WORKDIR /workspace

CMD ["bash"]
