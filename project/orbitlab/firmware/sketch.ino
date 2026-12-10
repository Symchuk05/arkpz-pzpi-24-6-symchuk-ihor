/*
 * OrbitLab - прошивка навчального космічного макета (ESP32, Wokwi).
 *
 * Що робить:
 *   1. Підключається до Wi-Fi і працює з Web API OrbitLab по HTTPS.
 *   2. Авторизується за логіном/паролем, отримує Bearer-токен.
 *   3. Читає профіль LED з API (крива генерації та крива навантаження).
 *   4. Виконує профіль через PWM (ledcWrite) на світлодіоді.
 *   5. Читає струм з INA219 (I2C) і температуру з NTC-термістора (ADC).
 *   6. Надсилає пакет вимірів у /api/experiments/{id}/measurements/batch,
 *      кожен кадр маркує synthetic=true і source="esp32-emulator".
 *   7. Тримає BLE GATT-сервіс: characteristic вибору тесту і characteristic
 *      паузи/продовження.
 *
 * Плата: ESP32 DevKit v4. Схема: firmware/diagram.json.
 */

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

// ------------------------- налаштування -------------------------

const char *WIFI_SSID = "Wokwi-GUEST";
const char *WIFI_PASS = "";

const char *API_BASE = "http://host.wokwi.internal:8000";  // локальний API через Wokwi Gateway
const char *API_EMAIL = "admin@orbitlab.ua";
const char *API_PASSWORD = "Admin12345!";

const uint32_t DEFAULT_EXPERIMENT_ID = 1;
const uint32_t SEND_INTERVAL_MS = 4000;
const float LED_VOLTAGE_V = 5.0f;
const int LED_PIN = 25;
const int NTC_PIN = 34;

const char *BLE_SERVICE_UUID = "6f1a0001-8f4b-4e8a-9d10-2b6c4a7e0001";
const char *BLE_TEST_UUID = "6f1a0001-8f4b-4e8a-9d10-2b6c4a7e0002";
const char *BLE_PAUSE_UUID = "6f1a0001-8f4b-4e8a-9d10-2b6c4a7e0003";

// ------------------------- стан -------------------------

struct ProfilePoint {
  float minute;
  float powerW;
};

const int MAX_POINTS = 12;
ProfilePoint generationPoints[MAX_POINTS];
ProfilePoint loadPoints[MAX_POINTS];
int generationCount = 0;
int loadCount = 0;
float peakPowerW = 1.0f;

String authToken = "";
uint32_t experimentId = DEFAULT_EXPERIMENT_ID;
bool paused = false;
bool timeToSend = false;
unsigned long lastSendAt = 0;
unsigned long startedAt = 0;
uint32_t frameCounter = 0;

// ------------------------- INA219 -------------------------

const uint8_t INA219_ADDR = 0x40;
const uint8_t INA219_REG_CONFIG = 0x00;
const uint8_t INA219_REG_SHUNT = 0x01;
const uint8_t INA219_REG_CALIBRATION = 0x05;
const float SHUNT_OHMS = 0.1f;
const float CURRENT_LSB_A = 0.0001f;

void ina219Write(uint8_t reg, uint16_t value) {
  Wire.beginTransmission(INA219_ADDR);
  Wire.write(reg);
  Wire.write((uint8_t)(value >> 8));
  Wire.write((uint8_t)(value & 0xFF));
  Wire.endTransmission();
}

uint16_t ina219Read(uint8_t reg) {
  Wire.beginTransmission(INA219_ADDR);
  Wire.write(reg);
  Wire.endTransmission(false);
  Wire.requestFrom((uint8_t)INA219_ADDR, (uint8_t)2);
  if (Wire.available() < 2) {
    return 0;
  }
  uint16_t high = Wire.read();
  uint16_t low = Wire.read();
  return (high << 8) | low;
}

void ina219Begin() {
  Wire.begin(21, 22);
  // 32V, ±320mV, 12 біт, безперервний режим
  ina219Write(INA219_REG_CONFIG, 0x399F);
  uint16_t calibration = (uint16_t)(0.04096f / (CURRENT_LSB_A * SHUNT_OHMS));
  ina219Write(INA219_REG_CALIBRATION, calibration);
}

float ina219CurrentA() {
  int16_t raw = (int16_t)ina219Read(INA219_REG_SHUNT);
  float shuntVoltage = raw * 0.01f;  // молодший біт 10 мкВ
  float current = shuntVoltage / SHUNT_OHMS;
  if (current < 0) {
    current = 0;
  }
  return current;
}

// ------------------------- NTC -------------------------

