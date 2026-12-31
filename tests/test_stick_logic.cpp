// g++ -std=c++17 tests/test_stick_logic.cpp -o /tmp/t && /tmp/t
#include <assert.h>
#include <stdio.h>
#include "../air_drum/firmware/airdrum_sticks/stick_logic.h"

static uint32_t t = 1000;

// Gira a 'gy' grados/s durante n muestras de 5 ms; devuelve cuántos golpes
static int swing(Stick &s, float gy, int n, Hit &hit, float gz = 0) {
  int hits = 0;
  for (int i = 0; i < n; i++) {
    float e = s.elevation() / 57.29578f;
    t += 5;
    hits += s.update(0, gy, gz, sinf(e) * 0.f, 0, 0, 0.005f, t, hit);
  }
  return hits;
}

static int stroke(Stick &s, float speed, Hit &hit) {
  int hits = swing(s, speed, 8, hit) + swing(s, 0, 4, hit);
  swing(s, -speed, 8, hit);
  swing(s, 0, 30, hit);
  return hits;
}

int main() {
  Hit hit;
  Stick s;
  assert(stroke(s, 500, hit) == 1 && hit.note == 38);  // centro = caja
  int soft = (stroke(s, 300, hit), hit.velocity);
  assert(stroke(s, 1200, hit) == 1 && hit.velocity == 127 && soft < 127);
  assert(stroke(s, 150, hit) == 0);  // movimiento lento

  swing(s, 0, 100, hit, 90);  // 45° a la izquierda
  assert(stroke(s, 500, hit) == 1 && hit.note == 42);
  swing(s, 0, 200, hit, -90);  // 45° a la derecha
  assert(stroke(s, 500, hit) == 1 && hit.note == 36);
  s.recenter();

  swing(s, -200, 50, hit);  // levantar la punta 50°
  assert(s.elevation() > 40);
  assert(swing(s, 400, 8, hit) + swing(s, 0, 4, hit) == 1 && hit.note == 45);
  puts("OK");
  return 0;
}
