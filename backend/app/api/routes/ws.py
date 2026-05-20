"""
WebSocket endpoint - replaces Fastify server.
Handles terminal client and admin browser connections.
"""
import json
import time
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlmodel import Session, select

from app.core.db import engine
from app.models import TerminalToken

router = APIRouter()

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

    async def connect(self, ws: WebSocket):
        await ws.accept()

    def disconnect(self, ws: WebSocket):
        # Remove from clients
        cid = None
        for k, v in list(self.clients.items()):
            if v == ws:
                cid = k
                break
        if cid:
            del self.clients[cid]
            self.client_info.pop(cid, None)
            self.log_buffers.pop(cid, None)
            self.broadcast_to_admins({"type": "CLIENT_DISCONNECTED", "clientId": cid})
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

    async def send_to_client(self, client_id: str, data: dict):
        ws = self.clients.get(client_id)
        if ws:
            await ws.send_text(json.dumps(data, ensure_ascii=False))

    def verify_token(self, token_value: str) -> dict | None:
        with Session(engine) as session:
            t = session.exec(
                select(TerminalToken).where(
                    TerminalToken.token == token_value,
                    TerminalToken.is_active == True,
                )
            ).first()
            if t:
                return {"name": t.name, "tokenValue": t.token, "bind_machine": t.bind_machine}
        return None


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
                token_info = manager.verify_token(token)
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
                    with Session(engine) as session:
                        t = session.exec(
                            select(TerminalToken).where(TerminalToken.token == token)
                        ).first()
                        if t:
                            t.bind_machine = cid
                            t.last_used_at = None  # will be set properly
                            session.add(t)
                            session.commit()

                await websocket.send_text(json.dumps({
                    "type": "REGISTERED",
                    "clientId": cid,
                    "message": "注册成功",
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
                    if info.get("status") == "online"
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
                    manager.client_info[client_id]["status"] = "online"
                await websocket.send_text(json.dumps({
                    "type": "HEARTBEAT_ACK",
                    "timestamp": int(time.time() * 1000),
                }))

            elif msg_type == "CMD_START" and role == "admin":
                # Admin dispatches command to a terminal
                target = data.get("clientId", "")
                payload = data.get("data", {})
                await manager.send_to_client(target, {
                    "type": "CMD_START",
                    "data": payload,
                    "timestamp": int(time.time() * 1000),
                })

            elif msg_type == "CMD_RESULT" and role == "client":
                await manager.broadcast_to_admins({
                    "type": "CMD_RESULT",
                    "clientId": client_id,
                    "data": data.get("data", {}),
                })

            elif msg_type == "LOG" and role == "client":
                entry = {
                    "timestamp": int(time.time() * 1000),
                    "level": data.get("level", "info"),
                    "message": data.get("message", ""),
                    "clientId": client_id,
                }
                buf = manager.log_buffers.setdefault(client_id, [])
                buf.append(entry)
                if len(buf) > 1000:
                    buf[:] = buf[-1000:]
                await manager.broadcast_to_admins({
                    "type": "LOG",
                    "clientId": client_id,
                    "data": entry,
                })

            elif msg_type == "LOG_SYNC" and role == "client":
                # Bulk log sync from terminal
                logs = data.get("logs", [])
                buf = manager.log_buffers.setdefault(client_id, [])
                for entry in logs:
                    entry["clientId"] = client_id
                    buf.append(entry)
                if len(buf) > 1000:
                    buf[:] = buf[-1000:]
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
                await manager.send_to_client(target, {
                    "type": "STOP_CLIENT",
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
        manager.disconnect(websocket)


# REST endpoints for Fastify-compatible API
from fastapi import Query as QueryParam

@router.get("/v1/terminals")
async def get_terminals():
    """List all online terminal clients."""
    return [
        info for info in manager.client_info.values()
        if info.get("status") == "online"
    ]


@router.get("/v1/logs/{client_id}")
async def get_logs(client_id: str):
    """Get log buffer for a specific client."""
    return {
        "clientId": client_id,
        "logs": manager.log_buffers.get(client_id, [])[-500:],  # last 500
    }


@router.post("/v1/remote/dispatch")
async def dispatch_command(data: dict):
    """Dispatch a command to a terminal client."""
    client_id = data.get("clientId")
    if not client_id or client_id not in manager.clients:
        return {"success": False, "error": "Client not found"}
    await manager.send_to_client(client_id, {
        "type": "CMD_START",
        "data": {
            "appId": data.get("appId"),
            "params": data.get("params", {}),
            "executionId": data.get("executionId"),
            "commandId": data.get("commandId", ""),
        },
        "timestamp": int(time.time() * 1000),
    })
    return {"success": True}


@router.post("/v1/internal/kick-by-token")
async def kick_by_token(data: dict):
    """Internal: kick all clients using a specific token."""
    token_value = data.get("token", "")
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
