# Образ FastAPI-сервісу OrbitLab.
# Контекст збірки - корінь проєкту project/orbitlab.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 orbit \
    && mkdir -p /data \
    && chown -R orbit:orbit /app /data

USER orbit

EXPOSE 8000

# api віддає /health, поки база доступна і застосунок живий
HEALTHCHECK --interval=10s --timeout=4s --start-period=20s --retries=6 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"

CMD ["sh", "docker/entrypoint.sh"]
