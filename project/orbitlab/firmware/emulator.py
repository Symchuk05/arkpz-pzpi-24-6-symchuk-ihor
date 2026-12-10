"""Локальний емулятор прошивки ESP32 для OrbitLab.

Повторює логіку firmware/sketch.ino без Wokwi та інтернету: читає профіль LED з
API, генерує кадри (струм, температура, LED-навантаження), надсилає їх пакетом у
POST /api/experiments/{id}/measurements/batch, підтримує паузу й вибір тесту.

Керування зі stdin (як послідовний порт):
    pause            пауза (кадри не генеруються)
    resume           продовжити
    test 2           вибрати інший експеримент (серія)
    status           показати стан
    quit             вийти

Приклади:
    python firmware/emulator.py --experiment 1 --samples 8 --interval 2
    python firmware/emulator.py --auto-experiment
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import select
import sys
import time
import httpx

LED_VOLTAGE_V = 5.0
BOOT_TS = time.time()


def log(message: str) -> None:
    stamp = time.strftime("%H:%M:%S", time.localtime())
    print(f"[{stamp}] [esp32-emulator] {message}", flush=True)


class Emulator:
    def __init__(self, args: argparse.Namespace) -> None:
        self.api = args.api.rstrip("/")
        self.email = args.email
        self.password = args.password
        self.experiment_id = args.experiment
        self.auto = args.auto_experiment
        self.interval = args.interval
        self.samples = args.samples
        self.seed = args.seed
        self.token: str | None = None
        self.profile: dict | None = None
        self.paused = False
        self.stopped = False
        self.sent = 0
        self.failed = 0
        self.seq = 0
        self.rng = random.Random(args.seed)
        self.started = time.time()

    # --- прошивка: Wi-Fi + HTTPS ---
    def connect(self) -> None:
        log(f"Wi-Fi підключено (емуляція), API: {self.api}")
        log("TLS: перевірку сертифіката вимкнено для навчального стенда")
        for attempt in range(1, 31):
            try:
                if httpx.get(f"{self.api}/health", timeout=3).status_code == 200:
                    log("API доступне, стартую сеанс")
                    return
            except httpx.HTTPError:
                pass
            log(f"API недоступне, спроба {attempt}/30")
            time.sleep(2)
        raise SystemExit("API не відповідає")

    def login(self) -> bool:
        response = httpx.post(
            f"{self.api}/api/auth/token",
            data={"username": self.email, "password": self.password},
            timeout=10,
        )
        if response.status_code != 200:
            log(f"Авторизація відхилена: HTTP {response.status_code}")
            return False
        self.token = response.json()["access_token"]
        log("Bearer-токен отримано")
        return True

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def resolve_experiment(self) -> bool:
        if not self.auto and self.experiment_id:
            return True
        rows = httpx.get(f"{self.api}/api/experiments", headers=self.headers(), timeout=10).json()
        if not rows:
            log("Немає жодного експерименту - спершу запусти tools/seed_demo.py")
            return False
        running = [row for row in rows if row["status"] == "running"]
        self.experiment_id = int((running or rows)[0]["id"])
        log(f"BLE/QR вибір тесту: експеримент №{self.experiment_id}")
        return True

    def load_profile(self) -> bool:
        experiment = httpx.get(
            f"{self.api}/api/experiments/{self.experiment_id}", headers=self.headers(), timeout=10
        )
        if experiment.status_code != 200:
            log(f"Експеримент №{self.experiment_id} недоступний: HTTP {experiment.status_code}")
            return False
        profile_id = experiment.json()["profile_id"]
        profile = httpx.get(f"{self.api}/api/profiles/{profile_id}", headers=self.headers(), timeout=10)
        profile.raise_for_status()
        self.profile = profile.json()
        log(
            f"Профіль LED завантажено: id={profile_id}, точок генерації {len(self.profile['points'])}, "
            f"точок навантаження {len(self.profile.get('load_points') or [])}"
        )
        return True

    # --- датчики ---
    @staticmethod
    def curve(points: list[dict], minute: float) -> float:
        ordered = sorted(points, key=lambda item: float(item["minute"]))
        if not ordered:
            return 0.0
        if minute <= float(ordered[0]["minute"]):
            return float(ordered[0]["power_w"])
        for left, right in zip(ordered, ordered[1:]):
            m0, p0 = float(left["minute"]), float(left["power_w"])
            m1, p1 = float(right["minute"]), float(right["power_w"])
            if m0 <= minute <= m1:
                return p0 + (p1 - p0) * (minute - m0) / (m1 - m0 or 1)
        return float(ordered[-1]["power_w"])

    def frame(self) -> dict:
        assert self.profile is not None
        self.seq += 1
        minute = (time.time() - self.started) / 60.0
        generation = self.curve(self.profile["points"], minute)
        demand_points = self.profile.get("load_points") or []
        demand = self.curve(demand_points, minute) if demand_points else generation * 0.8
        delivered = round(min(generation, demand), 3)
        duty = int(round(255 * delivered / max(generation, 0.1)))
        duty = max(0, min(255, duty))
        current = delivered / LED_VOLTAGE_V + self.rng.uniform(-0.015, 0.015)
        temperature = 22.0 + 6.0 * (delivered / max(self.profile["peak_power_w"], 0.1)) + self.rng.uniform(-0.5, 0.5)
        log(
            f"INA219: {current:.3f} A | NTC: {temperature:.2f} C | LED PWM: {duty}/255 "
            f"({delivered:.2f} W)"
        )
        return {
            "current_a": max(0.0, round(current, 3)),
            "temperature_c": round(temperature, 2),
            "led_load_w": delivered,
            "measured_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(),
            "is_synthetic": True,
            "quality_flag": "ok",
            "source": "esp32-emulator",
        }

    def send(self, items: list[dict]) -> bool:
        response = httpx.post(
            f"{self.api}/api/experiments/{self.experiment_id}/measurements/batch",
            headers=self.headers(),
            json={"items": items},
            timeout=15,
        )
        if response.status_code == 401 and self.login():
            response = httpx.post(
                f"{self.api}/api/experiments/{self.experiment_id}/measurements/batch",
                headers=self.headers(),
                json={"items": items},
                timeout=15,
            )
        if response.status_code == 201:
            log(f"POST /measurements/batch -> 201, прийнято {len(response.json())} кадр(ів)")
            return True
        log(f"POST /measurements/batch -> {response.status_code}: {response.text[:200]}")
        return False

    # --- stdin: послідовний порт ---
    def poll_stdin(self, timeout: float) -> None:
        ready, _, _ = select.select([sys.stdin], [], [], timeout)
        if not ready:
            return
        line = sys.stdin.readline()
        if not line:
            return
        parts = line.strip().split()
        if not parts:
            return
        command = parts[0].lower()
        if command == "pause":
            self.paused = True
            log("BLE: команда паузи, генерація кадрів зупинена")
        elif command == "resume":
            self.paused = False
            log("BLE: команда продовження")
        elif command == "test" and len(parts) > 1:
            try:
                self.experiment_id = int(parts[1])
                self.profile = None
                log(f"BLE: вибрано тест (експеримент) №{self.experiment_id}")
            except ValueError:
                log("Невірний номер тесту")
        elif command == "status":
            log(
                f"стан: {'пауза' if self.paused else 'робота'}, експеримент №{self.experiment_id}, "
                f"надіслано {self.sent}, помилок {self.failed}"
            )
        elif command in {"quit", "exit"}:
            self.stopped = True
            log("Команда виходу")
        else:
            log(f"Невідома команда: {command}")

    def run(self) -> int:
        self.connect()
        if not self.login():
            return 1
        if not self.resolve_experiment():
            return 1
        if not self.load_profile():
            return 1
        log("BLE GATT: сервіс 6f1a0001-... відкрито, characteristic вибору тесту і паузи")
        log("Готово до передачі. Команди stdin: pause, resume, test N, status, quit")

        pending: list[dict] = []
        while not self.stopped:
            self.poll_stdin(self.interval)
            if self.stopped:
                break
            if self.paused:
                continue
            if self.profile is None and not self.load_profile():
                continue
            pending.append(self.frame())
            if self.send(pending):
                self.sent += len(pending)
                pending = []
            else:
                self.failed += 1
                log(f"Кадри в локальному буфері: {len(pending)}")
            if self.samples and self.sent >= self.samples:
                break
        log(
            f"Сеанс завершено: надіслано {self.sent} кадр(ів), помилок {self.failed}, "
            f"буфер {len(pending)}"
        )
        return 0 if self.failed == 0 else 2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Емулятор прошивки ESP32 для OrbitLab")
    parser.add_argument("--api", default=os.getenv("ORBITLAB_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--email", default=os.getenv("ORBITLAB_EMAIL", "admin@orbitlab.ua"))
    parser.add_argument("--password", default=os.getenv("ORBITLAB_PASSWORD", "Admin12345!"))
    parser.add_argument("--experiment", type=int, default=int(os.getenv("ORBITLAB_EXPERIMENT_ID", "1")))
    parser.add_argument("--auto-experiment", action="store_true", help="взяти активну серію з API")
    parser.add_argument("--interval", type=float, default=2.0, help="секунд між кадрами")
    parser.add_argument("--samples", type=int, default=0, help="надіслати N кадрів і вийти (0 - без ліміту)")
    parser.add_argument("--seed", type=int, default=148, help="зерно генератора шуму датчиків")
    return parser.parse_args()


if __name__ == "__main__":
    try:
        raise SystemExit(Emulator(parse_args()).run())
    except KeyboardInterrupt:
        log("Зупинено з клавіатури")
        raise SystemExit(130)
