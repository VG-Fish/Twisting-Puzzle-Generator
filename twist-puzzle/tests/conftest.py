"""Fixtures for the tests of the server: a project folder with the default settings, and the app serving it."""
import pytest
from fastapi.testclient import TestClient

from core.config import Config, save
from server.app import create_app


@pytest.fixture
def project(tmp_path):
    save(Config(), tmp_path / "config.json")
    return tmp_path


@pytest.fixture
def web(project):
    return TestClient(create_app(project), base_url="http://127.0.0.1")
