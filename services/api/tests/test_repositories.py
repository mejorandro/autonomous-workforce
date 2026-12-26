import pytest
from alembic import command
from fastapi.testclient import TestClient

from workforce_api.app import create_app
from workforce_api.settings import Settings

URL = "/api/v1/repositories"
GITHUB = "https://github.com/owner/repo"


@pytest.fixture
def api(database_url, alembic_config):
    """An API connected to a migrated, empty database."""
    command.upgrade(alembic_config, "head")
    with TestClient(create_app(Settings(database_url=database_url))) as client:
        yield client
    command.downgrade(alembic_config, "base")


def test_register_with_defaults(api):
    response = api.post(URL, json={"url": GITHUB})

    assert response.status_code == 201
    created = response.json()
    assert created["id"].startswith("repo_")
    assert created["name"] == "repo"
    assert created["provider"] == "github"
    assert created["default_branch"] is None
    assert created["created_at"].endswith("Z")
    assert created["access"] == {"method": "anonymous", "credential_name": None}
    assert api.get(f"{URL}/{created['id']}").json() == created
    assert api.get(URL).json() == [created]


def test_register_with_full_git_configuration(api):
    body = {
        "url": "https://git.example.com/team/app.git",
        "name": "Customer app",
        "provider": "other",
        "default_branch": "develop",
        "access": {"method": "token", "credential_name": "GIT_CREDENTIAL_EXAMPLE"},
    }

    created = api.post(URL, json=body).json()

    assert {key: created[key] for key in body} == body


def test_ssh_uses_the_agent_by_default(api):
    created = api.post(URL, json={"url": "git@github.com:owner/repo.git"}).json()

    assert created["access"]["method"] == "ssh_agent"


def test_same_repository_cannot_be_registered_twice(api):
    api.post(URL, json={"url": GITHUB})

    response = api.post(URL, json={"url": "git@github.com:Owner/Repo.git"})

    assert response.status_code == 409
    assert len(api.get(URL).json()) == 1


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"url": "https://hunter2@github.com/owner/repo"},
        {"url": GITHUB, "token": "hunter2"},
        {"url": GITHUB, "default_branch": "--upload-pack=calc"},
        {"url": GITHUB, "provider": "other"},
        {"url": GITHUB, "name": "  "},
        {"url": GITHUB, "access": {"method": "ssh_agent"}},
        {"url": GITHUB, "access": {"method": "token"}},
        {"url": GITHUB, "access": {"method": "token", "credential_name": "ghp_hunter2"}},
        {"url": GITHUB, "access": {"method": "token", "credential_name": "ANTHROPIC_API_KEY"}},
        {"url": GITHUB, "access": {"method": "anonymous", "credential_name": "GIT_CREDENTIAL_A"}},
        {"url": "git@github.com:owner/repo", "access": {"method": "anonymous"}},
    ],
)
def test_invalid_registrations_store_nothing_and_do_not_echo_input(api, body):
    response = api.post(URL, json=body)

    assert response.status_code == 422
    assert "hunter2" not in response.text
    assert api.get(URL).json() == []


def test_update_changes_only_the_fields_sent(api):
    created = api.post(URL, json={"url": GITHUB, "default_branch": "main"}).json()
    item = f"{URL}/{created['id']}"
    access = {"method": "token", "credential_name": "GIT_CREDENTIAL_GITHUB"}

    updated = api.patch(item, json={"access": access}).json()

    assert updated["updated_at"] > created["updated_at"]
    assert updated == {**created, "access": access, "updated_at": updated["updated_at"]}
    assert api.patch(item, json={"default_branch": None}).json()["default_branch"] is None
    assert api.get(item).json()["access"] == access


@pytest.mark.parametrize(
    "body",
    [
        {"url": "https://github.com/owner/other"},
        {"name": None},
        {"access": None},
        {"access": {"method": "ssh_agent"}},
        {"default_branch": "a..b"},
    ],
)
def test_invalid_updates_change_nothing(api, body):
    created = api.post(URL, json={"url": GITHUB}).json()

    response = api.patch(f"{URL}/{created['id']}", json=body)

    assert response.status_code == 422
    assert api.get(f"{URL}/{created['id']}").json() == created


def test_unknown_repository_is_not_found(api):
    assert api.get(f"{URL}/repo_missing").status_code == 404
    assert api.patch(f"{URL}/repo_missing", json={"name": "x"}).status_code == 404


def test_database_down_is_reported(client):
    response = client.get(URL)

    assert response.status_code == 503
    assert response.json() == {"detail": "The database is unavailable"}


def test_missing_migrations_are_reported(database_url):
    with TestClient(create_app(Settings(database_url=database_url))) as client:
        response = client.get(URL)

    assert response.status_code == 503
    assert "alembic upgrade head" in response.json()["detail"]
