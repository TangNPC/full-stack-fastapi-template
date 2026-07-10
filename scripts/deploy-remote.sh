#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_CONFIG_FILE="${ROOT_DIR}/scripts/deploy-remote.env"

if [[ -f "${DEFAULT_CONFIG_FILE}" ]]; then
  # shellcheck disable=SC1090
  source "${DEFAULT_CONFIG_FILE}"
fi

DEPLOY_MODE="${DEPLOY_MODE:-full}"
DEFAULT_ENV_FILE="${ROOT_DIR}/.env"
if [[ -f "${ROOT_DIR}/.env.deploy" ]]; then
  DEFAULT_ENV_FILE="${ROOT_DIR}/.env.deploy"
elif [[ -f "${ROOT_DIR}/.env.production" ]]; then
  DEFAULT_ENV_FILE="${ROOT_DIR}/.env.production"
fi
ENV_FILE="${1:-${LOCAL_ENV_FILE:-${DEFAULT_ENV_FILE}}}"
REMOTE_HOST="${2:-${DEPLOY_REMOTE_HOST:-}}"
REMOTE_DIR="${3:-${DEPLOY_REMOTE_DIR:-/opt/project-template}}"
REMOTE_ENV_FILE="${4:-${DEPLOY_REMOTE_ENV_FILE:-.env}}"
PACKAGE_NAME="${5:-${DEPLOY_PACKAGE_NAME:-project-template-deploy.tar.gz}}"
IMAGE_ARCHIVE_NAME="${6:-${DEPLOY_IMAGE_ARCHIVE_NAME:-template-images.tar.gz}}"
SYNC_REMOTE_ENV="${SYNC_REMOTE_ENV:-0}"
TRANSFER_TOOL="${DEPLOY_TRANSFER_TOOL:-auto}"
SSH_CIPHER="${DEPLOY_SSH_CIPHER:-aes128-ctr}"
SSH_COMPRESSION="${DEPLOY_SSH_COMPRESSION:-no}"

usage() {
  cat <<'EOF'
Usage:
  DEPLOY_MODE=full|app|frontend|backend bash scripts/deploy-remote.sh [local-env-file] [user@host] [remote-dir] [remote-env-file] [package-name] [image-archive-name]

Examples:
  bash scripts/deploy-remote.sh .env.deploy root@192.168.1.10 /opt/project-template .env
  DEPLOY_MODE=app bash scripts/deploy-remote.sh .env.deploy root@192.168.1.10
  DEPLOY_MODE=frontend bash scripts/deploy-remote.sh .env.deploy root@192.168.1.10
  DEPLOY_MODE=backend bash scripts/deploy-remote.sh

Optional local defaults file:
  scripts/deploy-remote.env
EOF
}

SSH_OPTS=(
  -o "Compression=${SSH_COMPRESSION}"
  -c "${SSH_CIPHER}"
)
REMOTE_RSYNC_AVAILABLE=""
TRANSFER_PROGRESS_INTERVAL="${DEPLOY_PROGRESS_INTERVAL:-5}"

remote_has_rsync() {
  if [[ -n "${REMOTE_RSYNC_AVAILABLE}" ]]; then
    [[ "${REMOTE_RSYNC_AVAILABLE}" == "1" ]]
    return
  fi

  if ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "command -v rsync >/dev/null 2>&1"; then
    REMOTE_RSYNC_AVAILABLE="1"
    return 0
  fi

  REMOTE_RSYNC_AVAILABLE="0"
  return 1
}

format_bytes() {
  local bytes="$1"

  if command -v numfmt >/dev/null 2>&1; then
    numfmt --to=iec --suffix=B "${bytes}"
  else
    echo "${bytes}B"
  fi
}

