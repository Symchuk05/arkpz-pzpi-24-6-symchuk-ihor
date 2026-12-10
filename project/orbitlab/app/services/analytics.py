from __future__ import annotations

import datetime as dt
import statistics
from collections import defaultdict
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import ANOMALY_Z_SCORE, LED_VOLTAGE_V
from app.services.synthetic import demand_at, generation_at

PERIODS = {"minute": 1, "5min": 5, "hour": 60}


def _bucket_key(moment: dt.datetime, period: str) -> str:
    if period == "hour":
        return moment.strftime("%Y-%m-%d %H:00")
    if period == "5min":
        return moment.strftime("%Y-%m-%d %H:") + f"{(moment.minute // 5) * 5:02d}"
    return moment.strftime("%Y-%m-%d %H:%M")


def _timeline(
    experiment: models.Experiment,
    profile: models.Profile,
    rows: Sequence[models.Measurement],
    period: str,
) -> list[dt.datetime]:
    """Часова сітка: виміри, а якщо їх немає - сам профіль сценарію."""
    if rows:
        return [row.measured_at for row in rows]
    started = experiment.started_at or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    last_minute = max([float(p["minute"]) for p in profile.points] or [120.0])
    step = PERIODS.get(period, 5)
    moments = []
    minute = 0.0
    while minute <= last_minute:
        moments.append(started + dt.timedelta(minutes=minute))
        minute += step
    return moments or [started]


def balance_report(
    db: Session,
    experiment: models.Experiment,
    profile: models.Profile,
    period: str = "5min",
) -> schemas.BalanceReport:
    rows: Sequence[models.Measurement] = db.scalars(
        select(models.Measurement)
        .where(models.Measurement.experiment_id == experiment.id)
        .where(models.Measurement.quality_flag == "ok")
        .order_by(models.Measurement.measured_at)
    ).all()
    step = PERIODS.get(period, 5)
    started = experiment.started_at or (rows[0].measured_at if rows else dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))

    buckets: dict[str, list[float]] = defaultdict(list)
    measured: dict[str, int] = defaultdict(int)
    for moment in _timeline(experiment, profile, rows, period):
        minute = max(0.0, (moment - started).total_seconds() / 60.0)
        buckets[_bucket_key(moment, period)].append(minute)
    for row in rows:
        measured[_bucket_key(row.measured_at, period)] += 1

    points: list[schemas.BalancePoint] = []
    deficits: list[float] = []
    for key, minutes in sorted(buckets.items()):
        generation = statistics.fmean(generation_at(profile, m) for m in minutes)
        demand = statistics.fmean(demand_at(profile, m) for m in minutes)
        deficit = 0.0 if demand <= 0 else max(0.0, (demand - generation) / demand * 100)
        deficits.append(deficit)
        points.append(
            schemas.BalancePoint(
                period=key,
                generation_w=round(generation, 3),
                consumption_w=round(demand, 3),
                deficit_pct=round(deficit, 2),
                samples=measured.get(key, 0),
            )
        )

    generation_energy = round(sum(p.generation_w for p in points) * step / 60, 4)
    demand_energy = round(sum(p.consumption_w for p in points) * step / 60, 4)
    return schemas.BalanceReport(
        experiment_id=experiment.id,
        profile_id=profile.id,
        period=period,
        generation_wh=generation_energy,
        consumption_wh=demand_energy,
        deficit_pct=round(statistics.fmean(deficits), 2) if deficits else 0.0,
        max_deficit_pct=round(max(deficits), 2) if deficits else 0.0,
        points=points,
    )


def detect_anomalies(
    db: Session,
    experiment_id: int,
    z_threshold: float = ANOMALY_Z_SCORE,
    limit: int = 200,
) -> list[schemas.AnomalyOut]:
    rows: Sequence[models.Measurement] = db.scalars(
        select(models.Measurement)
        .where(models.Measurement.experiment_id == experiment_id)
        .where(models.Measurement.quality_flag == "ok")
        .order_by(models.Measurement.measured_at.desc())
        .limit(limit)
    ).all()
    if len(rows) < 5:
        return []
    values = [float(item.led_load_w) for item in rows]
    mean = statistics.fmean(values)
    deviation = statistics.pstdev(values)
    if deviation == 0:
        return []
    result: list[schemas.AnomalyOut] = []
    for item in rows:
        z_score = (float(item.led_load_w) - mean) / deviation
        if abs(z_score) >= z_threshold:
            result.append(
                schemas.AnomalyOut(
                    measurement_id=item.id,
                    experiment_id=item.experiment_id,
                    measured_at=item.measured_at,
                    led_load_w=item.led_load_w,
                    z_score=round(z_score, 3),
                    reason="Фактичне навантаження LED відхиляється від звичайного рівня",
                )
            )
    return sorted(result, key=lambda a: abs(a.z_score), reverse=True)


def experiment_totals(db: Session, experiment_id: int) -> dict:
    rows = db.scalars(
        select(models.Measurement)
        .where(models.Measurement.experiment_id == experiment_id)
        .order_by(models.Measurement.measured_at)
    ).all()
    if not rows:
        return {"samples": 0, "avg_current_a": 0.0, "max_temp_c": 0.0, "avg_led_w": 0.0, "energy_wh": 0.0}
    duration = (rows[-1].measured_at - rows[0].measured_at).total_seconds() / 3600
    avg_w = statistics.fmean(float(r.led_load_w) for r in rows)
    return {
        "samples": len(rows),
        "avg_current_a": round(statistics.fmean(float(r.current_a) for r in rows), 3),
        "max_temp_c": round(max(float(r.temperature_c) for r in rows), 2),
        "avg_led_w": round(avg_w, 3),
        "energy_wh": round(avg_w * duration, 4),
        "voltage_v": LED_VOLTAGE_V,
    }
