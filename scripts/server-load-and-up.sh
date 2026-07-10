#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env}"
IMAGE_ARCHIVE="${2:-${ROOT_DIR}/release/template-images.tar.gz}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker not found in PATH"
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "env file not found: ${ENV_FILE}"
  exit 1
fi

if [[ ! -f "${IMAGE_ARCHIVE}" ]]; then
  echo "image archive not found: ${IMAGE_ARCHIVE}"
  exit 1
fi

docker network create traefik-public >/dev/null 2>&1 || true

echo "Loading images from ${IMAGE_ARCHIVE}..."
gzip -dc "${IMAGE_ARCHIVE}" | docker load

echo "Starting stack without rebuilding custom images..."
docker compose --env-file "${ENV_FILE}" -f "${ROOT_DIR}/compose.yml" up -d --no-build --force-recreate

echo "Stack started."

