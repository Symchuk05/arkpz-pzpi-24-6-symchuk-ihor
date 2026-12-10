import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="orbitlab-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "rules"
os.environ["OFFLINE_MINUTES"] = "5"

import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture(scope="session")
def client():
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def token(client):
    response = client.post(
        "/api/auth/token", data={"username": "admin@orbitlab.ua", "password": "Admin12345!"}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture(scope="session")
def headers(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def operator_headers(client, headers):
    response = client.post(
        "/api/users",
        headers=headers,
        json={
            "email": "operator@orbitlab.ua",
            "full_name": "Оператор зміни",
            "role": "operator",
            "password": "Operator123!",
        },
    )
    assert response.status_code in (201, 409), response.text
    login = client.post(
        "/api/auth/token", data={"username": "operator@orbitlab.ua", "password": "Operator123!"}
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture(scope="session")
def context(client, headers):
    mockup = client.post(
        "/api/mockups",
        headers=headers,
        json={"name": "Навчальний макет «Орбіта-1»", "serial_number": "ORB-MK-2026-0148"},
    )
    assert mockup.status_code == 201, mockup.text
    mockup_id = mockup.json()["id"]

    channels = [
        {"code": "current_main", "kind": "current", "unit": "А", "source_label": "датчик струму INA219"},
        {"code": "temp_board", "kind": "temperature", "unit": "°C", "source_label": "термопара макета"},
        {
            "code": "source_synthetic",
            "kind": "led_load",
            "unit": "Вт",
            "source_label": "синтетичний профіль джерела",
            "is_synthetic": True,
            "min_valid": 0,
            "max_valid": 100,
        },
    ]
    for channel in channels:
        response = client.post(f"/api/mockups/{mockup_id}/channels", headers=headers, json=channel)
        assert response.status_code == 201, response.text

    profile = client.post(
        "/api/profiles",
        headers=headers,
        json={
            "name": "Сценарій «затемнення»",
            "source_kind": "solar",
            "description": "Провал генерації посередині сеансу",
            "peak_power_w": 5.0,
            "points": [
                {"minute": 0, "power_w": 4.2},
                {"minute": 30, "power_w": 4.8},
                {"minute": 60, "power_w": 0.6},
                {"minute": 90, "power_w": 4.6},
                {"minute": 120, "power_w": 2.0},
            ],
            "load_points": [
                {"minute": 0, "power_w": 1.2},
                {"minute": 30, "power_w": 1.6},
                {"minute": 60, "power_w": 3.9},
                {"minute": 90, "power_w": 2.4},
                {"minute": 120, "power_w": 1.8},
            ],
        },
    )
    assert profile.status_code == 201, profile.text
    profile_id = profile.json()["id"]

    experiment = client.post(
        "/api/experiments",
        headers=headers,
        json={
            "mockup_id": mockup_id,
            "profile_id": profile_id,
            "title": "Сеанс 1: затемнення джерела",
            "limit_current_a": 0.6,
            "limit_temp_c": 55.0,
            "limit_deficit_pct": 35.0,
        },
    )
    assert experiment.status_code == 201, experiment.text
    return {
        "mockup_id": mockup_id,
        "profile_id": profile_id,
        "experiment_id": experiment.json()["id"],
    }
