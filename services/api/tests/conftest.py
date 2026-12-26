import os

import pytest
from fastapi.testclient import TestClient

from workforce_api.app import create_app
from workforce_api.settings import Settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch, tmp_path):
    """Keep the developer's variables and .env file out of the tests."""
    for name in list(os.environ):
        if name.upper().startswith("WORKFORCE_API_"):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def client():
    with TestClient(create_app(Settings(environment="test"))) as test_client:
        yield test_client
