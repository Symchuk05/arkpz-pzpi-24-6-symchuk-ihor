# Прошивка та емулятор ESP32 для OrbitLab

Фізична плата для захисту не потрібна: макет живе у Wokwi, а для відео є
локальний емулятор тієї самої логіки. Обидва варіанти надсилають однаковий
payload у `POST /api/experiments/{id}/measurements/batch`, тому API не відрізняє
емулятор від «заліза».

## Склад

| Файл | Призначення |
| --- | --- |
| `sketch.ino` | прошивка ESP32: Wi-Fi, HTTPS, Bearer-токен, PWM LED, INA219, NTC, BLE GATT, серійний лог |
| `diagram.json` | схема Wokwi: ESP32 DevKit, LED з резистором, INA219, NTC, кнопка паузи |
| `libraries.txt` | версія ArduinoJson для Wokwi |
| `wokwi.toml` | конфіг локального запуску Wokwi for VS Code |
| `emulator.py` | локальний Python-емулятор: ті самі кадри, пауза й вибір тесту через stdin |

## Що робить прошивка

1. Підключається до `Wokwi-GUEST` і до API (`http://host.wokwi.internal:8000`).
2. Логіниться `admin@orbitlab.ua`, отримує Bearer-токен.
3. Читає `GET /api/experiments/{id}` і `GET /api/profiles/{profile_id}`.
4. Виконує криву навантаження через PWM: `ledcWrite(0, duty)`, duty рахується як
   `min(генерація, попит) / генерація`.
5. Читає струм з INA219 (I2C, адреса 0x40, шунт 0.1 Ом) і температуру з NTC 10k
   (ADC GPIO34, бета-модель 3950 K).
6. Кожні 4 с надсилає кадр з полями `current_a`, `temperature_c`, `led_load_w`,
   `is_synthetic=true`, `quality_flag`, `source="esp32-emulator"`.
7. Тримає BLE GATT-сервіс `6f1a0001-...`: characteristic вибору тесту приймає
   номер експерименту, characteristic паузи - `pause` / `resume`.
8. Пише серійний лог по кожному кадру і кожній відповіді API.

## Запуск у Wokwi (веб)

1. Відкрити https://wokwi.com/projects/new/esp32.
2. Вставити вміст `sketch.ino` у вкладку скетча, `diagram.json` - у вкладку
   `diagram.json`, додати бібліотеку `ArduinoJson` (6.21.3).
3. Підняти API локально (`docker compose up -d` або `uvicorn main:app`).
4. Відкрити публічний доступ до `http://127.0.0.1:8000` (Wokwi Gateway або
   тунель) і замінити `API_BASE` у скетчі на цю адресу.
5. Натиснути зелену кнопку Play.

Серійний лог, який має бути видно:

```
OrbitLab ESP32: старт прошивки навчального макета
[wifi] підключення....
[wifi] IP: 10.13.37.2
[auth] Bearer-токен отримано
[profile] експеримент 1, профіль 1: точок генерації 6, навантаження 6
[ble] GATT-сервіс OrbitLab-MK-0148 запущено
[ready] макет готовий до передачі телеметрії
[frame 1] t=0.07 хв | INA219 0.198 A | NTC 23.14 C | LED 211/255 (1.00 W)
[telemetry] пакет прийнято: HTTP 201, ...
```

Точні значення струму й температури залежать від профілю та шуму датчика, тому
в кадрі відео показуйте рядки, а не завчені числа.

## Запуск емулятора (для відео без Wokwi)

```bash
cd project/orbitlab
source .venv/bin/activate
python firmware/emulator.py --experiment 1 --samples 8 --interval 2
```

Команди через stdin (імітують BLE і послідовний порт):

```
pause      зупинити генерацію кадрів
resume     продовжити
test 2     перемкнутися на іншу серію експериментів
status     показати стан
quit       вийти
```

Очікуваний вивід:

```
[esp32-emulator] Профіль LED завантажено: id=1, точок генерації 6, точок навантаження 6
[esp32-emulator] BLE GATT: сервіс 6f1a0001-... відкрито
[esp32-emulator] INA219: 0.198 A | NTC: 23.21 C | LED PWM: 211/255 (1.00 W)
[esp32-emulator] POST /measurements/batch -> 201, прийнято 1 кадр(ів)
```

## Компіляція

`arduino-cli` у цьому середовищі не встановлений, а Wokwi недоступний офлайн,
тому прошивка компіляцією не перевірена. Локально її можна зібрати так:

```bash
arduino-cli core install esp32:esp32
arduino-cli lib install "ArduinoJson@6.21.3"
arduino-cli compile --fqbn esp32:esp32:esp32 --output-dir build project/orbitlab/firmware
```

Емулятор `emulator.py` перевірений реальним прогоном проти піднятого API, його
лог і код відповіді 201 наведені в README проєкту та у звіті.

## План фрагмента відео (2-3 хв)

1. Показати `firmware/sketch.ino`: блоки Wi-Fi, `sendBatch`, `ledcWrite`, BLE.
2. Відкрити Wokwi, натиснути Play, показати серійний лог до рядка `201`.
3. Відкрити вкладку API (`http://127.0.0.1:8000/docs`) і показати, що виміри
   з'явилися у `GET /api/experiments/1/measurements`.
4. Повернутися в термінал з `emulator.py`, надіслати `pause`, показати, що
   кадри перестали йти, потім `resume` і новий `201`.
5. Показати `test 2` - емулятор перемкнувся на серію «Затемнення джерела».
