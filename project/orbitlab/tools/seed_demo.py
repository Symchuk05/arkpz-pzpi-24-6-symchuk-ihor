"""Демонстраційні дані OrbitLab для запису відео.

Створює макет ORB-MK-2026-0148 з каналами, два профілі («Сонячний день» і
«Затемнення»), дві серії експериментів з історією вимірів за 2 години та
проганяє правила оповіщень. Скрипт ідемпотентний: повторний запуск нічого не
дублює, а з --force перестворює демонстраційні сутності.

Запуск (локально або в контейнері api):
    python tools/seed_demo.py
    python tools/seed_demo.py --force
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select  # noqa: E402

from app import crud, models, schemas  # noqa: E402
from app.config import DATABASE_URL  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.services import alerts as alerts_service  # noqa: E402
from app.services import synthetic  # noqa: E402

SERIAL = "ORB-MK-2026-0148"
MOCKUP_NAME = "Орбітальний макет OrbitLab"
ADMIN_EMAIL = "admin@orbitlab.ua"
ADMIN_PASSWORD = "Admin12345!"
OPERATOR_EMAIL = "operator@orbitlab.ua"
OPERATOR_PASSWORD = "Operator12345!"

SUNNY_POINTS = [
    {"minute": 0, "power_w": 1.2},
    {"minute": 20, "power_w": 3.8},
    {"minute": 45, "power_w": 5.6},
    {"minute": 70, "power_w": 5.2},
    {"minute": 95, "power_w": 3.4},
    {"minute": 120, "power_w": 1.6},
]
SUNNY_LOAD = [
    {"minute": 0, "power_w": 1.0},
    {"minute": 20, "power_w": 1.6},
    {"minute": 45, "power_w": 2.4},
    {"minute": 70, "power_w": 3.6},
    {"minute": 95, "power_w": 4.8},
    {"minute": 120, "power_w": 2.2},
]
ECLIPSE_POINTS = [
    {"minute": 0, "power_w": 4.8},
    {"minute": 30, "power_w": 4.6},
    {"minute": 32, "power_w": 0.2},
    {"minute": 60, "power_w": 0.2},
    {"minute": 62, "power_w": 4.4},
    {"minute": 120, "power_w": 3.2},
]
ECLIPSE_LOAD = [
    {"minute": 0, "power_w": 1.4},
    {"minute": 30, "power_w": 2.6},
    {"minute": 32, "power_w": 2.8},
    {"minute": 60, "power_w": 3.2},
    {"minute": 62, "power_w": 3.0},
    {"minute": 120, "power_w": 2.4},
]


def _now() -> dt.datetime:
    return models.utcnow()


def ensure_users(db) -> None:
    if crud.get_user_by_email(db, ADMIN_EMAIL) is None:
        crud.create_user(
            db,
            schemas.UserCreate(
                email=ADMIN_EMAIL,
                full_name="Адміністратор OrbitLab",
                role="admin",
                password=ADMIN_PASSWORD,
            ),
        )
    if crud.get_user_by_email(db, OPERATOR_EMAIL) is None:
        crud.create_user(
            db,
            schemas.UserCreate(
                email=OPERATOR_EMAIL,
                full_name="Оператор зміни",
                role="operator",
                password=OPERATOR_PASSWORD,
            ),
        )


def find_mockup(db) -> models.Mockup | None:
    return db.scalar(select(models.Mockup).where(models.Mockup.serial_number == SERIAL))


def wipe(db, mockup: models.Mockup) -> None:
    for alert in db.scalars(select(models.Alert).where(models.Alert.mockup_id == mockup.id)).all():
        db.delete(alert)
    for experiment in crud.list_experiments(db, mockup.id):
        alerts_service_alerts = db.scalars(
            select(models.Alert).where(models.Alert.experiment_id == experiment.id)
        ).all()
        for alert in alerts_service_alerts:
            db.delete(alert)
        for row in db.scalars(
            select(models.Measurement).where(models.Measurement.experiment_id == experiment.id)
        ).all():
            db.delete(row)
        db.delete(experiment)
    db.commit()
    for name in ("Сонячний день", "Затемнення"):
        for profile in db.scalars(select(models.Profile).where(models.Profile.name == name)).all():
            db.delete(profile)
    db.delete(mockup)
    db.commit()


def build_mockup(db) -> models.Mockup:
    mockup = crud.create_mockup(
        db,
        schemas.MockupCreate(
            name=MOCKUP_NAME,
            serial_number=SERIAL,
            board_revision="rev C",
            location="лабораторія 4-12, стенд OrbitLab",
            emission_factor=0.0,
        ),
    )
    channels = [
        dict(code="current_main", kind="current", unit="А",
             source_label="INA219 на шині LED", is_synthetic=False, max_valid=1.2),
        dict(code="temp_board", kind="temperature", unit="°C",
             source_label="NTC 10k біля LED-панелі", is_synthetic=False, max_valid=90.0),
        dict(code="led_panel", kind="led_load", unit="Вт",
             source_label="PWM-канал LED, розрахунок за струмом", is_synthetic=True, max_valid=6.0),
    ]
    for payload in channels:
        crud.add_channel(db, mockup, schemas.ChannelCreate(**payload))
    return mockup


def build_profile(db, name: str, description: str, points: list[dict], load_points: list[dict]) -> models.Profile:
    return crud.create_profile(
        db,
        schemas.ProfileCreate(
            name=name,
            source_kind="solar",
            description=description,
            peak_power_w=max(p["power_w"] for p in points),
            is_synthetic=True,
            points=points,
            load_points=load_points,
        ),
    )


def build_experiment(
    db,
    mockup: models.Mockup,
    profile: models.Profile,
    title: str,
    started_at: dt.datetime,
    finished_at: dt.datetime | None,
    seed: int,
) -> models.Experiment:
    experiment = crud.create_experiment(
        db,
        schemas.ExperimentCreate(
            mockup_id=mockup.id,
            profile_id=profile.id,
            title=title,
            limit_current_a=0.6,
            limit_temp_c=55.0,
            limit_deficit_pct=35.0,
        ),
    )
    experiment.status = "running" if finished_at is None else "finished"
    experiment.started_at = started_at
    experiment.finished_at = finished_at
    db.commit()
    db.refresh(experiment)

    rng = random.Random(seed)
    rows = []
    for minute in range(121):
        moment = started_at + dt.timedelta(minutes=minute)
        frame = synthetic.sample(profile, experiment, moment, rng)
        rows.append(models.Measurement(experiment_id=experiment.id, **frame))
    db.add_all(rows)
    db.commit()
    return experiment


def main() -> int:
    parser = argparse.ArgumentParser(description="Демонстраційні дані OrbitLab")
    parser.add_argument("--force", action="store_true", help="перестворити демонстраційні сутності")
    parser.add_argument("--quiet", action="store_true", help="лише підсумок")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        ensure_users(db)
        mockup = find_mockup(db)
        if mockup is not None and not args.force:
            experiments = crud.list_experiments(db, mockup.id)
            measurements = db.scalar(
                select(models.Measurement).where(
                    models.Measurement.experiment_id.in_([e.id for e in experiments] or [0])
                )
            )
            if experiments and measurements is not None:
                if not args.quiet:
                    print(f"Демо-дані вже є: макет {mockup.serial_number} (id={mockup.id}), "
                          f"експериментів {len(experiments)}. Нічого не змінено.")
                return 0
        if mockup is not None:
            wipe(db, mockup)
            mockup = None

        mockup = build_mockup(db)
        sunny = build_profile(
            db,
            "Сонячний день",
            "Ясний день: генерація зростає до піку після полудня, LED працює у штатному режимі",
            SUNNY_POINTS,
            SUNNY_LOAD,
        )
        eclipse = build_profile(
            db,
            "Затемнення",
            "Коротке затемнення джерела (хвилини 32-60): попит перевищує генерацію до 93%",
            ECLIPSE_POINTS,
            ECLIPSE_LOAD,
        )

        now = _now()
        sunny_experiment = build_experiment(
            db,
            mockup,
            sunny,
            "Сонячний день - базовий цикл",
            started_at=now - dt.timedelta(minutes=125),
            finished_at=None,
            seed=148,
        )
        eclipse_experiment = build_experiment(
            db,
            mockup,
            eclipse,
            "Затемнення джерела",
            started_at=now - dt.timedelta(minutes=180),
            finished_at=now - dt.timedelta(minutes=55),
            seed=101,
        )

        created_alerts = []
        # Стенд увімкнений: фізичні канали щойно передавали дані, інакше сідер сам
        # згенерує хибні оповіщення про офлайн ще до старту відео.
        crud.touch_channels(db, mockup.id, _now())
        for experiment in (sunny_experiment, eclipse_experiment):
            created_alerts.extend(alerts_service.evaluate(db, experiment))

        total_rows = db.scalar(select(models.Measurement).where(
            models.Measurement.experiment_id.in_([sunny_experiment.id, eclipse_experiment.id])
        )) is not None
        counts = {
            "каналів": len(crud.list_channels(db, mockup.id)),
            "профілів": 2,
            "експериментів": 2,
            "нових оповіщень": len(created_alerts),
        }
        if not args.quiet:
            print(f"База: {DATABASE_URL}")
            print(f"Сідер завершено: макет {mockup.serial_number} (id={mockup.id})")
            print(f"  «Сонячний день»: профіль id={sunny.id}, експеримент id={sunny_experiment.id} (running)")
            print(f"  «Затемнення»: профіль id={eclipse.id}, експеримент id={eclipse_experiment.id} (finished)")
            print("  " + ", ".join(f"{key}: {value}" for key, value in counts.items()))
            print("Історія: по 121 виміру на експеримент, крок 1 хв, канал led_panel позначено synthetic=true")
            if created_alerts:
                print("Оповіщення: " + ", ".join(f"{a.rule_type}" for a in created_alerts))
        return 0 if total_rows else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
