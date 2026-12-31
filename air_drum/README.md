# Air Drum (versión 100% software, sin sensores)

Batería virtual: detecta golpes frente a una webcam y reproduce el sonido
directo en Python, con la menor latencia posible. Sin electrónica, sin
soldar — solo cámara + software.

## Por qué esta arquitectura

Un pipeline de cámara + red neuronal (MediaPipe/CNN) tiene un piso de
latencia de ~100-150ms (tiempo de captura + inferencia), que para "sentir"
el golpe es notorio. La alternativa más rápida sin hardware extra es
**tracking por color (blob tracking) con OpenCV puro**: sin inferencia de
red neuronal, solo thresholding + contornos, corre a >100 FPS sin esfuerzo.

Y para el audio: en vez de pasar por Ableton (que agrega una capa extra de
MIDI + motor de audio externo), el sonido se reproduce directo en Python
con un buffer chico. Ableton queda como salida MIDI **opcional**, para
cuando quieras grabar la performance con tus propios samples/efectos y la
latencia extra no importe.

## Arquitectura

1. **Captura** (`capture.py`) — loop de cámara con OpenCV, overlay de zonas
   y feedback visual de golpes (para calibrar a ojo).
2. **Tracking por color** (`blob_tracker.py`) — detecta la posición de 1-2
   marcadores de color (ej. cinta naranja/verde en la punta de los dedos,
   opcional) vía `cv2.inRange` + contornos. Sin red neuronal.
3. **Detección de golpe** (`hit_detector.py`) — velocidad vertical del
   marcador, cruce descendente→ascendente = golpe, debounce, velocity.
4. **Zonas** (`zones.py`) — rectángulos configurables (kick, snare, hi-hat,
   crash, tom1, tom2).
5. **Audio directo** (`audio_output.py`) — `sounddevice` con buffer chico
   (64-128 samples), reproduce el sample .wav de cada zona al instante del
   golpe. Esta es la ruta principal de sonido.
6. **Salida MIDI opcional** (`midi_output.py`) — `mido` + `python-rtmidi`
   hacia un puerto virtual (IAC Driver en macOS), para alimentar un Drum
   Rack en Ableton cuando quieras grabar/producir. No es parte del camino
   crítico de latencia.
7. **Config** (`config.py`) — rangos de color HSV, mapeo zona→sample/nota,
   umbrales de velocidad/debounce.
8. **Orquestación** (`main.py`).

## Modo alternativo (sin marcador de color)

Si no quieres usar cinta/marcador de color, `hand_tracking.py` deja el
wrapper de MediaPipe Hands como alternativa — tracking de mano desnuda,
más cómodo pero con más latencia (~100-150ms en vez de ~30-80ms).

## Setup

- Marcador de color (opcional): cinta o guante de un color bien saturado
  (naranja fosforescente, verde lima) en la punta de 1-2 dedos.
- Samples: un .wav corto por zona en `air_drum/samples/`.
- (Opcional) Ableton: pista MIDI con Drum Rack, input escuchando IAC Driver.

## Dependencias

Ver `requirements.txt`. `mediapipe` y `mido`/`python-rtmidi` son opcionales
(solo si usas el modo alternativo o la salida a Ableton).

## Uso

Desde la raíz del repo:

```bash
python -m pip install -r air_drum/requirements.txt
```

```bash
python -m air_drum.main --no-audio
```

```bash
python -m air_drum.main
```

Teclas: `m` máscara HSV con sliders, `+`/`-` umbral, `,`/`.` debounce,
`s` guardar calibración, `q` salir.

### Calibrar

1. **Color** (`m`): mueve los sliders hasta que solo el marcador quede blanco.
   Primero H, luego sube S y V para quitar el fondo. Para rojo, deja
   "H min" mayor que "H max" (el rango da la vuelta).
2. **Umbral**: da golpes suaves y mira "ultima bajada" en pantalla. Pon el
   umbral algo por debajo de tu golpe más suave y por encima de tus
   movimientos normales. Golpes que no suenan: bájalo. Golpes fantasma: súbelo.
3. **Debounce**: si un golpe suena doble, súbelo de 10 en 10; si se pierden
   redobles en una misma zona, bájalo.
4. `s` para guardar. Si todo suena al máximo, sube `VELOCITY_FULL_SCALE` en
   `config.py`.

El marcador debe seguir visible al rebotar: si sale del cuadro, no hay golpe.

### Latencia

El audio de salida suma pocos ms; lo que domina es la cámara. Más luz permite
exposiciones cortas (más FPS, menos desenfoque). Usa audífonos con cable o los
parlantes del equipo: Bluetooth agrega del orden de 100 ms o más.

### Ableton (opcional)

Activa el bus IAC en "Configuración de Audio MIDI", instala
`mido python-rtmidi` y pon `MIDI_OUTPUT_ENABLED = True` en `config.py`.
El audio directo sigue sonando: baja la pista de Ableton si no quieres oír doble.

## Estado

Implementado y probado con frames sintéticos (`python -m pytest
tests/test_air_drum.py`). Pendiente: calibración con cámara y marcador reales.
Los samples actuales son placeholders (ver `samples/README.md`).
