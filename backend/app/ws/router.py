"""
WebSocket endpoint - replaces Fastify server.
Handles terminal client and admin browser connections.
"""
import json
import os
import uuid
import asyncio
from contextlib import suppress
from asyncio import create_task
import time
from typing import Annotated, Any

import jwt
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from jwt.exceptions import InvalidTokenError
from sqlalchemy import select
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.api.deps import has_permission
from app.auth.models import User
from app.auth.schemas import TokenPayload
from app.core import security
from app.core.config import settings
from app.core.db import AsyncSessionLocal
from app.roles.models import Role, UserProfile
from app.system_settings.service import get_screenshot_jpeg_quality
from app.terminals.models import TerminalToken
from app.executions.client_service import (
    count_client_execution_logs,
    count_client_executions,
    create_client_execution,
    append_execution_logs,
    delete_client_execution,
    finish_client_execution,
    get_client_execution_logs,
    get_latest_running_client_execution,
    list_client_executions,
    search_client_execution_logs,
)
from app.ws.schemas import (
    ClientExecutionLogPublic,
    ClientExecutionLogSearchMatch,
    ClientExecutionLogSearchResponse,
    ClientExecutionLogWindowResponse,
    ClientExecutionListResponse,
    ClientExecutionPublic,
    ClientLogEntry,
    ClientLogsResponse,
    DeleteClientExecutionResponse,
    DispatchCommandIn,
    DispatchCommandResponse,
    KickByTokenIn,
    KickByTokenResponse,
    TerminalClientInfo,
)

router = APIRouter()
RemotePermission = Annotated[object, Depends(has_permission("remote"))]
REDIS_TERMINAL_TTL_SECONDS = 90
REDIS_CHANNEL = "xbot:ws:commands"
PREVIEW_SCREENSHOT_JPEG_QUALITY = 25
PREVIEW_SCREENSHOT_MAX_WIDTH = 480


def _get_result_payload(data: dict) -> dict:
    """Compat with both old/new client result shapes."""
    payload = data.get("data")
    if isinstance(payload, dict):
        return payload
    payload = data.get("payload")
    if isinstance(payload, dict):
        return payload
    return {}


def _parse_execution_id(value: Any) -> int | None:
    try:
        if value in (None, ""):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


async def _websocket_user_has_permission(token: str, permission_key: str) -> bool:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
        if not token_data.sub:
            return False
        user_id = int(token_data.sub)
    except (InvalidTokenError, ValueError):
        return False

    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if not user or not user.is_active:
            return False
        if user.is_superuser:
            return True

        result = await session.execute(
            select(UserProfile).where(UserProfile.user_id == user.id)
        )
        profile = result.scalars().first()
        if not profile or not profile.role_id:
            return False

        role = await session.get(Role, profile.role_id)
        return bool(role and role.permissions.get(permission_key, False))


