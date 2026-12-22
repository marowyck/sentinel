"""Real PostgreSQL and Redis. Each pytest worker gets its own database and Redis number."""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import psycopg
import pytest

WORKER = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
_BASE = os.environ["SENTINEL_DATABASE_URL"].rsplit("/", 1)[0]
DATABASE = f"sentinel_{WORKER}"
os.environ["SENTINEL_DATABASE_URL"] = f"{_BASE}/{DATABASE}"
os.environ["SENTINEL_REDIS_URL"] = f"redis://redis:6379/{int(WORKER[2:]) + 1}"
os.environ["SENTINEL_DATA_DIR"] = f"/tmp/data-{WORKER}"

import dramatiq  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from sentinel_api.db import get_engine, new_session  # noqa: E402
from sentinel_api.deps import get_redis  # noqa: E402
from sentinel_api.main import app  # noqa: E402
from sentinel_api.models import Base  # noqa: E402
from sentinel_api.worker import broker  # noqa: E402

FIXTURES = Path("/app/fixtures")


@pytest.fixture(scope="session", autouse=True)
def database():
    admin = _BASE.replace("+psycopg", "") + "/postgres"
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(f'drop database if exists "{DATABASE}" with (force)')
        connection.execute(f'create database "{DATABASE}"')
    command.upgrade(Config("/app/apps/api/alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean(database):
    yield
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with get_engine().begin() as connection:
        connection.execute(text(f"truncate {tables} cascade"))
    get_redis().flushdb()


@pytest.fixture(autouse=True)
def quick_semgrep(request, monkeypatch):
    """Semgrep takes seconds to start, so only tests marked `semgrep` run the real one."""
    if "semgrep" not in request.keywords:
        monkeypatch.setattr("sentinel_engine.security.semgrep.scan", lambda binary, root: [])
        monkeypatch.setattr("sentinel_engine.security.semgrep.version", lambda binary: "stub")


@pytest.fixture
def db():
    with new_session() as session:
        yield session


class Client(TestClient):
    """Sends the CSRF token the way the web application does."""

    csrf = ""

    def sign_up(self, email="ana@example.com", name="Ana") -> Client:
        body = {"name": name, "email": email, "password": "correct horse battery"}
        reply = self.post("/api/v1/auth/register", json=body)
        assert reply.status_code == 201, reply.text
        self.headers["x-csrf-token"] = reply.json()["csrf_token"]
        return self


@pytest.fixture
def anonymous():
    return Client(app)


@pytest.fixture
def client():
    return Client(app).sign_up()


@pytest.fixture
def other():
    return Client(app).sign_up("eve@example.com", "Eve")


@pytest.fixture
def work():
    """Run queued jobs through a real Dramatiq worker until the queue is empty."""

    def run() -> None:
        worker = dramatiq.Worker(broker, worker_threads=1, worker_timeout=50)
        worker.start()
        try:
            broker.join("default", timeout=100_000)
            worker.join()
        finally:
            worker.stop()

    return run


def make_zip(files: dict[str, str | bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def zip_fixture(name: str) -> bytes:
    root = FIXTURES / name
    return make_zip(
        {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    )


def upload(client, content: bytes, name="shop"):
    files = {"file": ("source.zip", content, "application/zip")}
    return client.post("/api/v1/repositories/upload", data={"name": name}, files=files)
