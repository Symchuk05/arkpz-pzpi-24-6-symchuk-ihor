from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import crud, models, schemas
from app.database import SessionLocal, init_db
from app.routers import admin, alerts, analytics, auth, experiments, mockups, profiles, users

WEB_DIR = os.path.join(os.path.dirname(__file__), "web")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        if crud.get_user_by_email(db, "admin@orbitlab.ua") is None:
            crud.create_user(
                db,
                schemas.UserCreate(
                    email="admin@orbitlab.ua",
                    full_name="Адміністратор OrbitLab",
                    role="admin",
                    password="Admin12345!",
                ),
            )
            crud.audit(db, None, "seed", "user", None, "початковий адміністратор")
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="OrbitLab API",
    version="1.0.0",
    description="Серверна частина платформи аналізу енергобалансу навчального космічного макета",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(mockups.router)
app.include_router(profiles.router)
app.include_router(experiments.router)
app.include_router(analytics.router)
app.include_router(alerts.router)
app.include_router(admin.router)


@app.get("/health", tags=["system"], summary="Health")
def health() -> dict:
    return {"status": "ok", "service": "orbitlab-api", "version": "1.0.0"}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(os.path.join(WEB_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
