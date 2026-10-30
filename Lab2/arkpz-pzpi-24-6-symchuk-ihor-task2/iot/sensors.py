"""Модель давачів IoT-клієнта."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass
class SensorReading:
    value: float
    quality_flag: str = "ok"


class EnergyMeter:
    """Детермінований генератор миттєвого споживання для демонстрації."""

    def __init__(self, base_load: float = 12.0, amplitude: float = 4.0, seed: int = 14):
        self.base_load = base_load
        self.amplitude = amplitude
        self._random = random.Random(seed)
        self._tick = 0

    def read(self) -> SensorReading:
        self._tick += 1
        daily_wave = math.sin(self._tick / 12.0) * self.amplitude
        noise = self._random.uniform(-0.4, 0.4)
        value = max(0.0, round(self.base_load + daily_wave + noise, 3))
        return SensorReading(value=value)
