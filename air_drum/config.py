"""Configuración central: mapeo de zonas a notas MIDI y umbrales de detección.

TODO: ajustar notas según el Drum Rack real en Ableton, y afinar
VELOCITY_THRESHOLD / DEBOUNCE_MS en el modo de calibración.
"""

# Nombre de zona -> nota MIDI (General MIDI drum map como punto de partida)
ZONE_TO_MIDI_NOTE = {
    "kick": 36,
    "snare": 38,
    "hihat": 42,
    "crash": 49,
    "tom1": 45,
    "tom2": 47,
}

# Puerto MIDI virtual de salida (IAC Driver en macOS)
MIDI_OUTPUT_PORT_NAME = "IAC Driver Bus 1"

# Velocidad vertical mínima (px/frame) para considerar que hubo golpe
VELOCITY_THRESHOLD = 15.0

# Tiempo mínimo entre golpes de la misma zona, para evitar duplicados
DEBOUNCE_MS = 120

# Rango de velocity MIDI de salida
MIDI_VELOCITY_MIN = 40
MIDI_VELOCITY_MAX = 127
