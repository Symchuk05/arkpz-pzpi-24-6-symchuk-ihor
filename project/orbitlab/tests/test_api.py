from __future__ import annotations

import pytest


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "orbitlab-api"


def test_auth_required(client):
    response = client.get("/api/mockups")
    assert response.status_code == 401


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/auth/token", data={"username": "admin@orbitlab.ua", "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_login_returns_token_and_identity(client, headers):
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_create_mockup(client, headers, context):
    response = client.get(f"/api/mockups/{context['mockup_id']}", headers=headers)
    assert response.status_code == 200
    assert response.json()["serial_number"] == "ORB-MK-2026-0148"


def test_operator_cannot_create_mockup(client, operator_headers):
    response = client.post(
        "/api/mockups",
        headers=operator_headers,
        json={"name": "Заборонений макет", "serial_number": "ORB-DENY-1"},
    )
    assert response.status_code == 403


def test_channels_are_labelled_synthetic(client, headers, context):
    response = client.get(f"/api/mockups/{context['mockup_id']}/channels", headers=headers)
    assert response.status_code == 200
    channels = response.json()
    assert len(channels) == 3
    synthetic = [c for c in channels if c["is_synthetic"]]
    assert len(synthetic) == 1
    assert synthetic[0]["source_label"] == "синтетичний профіль джерела"


def test_profile_points_must_be_sorted(client, headers, context):
    response = client.post(
        "/api/profiles",
        headers=headers,
        json={
            "name": "Несортований",
            "source_kind": "solar",
            "peak_power_w": 3.0,
            "points": [{"minute": 60, "power_w": 3.0}, {"minute": 0, "power_w": 0.1}],
        },
    )
    assert response.status_code == 422


