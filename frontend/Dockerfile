# Stage 0, "build-stage", based on Bun, to build and compile the frontend
ARG BUN_IMAGE=docker.m.daocloud.io/oven/bun:1
ARG NGINX_IMAGE=docker.m.daocloud.io/library/nginx:alpine
FROM ${BUN_IMAGE} AS build-stage

WORKDIR /app

ARG BUN_REGISTRY=https://registry.npmmirror.com
RUN printf 'registry=%s\n' "${BUN_REGISTRY}" > /root/.npmrc

COPY package.json bun.lock /app/

COPY frontend/package.json /app/frontend/

WORKDIR /app/frontend

RUN bun install

COPY ./frontend /app/frontend
ARG VITE_API_URL

RUN bun run build


# Stage 1, based on Nginx, to have only the compiled app, ready for production with Nginx
FROM ${NGINX_IMAGE}

COPY --from=build-stage /app/frontend/dist/ /usr/share/nginx/html

COPY ./frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY ./frontend/nginx-backend-not-found.conf /etc/nginx/extra-conf.d/backend-not-found.conf
