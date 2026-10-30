"""Аналітична бізнес-логіка: агрегація споживання та пошук аномалій."""
from __future__ import annotations

import datetime as dt
import statistics
from collections import defaultdict
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import ANOMALY_Z_SCORE


def _period_key(moment: dt.datetime, period: str) -> str:
    if period == "month":
        return moment.strftime("%Y-%m")
    if period == "hour":
        return moment.strftime("%Y-%m-%d %H:00")
    return moment.strftime("%Y-%m-%d")


def consumption_report(
    db: Session,
    building_id: int,
    date_from: dt.date,
    date_to: dt.date,
    period: str = "day",
) -> schemas.ConsumptionReport:
    start = dt.datetime.combine(date_from, dt.time.min)
    end = dt.datetime.combine(date_to, dt.time.max)
    rows = db.execute(
        select(models.Measurement.measured_at, models.Measurement.value)
        .join(models.Device, models.Device.id == models.Measurement.device_id)
        .where(models.Device.building_id == building_id)
        .where(models.Measurement.measured_at >= start)
        .where(models.Measurement.measured_at <= end)
    ).all()

    buckets: dict[str, list[float]] = defaultdict(list)
    for measured_at, value in rows:
        buckets[_period_key(measured_at, period)].append(float(value))

    points = [
        schemas.ConsumptionPoint(period=key, total_kwh=round(sum(values), 3), samples=len(values))
        for key, values in sorted(buckets.items())
    ]
    total = round(sum(p.total_kwh for p in points), 3)
    average = round(total / len(points), 3) if points else 0.0
    return schemas.ConsumptionReport(
        building_id=building_id,
        from_date=date_from,
        to_date=date_to,
        total_kwh=total,
        average_kwh=average,
        points=points,
    )


def detect_anomalies(
    db: Session,
    device_id: int,
    z_threshold: float = ANOMALY_Z_SCORE,
    limit: int = 200,
) -> list[schemas.AnomalyOut]:
    rows: Sequence[models.Measurement] = db.scalars(
        select(models.Measurement)
        .where(models.Measurement.device_id == device_id)
        .where(models.Measurement.quality_flag == "ok")
        .order_by(models.Measurement.measured_at.desc())
        .limit(limit)
    ).all()
    if len(rows) < 5:
        return []

    values = [float(item.value) for item in rows]
    mean = statistics.fmean(values)
    deviation = statistics.pstdev(values)
    if deviation == 0:
        return []

    anomalies: list[schemas.AnomalyOut] = []
    for item in rows:
        z_score = (float(item.value) - mean) / deviation
        if abs(z_score) >= z_threshold:
            anomalies.append(
                schemas.AnomalyOut(
                    measurement_id=item.id,
                    device_id=item.device_id,
                    measured_at=item.measured_at,
                    value=item.value,
                    z_score=round(z_score, 3),
                    reason="Відхилення понад поріг z-score",
                )
            )
    return sorted(anomalies, key=lambda a: abs(a.z_score), reverse=True)


def daily_total(db: Session, building_id: int, day: dt.date) -> float:
    start = dt.datetime.combine(day, dt.time.min)
    end = dt.datetime.combine(day, dt.time.max)
    values = db.scalars(
        select(models.Measurement.value)
        .join(models.Device, models.Device.id == models.Measurement.device_id)
        .where(models.Device.building_id == building_id)
        .where(models.Measurement.measured_at >= start)
        .where(models.Measurement.measured_at <= end)
    ).all()
    return round(sum(float(v) for v in values), 3)


def building_load_profile(db: Session, building_id: int, days: int = 7) -> list[dict]:
    today = dt.date.today()
    result = []
    for offset in range(days - 1, -1, -1):
        day = today - dt.timedelta(days=offset)
        result.append({"date": day.isoformat(), "total_kwh": daily_total(db, building_id, day)})
    return result
