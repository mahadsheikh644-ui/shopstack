#!/bin/bash
# Runs in GitHub Actions: sends the config files to the server and starts the release there.
# Needs IMAGE and INSTANCE_ID.
set -euo pipefail
cd "$(dirname "$0")/.."

files=$(tar -cz compose.yml deploy scripts/release.sh | base64 -w0)
parameters=$(jq -n --arg files "$files" --arg image "$IMAGE" '{
  commands: [
    "set -eu",
    "cloud-init status --wait >/dev/null || true",
    "cd /opt/shopstack",
    "echo \($files) | base64 -d | tar -xz --no-same-owner",
    "bash scripts/release.sh \($image)"
  ],
  executionTimeout: ["900"]
}')

id=$(aws ssm send-command --instance-ids "$INSTANCE_ID" --document-name AWS-RunShellScript \
  --parameters "$parameters" --query Command.CommandId --output text)

status=Pending
for _ in $(seq 100); do
  sleep 10
  status=$(aws ssm get-command-invocation --command-id "$id" --instance-id "$INSTANCE_ID" \
    --query Status --output text || echo Pending)
  case $status in Pending | InProgress | Delayed) ;; *) break ;; esac
done

aws ssm get-command-invocation --command-id "$id" --instance-id "$INSTANCE_ID" \
  --query '[StandardOutputContent,StandardErrorContent]' --output text
echo "Deployment: $status"
[ "$status" = Success ]
