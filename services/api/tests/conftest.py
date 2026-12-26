import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient

from workforce_api.app import create_app
from workforce_api.settings import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    """Keep the developer's variables and .env file out of the tests."""
    for name in list(os.environ):
        if name.upper().startswith(("WORKFORCE_API_", "WORKFORCE_WORKER_", "GIT_", "PG")):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def client():
    """An API whose database does not exist."""
    url = f"postgresql://nobody:secret@127.0.0.1:{free_port()}/missing"
    with TestClient(create_app(Settings(environment="test", database_url=url))) as test_client:
        yield test_client


def find_pg_ctl() -> Path | None:
    on_path = shutil.which("pg_ctl")
    if on_path:
        return Path(on_path)
    installed = [
        *Path("C:/Program Files/PostgreSQL").glob("*/bin/pg_ctl.exe"),
        *Path("/usr/lib/postgresql").glob("*/bin/pg_ctl"),
    ]
    return max(installed, key=lambda path: int(path.parts[-3]), default=None)


@pytest.fixture(scope="session")
def database_url(tmp_path_factory):
    """A throwaway PostgreSQL server. It never touches an installed service or its data."""
    pg_ctl = find_pg_ctl()
    if pg_ctl is None:
        pytest.skip("PostgreSQL programs (pg_ctl, initdb) were not found")

    root = tmp_path_factory.mktemp("postgres")
    data, log, port = root / "data", root / "server.log", free_port()
    env = {name: value for name, value in os.environ.items() if not name.startswith("PG")}

    def run(program: str, *args: str) -> None:
        # Output is not captured: the server would inherit the pipe and block this call.
        subprocess.run(
            [str(pg_ctl.with_name(program + pg_ctl.suffix)), *args],
            env=env,
            check=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    run("initdb", "-D", str(data), "-U", "test", "-A", "trust", "-E", "UTF8", "--locale=C", "-N")
    options = f"-p {port} -c listen_addresses=127.0.0.1 -c fsync=off"
    if os.name != "nt":
        options += f" -c unix_socket_directories={root}"
    try:
        run("pg_ctl", "start", "-D", str(data), "-l", str(log), "-o", options, "-w")
        yield f"postgresql://test@127.0.0.1:{port}/postgres"
    finally:
        if (data / "postmaster.pid").exists():
            run("pg_ctl", "stop", "-D", str(data), "-m", "immediate", "-w")


@pytest.fixture
def alembic_config(database_url, monkeypatch):
    monkeypatch.setenv("WORKFORCE_API_DATABASE_URL", database_url)
    return Config(Path(__file__).parents[1] / "alembic.ini")
