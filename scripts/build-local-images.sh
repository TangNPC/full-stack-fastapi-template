#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${1:-${ROOT_DIR}/.env}"
DEPLOY_MODE="${2:-full}"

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
PYTHON_IMAGE="${PYTHON_IMAGE:-docker.m.daocloud.io/library/python:3.10-slim}"
UV_IMAGE="${UV_IMAGE:-ghcr.nju.edu.cn/astral-sh/uv:0.9.26}"
UV_INDEX_URL="${UV_INDEX_URL:-https://mirrors.aliyun.com/pypi/simple}"
BUN_IMAGE="${BUN_IMAGE:-docker.m.daocloud.io/oven/bun:1}"
BUN_REGISTRY="${BUN_REGISTRY:-https://registry.npmmirror.com}"
NGINX_IMAGE="${NGINX_IMAGE:-docker.m.daocloud.io/library/nginx:alpine}"

if [[ -n "${VITE_API_URL:-}" ]]; then
  FRONTEND_API_URL="${VITE_API_URL}"
elif [[ -n "${DOMAIN:-}" ]]; then
  FRONTEND_API_URL="https://api.${DOMAIN}"
else
  echo "missing VITE_API_URL or DOMAIN in ${ENV_FILE}"
  exit 1
fi

echo "Using env file: ${ENV_FILE}"
echo "Backend image: ${BACKEND_IMAGE}"
echo "Frontend image: ${FRONTEND_IMAGE}"
echo "Frontend API URL: ${FRONTEND_API_URL}"

build_backend() {
  local python_image="$1"
  local uv_image="$2"
  docker build \
    -f "${ROOT_DIR}/backend/Dockerfile" \
    -t "${BACKEND_IMAGE}" \
    --build-arg "PYTHON_IMAGE=${python_image}" \
    --build-arg "UV_IMAGE=${uv_image}" \
    --build-arg "UV_INDEX_URL=${UV_INDEX_URL}" \
    "${ROOT_DIR}"
}

if [[ "${DEPLOY_MODE}" == "full" || "${DEPLOY_MODE}" == "app" || "${DEPLOY_MODE}" == "backend" ]]; then
  echo "Building backend image..."
  if ! build_backend "${PYTHON_IMAGE}" "${UV_IMAGE}"; then
    echo "Primary backend base images failed, retrying with public defaults..."
    build_backend "python:3.10-slim" "ghcr.io/astral-sh/uv:0.9.26"
  fi
fi

build_frontend() {
  local bun_image="$1"
  local nginx_image="$2"
  docker build \
    -f "${ROOT_DIR}/frontend/Dockerfile" \
    -t "${FRONTEND_IMAGE}" \
    --build-arg "BUN_IMAGE=${bun_image}" \
    --build-arg "BUN_REGISTRY=${BUN_REGISTRY}" \
    --build-arg "NGINX_IMAGE=${nginx_image}" \
    --build-arg "VITE_API_URL=${FRONTEND_API_URL}" \
    "${ROOT_DIR}"
}

if [[ "${DEPLOY_MODE}" == "full" || "${DEPLOY_MODE}" == "app" || "${DEPLOY_MODE}" == "frontend" ]]; then
  echo "Building frontend image..."
  if ! build_frontend "${BUN_IMAGE}" "${NGINX_IMAGE}"; then
    echo "Primary frontend base images failed, retrying with Docker Hub defaults..."
    build_frontend "oven/bun:1" "nginx:alpine"
  fi
fi

echo "Local image build completed for mode: ${DEPLOY_MODE}"

