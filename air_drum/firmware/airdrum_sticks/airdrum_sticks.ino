// Air drum con baquetas: ESP32-S3 + 2 x MPU6050 -> MIDI por USB.
// Armado y pasos en README.md (carpeta air_drum/firmware).
//
// Arduino IDE: placa "ESP32S3 Dev Module", USB Mode "USB-OTG (TinyUSB)",
// USB CDC On Boot "Enabled".
#if ARDUINO_USB_MODE
#error "Selecciona Tools > USB Mode > USB-OTG (TinyUSB)"
#endif

#include <Wire.h>
#include "USB.h"
#include "USBMIDI.h"
#include "stick_logic.h"

const int PIN_SDA = 8;
const int PIN_SCL = 9;
const int PIN_RECENTER = 0;       // botón BOOT de la placa
const uint32_t I2C_HZ = 100000;   // conservador para cables largos
const uint32_t PERIOD_US = 5000;  // 200 lecturas por segundo
const uint32_t NOTE_MS = 50;
const uint8_t ADDRESS[2] = {0x68, 0x69};  // AD0 a GND / a 3V3
const uint8_t CHANNEL = 10;               // canal de batería

USBMIDI MIDI;
Stick sticks[2];
bool present[2];
float bias[2][3];

struct Pending { uint8_t note; uint32_t offAt; bool active; };
Pending pending[2];

bool writeRegister(uint8_t address, uint8_t reg, uint8_t value) {
  Wire.beginTransmission(address);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

// -> gyro en grados/s, accel en g
bool readSensor(uint8_t address, float g[3], float a[3]) {
  Wire.beginTransmission(address);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(address, (uint8_t)14) != 14) return false;
  int16_t raw[7];
  for (int i = 0; i < 7; i++) {
    uint8_t high = Wire.read();
    raw[i] = (int16_t)((high << 8) | Wire.read());
  }
  for (int i = 0; i < 3; i++) {
    a[i] = raw[i] / 4096.0f;    // rango ±8 g
    g[i] = raw[4 + i] / 16.4f;  // rango ±2000 °/s
  }
  return true;
}

bool initSensor(uint8_t address) {
  return writeRegister(address, 0x6B, 0x01)     // despertar
      && writeRegister(address, 0x1A, 0x02)     // filtro ~94 Hz
      && writeRegister(address, 0x1B, 0x18)     // ±2000 °/s
      && writeRegister(address, 0x1C, 0x10);    // ±8 g
}

// Las baquetas deben estar quietas unos 2 s
void calibrate(int i) {
  float g[3], a[3], sum[3] = {0, 0, 0};
  int count = 0;
  for (int n = 0; n < 400; n++) {
    if (readSensor(ADDRESS[i], g, a)) {
      for (int k = 0; k < 3; k++) sum[k] += g[k];
      count++;
    }
    delay(4);
  }
  for (int k = 0; k < 3; k++) bias[i][k] = count ? sum[k] / count : 0;
}

void setup() {
  Serial.begin(115200);
  MIDI.begin();
  USB.begin();
  pinMode(PIN_RECENTER, INPUT_PULLUP);
  Wire.begin(PIN_SDA, PIN_SCL, I2C_HZ);
  delay(2000);
  for (int i = 0; i < 2; i++) {
    present[i] = initSensor(ADDRESS[i]);
    Serial.printf("Baqueta %d: %s\n", i + 1, present[i] ? "OK" : "NO responde");
  }
  delay(100);
  for (int i = 0; i < 2; i++)
    if (present[i]) calibrate(i);
  Serial.println("Listo. Apunta al frente y pulsa BOOT para centrar.");
}

void loop() {
  static uint32_t last = micros();
  uint32_t now = micros();
  uint32_t ms = millis();

  for (int i = 0; i < 2; i++) {
    if (pending[i].active && (int32_t)(ms - pending[i].offAt) >= 0) {
      MIDI.noteOff(pending[i].note, 0, CHANNEL);
      pending[i].active = false;
    }
  }

  if (now - last < PERIOD_US) return;
  float dt = (now - last) / 1e6f;
  last = now;

  bool recenter = digitalRead(PIN_RECENTER) == LOW;
  for (int i = 0; i < 2; i++) {
    float g[3], a[3];
    if (!present[i] || !readSensor(ADDRESS[i], g, a)) continue;
    if (recenter) sticks[i].recenter();
    Hit hit;
    if (!sticks[i].update(g[0] - bias[i][0], g[1] - bias[i][1], g[2] - bias[i][2],
                          a[0], a[1], a[2], dt, ms, hit))
      continue;
    if (pending[i].active) MIDI.noteOff(pending[i].note, 0, CHANNEL);
    MIDI.noteOn(hit.note, hit.velocity, CHANNEL);
    pending[i] = {hit.note, ms + NOTE_MS, true};
    Serial.printf("baqueta %d nota %d vel %d fuerza %.0f lado %.0f altura %.0f\n",
                  i + 1, hit.note, hit.velocity, hit.peak, sticks[i].yaw,
                  sticks[i].elevation());
  }
}
