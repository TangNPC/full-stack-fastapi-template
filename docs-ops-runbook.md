# Xbot Server Ops Runbook

## 1. First-time deployment

### Local machine

Build images locally:

```bash
bash scripts/build-local-images.sh .env
```

Export runtime images:

```bash
bash scripts/export-local-images.sh .env release/xbot-images.tar.gz
```

Package deployment files:

```bash
bash scripts/package-deploy.sh
```

Upload both files to the server:

```bash
scp release/xbot_server_fastapi_deploy.tar.gz root@YOUR_SERVER_IP:/opt/fastapi_xbot/
scp release/xbot-images.tar.gz root@YOUR_SERVER_IP:/opt/fastapi_xbot/
```

### Server

Extract deploy package:

```bash
cd /opt/fastapi_xbot
tar -xzf xbot_server_fastapi_deploy.tar.gz
```

Create production env:

```bash
cp .env.production.example .env
vim .env
```

Required production values:

```env
ENVIRONMENT=production
DOMAIN=heytang.com
STACK_NAME=xbot

PROJECT_NAME=XbotProject

SECRET_KEY=your_real_secret_key
JWT_SECRET_KEY=your_real_jwt_secret
STORAGE_SECRET_KEY=your_real_storage_secret

FIRST_SUPERUSER=admin
FIRST_SUPERUSER_PASSWORD=your_real_admin_password

POSTGRES_SERVER=db
POSTGRES_PORT=5432
POSTGRES_DB=app
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_real_db_password
DATABASE_URL=postgresql://postgres:your_real_db_password@db:5432/app

FRONTEND_HOST=https://dashboard.heytang.com
BACKEND_CORS_ORIGINS=https://dashboard.heytang.com,https://api.heytang.com

APP_TIMEZONE=Asia/Shanghai
WINROBOT_SSL_VERIFY=false

DOCKER_IMAGE_BACKEND=xbot-backend
DOCKER_IMAGE_FRONTEND=xbot-frontend
TAG=latest

POSTGRES_IMAGE=docker.m.daocloud.io/postgres:18
REDIS_IMAGE=docker.m.daocloud.io/redis:7
ADMINER_IMAGE=docker.m.daocloud.io/library/adminer:latest

SMTP_HOST=
SMTP_USER=
SMTP_PASSWORD=
EMAILS_FROM_EMAIL=
SENTRY_DSN=
```

Load images and start the stack:

```bash
bash scripts/server-load-and-up.sh .env /opt/fastapi_xbot/xbot-images.tar.gz
```

Check status:

```bash
docker compose --env-file .env -f compose.yml ps
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 prestart
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 backend
docker compose --env-file .env -f compose.yml logs --no-color --tail=100 frontend
```

## 2. Start Traefik

Upload Traefik compose file:

```bash
scp compose.traefik.yml root@YOUR_SERVER_IP:/opt/traefik-public/
```

Server setup:

```bash
mkdir -p /opt/traefik-public
cd /opt/traefik-public
docker network create traefik-public
export USERNAME=admin
export PASSWORD='your_traefik_password'
export HASHED_PASSWORD=$(openssl passwd -apr1 "$PASSWORD")
export DOMAIN=heytang.com
export EMAIL='your_real_email@example.com'
docker compose -f compose.traefik.yml up -d
```

Check Traefik:

```bash
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker logs --tail=200 $(docker ps --format '{{.Names}}' | grep traefik)
```

## 3. Update only frontend

### Local machine

Rebuild local images:

```bash
bash scripts/build-local-images.sh .env
```

Export only the frontend image:

```bash
docker save xbot-frontend:latest | gzip > release/xbot-frontend-only.tar.gz
```

Upload:

```bash
scp release/xbot-frontend-only.tar.gz root@YOUR_SERVER_IP:/opt/fastapi_xbot/
```

### Server

Load and recreate frontend only:

```bash
docker load -i /opt/fastapi_xbot/xbot-frontend-only.tar.gz
cd /opt/fastapi_xbot
docker compose --env-file .env -f compose.yml up -d --no-build --force-recreate frontend
```

Check frontend:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=100 frontend
```

## 4. Update only backend

### Local machine

Rebuild local images:

```bash
bash scripts/build-local-images.sh .env
```

Export only the backend image:

```bash
docker save xbot-backend:latest | gzip > release/xbot-backend-only.tar.gz
```

Upload:

```bash
scp release/xbot-backend-only.tar.gz root@YOUR_SERVER_IP:/opt/fastapi_xbot/
```

### Server

Load and recreate backend-related containers:

```bash
docker load -i /opt/fastapi_xbot/xbot-backend-only.tar.gz
cd /opt/fastapi_xbot
docker compose --env-file .env -f compose.yml up -d --no-build --force-recreate prestart backend
```

Check backend:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 prestart
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 backend
```

Use this path when you changed any backend permission logic, such as:

- role permission enforcement
- menu/profile permission calculation
- health check / prestart behavior

## 5. Update the full stack

### Local machine

```bash
bash scripts/build-local-images.sh .env
bash scripts/export-local-images.sh .env release/xbot-images.tar.gz
bash scripts/package-deploy.sh
scp release/xbot_server_fastapi_deploy.tar.gz root@YOUR_SERVER_IP:/opt/fastapi_xbot/
scp release/xbot-images.tar.gz root@YOUR_SERVER_IP:/opt/fastapi_xbot/
```

### Server

```bash
cd /opt/fastapi_xbot
tar -xzf xbot_server_fastapi_deploy.tar.gz
bash scripts/server-load-and-up.sh .env /opt/fastapi_xbot/xbot-images.tar.gz
```

## 6. Common commands

View status:

```bash
docker compose --env-file .env -f compose.yml ps
```

Stop stack:

```bash
docker compose --env-file .env -f compose.yml down
```

Stop stack and remove volumes:

```bash
docker compose --env-file .env -f compose.yml down -v
```

Backend logs:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 backend
```

Prestart logs:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 prestart
```

Frontend logs:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=100 frontend
```

Database logs:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=200 db
```

Refresh backend and frontend after loading new images:

```bash
docker compose --env-file .env -f compose.yml up -d --no-build --force-recreate prestart backend frontend
```

## 7. Permission troubleshooting

If a user sees a menu or page they should not have:

1. Check the user's actual permissions from the backend:

```bash
docker compose --env-file .env -f compose.yml logs --no-color --tail=100 backend
```

2. Re-login in the browser.
Reason: the frontend reads permissions from `/api/v1/auth/profile`, and old browser state can make you think the role change did not apply.

3. Check whether the user is marked `is_staff`.
Important: after the latest fix, `is_staff` is no longer treated as full permission access. Real access should come from the assigned role permissions.

4. If you changed frontend permission display only:

```bash
docker load -i /opt/fastapi_xbot/xbot-frontend-only.tar.gz
docker compose --env-file .env -f compose.yml up -d --no-build --force-recreate frontend
```

5. If you changed backend permission logic:

```bash
docker load -i /opt/fastapi_xbot/xbot-backend-only.tar.gz
docker compose --env-file .env -f compose.yml up -d --no-build --force-recreate prestart backend
```

## 8. Final verification

Expected URLs:

- Frontend: `https://dashboard.heytang.com`
- API docs: `https://api.heytang.com/docs`
- Health check: `https://api.heytang.com/api/v1/utils/health-check/`
- Traefik dashboard: `https://traefik.heytang.com`

Windows client WebSocket URL:

```text
wss://api.heytang.com/api/v1/ws
```
