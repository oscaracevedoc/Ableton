# Air Drum → Ableton

Batería virtual: detecta golpes de manos frente a una webcam (visión computacional)
y dispara notas en un Drum Rack de Ableton Live vía MIDI. No reproduce audio en
Python — así se evita la latencia de audio de Python/navegador y el sonido lo
genera el motor de Ableton con el buffer ya afinado en la interfaz de audio.

## Arquitectura

1. **Captura** (`capture.py`) — loop de cámara con OpenCV.
2. **Tracking** (`hand_tracking.py`) — wrapper de MediaPipe Hands/Pose.
3. **Detección de golpe** (`hit_detector.py`) — velocidad vertical de la muñeca,
   cruce descendente→ascendente = golpe, con debounce y cálculo de velocity.
4. **Zonas** (`zones.py`) — rectángulos configurables (kick, snare, hi-hat,
   crash, tom1, tom2) mapeados a notas MIDI.
5. **Salida MIDI** (`midi_output.py`) — `mido` + `python-rtmidi` hacia un
   puerto virtual (IAC Driver en macOS). Nada de audio generado aquí.
6. **Config** (`config.py`) — mapeo zona→nota, umbrales de velocidad/debounce.
7. **Orquestación** (`main.py`).

## Setup en Ableton

- Pista MIDI con un Drum Rack cargado.
- Input de esa pista escuchando el bus IAC Driver.
- Notas del Drum Rack coincidiendo con las de `config.py`.

## Dependencias

Ver `requirements.txt`. En macOS, habilitar el puerto IAC Driver en
Audio MIDI Setup antes de correr `main.py`.

## Estado

Scaffold inicial — módulos por implementar. Ver TODOs en cada archivo.
