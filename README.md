# Project Template

一个基于 FastAPI + React 的全栈管理后台模板。

这个版本已经移除了原有专用自动化业务、远程终端、工作队列和桌面客户端能力，保留了适合继续二次开发的基础模块：

- 用户认证与登录
- API 令牌访问
- 用户管理
- 角色与权限管理
- 登录记录
- 系统设置
- 通用首页概览

## 本地启动

1. 复制环境变量模板

```bash
cp .env.local.example .env
```

2. 启动后端

```bash
cd backend
uv sync
uv run fastapi dev app/main.py
```

3. 启动前端

```bash
cd frontend
pnpm install
pnpm dev
```

## 默认账号

- 用户名：`admin`
- 密码：`admin123`

首次启动时会自动初始化管理员角色与超级管理员账号。

## API 调用

模板内置了 API 文档和 API 令牌能力：

- Swagger UI：`/docs`
- OpenAPI JSON：`/api/v1/openapi.json`
- 可在前端“API 令牌”页面创建长期 Bearer Token，适合脚本和第三方系统调用

## 模板化建议

- 在 `backend/app/api/main.py` 中继续挂载你的业务路由
- 在 `backend/app/roles/models.py` 中扩展权限点
- 在 `frontend/src/components/Sidebar/AppSidebar.tsx` 中添加导航入口
- 在 `frontend/src/routes/_layout` 中增加你的页面

## 部署

项目仍保留了通用 Docker 和远程部署脚本，默认镜像名已经改为模板命名：

- `template-backend`
- `template-frontend`
- `project-template-deploy.tar.gz`

如需继续裁剪部署流程，可从 `scripts/` 目录按需精简。
