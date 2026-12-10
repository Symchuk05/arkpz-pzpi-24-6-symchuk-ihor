# Докази: Android-застосунок OrbitLab Mobile

Дата: 2026-12-10. Тема 101, Симчук Ігор, ПЗПІ-24-6.

## 1. Команда збірки

```bash
cd /Users/a11/university_work/deliverables/AtARK/project/android
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
./gradlew :app:assembleDebug
```

Хвіст виводу (`evidence/build.log`):

```
> Task :app:packageDebug
> Task :app:createDebugApkListingFileRedirect
> Task :app:assembleDebug

BUILD SUCCESSFUL in 13s
35 actionable tasks: 4 executed, 31 up-to-date
```

Gradle wrapper 8.9, AGP 8.7.3, Kotlin 2.0.21, JDK 21, compileSdk 34, build-tools 34.0.0, minSdk 26.

## 2. APK

```
$ ls -lh app/build/outputs/apk/debug/app-debug.apk
-rw-r--r--@ 1 a11  staff   41M Dec 10 15:20 app/build/outputs/apk/debug/app-debug.apk
```

Підпис перевірено `apksigner verify --print-certs`: Signer #1 CN=Android Debug (стандартний debug-ключ).

`aapt2 dump badging`:

```
package: name='ua.orbitlab.mobile' versionCode='1' versionName='1.0.0'
sdkVersion:'26'
targetSdkVersion:'34'
uses-permission: android.permission.INTERNET
uses-permission: android.permission.CAMERA
uses-permission: android.permission.BLUETOOTH_SCAN (neverForLocation)
uses-permission: android.permission.BLUETOOTH_CONNECT
application-label:'OrbitLab'
```

## 3. Реальні звернення до API

`evidence/api_calls_console.log` (той самий протокол у `evidence/api_calls.log`):

```
POST   /api/auth/token                                      HTTP 200 (токен отримано, довжина 160)
GET    /api/mockups                                         HTTP 200 (очікували 200)
GET    /api/mockups/1/channels                              HTTP 200 (очікували 200)
GET    /api/mockups/1/qr.png                                HTTP 200 (очікували 200)
GET    /api/experiments?mockup_id=1                         HTTP 200 (очікували 200)
GET    /api/analytics/balance?experiment_id=2&period=5min   HTTP 200 (очікували 200)
GET    /api/analytics/summary?experiment_id=2               HTTP 200 (очікували 200)
GET    /api/alerts                                          HTTP 200 (очікували 200)
POST   /api/experiments/2/measurements/batch                HTTP 201 (очікували 201)
```

Скрипт: `scripts/verify_api.sh` (запускається з `ORBITLAB_EMAIL` і `ORBITLAB_PASSWORD` у середовищі,
пароль у файли не записується).

## 4. Емулятор: спроба і чесний результат

У середовищі не було ні пакета `emulator`, ні system image, ні AVD. Я встановив:

```bash
sdkmanager --install "emulator" "system-images;android-34;default;arm64-v8a"
echo no | avdmanager create avd -n orbitlab_test -k "system-images;android-34;default;arm64-v8a" -d pixel_5
```

Запуск (`evidence/emulator_attempt.log`):

```
$ emulator -avd orbitlab_test -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect
INFO  | Android emulator version 37.3.10.0
FATAL | Not enough space to create userdata partition. Available: 3421.37 MB ... need 7372.80 MB.
```

Причина: диск заповнений на 99 % (3.3 ГБ вільно), а емулятор API 34 вимагає 7.4 ГБ
під userdata і примусово виставляє 6 ГБ незалежно від `disk.dataPartition.size`.
Зменшення розділу через `-partition-size` і `config.ini` не допомогло: емулятор перезаписує
значення. `adb devices` порожній, тому `adb install` і скриншот з емулятора не отримані.
Це обмеження середовища, а не збірки: APK зібраний, підписаний і перевірений `aapt2`/`apksigner`.

Щоб підняти емулятор після звільнення ~5 ГБ:

```bash
export ANDROID_HOME=$HOME/Library/Android/sdk
$ANDROID_HOME/emulator/emulator -avd orbitlab_test -no-window -gpu swiftshader_indirect &
$ANDROID_HOME/platform-tools/adb wait-for-device
$ANDROID_HOME/platform-tools/adb install -r app/build/outputs/apk/debug/app-debug.apk
$ANDROID_HOME/platform-tools/adb shell am start -n ua.orbitlab.mobile/.MainActivity
```

Встановлені для спроби пакети займають близько 2.8 ГБ; видалити:
`sdkmanager --uninstall "system-images;android-34;default;arm64-v8a" emulator`.

## 5. Що є в застосунку, а що ні

Є: вхід з JWT, список макетів, QR-сканер (CameraX + ML Kit), QR макета (сервер + локальний ZXing),
BLE-сканування/підключення/запис номера серії, екран серії з графіком балансу, старт, локальна пауза
з чернеткою, фініш, фото стану (CameraX, локальний файл + нотатка), нотатка, пояснення дефіциту,
демонстраційна телеметрія пакетами, теми.

Немає або обмежено: серверного upload фото і поля нотатки в контракті (тому локально),
редагованих лімітів після створення серії (бекенд не має PATCH), фонового відправлення після
закриття застосунку (чернетка зберігається, відправлення - на екрані серії).

