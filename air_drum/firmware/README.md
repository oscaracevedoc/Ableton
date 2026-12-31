# Baquetas en el aire (ESP32-S3 + 2 x MPU6050)

Las baquetas mandan MIDI por USB directo a Ableton. No usa cámara ni Python.

## Compras

- 1 placa **ESP32-S3 DevKitC** (tiene que ser S3: el ESP32 común no hace MIDI por USB)
- 2 módulos **MPU6050** (GY-521)
- 2 baquetas
- Cable de 4 o 5 hilos flexible, máximo 1 m por baqueta
- Cables dupont y una protoboard (para probar antes de soldar)
- 1 cable USB **de datos** hacia el Mac
- Cautín, estaño, huincha aisladora, amarras

## Conexiones

| Pin MPU6050 | Baqueta 1 | Baqueta 2 |
|---|---|---|
| VCC | 3V3 | 3V3 |
| GND | GND | GND |
| SDA | GPIO 8 | GPIO 8 |
| SCL | GPIO 9 | GPIO 9 |
| AD0 | GND | **3V3** |

Conecta y desconecta cables solo con la placa sin energía.

## Montaje del sensor

En la punta de la baqueta, plano, con los chips hacia arriba y la flecha **X**
impresa en el módulo apuntando hacia la punta. Fíjalo firme: si baila, hay
golpes falsos.

## Cargar el programa (Arduino IDE)

1. Instala Arduino IDE 2.
2. Settings > "Additional boards manager URLs":
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
3. Boards Manager: instala **esp32** (de Espressif).
4. Abre `airdrum_sticks/airdrum_sticks.ino`.
5. En Tools: Board **ESP32S3 Dev Module**, USB Mode **USB-OTG (TinyUSB)**,
   USB CDC On Boot **Enabled**, Upload Mode **UART0 / Hardware CDC**.
6. Conecta el cable al puerto de la placa marcado **UART**, elige el puerto y pulsa Upload.
7. Pasa el cable al puerto marcado **USB**. Ese es el que usa Ableton.

## Probar

1. Deja las baquetas quietas sobre la mesa y pulsa **RESET**. Espera 3 segundos.
2. En el Serial Monitor (115200, puerto "USB") cada golpe muestra una línea.
3. En Ableton: Ajustes > Link/Tempo/MIDI > activa **Track** en la entrada de la
   placa. Crea una pista MIDI con un Drum Rack y ármala.
4. Apunta las baquetas al frente y pulsa **BOOT** para centrar.

## Cómo se toca

| | Izquierda | Centro | Derecha |
|---|---|---|---|
| Punta levantada | crash | tom1 | tom2 |
| Horizontal o abajo | hi-hat | caja | bombo |

La dirección izquierda/derecha se desvía con el tiempo: vuelve a pulsar BOOT.

## Ajustes (arriba en `stick_logic.h`)

- Golpes fantasma: sube `HIT_DPS`. Cuesta que suene: bájalo.
- Golpes dobles: sube `DEBOUNCE_MS`.
- Cuesta llegar a los lados: baja `SIDE_DEG`.
- Si suena al **levantar** y no al bajar, el sensor quedó al revés.

## Si algo falla

- "Baqueta N: NO responde": revisa VCC, GND, SDA, SCL y el AD0.
- Se cuelga o responde a ratos: cables más cortos; SDA y SCL no deben ir
  trenzados entre sí.
