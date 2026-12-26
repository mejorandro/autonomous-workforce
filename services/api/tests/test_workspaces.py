import base64
import functools
import json
import os
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from alembic import command
from fastapi.testclient import TestClient

from workforce_api.app import create_app
from workforce_api.settings import Settings
from workforce_worker import __main__ as cli
from workforce_worker import workspaces
from workforce_worker.git import GitError, run_git
from workforce_worker.workspaces import clone_repository

TOKEN = "hunter2-token"


def git(*args, cwd):
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    return subprocess.run(
        ["git", *identity, *args], cwd=cwd, env=env, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def served(tmp_path):
    """A bare repository with branches trunk (default) and develop, and a tag."""
    source = tmp_path / "source"
    source.mkdir()
    git("init", "-q", "-b", "trunk", cwd=source)
    (source / "file.txt").write_bytes(b"one\n")
    git("add", ".", cwd=source)
    git("commit", "-qm", "one", cwd=source)
    git("tag", "v1", cwd=source)
    git("switch", "-qc", "develop", cwd=source)
    (source / "file.txt").write_bytes(b"two\n")
    git("commit", "-qam", "two", cwd=source)
    git("switch", "-q", "trunk", cwd=source)
    (tmp_path / "www").mkdir()
    git("clone", "-q", "--bare", str(source), str(tmp_path / "www" / "repo.git"), cwd=tmp_path)
    git("update-server-info", cwd=tmp_path / "www" / "repo.git")
    return tmp_path / "www"


@pytest.fixture
def clone(tmp_path):
    """Clone through the internal function, which also accepts test-only transports."""

    def run(source, **options):
        defaults = {
            "branch": None,
            "token": None,
            "token_origin": None,
            "protocols": "file",
            "workspaces_dir": tmp_path / "workspaces",
            "timeout": 60,
        }
        return workspaces._clone(str(source), **(defaults | options))

    return run


@pytest.fixture
def http_server():
    servers = []

    def start(handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{server.server_port}"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


class PrivateHandler(SimpleHTTPRequestHandler):
    """Serves files only to requests that carry the token."""

    expected = "Basic " + base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()

    def do_GET(self):
        if self.headers["Authorization"] == self.expected:
            return super().do_GET()
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="test"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


def leftovers(tmp_path):
    root = tmp_path / "workspaces"
    return list(root.iterdir()) if root.exists() else []


def test_clones_the_remote_default_branch(served, clone):
    workspace = clone(served / "repo.git")

    assert workspace.branch == "trunk"
    assert workspace.commit == git("rev-parse", "trunk", cwd=served / "repo.git")
    assert (workspace.path / "file.txt").read_bytes() == b"one\n"


def test_clones_the_configured_branch(served, clone):
    workspace = clone(served / "repo.git", branch="develop")

    assert workspace.branch == "develop"
    assert (workspace.path / "file.txt").read_bytes() == b"two\n"


def test_each_clone_is_independent(served, clone):
    first, second = clone(served / "repo.git"), clone(served / "repo.git")
    (first.path / "file.txt").write_text("changed")

    assert first.path != second.path
    assert (second.path / "file.txt").read_bytes() == b"one\n"


def test_failures_leave_nothing_behind(served, clone, tmp_path):
    empty = tmp_path / "empty.git"
    git("init", "-q", "--bare", str(empty), cwd=tmp_path)

    for source, branch, message in [
        (served / "repo.git", "missing", "Remote branch missing not found"),
        (served / "repo.git", "v1", "is a tag"),
        (tmp_path / "nowhere", None, "not appear to be a git repository"),
        (empty, None, "no commits"),
    ]:
        with pytest.raises(GitError, match=message):
            clone(source, branch=branch)

    assert leftovers(tmp_path) == []


def test_timeout_stops_the_clone_and_cleans_up(clone, http_server, tmp_path):
    release = threading.Event()

    class SilentHandler(PrivateHandler):
        def do_GET(self):
            release.wait(30)

    try:
        with pytest.raises(GitError, match="did not finish within 1 seconds"):
            clone(f"{http_server(SilentHandler)}/repo.git", protocols="http", timeout=1)
    finally:
        release.set()
    assert leftovers(tmp_path) == []


def test_token_is_used_but_never_stored(served, clone, http_server):
    origin = http_server(functools.partial(PrivateHandler, directory=str(served)))

    workspace = clone(f"{origin}/repo.git", protocols="http", token=TOKEN, token_origin=origin)

    assert (workspace.path / "file.txt").exists()
    stored = [path for path in workspace.path.parent.rglob("*") if path.is_file()]
    assert stored
    assert not any(TOKEN.encode() in path.read_bytes() for path in stored)


def test_wrong_token_fails_without_showing_it(served, clone, http_server, tmp_path):
    origin = http_server(functools.partial(PrivateHandler, directory=str(served)))

    with pytest.raises(GitError, match="Access was denied") as error:
        clone(f"{origin}/repo.git", protocols="http", token="wrong-token", token_origin=origin)

    assert "wrong-token" not in str(error.value)
    assert leftovers(tmp_path) == []


def test_token_is_not_sent_to_another_server(clone, http_server):
    received = []

    class OtherHandler(PrivateHandler):
        def do_GET(self):
            received.append(self.headers["Authorization"])
            super().do_GET()

    other = http_server(OtherHandler)

    class RedirectHandler(PrivateHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", other + self.path)
            self.send_header("Content-Length", "0")
            self.end_headers()

    origin = http_server(RedirectHandler)

    with pytest.raises(GitError):
        clone(f"{origin}/repo.git", protocols="http", token=TOKEN, token_origin=origin)

    assert received and set(received) == {None}


def test_machine_configuration_and_hooks_are_ignored(served, clone, tmp_path, monkeypatch):
    marker = tmp_path / "hook-ran"
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    hook = hooks / "post-checkout"
    hook.write_text(f'#!/bin/sh\necho ran > "{marker.as_posix()}"\n', newline="\n")
    hook.chmod(0o755)
    config = tmp_path / "gitconfig"
    config.write_text(f"[core]\n\thooksPath = {hooks.as_posix()}\n\tautocrlf = true\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))

    # The hook works when Git does use this configuration.
    subprocess.run(
        ["git", "clone", "-q", str(served / "repo.git"), str(tmp_path / "control")], check=True
    )
    assert marker.exists()
    marker.unlink()

    workspace = clone(served / "repo.git")

    assert not marker.exists()
    assert (workspace.path / "file.txt").read_bytes() == b"one\n"


def test_worker_secrets_do_not_reach_git(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CREDENTIAL_OTHER", "hunter2")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "hunter2")
    monkeypatch.setenv("WORKFORCE_API_DATABASE_URL", "hunter2")

    output = run_git("-c", "alias.show-env=!env", "show-env", cwd=tmp_path, timeout=30)

    assert "GIT_TERMINAL_PROMPT=0" in output
    assert "hunter2" not in output


def test_links_in_the_repository_are_not_created(served, clone, tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    target.write_text("../../outside", newline="")
    blob = git("hash-object", "-w", str(target), cwd=source)
    git("update-index", "--add", "--cacheinfo", f"120000,{blob},link", cwd=source)
    git("commit", "-qm", "link", cwd=source)

    link = clone(source).path / "link"

    assert not link.is_symlink()
    assert link.read_text() == "../../outside"


@pytest.mark.parametrize(
    ("url", "branch", "token"),
    [
        ("file:///srv/repo", None, None),
        ("C:/repos/app", None, None),
        ("https://user:pass@example.com/a", None, None),
        ("https://example.com/a", "--upload-pack=calc", None),
        ("git@example.com:a/b", None, TOKEN),
    ],
)
def test_unsafe_requests_never_start_git(monkeypatch, tmp_path, url, branch, token):
    monkeypatch.setattr(workspaces, "run_git", lambda *a, **k: pytest.fail("Git was started"))

    with pytest.raises((ValueError, GitError)):
        clone_repository(url, branch=branch, token=token, workspaces_dir=tmp_path, timeout=5)


@pytest.fixture
def register(database_url, alembic_config, monkeypatch, tmp_path):
    command.upgrade(alembic_config, "head")
    monkeypatch.setenv("WORKFORCE_WORKER_WORKSPACES_DIR", str(tmp_path / "workspaces"))
    with TestClient(create_app(Settings(database_url=database_url))) as client:
        yield lambda **body: client.post("/api/v1/repositories", json=body).json(), client
    command.downgrade(alembic_config, "base")


def test_command_clones_and_saves_the_default_branch(register, served, monkeypatch, capsys):
    create, client = register
    repository = create(url="https://git.example.com/team/repo")

    def local_clone(source, **options):
        assert source == "https://git.example.com/team/repo"
        assert options["protocols"] == "https"
        return original(str(served / "repo.git"), **(options | {"protocols": "file"}))

    original = workspaces._clone
    monkeypatch.setattr(workspaces, "_clone", local_clone)

    cli.main(["clone", repository["id"]])

    result = json.loads(capsys.readouterr().out)
    assert result["branch"] == "trunk"
    assert os.path.isfile(os.path.join(result["path"], "file.txt"))
    saved = client.get(f"/api/v1/repositories/{repository['id']}").json()
    assert saved["default_branch"] == "trunk"


def test_command_reports_missing_repository_and_credential(register):
    create, _ = register
    repository = create(
        url="https://git.example.com/team/repo",
        access={"method": "token", "credential_name": "GIT_CREDENTIAL_TEST"},
    )

    with pytest.raises(SystemExit, match="Repository not found"):
        cli.main(["clone", "repo_missing"])
    with pytest.raises(SystemExit, match="GIT_CREDENTIAL_TEST is not set"):
        cli.main(["clone", repository["id"]])


def test_command_reports_bad_worker_settings(monkeypatch):
    monkeypatch.setenv("WORKFORCE_WORKER_WORKSPACES_DIR", "relative")

    with pytest.raises(SystemExit, match="WORKFORCE_WORKER_WORKSPACES_DIR: must be an absolute"):
        cli.main(["clone", "repo_x"])
