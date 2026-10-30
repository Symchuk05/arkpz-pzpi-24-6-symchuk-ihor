"""Конфігурація застосунку EcoPulse."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_URL = os.getenv("ECOPULSE_DATABASE_URL", f"sqlite:///{BASE_DIR / 'ecopulse.db'}")
SECRET_KEY = os.getenv("ECOPULSE_SECRET_KEY", "ecopulse-development-secret-key-change-me")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ECOPULSE_TOKEN_TTL", "120"))
ALGORITHM = "HS256"

# Порогові значення бізнес-правил
ANOMALY_Z_SCORE = float(os.getenv("ECOPULSE_ANOMALY_Z", "3.0"))
OFFLINE_MINUTES = int(os.getenv("ECOPULSE_OFFLINE_MINUTES", "30"))
HIGH_LOAD_KWH = float(os.getenv("ECOPULSE_HIGH_LOAD_KWH", "50.0"))
