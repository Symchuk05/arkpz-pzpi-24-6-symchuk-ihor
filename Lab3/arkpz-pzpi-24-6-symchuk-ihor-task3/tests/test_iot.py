"""Тести IoT-клієнта: автентифікація, пакетна передача та буферизація."""
import json

import httpx

from iot.client import EcoPulseIoTClient
from iot.config import IoTConfig
from iot.sensors import EnergyMeter, SensorReading


def make_config(tmp_path) -> IoTConfig:
    return IoTConfig(
        api_url="http://testserver",
        device_id=1,
        buffer_path=str(tmp_path / "buffer.json"),
        max_retries=1,
    )


def test_meter_is_deterministic():
    first = [EnergyMeter(seed=7).read().value for _ in range(3)]
    second = [EnergyMeter(seed=7).read().value for _ in range(3)]
    assert first == second
    assert all(value >= 0 for value in first)


def test_send_batch_success(tmp_path):
    calls = {"auth": 0, "batch": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/token":
            calls["auth"] += 1
            return httpx.Response(200, json={"access_token": "token"})
        if request.url.path == "/api/measurements/batch":
            calls["batch"] += 1
            return httpx.Response(201, json=[])
        return httpx.Response(404)

    client = EcoPulseIoTClient(make_config(tmp_path), httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.run_once([SensorReading(10.0), SensorReading(12.0)]) is True
    assert calls == {"auth": 1, "batch": 1}


def test_send_batch_buffers_on_failure(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/auth/token":
            return httpx.Response(200, json={"access_token": "token"})
        return httpx.Response(503)

    config = make_config(tmp_path)
    client = EcoPulseIoTClient(config, httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.run_once([SensorReading(5.0)]) is False

    buffered = json.loads((tmp_path / "buffer.json").read_text(encoding="utf-8"))
    assert buffered[0]["value"] == 5.0