def test_generate_profile_is_synthetic(client, headers):
    response = client.post(
        "/api/profiles/generate",
        headers=headers,
        json={"name": "Автогенерація", "source_kind": "hybrid", "peak_power_w": 6.0},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["is_synthetic"] is True
    minutes = [p["minute"] for p in body["points"]]
    assert minutes == sorted(minutes)


def test_simulate_produces_measurements(client, headers, context):
    response = client.post(
        f"/api/experiments/{context['experiment_id']}/simulate",
        headers=headers,
        json={"samples": 121, "interval_seconds": 60, "seed": 5},
    )
    assert response.status_code == 201, response.text
    items = response.json()
    assert len(items) == 121
    assert all(item["is_synthetic"] is True for item in items)


def test_batch_measurements(client, headers, context):
    payload = {
        "items": [
            {"current_a": 0.42, "temperature_c": 31.5, "led_load_w": 2.1, "quality_flag": "ok"},
            {"current_a": 0.51, "temperature_c": 33.2, "led_load_w": 2.55, "quality_flag": "ok"},
        ]
    }
    response = client.post(
        f"/api/experiments/{context['experiment_id']}/measurements/batch", headers=headers, json=payload
    )
    assert response.status_code == 201
    assert len(response.json()) == 2


def test_batch_requires_items(client, headers, context):
    response = client.post(
        f"/api/experiments/{context['experiment_id']}/measurements/batch", headers=headers, json={"items": []}
    )
    assert response.status_code == 422


def test_measurement_validation_rejects_negative_current(client, headers, context):
    response = client.post(
        f"/api/experiments/{context['experiment_id']}/measurements",
        headers=headers,
        json={"current_a": -1, "temperature_c": 25.0, "led_load_w": 1.0},
    )
    assert response.status_code == 422


def test_balance_report_has_deficit(client, headers, context):
    response = client.get(
        f"/api/analytics/balance?experiment_id={context['experiment_id']}&period=5min",
        headers=headers,
    )
    assert response.status_code == 200
    report = response.json()
    assert report["points"], "очікуємо агреговані точки"
    assert report["generation_wh"] > 0
    assert report["max_deficit_pct"] > 35, "сценарій «затемнення» має давати піковий дефіцит"


def test_invalid_period_returns_422(client, headers, context):
    response = client.get(
        f"/api/analytics/balance?experiment_id={context['experiment_id']}&period=year", headers=headers
    )
    assert response.status_code == 422


def test_unknown_experiment_returns_404(client, headers):
    response = client.get("/api/analytics/balance?experiment_id=999999", headers=headers)
    assert response.status_code == 404


def test_explain_falls_back_to_rules_without_llm(client, headers, context):
    response = client.post(
        "/api/analytics/explain", headers=headers, json={"experiment_id": context["experiment_id"]}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "rule-based"
    assert body["summary"]
    assert body["factors"]


def test_alert_rules_create_alerts(client, headers, context):
    response = client.post(
        f"/api/alerts/run?experiment_id={context['experiment_id']}", headers=headers
    )
    assert response.status_code == 200
    rule_types = {alert["rule_type"] for alert in response.json()}
    assert "balance_deficit" in rule_types
    assert any(rule.startswith("channel_offline:") for rule in rule_types)


def test_alert_rules_are_idempotent(client, headers, context):
    client.post(f"/api/alerts/run?experiment_id={context['experiment_id']}", headers=headers)
    again = client.post(f"/api/alerts/run?experiment_id={context['experiment_id']}", headers=headers)
    assert again.status_code == 200
    assert again.json() == []


def test_operator_can_resolve_alert_brush(client, headers, operator_headers):
    alerts = client.get("/api/alerts?only_open=true", headers=headers).json()
    assert alerts
    response = client.post(f"/api/alerts/{alerts[0]['id']}/resolve", headers=operator_headers)
    assert response.status_code == 403


def test_admin_stats(client, headers, context):
    response = client.get("/api/admin/stats", headers=headers)
    assert response.status_code == 200
    stats = response.json()
    assert stats["mockups"] >= 1
    assert stats["measurements"] >= 121


def test_audit_log_records_actions(client, headers):
    response = client.get("/api/admin/audit", headers=headers)
    assert response.status_code == 200
    actions = {row["action"] for row in response.json()}
    assert "create" in actions


def test_mockup_qr_is_png_with_contract(client, headers, context):
    response = client.get(f"/api/mockups/{context['mockup_id']}/qr.png", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_mockup_qr_unknown_returns_404(client, headers):
    response = client.get("/api/mockups/999999/qr.png", headers=headers)
    assert response.status_code == 404


def test_measurement_source_marks_channel_alive(client, headers, context):
    payload = {
        "items": [
            {
                "current_a": 0.33,
                "temperature_c": 29.0,
                "led_load_w": 1.65,
                "quality_flag": "ok",
                "source": "android-ble",
            }
        ]
    }
    response = client.post(
        f"/api/experiments/{context['experiment_id']}/measurements/batch", headers=headers, json=payload
    )
    assert response.status_code == 201
    assert response.json()[0]["source"] == "android-ble"
    channels = client.get(f"/api/mockups/{context['mockup_id']}/channels", headers=headers).json()
    physical = [c for c in channels if not c["is_synthetic"]]
    assert physical and all(c["last_seen_at"] for c in physical)


def test_manual_source_does_not_touch_channels(client, headers, context):
    channels = client.get(f"/api/mockups/{context['mockup_id']}/channels", headers=headers).json()
    before = {c["code"]: c["last_seen_at"] for c in channels if not c["is_synthetic"]}
    payload = {"items": [{"current_a": 0.2, "temperature_c": 28.0, "led_load_w": 1.0}]}
    response = client.post(
        f"/api/experiments/{context['experiment_id']}/measurements/batch", headers=headers, json=payload
    )
    assert response.status_code == 201
    after = {
        c["code"]: c["last_seen_at"]
        for c in client.get(f"/api/mockups/{context['mockup_id']}/channels", headers=headers).json()
        if not c["is_synthetic"]
    }
    assert before == after


def test_mobile_contract_fields_present(client, headers, context):
    experiments = client.get(
        f"/api/experiments?mockup_id={context['mockup_id']}", headers=headers
    ).json()
    assert experiments and {"id", "status", "title", "profile_id"} <= set(experiments[0])
    balance = client.get(
        f"/api/analytics/balance?experiment_id={context['experiment_id']}&period=5min", headers=headers
    ).json()
    assert {"deficit_pct", "max_deficit_pct", "points"} <= set(balance)
