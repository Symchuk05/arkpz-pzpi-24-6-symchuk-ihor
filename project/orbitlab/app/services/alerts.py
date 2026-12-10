from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.config import OFFLINE_MINUTES
from app.services import analytics


def _existing_open(db: Session, rule_type: str, experiment_id: int | None) -> bool:
    stmt = select(models.Alert).where(
        models.Alert.rule_type == rule_type,
        models.Alert.resolved_at.is_(None),
    )
    if experiment_id is None:
        stmt = stmt.where(models.Alert.experiment_id.is_(None))
    else:
        stmt = stmt.where(models.Alert.experiment_id == experiment_id)
    return db.scalar(stmt) is not None


def _add(db: Session, alert: models.Alert, created: list[models.Alert]) -> None:
    db.add(alert)
    created.append(alert)


def evaluate(db: Session, experiment: models.Experiment) -> list[models.Alert]:
    """Перевіряє правила оповіщень для експерименту. Дублі не створюються."""
    created: list[models.Alert] = []
    report = analytics.balance_report(db, experiment, experiment.profile, period="5min")
    totals = analytics.experiment_totals(db, experiment.id)

    if totals["samples"]:
        if report.max_deficit_pct > experiment.limit_deficit_pct and not _existing_open(
            db, "balance_deficit", experiment.id
        ):
            _add(
                db,
                models.Alert(
                    mockup_id=experiment.mockup_id,
                    experiment_id=experiment.id,
                    rule_type="balance_deficit",
                    severity="critical",
                    message=(
                        f"Піковий дефіцит енергобалансу {report.max_deficit_pct:.1f}% перевищує ліміт "
                        f"{experiment.limit_deficit_pct:.0f}% (сценарій «{experiment.title}»)"
                    ),
                ),
                created,
            )

        if totals["avg_current_a"] > experiment.limit_current_a and not _existing_open(
            db, "current_limit", experiment.id
        ):
            _add(
                db,
                models.Alert(
                    mockup_id=experiment.mockup_id,
                    experiment_id=experiment.id,
                    rule_type="current_limit",
                    severity="critical",
                    message=(
                        f"Середній струм {totals['avg_current_a']:.2f} А перевищує ліміт "
                        f"{experiment.limit_current_a:.2f} А"
                    ),
                ),
                created,
            )

        if totals["max_temp_c"] > experiment.limit_temp_c and not _existing_open(
            db, "temp_limit", experiment.id
        ):
            _add(
                db,
                models.Alert(
                    mockup_id=experiment.mockup_id,
                    experiment_id=experiment.id,
                    rule_type="temp_limit",
                    severity="warning",
                    message=(
                        f"Температура макета {totals['max_temp_c']:.1f} °C перевищує ліміт "
                        f"{experiment.limit_temp_c:.0f} °C"
                    ),
                ),
                created,
            )

        anomalies = analytics.detect_anomalies(db, experiment.id)
        if anomalies and not _existing_open(db, "consumption_anomaly", experiment.id):
            _add(
                db,
                models.Alert(
                    mockup_id=experiment.mockup_id,
                    experiment_id=experiment.id,
                    rule_type="consumption_anomaly",
                    severity="warning",
                    message=(
                        f"Виявлено {len(anomalies)} аномальних вимірів навантаження "
                        f"(максимальний z-score {anomalies[0].z_score:.2f})"
                    ),
                ),
                created,
            )

    threshold = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(minutes=OFFLINE_MINUTES)
    channels = db.scalars(
        select(models.Channel).where(models.Channel.mockup_id == experiment.mockup_id)
    ).all()
    for channel in channels:
        if channel.is_synthetic:
            # Розрахунковий канал не має власного джерела даних: офлайн для нього безглуздий.
            continue
        offline = channel.last_seen_at is None or channel.last_seen_at < threshold
        if offline and channel.status != "offline":
            channel.status = "offline"
            if not _existing_open(db, f"channel_offline:{channel.code}", experiment.id):
                _add(
                    db,
                    models.Alert(
                        mockup_id=experiment.mockup_id,
                        experiment_id=experiment.id,
                        rule_type=f"channel_offline:{channel.code}",
                        severity="warning",
                        message=(
                            f"Канал {channel.code} не передавав дані довше {OFFLINE_MINUTES} хв "
                            f"(джерело: {channel.source_label})"
                        ),
                    ),
                    created,
                )

    db.commit()
    for alert in created:
        db.refresh(alert)
    return created