float ntcTemperatureC() {
  int raw = analogRead(NTC_PIN);
  if (raw <= 0) {
    return -40.0f;
  }
  // NTC 10 кОм, послідовний резистор 10 кОм, B=3950, 25 C = 298.15 K
  const float seriesResistor = 10000.0f;
  const float nominalResistor = 10000.0f;
  const float nominalTempK = 298.15f;
  const float beta = 3950.0f;
  float resistance = seriesResistor * (4095.0f / (float)raw - 1.0f);
  float steinhart = resistance / nominalResistor;
  steinhart = log(steinhart);
  steinhart /= beta;
  steinhart += 1.0f / nominalTempK;
  steinhart = 1.0f / steinhart;
  return steinhart - 273.15f;
}

// ------------------------- HTTP -------------------------

bool httpRequest(const String &method, const String &path, const String &body,
                 const String &contentType, String &responseBody, int &statusCode) {
  WiFiClientSecure client;
  client.setInsecure();  // навчальний стенд: самопідписаний сертифікат
  HTTPClient http;
  String url = String(API_BASE) + path;
  if (!http.begin(client, url)) {
    Serial.println("[http] не вдалося відкрити з'єднання");
    return false;
  }
  http.addHeader("Content-Type", contentType);
  if (authToken.length() > 0) {
    http.addHeader("Authorization", "Bearer " + authToken);
  }
  int code;
  if (method == "GET") {
    code = http.GET();
  } else if (method == "POST") {
    code = http.POST(body);
  } else {
    code = http.sendRequest(method, body);
  }
  statusCode = code;
  responseBody = http.getString();
  http.end();
  Serial.printf("[http] %s %s -> %d\n", method.c_str(), path.c_str(), code);
  return code > 0;
}

bool login() {
  String body = "username=" + String(API_EMAIL) + "&password=" + String(API_PASSWORD);
  String response;
  int code = 0;
  if (!httpRequest("POST", "/api/auth/token", body, "application/x-www-form-urlencoded", response, code)) {
    return false;
  }
  if (code != 200) {
    Serial.printf("[auth] відмова: %s\n", response.c_str());
    return false;
  }
  JsonDocument doc;
  if (deserializeJson(doc, response) != DeserializationError::Ok) {
    return false;
  }
  authToken = doc["access_token"].as<String>();
  Serial.println("[auth] Bearer-токен отримано");
  return authToken.length() > 0;
}

bool readCurve(JsonVariantConst array, ProfilePoint *target, int &count) {
  count = 0;
  for (JsonVariantConst item : array.as<JsonArrayConst>()) {
    if (count >= MAX_POINTS) {
      break;
    }
    target[count].minute = item["minute"].as<float>();
    target[count].powerW = item["power_w"].as<float>();
    count++;
  }
  return count > 0;
}

bool loadProfile(uint32_t id) {
  String response;
  int code = 0;
  if (!httpRequest("GET", "/api/experiments/" + String(id), "", "", response, code) || code != 200) {
    return false;
  }
  JsonDocument experiment;
  if (deserializeJson(experiment, response) != DeserializationError::Ok) {
    return false;
  }
  uint32_t profileId = experiment["profile_id"].as<uint32_t>();

  if (!httpRequest("GET", "/api/profiles/" + String(profileId), "", "", response, code) || code != 200) {
    return false;
  }
  JsonDocument profile;
  if (deserializeJson(profile, response) != DeserializationError::Ok) {
    return false;
  }
  if (!readCurve(profile["points"], generationPoints, generationCount)) {
    return false;
  }
  readCurve(profile["load_points"], loadPoints, loadCount);
  peakPowerW = profile["peak_power_w"].as<float>();
  if (peakPowerW <= 0.1f) {
    peakPowerW = 0.1f;
  }
  Serial.printf("[profile] експеримент %u, профіль %u: точок генерації %d, навантаження %d\n",
                id, profileId, generationCount, loadCount);
  return true;
}

float interpolate(ProfilePoint *points, int count, float minute) {
  if (count <= 0) {
    return 0.0f;
  }
  if (minute <= points[0].minute) {
    return points[0].powerW;
  }
  for (int i = 0; i < count - 1; i++) {
    if (minute >= points[i].minute && minute <= points[i + 1].minute) {
      float span = points[i + 1].minute - points[i].minute;
      if (span <= 0) {
        return points[i + 1].powerW;
      }
      float ratio = (minute - points[i].minute) / span;
      return points[i].powerW + (points[i + 1].powerW - points[i].powerW) * ratio;
    }
  }
  return points[count - 1].powerW;
}

bool sendBatch(const String &itemsJson) {
  String payload = "{\"items\":[" + itemsJson + "]}";
  String response;
  int code = 0;
  if (!httpRequest("POST", "/api/experiments/" + String(experimentId) + "/measurements/batch",
                   payload, "application/json", response, code)) {
    return false;
  }
  if (code == 401) {
    authToken = "";
    if (login()) {
      return sendBatch(itemsJson);
    }
    return false;
  }
  if (code == 201) {
    Serial.printf("[telemetry] пакет прийнято: HTTP 201, %u байт\n", (unsigned)response.length());
    return true;
  }
  Serial.printf("[telemetry] помилка %d: %s\n", code, response.c_str());
  return false;
}

