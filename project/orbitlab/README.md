# OrbitLab - аналіз енергобалансу космічного навчального макета

Навчальний проєкт ПЗПІ-24-6 (Симчук Ігор Олександрович), тема ID 101: програмна
система аналізу енергобалансу космічного навчального макета за синтетичною
телеметрією. Фізичний макет не потрібен: телеметрію дає прошивка ESP32 у Wokwi
(або її локальний емулятор), а сервер рахує баланс, аномалії, оповіщення і
пояснює дефіцит моделлю LLM.

## Що входить

| Частина теми | Реалізація |
| --- | --- |
| Web API і бізнес-логіка | FastAPI, SQLAlchemy 2.0, JWT (pbkdf2), профілі живлення, ліміти, серії експериментів |
| Потік і пакетні дані | синтетична генерація, batch-приймання струму й температури, архів вимірів, часові агрегати |
| LLM-пояснення дефіциту | `POST /api/analytics/explain`: OpenAI-сумісний провайдер (Gemini/OpenRouter), fallback на правила |
| Вебклієнт | `web/`: редактор сценаріїв, графік балансу, порівняння навантажень, оповіщення |
| Android/Kotlin | контракт у розділі «API для мобільного клієнта» + QR макета (`GET /api/mockups/{id}/qr.png`) |
| ESP32 | `firmware/`: прошивка Wokwi + локальний емулятор, BLE, INA219, NTC, PWM LED |

## Стек

- Python 3.12, FastAPI 0.115, Uvicorn, SQLAlchemy 2.0, Pydantic 2
- PostgreSQL 16 у Docker, SQLite для локальних прогонів і тестів
- qrcode для QR макета, httpx для LLM і клієнта телеметрії
- Чистий HTML/CSS/JS у `web/` без збирача

## Структура

```
project/orbitlab/
  app/                 FastAPI: моделі, схеми, роутери, сервіси
  iot/client.py        клієнт телеметрії з локальним буфером
  firmware/            sketch.ino, diagram.json, emulator.py, README
  tools/seed_demo.py   демо-дані: макет, канали, профілі, серії, виміри
  web/                 вебклієнт
  tests/test_api.py    27 тестів API
  docker/entrypoint.sh старт api: очікування БД, сідер, uvicorn
  Dockerfile           образ api
  docker-compose.yml   PostgreSQL + api + iot
```

## Швидкий старт

### Локально (SQLite)

```bash
cd project/orbitlab
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python tools/seed_demo.py
uvicorn main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Вебклієнт: http://127.0.0.1:8000/

Облікові записи демо: `admin@orbitlab.ua` / `Admin12345!` (admin) і
`operator@orbitlab.ua` / `Operator12345!` (operator).

### Docker Compose (PostgreSQL + api + iot)

```bash
cd project/orbitlab
docker compose up -d --build
docker compose logs -f api
docker compose logs -f iot
```

Стек піднімається сам: `db` проходить healthcheck, `api` створює таблиці, сіє
демо-дані і стає healthy, після цього `iot` знаходить активну серію і починає
слати пакети (`POST /api/experiments/1/measurements/batch -> 201`).

Зупинка й очищення:

```bash
docker compose down        # зупинити
docker compose down -v     # зупинити й видалити том бази
```

## Демо-дані

`python tools/seed_demo.py` створює:

- макет `ORB-MK-2026-0148`, канали `current_main` (INA219), `temp_board` (NTC),
  `led_panel` (синтетичний розрахунковий канал);
- профіль «Сонячний день» - рівний день без критичного дефіциту;
- профіль «Затемнення» - провал генерації на хвилинах 32-60, піковий дефіцит
  понад 90%;
- дві серії експериментів по 121 виміру з кроком 1 хв, ліміти 0.6 А / 55 °C / 35%;
- оповіщення: `balance_deficit` для «Затемнення».

Повторний запуск нічого не дублює, `--force` перестворює демо-сутності.

## Тести

```bash
cd project/orbitlab
source .venv/bin/activate
pytest -q
```

27 тестів покривають авторизацію (401/403), ролі, валідацію (422), 404, batch,
баланс, аномалії, LLM-fallback, оповіщення й аудит.

## API для мобільного клієнта

Базовий URL: `http://<host>:8000`. Усі `/api/*`, крім `auth/token`, вимагають
заголовок `Authorization: Bearer <token>`. Формат - JSON, коди: `200` ок,
`201` створено, `401` немає або прострочений токен, `403` роль не дозволяє,
`404` об'єкта немає, `409` конфлікт, `422` невалідний payload.

### 1. Токен

```bash
curl -s -X POST http://127.0.0.1:8000/api/auth/token \
  -d 'username=operator@orbitlab.ua&password=Operator12345!'
# {"access_token":"eyJ...","token_type":"bearer"}
```

Профіль поточного користувача: `GET /api/auth/me`.

### 2. Макети і канали

```bash
curl -s http://127.0.0.1:8000/api/mockups -H "Authorization: Bearer $TOKEN"
curl -s http://127.0.0.1:8000/api/mockups/1 -H "Authorization: Bearer $TOKEN"
curl -s http://127.0.0.1:8000/api/mockups/1/channels -H "Authorization: Bearer $TOKEN"
curl -s -o mockup-qr.png http://127.0.0.1:8000/api/mockups/1/qr.png -H "Authorization: Bearer $TOKEN"
```