remote_file_size() {
  local remote_path="$1"
  local partial_path="${2:-}"
  local size

  size="$(ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "
    size=0
    if [ -f '${remote_path}' ]; then
      size=\$(wc -c < '${remote_path}')
    fi
    if [ -n '${partial_path}' ] && [ -f '${partial_path}' ]; then
      partial_size=\$(wc -c < '${partial_path}')
      if [ \"\${partial_size}\" -gt \"\${size}\" ]; then
        size=\${partial_size}
      fi
    fi
    echo \${size}
  " 2>/dev/null || echo 0)"
  size="${size//$'\n'/}"
  size="${size//[[:space:]]/}"

  if [[ "${size}" =~ ^[0-9]+$ ]]; then
    echo "${size}"
  else
    echo "0"
  fi
}

monitor_upload_progress() {
  local pid="$1"
  local remote_path="$2"
  local partial_path="$3"
  local total_bytes="$4"
  local label="$5"
  local last_reported="-1"

  while kill -0 "${pid}" >/dev/null 2>&1; do
    local current_bytes
    local percent

    current_bytes="$(remote_file_size "${remote_path}" "${partial_path}")"
    if [[ "${current_bytes}" != "${last_reported}" ]]; then
      if [[ "${total_bytes}" -gt 0 ]]; then
        percent=$(( current_bytes * 100 / total_bytes ))
      else
        percent=0
      fi

      echo "[upload] ${label}: $(format_bytes "${current_bytes}") / $(format_bytes "${total_bytes}") (${percent}%)"
      last_reported="${current_bytes}"
    fi

    sleep "${TRANSFER_PROGRESS_INTERVAL}"
  done
}

run_transfer() {
  local label="$1"
  local src="$2"
  local remote_path="$3"
  local partial_path="$4"
  shift 4

  local total_bytes
  total_bytes="$(wc -c < "${src}")"

  echo "Starting upload for ${label}: $(format_bytes "${total_bytes}")"

  "$@" &
  local transfer_pid=$!

  monitor_upload_progress "${transfer_pid}" "${remote_path}" "${partial_path}" "${total_bytes}" "${label}" &
  local monitor_pid=$!

  local transfer_status=0
  wait "${transfer_pid}" || transfer_status=$?

  kill "${monitor_pid}" >/dev/null 2>&1 || true
  wait "${monitor_pid}" 2>/dev/null || true

  if [[ "${transfer_status}" -ne 0 ]]; then
    return "${transfer_status}"
  fi

  echo "Completed upload for ${label}: $(format_bytes "$(remote_file_size "${remote_path}" "${partial_path}")")"
}

upload_file() {
  local src="$1"
  local dest_dir="$2"
  local base_name
  local remote_path
  local partial_path

  base_name="$(basename "${src}")"
  remote_path="${dest_dir}/${base_name}"
  partial_path="${dest_dir}/.rsync-partial/${base_name}"

  case "${TRANSFER_TOOL}" in
    auto)
      if command -v rsync >/dev/null 2>&1 && remote_has_rsync; then
        echo "Uploading ${base_name} with rsync (resume supported)"
        run_transfer "${base_name}" "${src}" "${remote_path}" "${partial_path}" \
          rsync -avP --partial-dir=.rsync-partial -e "ssh ${SSH_OPTS[*]}" "${src}" "${REMOTE_HOST}:${dest_dir}/"
      else
        echo "Uploading ${base_name} with scp"
        run_transfer "${base_name}" "${src}" "${remote_path}" "" \
          scp "${SSH_OPTS[@]}" "${src}" "${REMOTE_HOST}:${dest_dir}/"
      fi
      ;;
    rsync)
      if ! command -v rsync >/dev/null 2>&1; then
        echo "rsync not found in PATH"
        exit 1
      fi
      if ! remote_has_rsync; then
        echo "rsync not found on remote host: ${REMOTE_HOST}"
        exit 1
      fi
      echo "Uploading ${base_name} with rsync (resume supported)"
      run_transfer "${base_name}" "${src}" "${remote_path}" "${partial_path}" \
        rsync -avP --partial-dir=.rsync-partial -e "ssh ${SSH_OPTS[*]}" "${src}" "${REMOTE_HOST}:${dest_dir}/"
      ;;
    scp)
      echo "Uploading ${base_name} with scp"
      run_transfer "${base_name}" "${src}" "${remote_path}" "" \
        scp "${SSH_OPTS[@]}" "${src}" "${REMOTE_HOST}:${dest_dir}/"
      ;;
    *)
      echo "invalid DEPLOY_TRANSFER_TOOL: ${TRANSFER_TOOL}"
      echo "expected one of: auto, rsync, scp"
      exit 1
      ;;
  esac
}

