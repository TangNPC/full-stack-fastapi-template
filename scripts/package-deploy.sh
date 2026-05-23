#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RELEASE_DIR="${ROOT_DIR}/release"
OUTPUT_NAME="${1:-xbot_server_fastapi_deploy.tar.gz}"
OUTPUT_PATH="${RELEASE_DIR}/${OUTPUT_NAME}"

mkdir -p "${RELEASE_DIR}"
rm -f "${OUTPUT_PATH}"

tar \
  --exclude=.git \
  --exclude=.venv \
  --exclude=__pycache__ \
  --exclude=.pytest_cache \
  --exclude=.mypy_cache \
  --exclude=.ruff_cache \
  --exclude=node_modules \
  --exclude=frontend/node_modules \
  --exclude=frontend/dist \
  --exclude='*.db' \
  --exclude='.env.local' \
  --exclude='.env.development.local' \
  --exclude='.env.test.local' \
  --exclude='.env.production.local' \
  --exclude=.env \
  --exclude=frontend/.env \
  --exclude='*.tar' \
  --exclude='*.tar.gz' \
  --exclude='*.zip' \
  --exclude='client/.config_rebuild.json' \
  --exclude=release \
  -czf "${OUTPUT_PATH}" \
  -C "${ROOT_DIR}" \
  .

echo "Created: ${OUTPUT_PATH}"
ls -lh "${OUTPUT_PATH}"
