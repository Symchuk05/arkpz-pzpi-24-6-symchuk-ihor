"""Конфігурація IoT-клієнта EcoPulse."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class IoTConfig:
    api_url: str = os.getenv("ECOPULSE_API_URL", "http://127.0.0.1:8000")
    email: str = os.getenv("ECOPULSE_IOT_EMAIL", "admin@ecopulse.ua")
    password: str = os.getenv("ECOPULSE_IOT_PASSWORD", "Admin12345!")
    device_id: int = int(os.getenv("ECOPULSE_DEVICE_ID", "1"))
    interval_seconds: float = float(os.getenv("ECOPULSE_IOT_INTERVAL", "5"))
    batch_size: int = int(os.getenv("ECOPULSE_IOT_BATCH", "10"))
    buffer_path: str = os.getenv("ECOPULSE_IOT_BUFFER", "iot_buffer.json")
    timeout_seconds: float = float(os.getenv("ECOPULSE_IOT_TIMEOUT", "10"))
    max_retries: int = int(os.getenv("ECOPULSE_IOT_RETRIES", "3"))