case "${DEPLOY_MODE}" in
  full|app|backend|frontend)
    ;;
  *)
    echo "invalid DEPLOY_MODE: ${DEPLOY_MODE}"
    usage
    exit 1
    ;;
esac

if [[ -z "${REMOTE_HOST}" ]]; then
  usage
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "env file not found: ${ENV_FILE}"
  exit 1
fi

set -a
source "${ENV_FILE}"
set +a

if [[ "${ENVIRONMENT:-local}" == "local" ]]; then
  cat <<EOF
Refusing to deploy with a local development env file: ${ENV_FILE}

This usually causes:
- frontend built with VITE_API_URL=http://localhost:8000
- backend CORS only allowing localhost origins

Use a production/staging env file instead, for example:
  bash scripts/deploy-remote.sh .env.deploy
EOF
  exit 1
fi

for cmd in ssh scp bash docker; do
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "${cmd} not found in PATH"
    exit 1
  fi
done

if ! docker version >/dev/null 2>&1; then
  cat <<'EOF'
docker is present in PATH but not usable from this shell.
If you are running inside WSL, enable Docker Desktop WSL integration for this distro.
Docker Desktop -> Settings -> Resources -> WSL Integration -> enable this distro
EOF
  exit 1
fi

RELEASE_DIR="${ROOT_DIR}/release"
mkdir -p "${RELEASE_DIR}"

PACKAGE_PATH="${RELEASE_DIR}/${PACKAGE_NAME}"
IMAGE_ARCHIVE_PATH="${RELEASE_DIR}/${IMAGE_ARCHIVE_NAME}"

echo "Deploy mode: ${DEPLOY_MODE}"
echo "Deploy target: ${REMOTE_HOST}:${REMOTE_DIR}"
echo "Local build env file: ${ENV_FILE}"
echo "Remote env file: ${REMOTE_ENV_FILE}"
echo "Sync remote env: ${SYNC_REMOTE_ENV}"
echo "Transfer tool: ${TRANSFER_TOOL}"
echo "SSH cipher: ${SSH_CIPHER}"
echo "SSH compression: ${SSH_COMPRESSION}"
echo "Progress interval: ${TRANSFER_PROGRESS_INTERVAL}s"

echo "Step 1/4: build local images"
bash "${ROOT_DIR}/scripts/build-local-images.sh" "${ENV_FILE}" "${DEPLOY_MODE}"

if [[ "${DEPLOY_MODE}" == "full" ]]; then
  echo "Step 2/4: export local images and package deployment files"
  bash "${ROOT_DIR}/scripts/export-local-images.sh" "${ENV_FILE}" "${IMAGE_ARCHIVE_PATH}" full
  bash "${ROOT_DIR}/scripts/package-deploy.sh" "${PACKAGE_NAME}"

  echo "Step 3/4: upload package and images"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mkdir -p '${REMOTE_DIR}'"
  upload_file "${PACKAGE_PATH}" "${REMOTE_DIR}"
  upload_file "${IMAGE_ARCHIVE_PATH}" "${REMOTE_DIR}"
  if [[ "${SYNC_REMOTE_ENV}" == "1" ]]; then
    upload_file "${ENV_FILE}" "${REMOTE_DIR}"
    ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mv '${REMOTE_DIR}/$(basename "${ENV_FILE}")' '${REMOTE_DIR}/${REMOTE_ENV_FILE}'"
  fi

  echo "Step 4/4: extract and restart remote stack"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "
    set -euo pipefail
    cd '${REMOTE_DIR}'
    tar -xzf '${PACKAGE_NAME}'
    bash scripts/server-load-and-up.sh '${REMOTE_ENV_FILE}' '${REMOTE_DIR}/${IMAGE_ARCHIVE_NAME}'
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml ps
  "
