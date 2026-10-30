"""Точка входу FastAPI-застосунку EcoPulse."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import crud, schemas
from app.database import SessionLocal, init_db
from app.routers import admin, alerts, analytics, auth, buildings, devices, measurements, users

WEB_DIR = Path(__file__).resolve().parent / "web"


def seed_default_admin() -> None:
    db = SessionLocal()
    try:
        if crud.get_user_by_email(db, "admin@ecopulse.ua") is None:
            crud.create_user(
                db,
                schemas.UserCreate(
                    email="admin@ecopulse.ua",
                    full_name="Адміністратор EcoPulse",
                    password="Admin12345!",
                    role="admin",
                ),
            )
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    seed_default_admin()
    yield


app = FastAPI(
    title="EcoPulse API",
    version="1.0.0",
    description="Серверна частина платформи моніторингу енергоспоживання будівель",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(buildings.router)
app.include_router(devices.router)
app.include_router(measurements.router)
app.include_router(analytics.router)
app.include_router(alerts.router)
app.include_router(admin.router)

app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ecopulse-api", "version": app.version}
