"""Інтеграційні тести API та взаємодії з базою даних."""
import datetime as dt

from fastapi.testclient import TestClient


def create_building(client: TestClient, headers: dict, name: str = "Корпус А") -> int:
    response = client.post(
        "/api/buildings",
        json={"name": name, "address": "вул. Науки, 14", "city": "Харків", "area_m2": 1200.5},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def create_device(client: TestClient, headers: dict, building_id: int, serial: str = "MTR-001") -> int:
    response = client.post(
        "/api/devices",
        json={"building_id": building_id, "serial_number": serial, "device_type": "meter", "unit": "kWh"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_required(client):
    assert client.get("/api/buildings").status_code == 401


def test_login_and_me(client, auth_headers):
    response = client.get("/api/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_building_crud(client, auth_headers):
    building_id = create_building(client, auth_headers)
    response = client.get(f"/api/buildings/{building_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Корпус А"

    response = client.patch(
        f"/api/buildings/{building_id}", json={"area_m2": 1500.0}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["area_m2"] == 1500.0

    response = client.delete(f"/api/buildings/{building_id}", headers=auth_headers)
    assert response.status_code == 204


def test_measurement_and_consumption(client, auth_headers):
    building_id = create_building(client, auth_headers, "Корпус Б")
    device_id = create_device(client, auth_headers, building_id, "MTR-002")
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    for value in (10.0, 12.5, 8.0):
        response = client.post(
            "/api/measurements",
            json={"device_id": device_id, "value": value, "measured_at": now.isoformat()},
            headers=auth_headers,
        )
        assert response.status_code == 201, response.text

    response = client.get(
        "/api/analytics/consumption",
        params={
            "building_id": building_id,
            "date_from": now.date().isoformat(),
            "date_to": now.date().isoformat(),
            "period": "day",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["total_kwh"] == 30.5
    assert response.json()["points"][0]["samples"] == 3


def test_anomaly_detection(client, auth_headers):
    building_id = create_building(client, auth_headers, "Корпус В")
    device_id = create_device(client, auth_headers, building_id, "MTR-003")
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    for value in [10.0] * 10 + [100.0]:
        client.post(
            "/api/measurements",
            json={"device_id": device_id, "value": value, "measured_at": now.isoformat()},
            headers=auth_headers,
        )
    response = client.get(
        "/api/analytics/anomalies", params={"device_id": device_id, "threshold": 2.0}, headers=auth_headers
    )
    assert response.status_code == 200
    assert any(item["value"] == 100.0 for item in response.json())


def test_alerts_evaluate_and_resolve(client, auth_headers):
    building_id = create_building(client, auth_headers, "Корпус Г")
    device_id = create_device(client, auth_headers, building_id, "MTR-004")
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    client.post(
        "/api/measurements",
        json={"device_id": device_id, "value": 80.0, "measured_at": now.isoformat()},
        headers=auth_headers,
    )
    response = client.post(f"/api/alerts/evaluate/{building_id}", headers=auth_headers)
    assert response.status_code == 200
    alerts = response.json()
    assert any(item["rule_type"] == "high_daily_load" for item in alerts)

    alert_id = alerts[0]["id"]
    response = client.post(f"/api/alerts/{alert_id}/resolve", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["resolved_at"] is not None


def test_admin_stats_and_audit(client, auth_headers):
    response = client.get("/api/admin/stats", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["users"] >= 1

    response = client.get("/api/admin/audit", headers=auth_headers)
    assert response.status_code == 200
    assert len(response.json()) >= 1


def test_create_operator_and_forbidden_admin_access(client, auth_headers):
    response = client.post(
        "/api/users",
        json={
            "email": "operator@ecopulse.ua",
            "full_name": "Оператор Тестовий",
            "password": "Operator123!",
            "role": "operator",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text

    token = client.post(
        "/api/auth/token",
        json={"email": "operator@ecopulse.ua", "password": "Operator123!"},
    ).json()["access_token"]
    response = client.get("/api/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
