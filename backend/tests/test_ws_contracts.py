import asyncio
from datetime import datetime

from sqlmodel import Session, delete

from app import models  # noqa: F401 - ensure SQLModel relationships are registered
from app.core.db import engine
from app.executions.models import ClientExecution, ClientExecutionLog
from app.main import app
from app.ws.router import (
    get_client_execution_logs_endpoint,
    get_client_executions,
    get_logs,
    get_terminals,
    manager,
)


def run(coro):
    return asyncio.run(coro)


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
        session.commit()


def test_ws_openapi_paths_use_api_v1_prefix() -> None:
    paths = app.openapi()["paths"]

    assert "/api/v1/terminals" in paths
    assert "/api/v1/logs/{client_id}" in paths
    assert "/api/v1/remote/dispatch" in paths
    assert "/api/v1/remote/executions" in paths
    assert "/api/v1/remote/executions/{execution_id}/logs" in paths
    assert "/api/v1/remote/executions/{execution_id}" in paths

    assert "/v1/terminals" not in paths
    assert "/v1/logs/{client_id}" not in paths
    assert "/v1/remote/dispatch" not in paths
    assert "/v1/remote/executions" not in paths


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

    terminals = run(get_terminals())
    logs = run(get_logs("client-a"))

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

    executions = run(get_client_executions())
    logs = run(get_client_execution_logs_endpoint(execution_id))

    execution_payload = executions[0].model_dump(mode="json")
    log_payload = logs[0].model_dump(mode="json")

    assert execution_payload["client_id"] == "client-a"
    assert execution_payload["created_at"] == "2026-05-23T08:59:59+0000"
    assert execution_payload["started_at"] == "2026-05-23T09:00:00+0000"
    assert log_payload["message"] == "step-1"
    assert log_payload["created_at"] == "2026-05-23T09:00:30+0000"
