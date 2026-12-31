// Lógica de las baquetas, sin dependencias de Arduino (se prueba en el PC:
// tests/test_stick_logic.cpp).
//
// Ejes del sensor: X hacia la punta de la baqueta, Z hacia arriba (chip a la
// vista), Y hacia la izquierda. Con eso, bajar la baqueta es giro +Y.
#pragma once
#include <math.h>
#include <stdint.h>

// --- Ajustes ---
const float HIT_DPS = 250.0f;        // golpe mínimo (grados/s). Sube si hay golpes fantasma
const float FULL_DPS = 900.0f;       // golpe que ya suena al máximo
const float RELEASE_RATIO = 0.6f;    // dispara cuando frena a este % del máximo
const float REARM_DPS = 40.0f;       // hay que frenar hasta aquí antes del siguiente
const uint32_t DEBOUNCE_MS = 80;
const float SIDE_DEG = 25.0f;        // más allá: izquierda / derecha
const float HIGH_DEG = 10.0f;        // punta por encima de esto: fila de arriba
const int VELOCITY_MIN = 40;
const int VELOCITY_MAX = 127;

// Notas General MIDI (las mismas que air_drum/config.py)
const uint8_t NOTES_LOW[3] = {42, 38, 36};   // hihat, snare, kick
const uint8_t NOTES_HIGH[3] = {49, 45, 47};  // crash, tom1, tom2

struct Hit {
  uint8_t note;
  uint8_t velocity;
  float peak;
};

struct Stick {
  float ux = 0, uy = 0, uz = 1;  // "arriba" del mundo visto desde el sensor
  float yaw = 0;                 // grados; positivo = izquierda
  float peak = 0;
  bool armed = true;
  uint32_t lastHitMs = 0;

  void recenter() { yaw = 0; }

  float elevation() const {  // grados; positivo = punta hacia arriba
    float s = ux > 1 ? 1 : (ux < -1 ? -1 : ux);
    return asinf(s) * 57.29578f;
  }

  // gyro en grados/s (sin sesgo), accel en g, dt en segundos
  bool update(float gx, float gy, float gz, float ax, float ay, float az,
              float dt, uint32_t nowMs, Hit &hit) {
    // Seguir la vertical con el giroscopio y corregirla con el acelerómetro
    // solo cuando la baqueta está casi quieta (mide ~1 g)
    const float k = dt * 0.01745329f;
    float nx = ux + (gz * uy - gy * uz) * k;
    float ny = uy + (gx * uz - gz * ux) * k;
    float nz = uz + (gy * ux - gx * uy) * k;
    float a = sqrtf(ax * ax + ay * ay + az * az);
    if (a > 0.9f && a < 1.1f) {
      nx += 0.02f * (ax / a - nx);
      ny += 0.02f * (ay / a - ny);
      nz += 0.02f * (az / a - nz);
    }
    float n = sqrtf(nx * nx + ny * ny + nz * nz);
    ux = nx / n; uy = ny / n; uz = nz / n;
    yaw += (gx * ux + gy * uy + gz * uz) * dt;  // giro alrededor de la vertical

    if (!armed) {
      if (gy < REARM_DPS) armed = true;
      return false;
    }
    if (gy > peak) peak = gy;
    if (peak < HIT_DPS) {
      if (gy < REARM_DPS) peak = 0;
      return false;
    }
    if (gy > peak * RELEASE_RATIO) return false;  // todavía bajando

    float speed = peak;
    peak = 0;
    armed = false;
    if (lastHitMs != 0 && nowMs - lastHitMs < DEBOUNCE_MS) return false;
    lastHitMs = nowMs;

    int column = yaw > SIDE_DEG ? 0 : (yaw < -SIDE_DEG ? 2 : 1);
    float ratio = (speed - HIT_DPS) / (FULL_DPS - HIT_DPS);
    if (ratio > 1) ratio = 1;
    hit.note = (elevation() > HIGH_DEG ? NOTES_HIGH : NOTES_LOW)[column];
    hit.velocity = VELOCITY_MIN + (int)(ratio * (VELOCITY_MAX - VELOCITY_MIN) + 0.5f);
    hit.peak = speed;
    return true;
  }
};
