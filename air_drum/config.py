"""Configuración central.

TODO: calibrar HSV_COLOR_RANGE mostrando una máscara en vivo (cv2.inRange)
hasta que solo el marcador quede blanco; ajustar VELOCITY_THRESHOLD /
DEBOUNCE_MS en el modo de calibración de capture.py.
"""

# --- Tracking por color (ruta principal, baja latencia) ---

# Rango HSV (low, high) del marcador de color a trackear.
# Ejemplo de partida para naranja fosforescente; recalibrar con tu luz real.
HSV_COLOR_RANGE = {
    "low": (5, 150, 150),
    "high": (20, 255, 255),
}

# Área mínima de contorno (px^2) para considerar que es el marcador y no ruido
MIN_BLOB_AREA = 200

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

# Velocidad vertical mínima (px/frame) para considerar que hubo golpe
VELOCITY_THRESHOLD = 15.0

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
