# Deploy Checklist

## 1. Prepare environment

Copy the production template and fill in real values:

```bash
cp .env.production.example .env
```

Must change before deployment:

- `DOMAIN`
- `STACK_NAME`
- `SECRET_KEY`
- `JWT_SECRET_KEY`
- `STORAGE_SECRET_KEY`
- `FIRST_SUPERUSER_PASSWORD`
- `POSTGRES_PASSWORD`
- `DATABASE_URL`
- `FRONTEND_HOST`
- `BACKEND_CORS_ORIGINS`

Recommended for servers in mainland China:

- `UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple`
- `BUN_REGISTRY=https://registry.npmmirror.com`

Optional if your server also pulls base images slowly:

- `UV_IMAGE=ghcr.nju.edu.cn/astral-sh/uv:0.9.26`

## 2. Prepare DNS

Create DNS records pointing to your server:

- `dashboard.your-domain.com`
- `api.your-domain.com`

If you use the provided `compose.yml`, it assumes Traefik is already handling HTTPS.

## 3. Prepare server

Install:

- Docker Engine
- Docker Compose

If using Traefik:

```bash
docker network create traefik-public
```

## 4. Copy code to server

Example:

```bash
rsync -av --filter=":- .gitignore" ./ root@your-server:/root/code/app/
```

If your server is low-memory, do not build on the server. Use the local-image flow instead:

```bash
./scripts/build-local-images.sh .env
./scripts/export-local-images.sh .env release/xbot-images.tar.gz
./scripts/package-deploy.sh
```

Then upload both files to the server:

- `release/xbot_server_fastapi_deploy.tar.gz`
- `release/xbot-images.tar.gz`

If `scp` stalls on a large image archive, prefer `rsync` so the upload can resume:

```bash
rsync -avP release/xbot-images.tar.gz root@your-server:/root/code/app/release/
```

Extract the code package on the server, place your real `.env` in the project root, then run:

```bash
./scripts/server-load-and-up.sh .env release/xbot-images.tar.gz
```

## 5. Start services

```bash
cd /root/code/app
docker compose --env-file .env -f compose.yml build
docker compose --env-file .env -f compose.yml up -d
```

For low-memory servers that already loaded local images, use this instead:

```bash
cd /root/code/app
docker compose --env-file .env -f compose.yml up -d --no-build
```

## 6. Verify startup

Check containers:

```bash
docker compose --env-file .env -f compose.yml ps
```

Check logs:

```bash
docker compose --env-file .env -f compose.yml logs -f prestart
docker compose --env-file .env -f compose.yml logs -f backend
docker compose --env-file .env -f compose.yml logs -f frontend
docker compose --env-file .env -f compose.yml logs -f db
```

Expected:

- `prestart` finishes successfully
- `backend` health check becomes healthy
- `frontend` starts normally
- `db` stays healthy

## 7. Verify URLs

- Frontend: `https://dashboard.your-domain.com`
- API docs: `https://api.your-domain.com/docs`
- Health check: `https://api.your-domain.com/api/v1/utils/health-check/`

## 8. Verify WebSocket

The Windows client should use:

```text
wss://api.your-domain.com/api/v1/ws
```

## 9. Common problems

Frontend opens but API fails:

- Check `VITE_API_URL` build arg in `compose.yml`
- Check `FRONTEND_HOST`
- Check `BACKEND_CORS_ORIGINS`

Backend cannot connect to DB:

- Check `POSTGRES_PASSWORD`
- Check `DATABASE_URL`
- Make sure `DATABASE_URL` uses `db:5432`, not `localhost`

Client WebSocket 403 / connect failure:

- Check terminal token is valid
- Check client is using `/api/v1/ws`
- Check `api` domain is reachable from the client machine
