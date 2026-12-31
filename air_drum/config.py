"""Configuración central.

Los valores que se ajustan en vivo (HSV_COLOR_RANGE, VELOCITY_THRESHOLD,
DEBOUNCE_MS) se pueden guardar desde capture.py con la tecla "s"; quedan en
air_drum/calibration.json y pisan los de este archivo al arrancar.
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = BASE_DIR / "samples"
CALIBRATION_FILE = BASE_DIR / "calibration.json"
ZONES_FILE = BASE_DIR / "zones.json"  # opcional, ver zones.py

# --- Cámara ---

CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480  # los frames se escalan a este alto: las velocidades van en px de aquí
CAMERA_FPS = 60  # se pide; la cámara entrega lo que pueda (muchas solo 30)
MIRROR = True  # vista tipo espejo

# --- Tracking por color (ruta principal, baja latencia) ---

# Rango HSV (low, high) del marcador de color a trackear.
# Ejemplo de partida para naranja fosforescente; recalibrar con tu luz real.
HSV_COLOR_RANGE = {
    "low": (5, 150, 150),
    "high": (20, 255, 255),
}

# Área mínima de contorno (px^2) para considerar que es el marcador y no ruido
MIN_BLOB_AREA = 200

# Cuántos marcadores seguir (uno por mano) y cuánto puede "saltar" uno entre
# frames para considerarlo el mismo
MAX_MARKERS = 2
MARKER_MAX_JUMP_PX = 200
# Si un marcador desaparece más que esto, se olvida su trayectoria
MARKER_LOST_MS = 100

# --- Zonas / mapeo de sonido ---

# Nombre de zona -> archivo de sample (ruta relativa a air_drum/samples/)
ZONE_TO_SAMPLE = {
    "kick": "kick.wav",
    "snare": "snare.wav",
    "hihat": "hihat.wav",
    "crash": "crash.wav",
    "tom1": "tom1.wav",
    "tom2": "tom2.wav",
}

# Nombre de zona -> nota MIDI (General MIDI drum map), para la salida opcional a Ableton
ZONE_TO_MIDI_NOTE = {
    "kick": 36,
    "snare": 38,
    "hihat": 42,
    "crash": 49,
    "tom1": 45,
    "tom2": 47,
}

# --- Detección de golpe ---

# Velocidad vertical mínima para considerar que hubo golpe. Unidad: px por
# frame a REFERENCE_FPS (se corrige con el tiempo real entre frames, así el
# umbral significa lo mismo con una cámara a 30 o a 60 FPS)
VELOCITY_THRESHOLD = 15.0
REFERENCE_FPS = 30.0

# Velocidad de bajada (misma unidad) que ya suena al máximo
VELOCITY_FULL_SCALE = 60.0

# Por debajo de esto se considera que el marcador se detuvo (filtra temblor)
STOP_SPEED = 1.0

# Tiempo mínimo entre golpes de la misma zona, para evitar duplicados
DEBOUNCE_MS = 120

# Rango de velocity de salida (tanto para volumen de audio como para MIDI)
VELOCITY_MIN = 40
VELOCITY_MAX = 127

# --- Audio directo ---

AUDIO_SAMPLE_RATE = 44100
AUDIO_BLOCK_SIZE = 128  # frames por buffer; bajar si el hardware lo soporta sin glitches

# --- MIDI opcional a Ableton ---

MIDI_OUTPUT_ENABLED = False
MIDI_OUTPUT_PORT_NAME = "IAC Driver Bus 1"

# --- Calibración persistida ---

_PERSISTED = ("VELOCITY_THRESHOLD", "DEBOUNCE_MS")


def save_calibration() -> None:
    data = {name: globals()[name] for name in _PERSISTED}
    data["HSV_COLOR_RANGE"] = {k: list(v) for k, v in HSV_COLOR_RANGE.items()}
    CALIBRATION_FILE.write_text(json.dumps(data, indent=2))


def load_calibration() -> None:
    if not CALIBRATION_FILE.exists():
        return
    try:
        data = json.loads(CALIBRATION_FILE.read_text())
        for name in _PERSISTED:
            if name in data:
                globals()[name] = data[name]
        for key, value in data.get("HSV_COLOR_RANGE", {}).items():
            HSV_COLOR_RANGE[key] = tuple(value)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        print(f"[config] calibration.json ilegible, se ignora: {exc}")


load_calibration()
