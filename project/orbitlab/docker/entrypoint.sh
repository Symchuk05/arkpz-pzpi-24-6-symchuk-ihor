#!/usr/bin/env sh
# Старт api у контейнері: чекає PostgreSQL, створює таблиці, сіє демо-дані,
# потім віддає керування uvicorn. Сідер ідемпотентний, тому рестарт безпечний.
set -eu

python - <<'PY'
import os
import time

import psycopg2

url = os.environ["DATABASE_URL"]
dsn = url.split("://", 1)[1]
credentials, hostpart = dsn.split("@", 1)
user, password = credentials.split(":", 1)
hostport, database = hostpart.split("/", 1)
host, port = hostport.split(":", 1)

deadline = time.monotonic() + 90
while True:
    try:
        psycopg2.connect(host=host, port=int(port), user=user, password=password, dbname=database, connect_timeout=3).close()
        print("[entrypoint] PostgreSQL доступний", flush=True)
        break
    except psycopg2.OperationalError as error:
        if time.monotonic() > deadline:
            raise SystemExit(f"[entrypoint] PostgreSQL недоступний: {error}")
        time.sleep(2)
PY

python tools/seed_demo.py --quiet || echo "[entrypoint] сідер пропущено, API стартує з наявними даними"

exec uvicorn main:app --host 0.0.0.0 --port 8000 --proxy-headers
