"""Спільні фікстури для тестів EcoPulse."""
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DB = Path(__file__).parent / "test_ecopulse.db"
os.environ["ECOPULSE_DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["ECOPULSE_SECRET_KEY"] = "test-secret-key"


@pytest.fixture(scope="session", autouse=True)
def clean_database():
    if TEST_DB.exists():
        TEST_DB.unlink()
    yield
    if TEST_DB.exists():
        TEST_DB.unlink()


@pytest.fixture()
def client():
    from main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_token(client):
    response = client.post(
        "/api/auth/token",
        json={"email": "admin@ecopulse.ua", "password": "Admin12345!"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture()
def auth_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}
