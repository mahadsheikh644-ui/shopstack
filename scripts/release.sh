#!/bin/bash
# Runs on the server: starts the given image, or goes back to the previous one if it fails.
set -euo pipefail
cd /opt/shopstack
image=$1
previous=$(sed -n 's/^API_IMAGE=//p' .env)

start() {
  sed -i "s|^API_IMAGE=.*|API_IMAGE=$1|" .env
  docker compose up -d --no-build --remove-orphans --wait --wait-timeout 300
}

registry=${image%%/*}
region=$(echo "$registry" | cut -d. -f4)
aws ecr get-login-password --region "$region" |
  docker login --username AWS --password-stdin "$registry"
docker pull -q "$image"

if ! start "$image"; then
  docker compose logs --tail 50 migrate api || true
  if [ -n "$previous" ]; then
    echo "Release failed, going back to $previous"
    start "$previous"
  fi
  exit 1
fi

# Pick up changed config files.
docker compose exec -T nginx nginx -s reload
docker compose kill -s HUP prometheus
docker image prune -af --filter "until=168h" >/dev/null
echo "Now running $image"
