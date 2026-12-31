"""Detección de golpe a partir de la trayectoria vertical de una mano.

TODO: clase HitDetector que mantiene historial de posición Y por mano,
calcula velocidad vertical entre frames, detecta el cruce
descendente -> ascendente (el punto más bajo del golpe) por encima de
config.VELOCITY_THRESHOLD, aplica debounce (config.DEBOUNCE_MS) por zona,
y devuelve un evento de golpe con velocity MIDI calculada a partir de la
velocidad del golpe (mapeada a config.MIDI_VELOCITY_MIN..MAX).
"""

from dataclasses import dataclass


@dataclass
class HitEvent:
    zone: str
    midi_velocity: int


class HitDetector:
    def __init__(self) -> None:
        raise NotImplementedError

    def update(self, hand_id: str, x: float, y: float, timestamp_ms: float):
        raise NotImplementedError
