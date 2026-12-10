"""Синтетична телеметрія навчального космічного макета.

Сценарій описує дві криві: профіль генерації джерела (points) і профіль
навантаження (load_points). LED-навантаження отримує стільки енергії, скільки
джерело може віддати, тому дефіцит виникає лише тоді, коли попит перевищує
генерацію. Усі канали маркуються як синтетичні.
"""
from __future__ import annotations

import datetime as dt
import random

from app import models
from app.config import LED_VOLTAGE_V


def interpolate(points: list[dict], minute: float) -> float:
    """Лінійна інтерполяція кривої; поза межами - крайні значення."""
    if not points:
        return 0.0
    ordered = sorted(points, key=lambda p: float(p["minute"]))
    if minute <= float(ordered[0]["minute"]):
        return float(ordered[0]["power_w"])
    if minute >= float(ordered[-1]["minute"]):
        return float(ordered[-1]["power_w"])
    for left, right in zip(ordered, ordered[1:]):
        m0, p0 = float(left["minute"]), float(left["power_w"])
        m1, p1 = float(right["minute"]), float(right["power_w"])
        if m0 <= minute <= m1:
            if m1 == m0:
                return p1
            return p0 + (p1 - p0) * (minute - m0) / (m1 - m0)
    return float(ordered[-1]["power_w"])


def generation_at(profile: models.Profile, minute: float) -> float:
    return interpolate(profile.points, minute)


def demand_at(profile: models.Profile, minute: float) -> float:
    if profile.load_points:
        return interpolate(profile.load_points, minute)
    return round(profile.peak_power_w * 0.75, 3)


def delivered_at(profile: models.Profile, minute: float) -> float:
    """Фактично віддана потужність: не більше попиту й не більше генерації."""
    return round(min(demand_at(profile, minute), generation_at(profile, minute)), 4)


def sample(
    profile: models.Profile,
    experiment: models.Experiment,
    moment: dt.datetime,
    rng: random.Random | None = None,
) -> dict:
    rng = rng or random.Random()
    started = experiment.started_at or moment
    minute = max(0.0, (moment - started).total_seconds() / 60.0)
    delivered = delivered_at(profile, minute)
    current = delivered / LED_VOLTAGE_V
    ambient = 22.0
    heating = 6.0 * (delivered / max(profile.peak_power_w, 0.1))
    temperature = ambient + heating + rng.uniform(-0.6, 0.6)
    return {
        "measured_at": moment,
        "current_a": max(0.0, round(current + rng.uniform(-0.02, 0.02), 3)),
        "temperature_c": round(temperature, 2),
        "led_load_w": delivered,
        "is_synthetic": True,
        "quality_flag": "ok",
        "source": "server-replay",
    }
