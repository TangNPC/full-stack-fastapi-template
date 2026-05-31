import asyncio
from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from app import models  # noqa: F401 - ensure SQLModel relationships are registered
from app.core.config import settings
from app.core.db import engine
from app.executions.client_service import finish_client_execution
from app.executions.models import ClientExecution, ClientExecutionLog
from app.terminals.models import TerminalToken
from app.main import app
from app.ws.router import (
    get_client_execution_logs_endpoint,
    get_client_executions,
    get_logs,
    search_client_execution_logs_endpoint,
    get_terminals,
    manager,
)

AUTH_OK = object()


def run(coro):
    return asyncio.run(coro)


class AsyncSessionAdapter:
    def __init__(self, session: Session):
        self._session = session

    def add(self, instance):
        self._session.add(instance)

    async def get(self, model, identity):
        return self._session.get(model, identity)

    async def execute(self, statement):
        return self._session.execute(statement)

    async def commit(self):
        self._session.commit()

    async def refresh(self, instance):
        self._session.refresh(instance)


def setup_function() -> None:
    manager.client_info.clear()
    manager.log_buffers.clear()
    manager.execution_results.clear()
    manager.active_executions.clear()
    manager.pending_apps.clear()
    manager.clients.clear()
    manager.admins.clear()
    with Session(engine) as session:
        session.execute(delete(ClientExecutionLog))
        session.execute(delete(ClientExecution))
        session.execute(delete(TerminalToken))
        session.commit()


def teardown_function() -> None:
    manager.client_info.clear()
    manager.log_buffers.clear()
    manager.execution_results.clear()
    manager.active_executions.clear()
    manager.pending_apps.clear()
    manager.clients.clear()
    manager.admins.clear()
    with Session(engine) as session:
        session.execute(delete(ClientExecutionLog))
        session.execute(delete(ClientExecution))
        session.execute(delete(TerminalToken))
        session.commit()


def test_ws_openapi_paths_use_api_v1_prefix() -> None:
    paths = app.openapi()["paths"]

    assert "/api/v1/terminals" in paths
    assert "/api/v1/logs/{client_id}" in paths
    assert "/api/v1/remote/dispatch" in paths
    assert "/api/v1/remote/executions" in paths
    assert "/api/v1/remote/executions/{execution_id}/logs" in paths
    assert "/api/v1/remote/executions/{execution_id}" in paths
    assert "/api/v1/utils/app-timezone/" in paths

    assert "/v1/terminals" not in paths
    assert "/v1/logs/{client_id}" not in paths
    assert "/v1/remote/dispatch" not in paths
    assert "/v1/remote/executions" not in paths


def test_remote_rest_routes_require_auth() -> None:
    client = TestClient(app)

    response = client.get("/api/v1/remote/executions")

    assert response.status_code in {401, 403}


def test_admin_websocket_requires_remote_permission() -> None:
    client = TestClient(app)

    with client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({
            "type": "ADMIN_REGISTER",
            "clientId": "admin-test",
            "payload": {},
        })
        response = websocket.receive_json()

    assert response["type"] == "ERROR"
    assert response["message"] == "无权访问终端管理"
    assert "admin-test" not in manager.admins


def test_admin_websocket_accepts_superuser_token() -> None:
    client = TestClient(app)
    login = client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={
            "username": settings.FIRST_SUPERUSER,
            "password": settings.FIRST_SUPERUSER_PASSWORD,
        },
    )
    token = login.json()["access_token"]

    with client.websocket_connect("/api/v1/ws") as websocket:
        websocket.send_json({
            "type": "ADMIN_REGISTER",
            "clientId": "admin-test",
            "payload": {"token": token},
        })
        response = websocket.receive_json()

    assert response["type"] == "ADMIN_REGISTERED"
    assert response["clientId"] == "admin-test"


def test_terminal_token_bound_to_another_client_is_rejected() -> None:
    with Session(engine) as session:
        session.add(TerminalToken(
            name="token-a",
            token="token-a",
            is_active=True,
            bind_machine="client-a",
        ))
        session.commit()

    token_info = run(manager.verify_token("token-a", "client-b"))

    assert token_info is None


def test_get_terminals_and_logs_return_expected_shapes() -> None:
    manager.client_info["client-a"] = {
        "clientId": "client-a",
        "clientName": "终端A",
        "hostname": "host-a",
        "os": "Windows",
        "version": "1.0.0",
        "ip": "127.0.0.1",
        "tokenName": "Token A",
        "tokenValue": "token-a",
        "status": "online",
    }
    manager.log_buffers["client-a"] = [
        {"timestamp": 123456, "level": "info", "message": "hello", "clientId": "client-a"}
    ]

    terminals = run(get_terminals(AUTH_OK))
    logs = run(get_logs("client-a", AUTH_OK))

    assert terminals[0]["clientId"] == "client-a"
    assert terminals[0]["clientName"] == "终端A"
    assert logs["clientId"] == "client-a"
    assert logs["logs"][0].message == "hello"