# In-memory state
class ConnectionManager:
    def __init__(self):
        self.worker_id = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"
        self.redis: Redis | None = None
        self._pubsub_task = None
        # client_id -> WebSocket
        self.clients: dict[str, WebSocket] = {}
        # admin_id -> WebSocket
        self.admins: dict[str, WebSocket] = {}
        # client_id -> client_info
        self.client_info: dict[str, dict[str, Any]] = {}
        # client_id -> list of log entries (max 1000)
        self.log_buffers: dict[str, list[dict]] = {}
        # client_id -> list of execution results
        self.execution_results: dict[str, list[dict]] = {}
        # client_id -> active execution DB id
        self.active_executions: dict[str, int] = {}
        # client_id -> current dispatched app info
        self.pending_apps: dict[str, dict] = {}
        # client_id -> stop request timestamp
        self.stop_requests: dict[str, int] = {}
        # execution ids explicitly stopped from admin console
        self.stopped_execution_ids: set[int] = set()

    async def startup(self):
        if not settings.REDIS_URL:
            return
        self.redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            await self.redis.ping()
            self._pubsub_task = create_task(self._listen_redis_commands())
        except RedisError:
            self.redis = None

    async def shutdown(self):
        if self._pubsub_task:
            self._pubsub_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._pubsub_task
        if self.redis:
            await self.redis.aclose()

    def _terminal_key(self, client_id: str) -> str:
        return f"xbot:terminal:{client_id}"

    def _active_execution_key(self, client_id: str) -> str:
        return f"xbot:active-execution:{client_id}"

    def _stop_request_key(self, client_id: str) -> str:
        return f"xbot:stop-request:{client_id}"

    def _stopped_execution_key(self, execution_id: int) -> str:
        return f"xbot:stopped-execution:{execution_id}"

    def _log_buffer_key(self, client_id: str) -> str:
        return f"xbot:logs:{client_id}"

    async def _set_terminal_info(self, client_id: str, info: dict[str, Any]):
        self.client_info[client_id] = info
        if not self.redis:
            return
        try:
            await self.redis.set(
                self._terminal_key(client_id),
                json.dumps(info, ensure_ascii=False),
                ex=REDIS_TERMINAL_TTL_SECONDS,
            )
        except RedisError:
            pass

    async def _refresh_terminal_info(self, client_id: str, **updates: Any):
        info = self.client_info.get(client_id, {})
        if not info and self.redis:
            info = await self.get_terminal_info(client_id) or {}
        if not info:
            return
        info.update(updates)
        await self._set_terminal_info(client_id, info)

    async def _remove_terminal_info(self, client_id: str):
        self.client_info.pop(client_id, None)
        if self.redis:
            with suppress(RedisError):
                await self.redis.delete(self._terminal_key(client_id))
                await self.redis.delete(self._log_buffer_key(client_id))

    async def set_active_execution(self, client_id: str, execution_id: int):
        self.active_executions[client_id] = execution_id
        if self.redis:
            with suppress(RedisError):
                await self.redis.set(
                    self._active_execution_key(client_id),
                    str(execution_id),
                    ex=3600,
                )

    async def get_active_execution(self, client_id: str | None) -> int | None:
        if not client_id:
            return None
        if client_id in self.active_executions:
            return self.active_executions[client_id]
        if not self.redis:
            return None
        try:
            value = await self.redis.get(self._active_execution_key(client_id))
            return int(value) if value else None
        except (RedisError, TypeError, ValueError):
            return None

    async def pop_active_execution(self, client_id: str | None) -> int | None:
        if not client_id:
            return None
        value = self.active_executions.pop(client_id, None)
        if not self.redis:
            return value
        try:
            redis_value = await self.redis.get(self._active_execution_key(client_id))
            await self.redis.delete(self._active_execution_key(client_id))
            return value if value is not None else int(redis_value) if redis_value else None
        except (RedisError, TypeError, ValueError):
            return value

    async def set_stop_request(self, client_id: str):
        timestamp = int(time.time() * 1000)
        self.stop_requests[client_id] = timestamp
        if self.redis:
            with suppress(RedisError):
                await self.redis.set(self._stop_request_key(client_id), str(timestamp), ex=3600)

    async def get_stop_request(self, client_id: str | None) -> int | None:
        if not client_id:
            return None
        if client_id in self.stop_requests:
            return self.stop_requests[client_id]
        if not self.redis:
            return None
        try:
            value = await self.redis.get(self._stop_request_key(client_id))
            return int(value) if value else None
        except (RedisError, TypeError, ValueError):
            return None

    async def clear_stop_request(self, client_id: str | None):
        if not client_id:
            return
        self.stop_requests.pop(client_id, None)
        if self.redis:
            with suppress(RedisError):
                await self.redis.delete(self._stop_request_key(client_id))

    async def add_stopped_execution(self, execution_id: int):
        self.stopped_execution_ids.add(execution_id)
        if self.redis:
            with suppress(RedisError):
                await self.redis.set(
                    self._stopped_execution_key(execution_id),
                    "1",
                    ex=3600,
                )

    async def consume_stopped_execution(self, execution_id: int | None) -> bool:
        if execution_id is None:
            return False
        local = execution_id in self.stopped_execution_ids
        self.stopped_execution_ids.discard(execution_id)
        if not self.redis:
            return local
        try:
            redis_key = self._stopped_execution_key(execution_id)
            redis_value = await self.redis.get(redis_key)
            await self.redis.delete(redis_key)
            return local or bool(redis_value)
        except RedisError:
            return local

    async def append_log_buffer(self, client_id: str | None, logs: list[Any]):
        if not client_id or not logs:
            return
        buf = self.log_buffers.setdefault(client_id, [])
        normalized = []
        for entry in logs:
            item = {"message": entry} if isinstance(entry, str) else entry
            if not isinstance(item, dict):
                item = {"message": str(item)}
            item["clientId"] = client_id
            normalized.append(item)
            buf.append(item)
        if len(buf) > 1000:
            buf[:] = buf[-1000:]
        if not self.redis:
            return
        try:
            key = self._log_buffer_key(client_id)
            await self.redis.rpush(
                key,
                *[json.dumps(item, ensure_ascii=False) for item in normalized],
            )
            await self.redis.ltrim(key, -1000, -1)
            await self.redis.expire(key, 3600)
        except RedisError:
            pass

    async def get_log_buffer(self, client_id: str) -> list[Any]:
        if self.redis:
            try:
                raw_items = await self.redis.lrange(self._log_buffer_key(client_id), -500, -1)
                logs = []
                for raw in raw_items:
                    try:
                        item = json.loads(raw)
                    except json.JSONDecodeError:
                        item = {"message": raw}
                    logs.append(item)
                return logs
            except RedisError:
                pass
        return self.log_buffers.get(client_id, [])[-500:]

    async def get_terminal_info(self, client_id: str) -> dict[str, Any] | None:
        if client_id in self.client_info:
            return self.client_info[client_id]
        if not self.redis:
            return None
        try:
            raw = await self.redis.get(self._terminal_key(client_id))
            if not raw:
                return None
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except (RedisError, json.JSONDecodeError):
            return None

    async def list_terminal_info(self) -> list[dict[str, Any]]:
        if not self.redis:
            return list(self.client_info.values())
        terminals = []
        try:
            async for key in self.redis.scan_iter("xbot:terminal:*"):
                raw = await self.redis.get(key)
                if not raw:
                    continue
                data = json.loads(raw)
                if isinstance(data, dict):
                    terminals.append(data)
        except (RedisError, json.JSONDecodeError):
            return list(self.client_info.values())
        return terminals

    async def publish_command(self, data: dict[str, Any]) -> bool:
        if not self.redis:
            return False
        try:
            await self.redis.publish(
                REDIS_CHANNEL,
                json.dumps({**data, "originWorkerId": self.worker_id}, ensure_ascii=False),
            )
            return True
        except RedisError:
            return False

    async def publish_to_worker(self, worker_id: str, data: dict[str, Any]) -> bool:
        if worker_id == self.worker_id:
            target = data.get("clientId", "")
            payload = data.get("payload", {})
            if isinstance(target, str) and isinstance(payload, dict):
                return await self.send_to_client_local(target, payload)
            return False
        return await self.publish_command({**data, "workerId": worker_id})

    async def _listen_redis_commands(self):
        if not self.redis:
            return
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(REDIS_CHANNEL)
        try:
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                try:
                    data = json.loads(message.get("data") or "{}")
                except json.JSONDecodeError:
                    continue
                if data.get("type") == "BROADCAST_ADMINS" and data.get("originWorkerId") == self.worker_id:
                    continue
                if data.get("workerId") != self.worker_id:
                    if data.get("type") != "BROADCAST_ADMINS":
                        continue
                if data.get("type") == "SEND_TO_CLIENT":
                    client_id = data.get("clientId", "")
                    payload = data.get("payload", {})
                    if isinstance(client_id, str) and isinstance(payload, dict):
                        await self.send_to_client_local(client_id, payload)
                elif data.get("type") == "BROADCAST_ADMINS":
                    payload = data.get("payload", {})
                    if isinstance(payload, dict):
                        await self.broadcast_to_admins_local(payload)
        finally:
            await pubsub.aclose()

    async def connect(self, ws: WebSocket):
        await ws.accept()

    async def disconnect(self, ws: WebSocket):
        # Remove from clients
        cid = None
        for k, v in list(self.clients.items()):
            if v == ws:
                cid = k
                break
        if cid:
            # A reconnect with the same clientId may already have replaced this
            # socket. In that case, do not let the stale disconnect erase the
            # live connection's in-memory state.
            if self.clients.get(cid) != ws:
                return
            exec_id = await self.pop_active_execution(cid)
            await self.clear_stop_request(cid)
            if exec_id is not None:
                self.stopped_execution_ids.discard(exec_id)
            if exec_id:
                try:
                    async with AsyncSessionLocal() as session:
                        await finish_client_execution(
                            session=session,
                            execution_id=exec_id,
                            status="failed",
                            result_message="Client disconnected before execution completed.",
                        )
                except Exception:
                    pass
            del self.clients[cid]
            await self._remove_terminal_info(cid)
            self.log_buffers.pop(cid, None)
            self.pending_apps.pop(cid, None)
            await self.broadcast_to_admins({"type": "CLIENT_DISCONNECTED", "clientId": cid})
        # Remove from admins
        for k, v in list(self.admins.items()):
            if v == ws:
                del self.admins[k]
                return

    async def broadcast_to_admins_local(self, data: dict):
        msg = json.dumps({**data, "timestamp": int(time.time() * 1000)}, ensure_ascii=False)
        dead = []
        for aid, ws in self.admins.items():
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(aid)
        for aid in dead:
            self.admins.pop(aid, None)

    async def broadcast_to_admins(self, data: dict):
        await self.broadcast_to_admins_local(data)
        if self.redis:
            await self.publish_command({"type": "BROADCAST_ADMINS", "payload": data})

    async def send_to_client_local(self, client_id: str, data: dict) -> bool:
        ws = self.clients.get(client_id)
        if ws:
            try:
                await ws.send_text(json.dumps(data, ensure_ascii=False))
                return True
            except Exception:
                if self.clients.get(client_id) == ws:
                    await self.disconnect(ws)
                return False
        return False

    async def send_to_client(self, client_id: str, data: dict) -> bool:
        if await self.send_to_client_local(client_id, data):
            return True
        info = await self.get_terminal_info(client_id)
        worker_id = info.get("workerId", "") if info else ""
        if worker_id:
            return await self.publish_to_worker(
                worker_id,
                {"type": "SEND_TO_CLIENT", "clientId": client_id, "payload": data},
            )
        return False

    async def verify_token(self, token_value: str, client_id: str = "") -> dict | None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TerminalToken).where(
                    TerminalToken.token == token_value,
                    TerminalToken.is_active == True,
                )
            )
            t = result.scalars().first()
            if not t:
                return None
            if t.bind_machine and client_id and t.bind_machine != client_id:
                return None
            return {"name": t.name, "tokenValue": t.token, "bind_machine": t.bind_machine}
        return None

    async def bind_machine_if_needed(self, token_value: str, client_id: str) -> None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TerminalToken).where(TerminalToken.token == token_value)
            )
            token = result.scalars().first()
            if token and not token.bind_machine:
                token.bind_machine = client_id
                token.last_used_at = None
                session.add(token)
                await session.commit()


manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    role: str | None = None  # "client" or "admin"
    client_id: str | None = None

    try:
        async for raw in websocket.iter_text():
            try:
                data: dict = json.loads(raw)
            except json.JSONDecodeError:
                continue

            msg_type = data.get("type", "")

            if msg_type == "REGISTER":
                # Terminal client registration
                token = data.get("token", "")
                cid = data.get("clientId", "")
                token_info = await manager.verify_token(token, cid)
                if not token_info:
                    await websocket.send_text(json.dumps({
                        "type": "ERROR",
                        "message": "令牌验证失败",
                        "timestamp": int(time.time() * 1000),
                    }))
                    continue

                role = "client"
                client_id = cid
                manager.clients[cid] = websocket
                await manager._set_terminal_info(cid, {
                    "clientId": cid,
                    "clientName": data.get("clientName", ""),
                    "hostname": data.get("hostname", ""),
                    "os": data.get("os", ""),
                    "version": data.get("version", ""),
                    "ip": data.get("ip", ""),
                    "tokenName": token_info["name"],
                    "tokenValue": token_info["tokenValue"],
                    "status": "online",
                    "lastHeartbeat": time.time(),
                    "workerId": manager.worker_id,
                })
                manager.log_buffers.setdefault(cid, [])
                manager.execution_results.setdefault(cid, [])

                # Update bind_machine if not set
                if not token_info.get("bind_machine"):
                    await manager.bind_machine_if_needed(token, cid)

                await websocket.send_text(json.dumps({
                    "type": "REGISTERED",
                    "clientId": cid,
                    "message": "验证成功",
                    "timestamp": int(time.time() * 1000),
                }))

                await manager.broadcast_to_admins({
                    "type": "CLIENT_CONNECTED",
                    "clientId": cid,
                    "tokenName": token_info["name"],
                    "tokenValue": token_info["tokenValue"],
                    "hostname": data.get("hostname", ""),
                    "os": data.get("os", ""),
                    "version": data.get("version", ""),
                })

            elif msg_type == "ADMIN_REGISTER":
                payload = data.get("payload", {})
                admin_token = payload.get("token", "") if isinstance(payload, dict) else ""
                if not await _websocket_user_has_permission(admin_token, "remote"):
                    await websocket.send_text(json.dumps({
                        "type": "ERROR",
                        "message": "无权访问终端管理",
                        "timestamp": int(time.time() * 1000),
                    }))
                    await websocket.close(code=1008)
                    break

                role = "admin"
                client_id = data.get("clientId", "")
                manager.admins[client_id] = websocket

                # Send current client list
                clients_list = [
                    info for info in await manager.list_terminal_info()
                    # 返回所有已注册客户端，不按 status 过滤（与旧项目行为一致）
                ]
                await websocket.send_text(json.dumps({
                    "type": "ADMIN_REGISTERED",
                    "clientId": client_id,
                    "timestamp": int(time.time() * 1000),
                }))
                await websocket.send_text(json.dumps({
                    "type": "CLIENT_LIST",
                    "data": clients_list,
                    "timestamp": int(time.time() * 1000),
                }))

            elif msg_type == "HEARTBEAT":
                if client_id:
                    await manager._refresh_terminal_info(client_id, lastHeartbeat=time.time())
                await websocket.send_text(json.dumps({
                    "type": "HEARTBEAT_ACK",
                    "timestamp": int(time.time() * 1000),
                }))

            elif msg_type == "CMD_START" and role == "admin":
                # Admin dispatches command to a terminal
                target = data.get("clientId", "")
                payload = data.get("data", {})
                app_id = payload.get("appId", "")
                app_name = payload.get("appName", "")
                client_info = await manager.get_terminal_info(target) or {}
                client_name = client_info.get("clientName", "") or client_info.get("hostname", "") or target

                # Create DB execution record
                try:
                    async with AsyncSessionLocal() as session:
                        execution = await create_client_execution(
                            session=session,
                            client_id=target,
                            client_name=client_name,
                            app_id=app_id,
                            app_name=app_name,
                            params=payload.get("params"),
                        )
                        await manager.set_active_execution(target, execution.id)
                        manager.pending_apps[target] = {
                            "app_id": app_id,
                            "app_name": app_name,
                        }
                        await manager.clear_stop_request(target)
                        payload["executionId"] = str(execution.id)
                except Exception:
                    pass  # DB write failure shouldn't block the command

                await manager.send_to_client(target, {
                    "type": "CMD_START",
                    "data": payload,
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type in {"CMD_RESULT", "COMMAND_RESULT"} and role == "client":
                result_data = _get_result_payload(data)
                exec_id = _parse_execution_id(result_data.get("executionId"))
                if exec_id is None:
                    exec_id = await manager.get_active_execution(client_id)
                manager.pending_apps.pop(client_id, None)
                await manager.clear_stop_request(client_id)
                success = result_data.get("success", False)
                result_msg = str(result_data.get("output", ""))[:2000]
                try:
                    async with AsyncSessionLocal() as session:
                        if exec_id is None and client_id:
                            latest_running = await get_latest_running_client_execution(session, client_id)
                            if latest_running:
                                exec_id = latest_running.id
                        active_exec_id = await manager.get_active_execution(client_id)
                        if active_exec_id == exec_id:
                            await manager.pop_active_execution(client_id)
                        if exec_id:
                            was_stopped = await manager.consume_stopped_execution(exec_id)
                            if was_stopped:
                                success = False
                                result_msg = "Execution was stopped manually from the admin console."
                            await finish_client_execution(
                                session=session,
                                execution_id=exec_id,
                                status="success" if success else "failed",
                                result_message=result_msg,
                            )
                except Exception:
                    pass
                await manager.broadcast_to_admins({
                    "type": "CMD_RESULT",
                    "clientId": client_id,
                    "data": result_data,
                })

            elif msg_type == "LOG" and role == "client":
                # Real-time broadcast only — LOG_SYNC handles buffer
                if client_id:
                    await manager._refresh_terminal_info(client_id, lastLogTime=time.time())
                # Persist single log to active execution
                exec_id = await manager.get_active_execution(client_id)
                msg = data.get("message", "")
                await manager.append_log_buffer(client_id, [{
                    "timestamp": int(time.time() * 1000),
                    "level": data.get("level", "info"),
                    "message": msg,
                    "clientId": client_id,
                }])
                if exec_id:
                    try:
                        async with AsyncSessionLocal() as session:
                            await append_execution_logs(session, exec_id, [msg])
                    except Exception:
                        pass
                await manager.broadcast_to_admins({
                    "type": "LOG",
                    "clientId": client_id,
                    "data": {
                        "timestamp": int(time.time() * 1000),
                        "level": data.get("level", "info"),
                        "message": data.get("message", ""),
                        "clientId": client_id,
                    },
                })

            elif msg_type == "LOG_SYNC" and role == "client":
                # Bulk log sync from terminal
                if client_id:
                    await manager._refresh_terminal_info(client_id, lastLogTime=time.time())
                logs = data.get("logs", [])
                await manager.append_log_buffer(client_id, logs)

                # Persist log strings to DB
                exec_id = await manager.get_active_execution(client_id)
                if exec_id:
                    messages = [
                        e.get("message", "") if isinstance(e, dict) else str(e)
                        for e in logs[-200:]
                    ]
                    try:
                        async with AsyncSessionLocal() as session:
                            await append_execution_logs(session, exec_id, messages)
                    except Exception:
                        pass

                await manager.broadcast_to_admins({
                    "type": "LOG_SYNC",
                    "clientId": client_id,
                    "data": logs[-200:],  # send last 200 to avoid flooding
                })

            elif msg_type == "EXECUTION_RESULT" and role == "client":
                result = data.get("data", {})
                results = manager.execution_results.setdefault(client_id, [])
                results.append(result)
                await manager.broadcast_to_admins({
                    "type": "EXECUTION_RESULT",
                    "clientId": client_id,
                    "data": result,
                })

            elif msg_type == "STOP_CLIENT" and role == "admin":
                target = data.get("clientId", "")
                await manager.set_stop_request(target)
                active_exec_id = await manager.get_active_execution(target)
                if active_exec_id is not None:
                    await manager.add_stopped_execution(active_exec_id)
                await manager.send_to_client(target, {
                    "type": "STOP_CLIENT",
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "REQUEST_TOKEN" and role == "admin":
                target = data.get("clientId", "")
                if not target:
                    await websocket.send_text(json.dumps({
                        "type": "ERROR",
                        "message": "clientId 不能为空",
                        "timestamp": int(time.time() * 1000),
                    }))
                else:
                    sent = await manager.send_to_client(target, {
                        "type": "REQUEST_TOKEN",
                        "requestId": data.get("requestId", ""),
                        "timestamp": int(time.time() * 1000),
                    })
                    if not sent:
                        await websocket.send_text(json.dumps({
                            "type": "ERROR",
                            "message": "终端不在线",
                            "timestamp": int(time.time() * 1000),
                        }))

            elif msg_type == "REQUEST_SCREENSHOT" and role == "admin":
                target = data.get("clientId", "")
                request_id = data.get("requestId", "")
                profile = data.get("profile", "detail")
                is_preview = str(profile or "").lower() == "preview"
                requested_quality = data.get("jpegQuality")
                requested_max_width = data.get("maxWidth")
                if not target:
                    await websocket.send_text(json.dumps({
                        "type": "SCREENSHOT_RESPONSE",
                        "clientId": "",
                        "requestId": request_id,
                        "payload": {
                            "success": False,
                            "error": "clientId 不能为空",
                        },
                        "timestamp": int(time.time() * 1000),
                    }))
                else:
                    async with AsyncSessionLocal() as session:
                        jpeg_quality = await get_screenshot_jpeg_quality(session)
                    if is_preview and requested_quality is None:
                        jpeg_quality = PREVIEW_SCREENSHOT_JPEG_QUALITY
                    try:
                        if requested_quality is not None:
                            jpeg_quality = max(1, min(100, int(requested_quality)))
                    except (TypeError, ValueError):
                        pass
                    max_width = None
                    try:
                        if requested_max_width is not None:
                            max_width = max(1, int(requested_max_width))
                    except (TypeError, ValueError):
                        max_width = None
                    if is_preview and max_width is None:
                        max_width = PREVIEW_SCREENSHOT_MAX_WIDTH
                    screenshot_request = {
                        "type": "REQUEST_SCREENSHOT",
                        "requestId": request_id,
                        "profile": profile,
                        "jpegQuality": jpeg_quality,
                        "timestamp": int(time.time() * 1000),
                    }
                    if max_width:
                        screenshot_request["maxWidth"] = max_width
                    sent = await manager.send_to_client(target, {
                        **screenshot_request,
                    })
                    if not sent:
                        await websocket.send_text(json.dumps({
                            "type": "SCREENSHOT_RESPONSE",
                            "clientId": target,
                            "requestId": request_id,
                            "payload": {
                                "success": False,
                                "error": "终端不在线",
                            },
                            "timestamp": int(time.time() * 1000),
                        }))

            elif msg_type == "TOKEN_RESPONSE" and role == "client":
                payload = data.get("payload", {})
                await manager.broadcast_to_admins({
                    "type": "TOKEN_RESPONSE",
                    "clientId": client_id,
                    "token": payload.get("token", "") if isinstance(payload, dict) else "",
                    "requestId": data.get("requestId", ""),
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "SCREENSHOT_RESPONSE" and role == "client":
                payload = data.get("payload", {})
                await manager.broadcast_to_admins({
                    "type": "SCREENSHOT_RESPONSE",
                    "clientId": client_id,
                    "requestId": data.get("requestId", ""),
                    "payload": payload if isinstance(payload, dict) else {},
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "REMOTE_POINTER" and role == "admin":
                target = data.get("clientId", "")
                request_id = data.get("requestId", "")
                if not target:
                    await websocket.send_text(json.dumps({
                        "type": "REMOTE_POINTER_RESULT",
                        "clientId": "",
                        "requestId": request_id,
                        "payload": {
                            "success": False,
                            "error": "clientId 不能为空",
                        },
                        "timestamp": int(time.time() * 1000),
                    }))
                else:
                    sent = await manager.send_to_client(target, {
                        "type": "REMOTE_POINTER",
                        "requestId": request_id,
                        "action": data.get("action", "click"),
                        "button": data.get("button", "left"),
                        "x": data.get("x", 0),
                        "y": data.get("y", 0),
                        "timestamp": int(time.time() * 1000),
                    })
                    if not sent:
                        await websocket.send_text(json.dumps({
                            "type": "REMOTE_POINTER_RESULT",
                            "clientId": target,
                            "requestId": request_id,
                            "payload": {
                                "success": False,
                                "error": "终端不在线",
                            },
                            "timestamp": int(time.time() * 1000),
                        }))

            elif msg_type == "REMOTE_POINTER_RESULT" and role == "client":
                payload = data.get("payload", {})
                await manager.broadcast_to_admins({
                    "type": "REMOTE_POINTER_RESULT",
                    "clientId": client_id,
                    "requestId": data.get("requestId", ""),
                    "payload": payload if isinstance(payload, dict) else {},
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "REMOTE_TEXT" and role == "admin":
                target = data.get("clientId", "")
                request_id = data.get("requestId", "")
                text = data.get("text", "")
                if not target:
                    await websocket.send_text(json.dumps({
                        "type": "REMOTE_TEXT_RESULT",
                        "clientId": "",
                        "requestId": request_id,
                        "payload": {
                            "success": False,
                            "error": "clientId 不能为空",
                        },
                        "timestamp": int(time.time() * 1000),
                    }))
                else:
                    sent = await manager.send_to_client(target, {
                        "type": "REMOTE_TEXT",
                        "requestId": request_id,
                        "text": text if isinstance(text, str) else str(text),
                        "timestamp": int(time.time() * 1000),
                    })
                    if not sent:
                        await websocket.send_text(json.dumps({
                            "type": "REMOTE_TEXT_RESULT",
                            "clientId": target,
                            "requestId": request_id,
                            "payload": {
                                "success": False,
                                "error": "终端不在线",
                            },
                            "timestamp": int(time.time() * 1000),
                        }))

            elif msg_type == "REMOTE_TEXT_RESULT" and role == "client":
                payload = data.get("payload", {})
                await manager.broadcast_to_admins({
                    "type": "REMOTE_TEXT_RESULT",
                    "clientId": client_id,
                    "requestId": data.get("requestId", ""),
                    "payload": payload if isinstance(payload, dict) else {},
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "REMOTE_KEY" and role == "admin":
                target = data.get("clientId", "")
                request_id = data.get("requestId", "")
                action = data.get("action", "")
                if not target:
                    await websocket.send_text(json.dumps({
                        "type": "REMOTE_KEY_RESULT",
                        "clientId": "",
                        "requestId": request_id,
                        "payload": {
                            "success": False,
                            "error": "clientId 不能为空",
                        },
                        "timestamp": int(time.time() * 1000),
                    }))
                else:
                    sent = await manager.send_to_client(target, {
                        "type": "REMOTE_KEY",
                        "requestId": request_id,
                        "action": action if isinstance(action, str) else str(action),
                        "count": data.get("count", 1),
                        "timestamp": int(time.time() * 1000),
                    })
                    if not sent:
                        await websocket.send_text(json.dumps({
                            "type": "REMOTE_KEY_RESULT",
                            "clientId": target,
                            "requestId": request_id,
                            "payload": {
                                "success": False,
                                "error": "终端不在线",
                            },
                            "timestamp": int(time.time() * 1000),
                        }))

            elif msg_type == "REMOTE_KEY_RESULT" and role == "client":
                payload = data.get("payload", {})
                await manager.broadcast_to_admins({
                    "type": "REMOTE_KEY_RESULT",
                    "clientId": client_id,
                    "requestId": data.get("requestId", ""),
                    "payload": payload if isinstance(payload, dict) else {},
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "ENGINE_STATUS" and role == "client":
                # 兼容旧格式 payload.{status} 和新格式 status.{status}
                engine_status = data.get("payload", data.get("status", data.get("data", {})))
                if client_id:
                    await manager._refresh_terminal_info(
                        client_id,
                        engineStatus=engine_status,
                        lastHeartbeat=time.time(),
                    )
                status_value = ""
                if isinstance(engine_status, dict):
                    status_value = str(engine_status.get("status", "")).lower()
                if status_value == "idle" and client_id:
                    exec_id = await manager.pop_active_execution(client_id)
                    manager.pending_apps.pop(client_id, None)
                    try:
                        async with AsyncSessionLocal() as session:
                            if exec_id is None:
                                latest_running = await get_latest_running_client_execution(session, client_id)
                                if latest_running:
                                    exec_id = latest_running.id
                            if exec_id:
                                stop_requested = (
                                    await manager.consume_stopped_execution(exec_id)
                                    or await manager.get_stop_request(client_id) is not None
                                )
                                await finish_client_execution(
                                    session=session,
                                    execution_id=exec_id,
                                    status="failed",
                                    result_message=(
                                        "Execution was stopped manually from the admin console."
                                        if stop_requested
                                        else "Engine reported idle before CMD_RESULT was received."
                                    ),
                                )
                    except Exception:
                        pass
                await manager.broadcast_to_admins({
                    "type": "ENGINE_STATUS",
                    "clientId": client_id,
                    "payload": engine_status,
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "CONFIG_UPDATE" and role == "admin":
                # Relay config to terminal
                target = data.get("clientId", "")
                if target:
                    await manager.send_to_client(target, data)

    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(websocket)


# REST endpoints
@router.get("/terminals", response_model=list[TerminalClientInfo])
async def get_terminals(_: RemotePermission):
    """List all online terminal clients."""
    return [
        info for info in await manager.list_terminal_info()
        # 返回所有已注册客户端，不按 status 过滤（与旧项目行为一致）
    ]


@router.get("/logs/{client_id}", response_model=ClientLogsResponse)
async def get_logs(client_id: str, _: RemotePermission):
    """Get log buffer for a specific client."""
    return {
        "clientId": client_id,
        "logs": [
            ClientLogEntry.model_validate(entry)
            if isinstance(entry, dict)
            else ClientLogEntry(message=str(entry), clientId=client_id)
            for entry in await manager.get_log_buffer(client_id)
        ],
    }


@router.post("/remote/dispatch", response_model=DispatchCommandResponse)
async def dispatch_command(data: DispatchCommandIn, _: RemotePermission):
    """Dispatch a command to a terminal client."""
    client_id = data.clientId
    client_info = await manager.get_terminal_info(client_id) if client_id else None
    if not client_id or not client_info:
        return {"success": False, "error": "Client not found"}
    app_id = data.appId
    app_name = data.appName
    client_name = client_info.get("clientName", "") or client_info.get("hostname", "") or client_id

    # Create DB execution record
    try:
        async with AsyncSessionLocal() as session:
            execution = await create_client_execution(
                session=session,
                client_id=client_id,
                client_name=client_name,
                app_id=app_id,
                app_name=app_name,
                params=data.params,
            )
            await manager.set_active_execution(client_id, execution.id)
            manager.pending_apps[client_id] = {
                "app_id": app_id,
                "app_name": app_name,
            }
            db_execution_id = str(execution.id)
    except Exception:
        db_execution_id = ""

    sent = await manager.send_to_client(client_id, {
        "type": "CMD_START",
        "data": {
            "appId": app_id,
            "params": data.params,
            "executionId": db_execution_id,
            "commandId": data.commandId,
        },
        "timestamp": int(time.time() * 1000),
    })
    if not sent:
        return {"success": False, "error": "Client not reachable"}
    return {"success": True}


@router.post("/internal/kick-by-token", response_model=KickByTokenResponse)
async def kick_by_token(data: KickByTokenIn, _: RemotePermission):
    """Internal: kick all clients using a specific token."""
    token_value = data.token
    kicked = []
    for info in await manager.list_terminal_info():
        cid = info.get("clientId", "")
        if info.get("tokenValue") == token_value:
            await manager.send_to_client(cid, {
                "type": "STOP_CLIENT",
                "message": "令牌已被禁用",
                "timestamp": int(time.time() * 1000),
            })
            manager.clients.pop(cid, None)
            await manager._remove_terminal_info(cid)
            manager.log_buffers.pop(cid, None)
            kicked.append(cid)
    return {"success": True, "kicked": kicked}


@router.get("/remote/executions", response_model=ClientExecutionListResponse)
async def get_client_executions(
    _: RemotePermission,
    client_id: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> ClientExecutionListResponse:
    """List execution history for terminal clients."""
    async with AsyncSessionLocal() as session:
        total = await count_client_executions(session, client_id=client_id)
        executions = await list_client_executions(
            session, client_id=client_id, skip=skip, limit=limit,
        )
        return ClientExecutionListResponse(
            items=[
                ClientExecutionPublic(
                    id=e.id,
                    client_id=e.client_id,
                    client_name=e.client_name,
                    app_id=e.app_id,
                    app_name=e.app_name,
                    params=e.params,
                    status=e.status,
                    started_at=e.started_at,
                    finished_at=e.finished_at,
                    duration=e.duration,
                    result_message=e.result_message,
                    extra_info=e.extra_info,
                    created_at=e.created_at,
                )
                for e in executions
            ],
            total=total,
        )


@router.get(
    "/remote/executions/{execution_id}/logs",
    response_model=ClientExecutionLogWindowResponse,
)
async def get_client_execution_logs_endpoint(
    execution_id: int,
    _: RemotePermission,
    skip: int | None = None,
    limit: int = 500,
):
    """Get a log window for a specific execution."""
    async with AsyncSessionLocal() as session:
        total = await count_client_execution_logs(session, execution_id)
        normalized_limit = max(1, min(limit, 500))
        if total == 0:
            return ClientExecutionLogWindowResponse(
                logs=[],
                total=0,
                window_start=0,
                window_end=0,
                has_more_before=False,
                has_more_after=False,
            )

        normalized_skip = (
            max(0, total - normalized_limit)
            if skip is None
            else max(0, skip)
        )
        if normalized_skip >= total:
            normalized_skip = max(0, total - normalized_limit)

        logs = await get_client_execution_logs(
            session,
            execution_id,
            skip=normalized_skip,
            limit=normalized_limit,
        )
        items = [
            ClientExecutionLogPublic(
                id=l.id,
                execution_id=l.execution_id,
                message=l.message,
                created_at=l.created_at,
            )
            for l in logs
        ]
        window_start = normalized_skip
        window_end = normalized_skip + len(items)
        return ClientExecutionLogWindowResponse(
            logs=items,
            total=total,
            window_start=window_start,
            window_end=window_end,
            has_more_before=window_start > 0,
            has_more_after=window_end < total,
        )


@router.get(
    "/remote/executions/{execution_id}/logs/search",
    response_model=ClientExecutionLogSearchResponse,
)
async def search_client_execution_logs_endpoint(
    execution_id: int,
    query: str,
    _: RemotePermission,
    limit: int = 200,
):
    """Search all logs for a specific execution."""
    async with AsyncSessionLocal() as session:
        total_logs = await count_client_execution_logs(session, execution_id)
        total_matches, matches = await search_client_execution_logs(
            session,
            execution_id,
            query,
            limit=max(1, min(limit, 500)),
        )
        return ClientExecutionLogSearchResponse(
            query=query,
            total_logs=total_logs,
            total_matches=total_matches,
            matches=[
                ClientExecutionLogSearchMatch(
                    id=log_id,
                    execution_id=match_execution_id,
                    position=position,
                    created_at=created_at,
                )
                for position, log_id, match_execution_id, created_at in matches
            ],
        )


@router.delete(
    "/remote/executions/{execution_id}",
    response_model=DeleteClientExecutionResponse,
)
async def delete_client_execution_endpoint(
    execution_id: int,
    _: RemotePermission,
):
    async with AsyncSessionLocal() as session:
        deleted = await delete_client_execution(session, execution_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Execution not found")
        return {"success": True}
