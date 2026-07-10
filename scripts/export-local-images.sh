#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env}"
OUTPUT_PATH="${2:-${ROOT_DIR}/release/template-images.tar.gz}"
DEPLOY_MODE="${3:-full}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker not found in PATH"
  exit 1
fi

if ! docker version >/dev/null 2>&1; then
  cat <<'EOF'
docker is present in PATH but not usable from this shell.
If you are running inside WSL, enable Docker Desktop WSL integration for this distro.
Docker Desktop -> Settings -> Resources -> WSL Integration -> enable this distro
EOF
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "env file not found: ${ENV_FILE}"
  exit 1
fi

case "${DEPLOY_MODE}" in
  full|app|backend|frontend)
    ;;
  *)
    echo "invalid deploy mode: ${DEPLOY_MODE}"
    echo "expected one of: full, app, backend, frontend"
    exit 1
    ;;
esac

set -a
source "${ENV_FILE}"
set +a

BACKEND_IMAGE="${DOCKER_IMAGE_BACKEND:-template-backend}:${TAG:-latest}"
FRONTEND_IMAGE="${DOCKER_IMAGE_FRONTEND:-template-frontend}:${TAG:-latest}"
POSTGRES_IMAGE="${POSTGRES_IMAGE:-docker.m.daocloud.io/postgres:18}"
REDIS_IMAGE="${REDIS_IMAGE:-docker.m.daocloud.io/redis:7}"
ADMINER_IMAGE="${ADMINER_IMAGE:-docker.m.daocloud.io/library/adminer:latest}"
case "${DEPLOY_MODE}" in
  full)
    IMAGES=(
      "${BACKEND_IMAGE}"
      "${FRONTEND_IMAGE}"
      "${POSTGRES_IMAGE}"
      "${REDIS_IMAGE}"
      "${ADMINER_IMAGE}"
    )
    ;;
  app)
    IMAGES=(
      "${BACKEND_IMAGE}"
      "${FRONTEND_IMAGE}"
    )
    ;;
  backend)
    IMAGES=("${BACKEND_IMAGE}")
    ;;
  frontend)
    IMAGES=("${FRONTEND_IMAGE}")
    ;;
esac

mkdir -p "$(dirname "${OUTPUT_PATH}")"
rm -f "${OUTPUT_PATH}"

echo "Exporting images for mode: ${DEPLOY_MODE}"
for image in "${IMAGES[@]}"; do
  echo "  - ${image}"
  if ! docker image inspect "${image}" >/dev/null 2>&1; then
    echo "    image not found locally, pulling..."
    docker pull "${image}"
  fi
done

docker save "${IMAGES[@]}" | gzip > "${OUTPUT_PATH}"

echo "Created: ${OUTPUT_PATH}"
ls -lh "${OUTPUT_PATH}"