`GET /api/mockups/{id}/qr.png` віддає `image/png` з QR, у якому JSON
`{"mockup_id":1,"serial_number":"ORB-MK-2026-0148"}`. Android сканує QR, бере
`mockup_id` і далі тягне серії та канали.

### 3. Серії експериментів

```bash
curl -s "http://127.0.0.1:8000/api/experiments?mockup_id=1" -H "Authorization: Bearer $TOKEN"
curl -s http://127.0.0.1:8000/api/experiments/1 -H "Authorization: Bearer $TOKEN"
curl -s http://127.0.0.1:8000/api/experiments/1/measurements?limit=10 -H "Authorization: Bearer $TOKEN"
```

`status` буває `planned`, `running`, `paused`, `finished`; для вибору тесту в
застосунку орієнтуйтеся на `running`.

### 4. Пакет вимірів (BLE-сеанс)

```bash
curl -s -X POST http://127.0.0.1:8000/api/experiments/1/measurements/batch \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"items":[{"current_a":0.42,"temperature_c":31.5,"led_load_w":2.1,
                 "is_synthetic":true,"quality_flag":"ok","source":"android-ble"}]}'
# 201 Created, масив прийнятих вимірів
```

`items` - 1..500 елементів. Обов'язкові `current_a` (0..50), `temperature_c`
(-40..200), `led_load_w` (0..1000); `measured_at` необов'язковий, сервер
виставить час приймання. `source` відрізняє ручне введення (`manual`) від
пристрою: пакет з `source != "manual"` оновлює `last_seen_at` каналів.

### 5. Баланс, аномалії, пояснення

```bash
curl -s "http://127.0.0.1:8000/api/analytics/balance?experiment_id=2&period=5min" \
  -H "Authorization: Bearer $TOKEN"
curl -s "http://127.0.0.1:8000/api/analytics/anomalies?experiment_id=2&threshold=2.5" \
  -H "Authorization: Bearer $TOKEN"
curl -s -X POST http://127.0.0.1:8000/api/analytics/explain \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"experiment_id":2}'
```

`period`: `minute`, `5min`, `hour` (інше - 422). `explain` повертає
`provider="llm"` з `llm_model`, якщо провайдер відповів, інакше
`provider="rule-based"`.

### 6. Оповіщення

```bash
curl -s "http://127.0.0.1:8000/api/alerts?only_open=true" -H "Authorization: Bearer $TOKEN"
curl -s -X POST "http://127.0.0.1:8000/api/alerts/run?experiment_id=2" -H "Authorization: Bearer $TOKEN"
```

Правила: `balance_deficit`, `current_limit`, `temp_limit`,
`consumption_anomaly`, `channel_offline`. Повторний прогін не створює дублів.
Розв'язання оповіщення - `POST /api/alerts/{id}/resolve`, лише admin/analyst.

### Коди помилок

| Код | Коли |
| --- | --- |
| 401 | немає заголовка, токен прострочений або пароль невірний |
| 403 | роль не має прав (наприклад, operator створює профіль) |
| 404 | макета, профілю, експерименту або оповіщення не існує |
| 409 | дубль пошти користувача |
| 422 | невалідні поля: від'ємний струм, порожній batch, поганий period |

## LLM

`app/config.py` збирає список OpenAI-сумісних конфігурацій:

1. явні `LLM_BASE_URL` + `LLM_API_KEY`;
2. `GEMINI_API_KEY` -> `https://generativelanguage.googleapis.com/v1beta/openai`,
   модель `gemini-2.0-flash`;
3. `OPENROUTER_API_KEY` / `OPENAI_API_KEY` + `OPENAI_BASE_URL` і `OPENAI_MODEL`,
   далі запасні безкоштовні моделі OpenRouter.

Ключі читаються лише з env, у код і документацію не потрапляють. Якщо жодна
конфігурація не відповіла, ендпоінт повертає детермінований розбір за правилами.
Вимкнути LLM примусово: `LLM_PROVIDER=rules`.

Змінні: `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`,
`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`,
`OPENAI_MODEL`, `LLM_TIMEOUT_SECONDS`.

## Прошивка й емулятор ESP32

Деталі - `firmware/README.md`. Коротко:

```bash
python firmware/emulator.py --experiment 1 --samples 8 --interval 2
```

Емулятор повторює логіку `sketch.ino`: читає профіль, рахує `min(генерація,
попит)`, маркує кадри `synthetic=true` і `source="esp32-emulator"`, підтримує
`pause`, `resume`, `test N`.

## Змінні середовища

| Змінна | Призначення |
| --- | --- |
| `DATABASE_URL` | рядок підключення (за замовчуванням SQLite) |
| `SECRET_KEY` | підпис JWT, у проді обов'язково змінити |
| `OFFLINE_MINUTES` | поріг правила `channel_offline` |
| `LLM_*`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_*` | LLM-провайдер |
| `ORBITLAB_API_URL`, `ORBITLAB_EMAIL`, `ORBITLAB_PASSWORD`, `ORBITLAB_EXPERIMENT_ID` | клієнт телеметрії |

## Правила проєкту

- у текстах лише дефіс `-`, без довгого тире;
- без курсиву в інтерфейсі, системні шрифти;
- без емодзі в UI;
- усі числа в звітах і демо - з реальних прогонів.
