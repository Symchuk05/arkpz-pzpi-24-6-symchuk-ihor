# OrbitLab Mobile - Android-застосунок

Нативний клієнт для програмної системи аналізу енергобалансу космічного навчального макета
(тема 101, Симчук Ігор, ПЗПІ-24-6). Застосунок працює з FastAPI-сервером `project/orbitlab`:
профілі живлення, серії експериментів, виміри, баланс, оповіщення та пояснення дефіциту.

## Можливості

| Екран | Що робить |
| --- | --- |
| Вхід | електронна пошта і пароль, адреса API, збереження JWT-токена |
| Макети | список макетів з сервера, перехід до макета, вихід |
| Сканер QR | CameraX + ML Kit, вибір макета за QR, ручний ввід серійного номера |
| QR макета | PNG з `GET /api/mockups/{id}/qr.png`, запасна локальна генерація ZXing |
| Макет | канали, серії, створення нової серії з профілем і лімітами |
| Серія | живий баланс (графік), старт, локальна пауза, фініш, показники, фото, нотатка, пояснення дефіциту |
| Bluetooth | сканування ESP32, підключення GATT, запис номера серії експерименту |
| Фото стану | CameraX ImageCapture, файл у приватному сховищі, факт фото в нотатці серії |
| Налаштування | адреса API, тема (системна, світла, темна), обліковий запис, BLE-контракт |

Технічно: Kotlin, Jetpack Compose, Material 3, Navigation Compose, Retrofit + kotlinx.serialization,
OkHttp, DataStore, CameraX, ML Kit Barcode, ZXing (локальний QR), Coil.
minSdk 26, targetSdk 34, compileSdk 34.

## Збірка

Потрібні JDK 17 або 21, Android SDK з `platforms;android-34` і `build-tools;34.0.0`.

```bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
cd project/android
./gradlew :app:assembleDebug
ls -lh app/build/outputs/apk/debug/app-debug.apk
```

`local.properties` містить `sdk.dir` і не комітиться. Якщо SDK в іншому місці:

```bash
printf 'sdk.dir=%s\n' "$HOME/Library/Android/sdk" > local.properties
```

Встановлення на підключений пристрій або емулятор:

```bash
$HOME/Library/Android/sdk/platform-tools/adb install -r app/build/outputs/apk/debug/app-debug.apk
$HOME/Library/Android/sdk/platform-tools/adb shell am start -n ua.orbitlab.mobile/.MainActivity
```

## Підключення до API

1. Запустіть сервер: `cd project/orbitlab && uvicorn main:app --host 0.0.0.0 --port 8000`.
2. На екрані входу натисніть "Змінити адресу сервера" і введіть базову адресу:
   - емулятор Android: `http://10.0.2.2:8000/`
   - фізичний телефон у тій самій мережі: `http://<IP комп'ютера>:8000/`
   - HTTPS-стенд: `https://<домен>/`
3. Увійдіть демонстраційним користувачем, якого створює `project/orbitlab/tools/seed_demo.py`
   (логін і пароль задаються цим скриптом і змінними `ORBITLAB_*`; у застосунок вони вводяться вручну
   і зберігається лише токен).
4. Адресу можна змінити пізніше в Налаштуваннях; застосунок перевіряє з'єднання запитом `GET /api/auth/me`.

Для HTTP (без TLS) у маніфесті ввімкнено `usesCleartextTraffic`; для продуктивного стенда
використовуйте HTTPS. Токен зберігається в DataStore і додається як `Authorization: Bearer`.

### Контракт, який використовує застосунок

```
POST /api/auth/token                          (form: username, password)
GET  /api/auth/me
GET  /api/mockups
GET  /api/mockups/{id}/channels
GET  /api/mockups/{id}/qr.png
GET  /api/profiles
GET  /api/experiments?mockup_id=
POST /api/experiments
GET  /api/experiments/{id}
POST /api/experiments/{id}/start
POST /api/experiments/{id}/finish
POST /api/experiments/{id}/measurements/batch
GET  /api/analytics/balance?experiment_id=&period=5min
GET  /api/analytics/summary?experiment_id=
POST /api/analytics/explain
GET  /api/alerts
POST /api/alerts/{id}/resolve
```

Помилки обробляються людськими повідомленнями українською: 401 - повторний вхід,
403 - недостатньо прав, 404 - запис відсутній, 422 - перевірка полів (текст береться з `detail`),
5xx - сервер тимчасово недоступний, мережеві збої - окремі підказки.

## BLE-контракт ESP32

| Роль | UUID |
| --- | --- |
| Сервіс вибору тесту | `6f1e0001-8b1a-4c8e-9f2d-1a2b3c4d5e6f` |
| Запис номера серії (write) | `6f1e0002-8b1a-4c8e-9f2d-1a2b3c4d5e6f` |
| Статус (notify, UTF-8) | `6f1e0003-8b1a-4c8e-9f2d-1a2b3c4d5e6f` |

Пристрій шукається за префіксом назви `OrbitLab` або за сервісом. Телефон пише рядок
`EXP-<id серії>` у characteristic серії; макет відповідає статусом у notify.
Якщо прошивка використовує інші UUID, змініть `BleContract.kt` і README разом.

## Фото стану і локальна пауза

У контракті бекенда немає upload-ендпоінта і поля нотатки серії, тому:

- фото зберігається у `filesDir/photos/exp<id>_<час>.jpg` і показується в застосунку;
- факт фото додається в локальну нотатку серії (`filesDir/series_drafts.json`);
- локальна пауза не змінює статус серії на сервері: вона зупиняє відправлення,
  а виміри накопичуються в чернетці; кнопка "Надіслати" відправляє їх пакетом
  `POST /api/experiments/{id}/measurements/batch`.

Коли бекенд отримає upload і поле нотатки, ці два місця замінюються на серверні виклики.

## QR: основний і запасний шлях

Основний шлях - `GET /api/mockups/{id}/qr.png` (бекенд віддає PNG з
`{"mockup_id":..,"serial_number":".."}`). Якщо ендпоінт недоступний або відповідає помилкою,
застосунок генерує QR локально (ZXing) з тим самим payload і показує джерело коду.
Сканер приймає і JSON, і голий серійний номер.

## Сценарій відео ЛР4/ЛР5 (3-4 хвилини)

1. 0:00-0:30 - запуск сервера, показ `http://127.0.0.1:8000/docs`.
2. 0:30-1:00 - вхід у застосунку, адреса API, список макетів (доказ `GET /api/mockups`).
3. 1:00-1:30 - QR: показ QR макета, сканування, ручний ввід як запасний шлях.
4. 1:30-2:10 - макет: канали, створення серії з профілем "Сонячний день", ліміти.
5. 2:10-2:50 - серія: старт, демонстраційна телеметрія, графік балансу, показники.
6. 2:50-3:15 - локальна пауза, чернетка, відправлення пакета, продовження.
7. 3:15-3:40 - фото стану, нотатка, пояснення дефіциту, фініш серії.
8. 3:40-4:00 - BLE: сканування ESP32, підключення, запис номера серії (або пояснення,
   якщо фізичного макета немає під рукою).

## Обмеження середовища

- На машині збірки немає Android Emulator і system image, тому інсталяція та скриншот
  з емулятора можуть бути недоступні; збірка APK перевірена, команда і шлях наведені в README.
- BLE і камера перевіряються на фізичному пристрої; на емуляторі BLE відсутній.
- Демонстраційна телеметрія в застосунку генерує синтетичні виміри з позначкою
  `source=android-demo` і `is_synthetic=true`, щоб відрізняти їх від даних ESP32.
