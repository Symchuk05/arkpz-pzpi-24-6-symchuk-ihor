"""Запуск IoT-клієнта EcoPulse."""
from __future__ import annotations

import logging
import time

from iot.client import EcoPulseIoTClient
from iot.config import IoTConfig
from iot.sensors import EnergyMeter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    config = IoTConfig()
    client = EcoPulseIoTClient(config)
    meter = EnergyMeter()
    batch = []
    while True:
        batch.append(meter.read())
        if len(batch) >= config.batch_size:
            client.run_once(batch)
            batch.clear()
        time.sleep(config.interval_seconds)


if __name__ == "__main__":
    main()
