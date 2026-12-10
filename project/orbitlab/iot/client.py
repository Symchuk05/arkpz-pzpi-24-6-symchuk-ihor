"""Клієнт синтетичної телеметрії навчального макета.

Поводиться як прошивка ESP32: читає профіль джерела з Web API, генерує виміри
струму й температури, надсилає пакетом. Якщо API недоступне - складає пакети в
локальний буфер і повторює спробу, щоб дані не губилися.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import random
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("telemetry")


@dataclass
class Config:
    api_url: str
    email: str
    password: str
    experiment_id: int
    buffer_path: Path
    interval_seconds: int
    led_voltage_v: float
    seed: int
    wait_seconds: int


def load_config() -> Config:
    return Config(
        api_url=os.getenv("ORBITLAB_API_URL", "http://127.0.0.1:8000"),
        email=os.getenv("ORBITLAB_EMAIL", "admin@orbitlab.ua"),
        password=os.getenv("ORBITLAB_PASSWORD", "Admin12345!"),
        experiment_id=int(os.getenv("ORBITLAB_EXPERIMENT_ID", "1")),
        buffer_path=Path(os.getenv("ORBITLAB_BUFFER", "telemetry_buffer.json")),
        interval_seconds=int(os.getenv("ORBITLAB_INTERVAL", "3")),
        led_voltage_v=float(os.getenv("ORBITLAB_LED_VOLTAGE", "5.0")),
        seed=int(os.getenv("ORBITLAB_SEED", "101")),
        wait_seconds=int(os.getenv("ORBITLAB_WAIT", "120")),
    )


class TelemetryClient:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.token: str | None = None
        self.experiment_id: int | None = config.experiment_id or None
        self.profile_data: dict | None = None
        self.rng = random.Random(config.seed)
        self.last_sent_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        self.sequence = 0

    # --- автентифікація ---
    def wait_for_api(self) -> None:
        """Чекає, доки API підніметься: у compose база й міграції стартують першими."""
        deadline = time.monotonic() + self.config.wait_seconds
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{self.config.api_url}/health", timeout=2).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            log.info("API ще не готове, повторюю через 2 с")
            time.sleep(2)
        raise SystemExit("API не піднялося за відведений час")

    def login(self) -> bool:
        try:
            response = httpx.post(
                f"{self.config.api_url}/api/auth/token",
                data={"username": self.config.email, "password": self.config.password},
                timeout=5,
            )
            response.raise_for_status()
            self.token = response.json()["access_token"]
            log.info("Авторизація успішна, макет готовий до передачі")
            return True
        except httpx.HTTPError as error:
            log.warning("Авторизація не вдалася: %s", error)
            return False

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    # --- буфер ---
    def _read_buffer(self) -> list[dict]:
        if not self.config.buffer_path.exists():
            return []
        try:
            return json.loads(self.config.buffer_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []

    def _write_buffer(self, items: list[dict]) -> None:
        if items:
            self.config.buffer_path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        elif self.config.buffer_path.exists():
            self.config.buffer_path.unlink()

    def buffered(self) -> int:
        return len(self._read_buffer())

    # --- телеметрія ---
    def resolve_experiment(self) -> bool:
        """Бере активний експеримент, якщо id не задано вручну (зручно в compose)."""
        if self.experiment_id is not None:
            return True
        try:
            response = httpx.get(f"{self.config.api_url}/api/experiments", headers=self.headers, timeout=5)
            response.raise_for_status()
            rows = response.json()
        except httpx.HTTPError as error:
            log.warning("Список експериментів недоступний: %s", error)
            return False
        if not rows:
            log.warning("У базі немає жодного експерименту, чекаю на сідер")
            return False
        running = [row for row in rows if row["status"] == "running"]
        chosen = max(running or rows, key=lambda row: row["id"])
        self.experiment_id = int(chosen["id"])
        log.info("Обрано експеримент №%s «%s»", chosen["id"], chosen["title"])
        return True

    def _load_profile(self) -> dict:
        if self.profile_data is not None:
            return self.profile_data
        response = httpx.get(
            f"{self.config.api_url}/api/experiments/{self.experiment_id}",
            headers=self.headers,
            timeout=5,
        )
        response.raise_for_status()
        profile_id = response.json()["profile_id"]
        profile = httpx.get(
            f"{self.config.api_url}/api/profiles/{profile_id}", headers=self.headers, timeout=5
        )
        profile.raise_for_status()
        self.profile_data = profile.json()
        log.info("Профіль LED завантажено з API: id=%s, точок %d", profile_id, len(self.profile_data["points"]))
        return self.profile_data

    @staticmethod
    def _curve(points: list[dict], minute: float) -> float:
        ordered = sorted(points, key=lambda p: float(p["minute"]))
        if not ordered:
            return 0.0
        if minute <= float(ordered[0]["minute"]):
            return float(ordered[0]["power_w"])
        for left, right in zip(ordered, ordered[1:]):
            m0, p0 = float(left["minute"]), float(left["power_w"])
            m1, p1 = float(right["minute"]), float(right["power_w"])
            if m0 <= minute <= m1:
                span = m1 - m0 or 1
                return p0 + (p1 - p0) * (minute - m0) / span
        return float(ordered[-1]["power_w"])

    def _sample(self, profile: dict, minute: float | None = None) -> dict:
        """Кадр як у прошивки: LED отримує min(попит, генерація), струм рахуємо за 5 В."""
        self.sequence += 1
        if minute is None:
            minute = self.sequence * self.config.interval_seconds / 60.0
        generation = self._curve(profile["points"], minute)
        demand_points = profile.get("load_points") or []
        demand = self._curve(demand_points, minute) if demand_points else generation * 0.8
        delivered = round(min(generation, demand), 3)
        current = round(delivered / self.config.led_voltage_v + self.rng.uniform(-0.02, 0.02), 3)
        temperature = round(22.0 + 6.0 * (delivered / max(generation, 0.1)) + self.rng.uniform(-0.6, 0.6), 2)
        return {
            "current_a": max(0.0, current),
            "temperature_c": temperature,
            "led_load_w": delivered,
            "measured_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(),
            "is_synthetic": True,
            "quality_flag": "ok",
            "source": "telemetry-client",
        }

    def send(self, items: list[dict]) -> bool:
        try:
            response = httpx.post(
                f"{self.config.api_url}/api/experiments/{self.experiment_id}/measurements/batch",
                headers=self.headers,
                json={"items": items},
                timeout=8,
            )
            if response.status_code == 401:
                self.token = None
                self.login()
                return False
            response.raise_for_status()
            log.info("Пакет із %d вимірів прийнято: HTTP %s", len(items), response.status_code)
            return True
        except httpx.HTTPError as error:
            log.warning("Не вдалося надіслати пакет: %s", error)
            return False

    def cycle(self) -> None:
        if self.token is None and not self.login():
            return
        if not self.resolve_experiment():
            return
        try:
            profile = self._load_profile()
        except httpx.HTTPError as error:
            log.warning("Профіль недоступний: %s", error)
            return

        pending = self._read_buffer()
        item = self._sample(profile)
        log.info(
            "Кадр: current_a=%.3f temperature_c=%.2f led_load_w=%.2f synthetic=true",
            item["current_a"],
            item["temperature_c"],
            item["led_load_w"],
        )
        pending.append(item)
        if pending and self.send(pending):
            self._write_buffer([])
            log.info("Буфер порожній: накопичені виміри пішли на сервер")
        else:
            self._write_buffer(pending)
            log.warning("Виміри збережено в локальний буфер: %d", len(pending))
        self.last_sent_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

    def run_forever(self) -> None:
        log.info("Клієнт телеметрії стартував: %s, інтервал %d с", self.config.api_url, self.config.interval_seconds)
        self.wait_for_api()
        while True:
            self.cycle()
            time.sleep(self.config.interval_seconds)


if __name__ == "__main__":
    TelemetryClient(load_config()).run_forever()
