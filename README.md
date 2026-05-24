# Xbot Server FastAPI

Xbot 是一个面向远程终端管理和任务调度的全栈项目，包含：

- FastAPI 后端 API
- React + Vite 管理后台
- WebSocket 终端连接与远程下发能力
- 应用任务、工作队列、角色权限、异地账号管理
- 一个独立的 Windows 客户端脚本 `client/xbot_client.py`

这个仓库已经不是原始 `full-stack-fastapi-template` 的示例站点，实际业务围绕“终端接入、远程执行、执行日志、队列调度”展开。

## 技术栈

- 后端：FastAPI、SQLModel、Pydantic、Alembic、PostgreSQL
- 前端：React 19、TypeScript、Vite、TanStack Router、TanStack Query、Tailwind CSS、shadcn/ui
- 通信：REST API + WebSocket
- 开发与部署：Docker Compose

## 主要功能

- 用户登录、资料维护、修改密码
- 用户管理、角色管理、权限控制
- 终端令牌管理
- 远程终端在线状态查看
- 远程任务下发、执行记录、日志查看
- 应用任务管理
- 工作队列与队列项管理
- 异地账号管理
- 仪表盘统计
- WinRobot / ShadowBot 相关导入与调用接口

## 目录结构

```text
.
├── backend/               # FastAPI 后端
├── frontend/              # React 管理后台
├── scripts/               # 顶层辅助脚本
├── compose.yml            # 基础容器编排
├── compose.override.yml   # 本地开发覆盖配置
├── development.md         # 开发说明
└── client/                # Windows 客户端与本地配置
```

## 快速启动

### 1. 准备环境文件

本地开发和线上部署不要共用同一套环境变量。

- 本地开发：复制 `.env.local.example` 为 `.env`
- 线上部署：服务器上单独维护 `.env`，本地只保留非敏感的 `.env.deploy`

如果你在本地开发，项目根目录可以先使用这类最小可用配置：

```env
DOMAIN=localhost
STACK_NAME=xbot
ENVIRONMENT=local

PROJECT_NAME=XbotProject
SECRET_KEY=changeme_secret_key
JWT_SECRET_KEY=
STORAGE_SECRET_KEY=

FIRST_SUPERUSER=admin
FIRST_SUPERUSER_EMAIL=admin@xbot.local
FIRST_SUPERUSER_PASSWORD=admin123

POSTGRES_SERVER=db
POSTGRES_PORT=5432
POSTGRES_DB=app
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

DATABASE_URL=postgresql://postgres:postgres@db:5432/app

FRONTEND_HOST=http://localhost:5173
BACKEND_CORS_ORIGINS=http://localhost:5173
VITE_API_URL=http://localhost:8000
```

说明：

- Docker 环境下，后端连库地址通常是 `db:5432`
- 如果你在宿主机本地运行后端，`DATABASE_URL` 需要改成 `localhost:5432`
- `compose.override.yml` 将前端容器映射到 `5173`
- 本地开发时不要把 `VITE_API_URL` 指到线上，否则你会看到“本地后端 + 线上前端 API”的混合状态

### 2. Docker 方式启动整套环境

在项目根目录运行：

```bash
docker compose watch
```

启动后可访问：

- 前端：`http://localhost:5173`
- 后端：`http://localhost:8000`
- Swagger：`http://localhost:8000/docs`
- Adminer：`http://localhost:8080`
- MailCatcher：`http://localhost:1080`
- Traefik 控制台：`http://localhost:8090`

### 3. 分开本地开发

如果你想前后端分开运行，常见方式是：

1. 用 Docker 启动数据库和附属服务
2. 本地启动后端
3. 本地启动前端

先启动基础服务：

```bash
docker compose up -d db adminer mailcatcher
```

然后本地启动后端：

```bash
cd backend
uv sync
source .venv/bin/activate
fastapi dev app/main.py
```

再本地启动前端：

```bash
cd frontend
bun install
bun run dev
```

如果你走仓库根目录 workspace 脚本，也可以直接：

```bash
pnpm install
pnpm dev
```

此时通常访问：

- 前端：`http://localhost:5173`
- 后端：`http://localhost:8000`

## 后端核心模块

后端入口：

- `backend/app/main.py`
- `backend/app/api/main.py`

核心路由模块：

- `auth`：认证与个人资料
- `users`：用户管理
- `roles`：角色与权限
- `apps`：应用任务
- `terminal-tokens`：终端令牌
- `work-queues`：工作队列
- `yd-accounts`：异地账号
- `dashboard`：统计信息
- `winrobot`：外部机器人/应用导入相关接口
- `ws`：WebSocket、远程下发、执行日志、在线终端

## 前端页面概览

主要页面位于 `frontend/src/routes`：

- `login` / `signup` / `recover-password`
- `admin`
- `roles`
- `apps`
- `remote`
- `work-queue`
- `yd-accounts`
- `settings`
- `system-settings`

## 常用命令

顶层：

```bash
docker compose watch
bash scripts/generate-client.sh
bash scripts/test.sh
bash scripts/deploy-remote.sh .env.deploy root@YOUR_SERVER_IP /opt/fastapi_xbot .env
```

远程部署补充：

- 全量部署：`bash scripts/deploy-remote.sh .env.deploy root@YOUR_SERVER_IP /opt/fastapi_xbot .env`
- 只部署前端：`DEPLOY_MODE=frontend bash scripts/deploy-remote.sh .env.deploy root@YOUR_SERVER_IP`
- 只部署后端：`DEPLOY_MODE=backend bash scripts/deploy-remote.sh .env.deploy root@YOUR_SERVER_IP`
- 如果不想每次都传服务器参数，可以复制 `scripts/deploy-remote.env.example` 为 `scripts/deploy-remote.env`，填好默认值后直接执行 `bash scripts/deploy-remote.sh`
- 默认不会上传本地 env 覆盖服务器上的 `.env`。只有在显式设置 `SYNC_REMOTE_ENV=1` 时才会同步。

后端：

```bash
cd backend
uv sync
fastapi dev app/main.py
bash scripts/test.sh
```

前端：

```bash
cd frontend
bun install
bun run dev
bun run build
bun run test
```

或者在仓库根目录执行：

```bash
pnpm install
pnpm dev
pnpm test
```

## OpenAPI Client 生成

当前项目使用后端 OpenAPI schema 生成前端客户端。后端接口变更后，执行：

```bash
bash scripts/generate-client.sh
```

该脚本会：

1. 从后端导出 OpenAPI JSON
2. 写入 `frontend/openapi.json`
3. 重新生成前端客户端
4. 执行前端 lint

## 测试

后端测试：

```bash
cd backend
bash scripts/test.sh
```

整仓集成测试：

```bash
bash scripts/test.sh
```

前端 E2E：

```bash
cd frontend
bun run test
```

## 相关文档

- [backend/README.md](./backend/README.md)
- [frontend/README.md](./frontend/README.md)
- [development.md](./development.md)
- [deployment.md](./deployment.md)

## License

MIT