elif [[ "${DEPLOY_MODE}" == "app" ]]; then
  IMAGE_ARCHIVE_PATH="${RELEASE_DIR}/template-app-only.tar.gz"

  echo "Step 2/4: export backend and frontend images"
  bash "${ROOT_DIR}/scripts/export-local-images.sh" "${ENV_FILE}" "${IMAGE_ARCHIVE_PATH}" app

  echo "Step 3/4: upload app images"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mkdir -p '${REMOTE_DIR}'"
  upload_file "${IMAGE_ARCHIVE_PATH}" "${REMOTE_DIR}"
  if [[ "${SYNC_REMOTE_ENV}" == "1" ]]; then
    upload_file "${ENV_FILE}" "${REMOTE_DIR}"
    ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mv '${REMOTE_DIR}/$(basename "${ENV_FILE}")' '${REMOTE_DIR}/${REMOTE_ENV_FILE}'"
  fi

  echo "Step 4/4: recreate app services on remote"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "
    set -euo pipefail
    cd '${REMOTE_DIR}'
    docker load -i '${REMOTE_DIR}/$(basename "${IMAGE_ARCHIVE_PATH}")'
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml up -d --no-build --force-recreate prestart backend frontend
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml ps prestart backend frontend
  "
elif [[ "${DEPLOY_MODE}" == "frontend" ]]; then
  IMAGE_ARCHIVE_PATH="${RELEASE_DIR}/template-frontend-only.tar.gz"

  echo "Step 2/4: export frontend image"
  bash "${ROOT_DIR}/scripts/export-local-images.sh" "${ENV_FILE}" "${IMAGE_ARCHIVE_PATH}" frontend

  echo "Step 3/4: upload frontend image"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mkdir -p '${REMOTE_DIR}'"
  upload_file "${IMAGE_ARCHIVE_PATH}" "${REMOTE_DIR}"
  if [[ "${SYNC_REMOTE_ENV}" == "1" ]]; then
    upload_file "${ENV_FILE}" "${REMOTE_DIR}"
    ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mv '${REMOTE_DIR}/$(basename "${ENV_FILE}")' '${REMOTE_DIR}/${REMOTE_ENV_FILE}'"
  fi

  echo "Step 4/4: recreate frontend on remote"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "
    set -euo pipefail
    cd '${REMOTE_DIR}'
    docker load -i '${REMOTE_DIR}/$(basename "${IMAGE_ARCHIVE_PATH}")'
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml up -d --no-build --force-recreate frontend
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml ps frontend
  "
else
  IMAGE_ARCHIVE_PATH="${RELEASE_DIR}/template-backend-only.tar.gz"

  echo "Step 2/4: export backend image"
  bash "${ROOT_DIR}/scripts/export-local-images.sh" "${ENV_FILE}" "${IMAGE_ARCHIVE_PATH}" backend

  echo "Step 3/4: upload backend image"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mkdir -p '${REMOTE_DIR}'"
  upload_file "${IMAGE_ARCHIVE_PATH}" "${REMOTE_DIR}"
  if [[ "${SYNC_REMOTE_ENV}" == "1" ]]; then
    upload_file "${ENV_FILE}" "${REMOTE_DIR}"
    ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "mv '${REMOTE_DIR}/$(basename "${ENV_FILE}")' '${REMOTE_DIR}/${REMOTE_ENV_FILE}'"
  fi

  echo "Step 4/4: recreate prestart/backend on remote"
  ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" "
    set -euo pipefail
    cd '${REMOTE_DIR}'
    docker load -i '${REMOTE_DIR}/$(basename "${IMAGE_ARCHIVE_PATH}")'
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml up -d --no-build --force-recreate prestart backend
    docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml ps prestart backend
  "
fi

echo "Remote deploy completed."
echo "Useful follow-up:"
echo "ssh ${REMOTE_HOST} \"cd '${REMOTE_DIR}' && docker compose --env-file '${REMOTE_ENV_FILE}' -f compose.yml logs --no-color --tail=200 prestart backend frontend\""

