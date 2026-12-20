#!/bin/bash
# Runs once, when the server first starts.
set -euo pipefail

dnf install -y docker
systemctl enable --now docker

plugins=/usr/local/lib/docker/cli-plugins
mkdir -p "$plugins"
curl -fsSL --retry 5 -o "$plugins/docker-compose" \
  https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64
echo "cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359  $plugins/docker-compose" | sha256sum -c
chmod +x "$plugins/docker-compose"

# Passwords are made here, so they never appear in Terraform or GitHub.
mkdir -p /opt/shopstack
umask 077
cat > /opt/shopstack/.env <<ENV
POSTGRES_PASSWORD=$(openssl rand -hex 32)
JWT_SECRET=$(openssl rand -hex 32)
GRAFANA_PASSWORD=$(openssl rand -hex 32)
HTTP_PORT=80
API_IMAGE=
ENV
