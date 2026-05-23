#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env}"
OUTPUT_PATH="${2:-${ROOT_DIR}/release/xbot-images.tar.gz}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker not found in PATH"
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "env file not found: ${ENV_FILE}"
  exit 1
fi

set -a
source "${ENV_FILE}"
set +a

BACKEND_IMAGE="${DOCKER_IMAGE_BACKEND:-xbot-backend}:${TAG:-latest}"
FRONTEND_IMAGE="${DOCKER_IMAGE_FRONTEND:-xbot-frontend}:${TAG:-latest}"
POSTGRES_IMAGE="${POSTGRES_IMAGE:-postgres:18}"
ADMINER_IMAGE="${ADMINER_IMAGE:-adminer:latest}"
IMAGES=(
  "${BACKEND_IMAGE}"
  "${FRONTEND_IMAGE}"
  "${POSTGRES_IMAGE}"
  "${ADMINER_IMAGE}"
)

mkdir -p "$(dirname "${OUTPUT_PATH}")"
rm -f "${OUTPUT_PATH}"

echo "Exporting images:"
for image in "${IMAGES[@]}"; do
  echo "  - ${image}"
done

docker save "${IMAGES[@]}" | gzip > "${OUTPUT_PATH}"

echo "Created: ${OUTPUT_PATH}"
ls -lh "${OUTPUT_PATH}"
