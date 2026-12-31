"""Detección de golpe a partir de la trayectoria vertical de un marcador
(salida de blob_tracker.py, o de hand_tracking.py en el modo alternativo).

TODO: clase HitDetector que mantiene historial de posición Y por marcador,
calcula velocidad vertical entre frames, detecta el cruce
descendente -> ascendente (el punto más bajo del golpe) por encima de
config.VELOCITY_THRESHOLD, aplica debounce (config.DEBOUNCE_MS) por zona,
y devuelve un evento de golpe con velocity calculada a partir de la
velocidad del golpe (mapeada a config.VELOCITY_MIN..MAX). Esa velocity
sirve tanto para audio_output.play() como para midi_output si está activo.
"""

from dataclasses import dataclass


@dataclass
class HitEvent:
    zone: str
    velocity: int


class HitDetector:
    def __init__(self) -> None:
        raise NotImplementedError

    def update(self, marker_id: str, x: float, y: float, timestamp_ms: float):
        raise NotImplementedError
