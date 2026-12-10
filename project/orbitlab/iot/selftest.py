"""Самотест клієнта без мережі: перевіряє буфер і генерацію вимірів."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from iot.client import Config, TelemetryClient


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        config = Config(
            api_url="http://127.0.0.1:9",
            email="admin@orbitlab.ua",
            password="Admin12345!",
            experiment_id=1,
            buffer_path=Path(tmp) / "buffer.json",
            interval_seconds=60,
            led_voltage_v=5.0,
            seed=7,
            wait_seconds=5,
        )
        client = TelemetryClient(config)
        profile = {
            "points": [
                {"minute": 0, "power_w": 0.0},
                {"minute": 60, "power_w": 4.0},
                {"minute": 120, "power_w": 1.0},
            ],
            "load_points": [
                {"minute": 0, "power_w": 1.0},
                {"minute": 60, "power_w": 5.0},
                {"minute": 120, "power_w": 2.0},
            ],
        }
        sample = client._sample(profile, 60)
        required = {"current_a", "temperature_c", "led_load_w", "measured_at", "is_synthetic", "quality_flag"}
        assert required.issubset(sample), sample.keys()
        assert sample["is_synthetic"] is True
        assert sample["led_load_w"] == 4.0
        assert 0.0 <= sample["current_a"] <= 0.82

        client._write_buffer([sample])
        assert client.buffered() == 1
        restored = json.loads(config.buffer_path.read_text(encoding="utf-8"))
        assert restored[0]["quality_flag"] == "ok"
        client._write_buffer([])
        assert client.buffered() == 0 and not config.buffer_path.exists()
    print("selftest ok: генерація вимірів, маркування is_synthetic і файловий буфер працюють")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
