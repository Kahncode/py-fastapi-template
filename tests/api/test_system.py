import time
from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from api.main import app
from shared.core.config import DatabaseSettings
from shared.core.system import READY_TIMEOUT_SECONDS
from shared.services.sql_db import SQLDatabaseService
from tests.conftest import SeededDB

client = TestClient(app)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/v1/system/health"),
        ("get", "/v1/system/healthz"),
        ("get", "/health"),
        ("get", "/healthz"),
        ("head", "/v1/system/health"),
        ("head", "/v1/system/healthz"),
        ("head", "/health"),
        ("head", "/healthz"),
    ],
)
def test_system_health(method: str, path: str) -> None:
    response = getattr(client, method)(path)
    assert response.status_code == HTTPStatus.OK
    if method == "get":
        assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "path",
    [
        "/v1/system/version",
        "/version",
    ],
)
def test_system_version(path: str) -> None:
    response = client.get(path)
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert "name" in data
    assert "version" in data


@pytest.mark.parametrize("path", ["/ready", "/v1/system/ready"])
async def test_ready(seeded_db: SeededDB, path: str) -> None:  # noqa: ARG001
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as async_client:
        response = await async_client.get(path)
    assert response.status_code == HTTPStatus.OK


def test_not_ready_soon_after_the_database_is_lost(monkeypatch: pytest.MonkeyPatch) -> None:
    unreachable = SQLDatabaseService(DatabaseSettings(url="postgresql://user@127.0.0.1:1/none"))
    monkeypatch.setattr(app.state.services, "database", unreachable)
    start = time.perf_counter()
    response = client.get("/ready")
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert time.perf_counter() - start < READY_TIMEOUT_SECONDS + 1


def test_ready_without_a_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app.state.services, "database", None)
    assert client.get("/ready").status_code == HTTPStatus.OK


def test_route_needing_a_missing_service_responds_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app.state.services, "database", None)
    response = client.get("/dev/test/database")
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.json() == {"detail": "No database configured"}


def test_environment_gives_no_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOME_SECRET", "the-value")
    response = client.get("/dev/environment")
    assert "SOME_SECRET" in response.json()
    assert "the-value" not in response.text
