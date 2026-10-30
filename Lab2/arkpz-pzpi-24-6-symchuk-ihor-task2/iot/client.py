"""HTTP-клієнт IoT з буферизацією та повторними спробами."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Iterable

import httpx

from iot.config import IoTConfig
from iot.sensors import SensorReading

logger = logging.getLogger("ecopulse.iot")


class EcoPulseIoTClient:
    def __init__(self, config: IoTConfig | None = None, http_client: httpx.Client | None = None):
        self.config = config or IoTConfig()
        self._http = http_client or httpx.Client(timeout=self.config.timeout_seconds)
        self._token: str | None = None
        self._buffer_path = Path(self.config.buffer_path)

    def authenticate(self) -> str:
        response = self._http.post(
            f"{self.config.api_url}/api/auth/token",
            json={"email": self.config.email, "password": self.config.password},
        )
        response.raise_for_status()
        self._token = response.json()["access_token"]
        return self._token

    def _headers(self) -> dict[str, str]:
        if self._token is None:
            self.authenticate()
        return {"Authorization": f"Bearer {self._token}"}

    def send_batch(self, readings: Iterable[SensorReading]) -> bool:
        payload = {
            "items": [
                {
                    "device_id": self.config.device_id,
                    "value": reading.value,
                    "quality_flag": reading.quality_flag,
                }
                for reading in readings
            ]
        }
        if not payload["items"]:
            return True

        last_error: Exception | None = None
        for attempt in range(1, self.config.max_retries + 1):
            try:
                response = self._http.post(
                    f"{self.config.api_url}/api/measurements/batch",
                    json=payload,
                    headers=self._headers(),
                )
                if response.status_code == 401:
                    self._token = None
                    self.authenticate()
                    continue
                response.raise_for_status()
                self._drain_buffer()
                return True
            except Exception as exc:  # noqa: BLE001 - клієнт має пережити будь-який збій мережі
                last_error = exc
                logger.warning("Спроба %s/%s не вдалася: %s", attempt, self.config.max_retries, exc)
                time.sleep(min(2 ** attempt * 0.1, 2.0))
        logger.error("Не вдалося передати пакет: %s", last_error)
        self._append_buffer(payload)
        return False

    def _append_buffer(self, payload: dict) -> None:
        existing = []
        if self._buffer_path.exists():
            try:
                existing = json.loads(self._buffer_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                existing = []
        existing.extend(payload["items"])
        self._buffer_path.write_text(json.dumps(existing, ensure_ascii=False), encoding="utf-8")

    def _drain_buffer(self) -> None:
        if not self._buffer_path.exists():
            return
        try:
            items = json.loads(self._buffer_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            self._buffer_path.unlink(missing_ok=True)
            return
        if not items:
            self._buffer_path.unlink(missing_ok=True)
            return
        response = self._http.post(
            f"{self.config.api_url}/api/measurements/batch",
            json={"items": items},
            headers=self._headers(),
        )
        if response.status_code < 300:
            self._buffer_path.unlink(missing_ok=True)

    def run_once(self, readings: Iterable[SensorReading]) -> bool:
        return self.send_batch(readings)