// ------------------------- BLE -------------------------

class TestCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *characteristic) override {
    String value = characteristic->getValue().c_str();
    value.trim();
    if (value.length() == 0) {
      return;
    }
    if (value == "pause") {
      paused = true;
      Serial.println("[ble] команда паузи");
      return;
    }
    if (value == "resume") {
      paused = false;
      Serial.println("[ble] команда продовження");
      return;
    }
    uint32_t id = (uint32_t)value.toInt();
    if (id > 0 && id != experimentId) {
      experimentId = id;
      Serial.printf("[ble] вибрано тест %u\n", experimentId);
      if (loadProfile(experimentId)) {
        startedAt = millis();
        frameCounter = 0;
        Serial.println("[ble] профіль нового тесту завантажено");
      }
    }
  }
};

class PauseCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *characteristic) override {
    String value = characteristic->getValue().c_str();
    value.trim();
    if (value == "pause") {
      paused = true;
      Serial.println("[ble] characteristic паузи: pause");
    } else if (value == "resume") {
      paused = false;
      Serial.println("[ble] characteristic паузи: resume");
    }
  }
};

void startBle() {
  BLEDevice::init("OrbitLab-MK-0148");
  BLEServer *server = BLEDevice::createServer();
  BLEService *service = server->createService(BLE_SERVICE_UUID);

  BLECharacteristic *testCharacteristic = service->createCharacteristic(
      BLE_TEST_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_WRITE);
  testCharacteristic->setCallbacks(new TestCallbacks());
  testCharacteristic->setValue("1");

  BLECharacteristic *pauseCharacteristic = service->createCharacteristic(
      BLE_PAUSE_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_WRITE);
  pauseCharacteristic->setCallbacks(new PauseCallbacks());
  pauseCharacteristic->setValue("resume");

  service->start();
  BLEAdvertising *advertising = BLEDevice::getAdvertising();
  advertising->addServiceUUID(BLE_SERVICE_UUID);
  advertising->start();
  Serial.println("[ble] GATT-сервіс OrbitLab-MK-0148 запущено");
}

// ------------------------- Arduino -------------------------

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println();
  Serial.println("OrbitLab ESP32: старт прошивки навчального макета");
  Serial.printf("Серійний номер: ORB-MK-2026-0148, канал synthetic маркується як esp32-emulator\n");

  ledcSetup(0, 5000, 8);
  ledcAttachPin(LED_PIN, 0);
  ledcWrite(0, 0);

  ina219Begin();
  analogReadResolution(12);

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("[wifi] підключення");
  for (int attempt = 0; attempt < 40 && WiFi.status() != WL_CONNECTED; attempt++) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[wifi] немає з'єднання, перезапуск через 10 с");
    delay(10000);
    ESP.restart();
  }
  Serial.print("[wifi] IP: ");
  Serial.println(WiFi.localIP());

  if (!login()) {
    Serial.println("[api] авторизація не вдалася, перезапуск через 10 с");
    delay(10000);
    ESP.restart();
  }
  loadProfile(experimentId);

  startBle();
  startedAt = millis();
  Serial.println("[ready] макет готовий до передачі телеметрії");
}

void loop() {
  unsigned long now = millis();
  if (paused || now - lastSendAt < SEND_INTERVAL_MS) {
    delay(50);
    return;
  }
  lastSendAt = now;
  frameCounter++;

  float minute = (now - startedAt) / 60000.0f;
  float generation = interpolate(generationPoints, generationCount, minute);
  float demand = interpolate(loadPoints, loadCount, minute);
  if (loadCount == 0) {
    demand = generation * 0.8f;
  }
  float delivered = min(generation, demand);
  int duty = (int)(255.0f * delivered / max(generation, 0.1f));
  duty = constrain(duty, 0, 255);
  ledcWrite(0, duty);

  float current = ina219CurrentA();
  float temperature = ntcTemperatureC();
  Serial.printf("[frame %u] t=%.2f хв | INA219 %.3f A | NTC %.2f C | LED %d/255 (%.2f W)\n",
                frameCounter, minute, current, temperature, duty, delivered);

  StaticJsonDocument<256> frame;
  frame["current_a"] = serialized(String(current, 3));
  frame["temperature_c"] = serialized(String(temperature, 2));
  frame["led_load_w"] = serialized(String(delivered, 2));
  frame["is_synthetic"] = true;
  frame["quality_flag"] = "ok";
  frame["source"] = "esp32-emulator";
  // measured_at не передаємо: сервер виставить час приймання пакета

  String item;
  serializeJson(frame, item);
  sendBatch(item);
}
