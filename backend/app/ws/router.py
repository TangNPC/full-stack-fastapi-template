"""
WebSocket endpoint - replaces Fastify server.
Handles terminal client and admin browser connections.
"""
import json
import time
from typing import Any

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.db import AsyncSessionLocal
from app.terminals.models import TerminalToken
from app.executions.client_service import (
    create_client_execution,
    finish_client_execution,
    append_execution_logs,
    list_client_executions,
    get_latest_running_client_execution,
    get_client_execution_logs,
    delete_client_execution,
)
from app.ws.schemas import (
    ClientExecutionLogPublic,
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

# In-memory state
class ConnectionManager:
    def __init__(self):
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
            exec_id = self.active_executions.pop(cid, None)
            self.stop_requests.pop(cid, None)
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
            self.client_info.pop(cid, None)
            self.log_buffers.pop(cid, None)
            self.pending_apps.pop(cid, None)
            await self.broadcast_to_admins({"type": "CLIENT_DISCONNECTED", "clientId": cid})
        # Remove from admins
        for k, v in list(self.admins.items()):
            if v == ws:
                del self.admins[k]
                return

    async def broadcast_to_admins(self, data: dict):
        msg = json.dumps({**data, "timestamp": int(time.time() * 1000)}, ensure_ascii=False)
        dead = []
        for aid, ws in self.admins.items():
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(aid)
        for aid in dead:
            self.admins.pop(aid, None)

    async def send_to_client(self, client_id: str, data: dict) -> bool:
        ws = self.clients.get(client_id)
        if ws:
            await ws.send_text(json.dumps(data, ensure_ascii=False))
            return True
        return False

    async def verify_token(self, token_value: str) -> dict | None:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(TerminalToken).where(
                    TerminalToken.token == token_value,
                    TerminalToken.is_active == True,
                )
            )
            t = result.scalars().first()
            if t:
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
                token_info = await manager.verify_token(token)
                if not token_info:
                    await websocket.send_text(json.dumps({
                        "type": "ERROR",
                        "message": "令牌验证失败",
                        "timestamp": int(time.time() * 1000),
                    }))
                    continue

                cid = data.get("clientId", "")
                role = "client"
                client_id = cid
                manager.clients[cid] = websocket
                manager.client_info[cid] = {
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
                }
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
                role = "admin"
                client_id = data.get("clientId", "")
                manager.admins[client_id] = websocket

                # Send current client list
                clients_list = [
                    info for info in manager.client_info.values()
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
                if client_id in manager.client_info:
                    manager.client_info[client_id]["lastHeartbeat"] = time.time()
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
                client_info = manager.client_info.get(target, {})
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
                        manager.active_executions[target] = execution.id
                        manager.pending_apps[target] = {
                            "app_id": app_id,
                            "app_name": app_name,
                        }
                        manager.stop_requests.pop(target, None)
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
                    exec_id = manager.active_executions.get(client_id)
                manager.pending_apps.pop(client_id, None)
                manager.stop_requests.pop(client_id, None)
                success = result_data.get("success", False)
                result_msg = str(result_data.get("output", ""))[:2000]
                try:
                    async with AsyncSessionLocal() as session:
                        if exec_id is None and client_id:
                            latest_running = await get_latest_running_client_execution(session, client_id)
                            if latest_running:
                                exec_id = latest_running.id
                        active_exec_id = manager.active_executions.get(client_id)
                        if active_exec_id == exec_id:
                            manager.active_executions.pop(client_id, None)
                        if exec_id:
                            was_stopped = exec_id in manager.stopped_execution_ids
                            if was_stopped:
                                manager.stopped_execution_ids.discard(exec_id)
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
                if client_id in manager.client_info:
                    manager.client_info[client_id]["lastLogTime"] = time.time()
                # Persist single log to active execution
                exec_id = manager.active_executions.get(client_id)
                if exec_id:
                    msg = data.get("message", "")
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
                if client_id in manager.client_info:
                    manager.client_info[client_id]["lastLogTime"] = time.time()
                logs = data.get("logs", [])
                buf = manager.log_buffers.setdefault(client_id, [])
                for entry in logs:
                    if isinstance(entry, str):
                        entry = {"message": entry}
                    entry["clientId"] = client_id
                    buf.append(entry)
                if len(buf) > 1000:
                    buf[:] = buf[-1000:]

                # Persist log strings to DB
                exec_id = manager.active_executions.get(client_id)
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
                manager.stop_requests[target] = int(time.time() * 1000)
                active_exec_id = manager.active_executions.get(target)
                if active_exec_id is not None:
                    manager.stopped_execution_ids.add(active_exec_id)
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

            elif msg_type == "TOKEN_RESPONSE" and role == "client":
                payload = data.get("payload", {})
                await manager.broadcast_to_admins({
                    "type": "TOKEN_RESPONSE",
                    "clientId": client_id,
                    "token": payload.get("token", "") if isinstance(payload, dict) else "",
                    "requestId": data.get("requestId", ""),
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "ENGINE_STATUS" and role == "client":
                # 兼容旧格式 payload.{status} 和新格式 status.{status}
                engine_status = data.get("payload", data.get("status", data.get("data", {})))
                if client_id in manager.client_info:
                    manager.client_info[client_id]["engineStatus"] = engine_status
                    manager.client_info[client_id]["lastHeartbeat"] = time.time()
                status_value = ""
                if isinstance(engine_status, dict):
                    status_value = str(engine_status.get("status", "")).lower()
                if status_value == "idle" and client_id:
                    exec_id = manager.active_executions.pop(client_id, None)
                    manager.pending_apps.pop(client_id, None)
                    try:
                        async with AsyncSessionLocal() as session:
                            if exec_id is None:
                                latest_running = await get_latest_running_client_execution(session, client_id)
                                if latest_running:
                                    exec_id = latest_running.id
                            if exec_id:
                                stop_requested = (
                                    exec_id in manager.stopped_execution_ids
                                    or manager.stop_requests.get(client_id) is not None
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

            elif msg_type == "CONFIG_UPDATE":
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
async def get_terminals():
    """List all online terminal clients."""
    return [
        info for info in manager.client_info.values()
        # 返回所有已注册客户端，不按 status 过滤（与旧项目行为一致）
    ]


@router.get("/logs/{client_id}", response_model=ClientLogsResponse)
async def get_logs(client_id: str):
    """Get log buffer for a specific client."""
    return {
        "clientId": client_id,
        "logs": [
            ClientLogEntry.model_validate(entry)
            if isinstance(entry, dict)
            else ClientLogEntry(message=str(entry), clientId=client_id)
            for entry in manager.log_buffers.get(client_id, [])[-500:]
        ],
    }


@router.post("/remote/dispatch", response_model=DispatchCommandResponse)
async def dispatch_command(data: DispatchCommandIn):
    """Dispatch a command to a terminal client."""
    client_id = data.clientId
    if not client_id or client_id not in manager.clients:
        return {"success": False, "error": "Client not found"}
    app_id = data.appId
    app_name = data.appName
    client_info = manager.client_info.get(client_id, {})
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
            manager.active_executions[client_id] = execution.id
            manager.pending_apps[client_id] = {
                "app_id": app_id,
                "app_name": app_name,
            }
            db_execution_id = str(execution.id)
    except Exception:
        db_execution_id = ""

    await manager.send_to_client(client_id, {
        "type": "CMD_START",
        "data": {
            "appId": app_id,
            "params": data.params,
            "executionId": db_execution_id,
            "commandId": data.commandId,
        },
        "timestamp": int(time.time() * 1000),
    })
    return {"success": True}


@router.post("/internal/kick-by-token", response_model=KickByTokenResponse)
async def kick_by_token(data: KickByTokenIn):
    """Internal: kick all clients using a specific token."""
    token_value = data.token
    kicked = []
    for cid, info in list(manager.client_info.items()):
        if info.get("tokenValue") == token_value:
            ws = manager.clients.get(cid)
            if ws:
                try:
                    await ws.send_text(json.dumps({
                        "type": "STOP_CLIENT",
                        "message": "令牌已被禁用",
                        "timestamp": int(time.time() * 1000),
                    }))
                    await ws.close()
                except Exception:
                    pass
            manager.clients.pop(cid, None)
            manager.client_info.pop(cid, None)
            manager.log_buffers.pop(cid, None)
            kicked.append(cid)
    return {"success": True, "kicked": kicked}


@router.get("/remote/executions", response_model=list[ClientExecutionPublic])
async def get_client_executions(
    client_id: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[ClientExecutionPublic]:
    """List execution history for terminal clients."""
    async with AsyncSessionLocal() as session:
        executions = await list_client_executions(
            session, client_id=client_id, skip=skip, limit=limit,
        )
        return [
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
        ]


@router.get(
    "/remote/executions/{execution_id}/logs",
    response_model=list[ClientExecutionLogPublic],
)
async def get_client_execution_logs_endpoint(execution_id: int):
    """Get logs for a specific execution."""
    async with AsyncSessionLocal() as session:
        logs = await get_client_execution_logs(session, execution_id)
        return [
            ClientExecutionLogPublic(
                id=l.id,
                execution_id=l.execution_id,
                message=l.message,
                created_at=l.created_at,
            )
            for l in logs
        ]


@router.delete(
    "/remote/executions/{execution_id}",
    response_model=DeleteClientExecutionResponse,
)
async def delete_client_execution_endpoint(execution_id: int):
    async with AsyncSessionLocal() as session:
        deleted = await delete_client_execution(session, execution_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Execution not found")
        return {"success": True}