def test_remote_execution_routes_serialize_datetime_with_custom_model() -> None:
    with Session(engine) as session:
        execution = ClientExecution(
            client_id="client-a",
            client_name="终端A",
            app_id="app-1",
            app_name="应用A",
            params={"foo": "bar"},
            status="success",
            started_at=datetime(2026, 5, 23, 9, 0, 0),
            finished_at=datetime(2026, 5, 23, 9, 1, 0),
            duration=60,
            result_message="ok",
            created_at=datetime(2026, 5, 23, 8, 59, 59),
        )
        session.add(execution)
        session.commit()
        session.refresh(execution)

        log = ClientExecutionLog(
            execution_id=execution.id,
            message="step-1",
            created_at=datetime(2026, 5, 23, 9, 0, 30),
        )
        session.add(log)
        session.commit()
        execution_id = execution.id

    executions = run(get_client_executions(AUTH_OK))
    logs = run(get_client_execution_logs_endpoint(execution_id, AUTH_OK))

    execution_payload = executions[0].model_dump(mode="json")
    log_payload = logs.logs[0].model_dump(mode="json")

    assert execution_payload["client_id"] == "client-a"
    assert execution_payload["created_at"] == "2026-05-23T08:59:59+0000"
    assert execution_payload["started_at"] == "2026-05-23T09:00:00+0000"
    assert log_payload["message"] == "step-1"
    assert log_payload["created_at"] == "2026-05-23T09:00:30+0000"
    assert logs.total == 1
    assert logs.window_start == 0
    assert logs.window_end == 1
    assert logs.has_more_before is False
    assert logs.has_more_after is False


def test_get_client_execution_logs_endpoint_returns_latest_window_by_default() -> None:
    with Session(engine) as session:
        execution = ClientExecution(
            client_id="client-b",
            client_name="终端B",
            app_id="app-2",
            app_name="应用B",
            status="success",
            started_at=datetime(2026, 5, 23, 10, 0, 0),
            finished_at=datetime(2026, 5, 23, 10, 30, 0),
            created_at=datetime(2026, 5, 23, 9, 59, 0),
        )
        session.add(execution)
        session.commit()
        session.refresh(execution)

        for index in range(600):
            session.add(
                ClientExecutionLog(
                    execution_id=execution.id,
                    message=f"log-{index}",
                    created_at=datetime(2026, 5, 23, 10, 0, 0),
                )
            )
        session.commit()
        execution_id = execution.id

    logs = run(get_client_execution_logs_endpoint(execution_id, AUTH_OK))

    assert logs.total == 600
    assert logs.window_start == 100
    assert logs.window_end == 600
    assert logs.has_more_before is True
    assert logs.has_more_after is False
    assert len(logs.logs) == 500
    assert logs.logs[0].message == "log-100"
    assert logs.logs[-1].message == "log-599"


def test_search_client_execution_logs_endpoint_returns_global_positions() -> None:
    with Session(engine) as session:
        execution = ClientExecution(
            client_id="client-c",
            client_name="终端C",
            app_id="app-3",
            app_name="应用C",
            status="success",
            started_at=datetime(2026, 5, 23, 11, 0, 0),
            finished_at=datetime(2026, 5, 23, 11, 30, 0),
            created_at=datetime(2026, 5, 23, 10, 59, 0),
        )
        session.add(execution)
        session.commit()
        session.refresh(execution)

        for message in ["alpha", "needle-a", "beta", "needle-b", "gamma"]:
            session.add(
                ClientExecutionLog(
                    execution_id=execution.id,
                    message=message,
                    created_at=datetime(2026, 5, 23, 11, 0, 0),
                )
            )
        session.commit()
        execution_id = execution.id

    result = run(search_client_execution_logs_endpoint(
        execution_id,
        query="needle",
        _=AUTH_OK,
        limit=10,
    ))

    assert result.total_logs == 5
    assert result.total_matches == 2
    assert [match.position for match in result.matches] == [1, 3]


def test_finish_client_execution_appends_result_log() -> None:
    with Session(engine) as session:
        execution = ClientExecution(
            client_id="client-d",
            client_name="终端D",
            app_id="app-4",
            app_name="应用D",
            status="running",
            started_at=datetime(2026, 5, 23, 12, 0, 0),
            created_at=datetime(2026, 5, 23, 11, 59, 0),
        )
        session.add(execution)
        session.commit()
        session.refresh(execution)
        execution_id = execution.id

        run(
            finish_client_execution(
                AsyncSessionAdapter(session),
                execution_id,
                status="failed",
                result_message="task crashed",
            )
        )

        logs = list(
            session.exec(
                select(ClientExecutionLog).where(
                    ClientExecutionLog.execution_id == execution_id
                )
            ).all()
        )

    assert len(logs) == 1
    assert logs[0].message == "[ERROR] task crashed"


def test_finish_client_execution_allows_cmd_result_to_replace_idle_fallback() -> None:
    with Session(engine) as session:
        execution = ClientExecution(
            client_id="client-e",
            client_name="终端E",
            app_id="app-5",
            app_name="应用E",
            status="running",
            started_at=datetime(2026, 5, 23, 13, 0, 0),
            created_at=datetime(2026, 5, 23, 12, 59, 0),
        )
        session.add(execution)
        session.commit()
        session.refresh(execution)
        execution_id = execution.id

        run(
            finish_client_execution(
                AsyncSessionAdapter(session),
                execution_id,
                status="failed",
                result_message="Engine reported idle before CMD_RESULT was received.",
            )
        )
        run(
            finish_client_execution(
                AsyncSessionAdapter(session),
                execution_id,
                status="success",
                result_message="task completed",
            )
        )

        session.refresh(execution)
        logs = list(
            session.exec(
                select(ClientExecutionLog).where(
                    ClientExecutionLog.execution_id == execution_id
                )
            ).all()
        )

    assert execution.status == "success"
    assert execution.result_message == "task completed"
    assert [log.message for log in logs] == ["[RESULT] task completed"]
