"""Detección de golpe a partir de la trayectoria vertical de un marcador.

Un golpe es el punto más bajo de una bajada rápida: mientras el marcador baja
(y de imagen creciente) se guarda la velocidad máxima; cuando deja de bajar o
rebota, si esa máxima superó config.VELOCITY_THRESHOLD, hay golpe en la zona
del punto más bajo. Por construcción se detecta un frame después del fondo.
"""

from dataclasses import dataclass

from air_drum import config

_MIN_DT_MS = 8.0  # dos frames entregados "pegados" no deben inflar la velocidad


@dataclass
class HitEvent:
    zone: str
    velocity: int
    speed: float = 0.0  # velocidad máxima de la bajada, para calibrar


@dataclass
class _Track:
    y: float
    t: float
    peak: float = 0.0
    low_x: float = 0.0
    low_y: float = 0.0


def speed_to_velocity(speed: float) -> int:
    """Mapea [umbral, VELOCITY_FULL_SCALE] a [VELOCITY_MIN, VELOCITY_MAX]."""
    span = max(config.VELOCITY_FULL_SCALE - config.VELOCITY_THRESHOLD, 1.0)
    ratio = min(max((speed - config.VELOCITY_THRESHOLD) / span, 0.0), 1.0)
    return round(config.VELOCITY_MIN + ratio * (config.VELOCITY_MAX - config.VELOCITY_MIN))


class HitDetector:
    def __init__(self, zones, frame_width: int = config.FRAME_WIDTH,
                 frame_height: int = config.FRAME_HEIGHT) -> None:
        self.zones = zones
        self.frame_size = (frame_width, frame_height)
        self.last_descent_speed = 0.0  # incluye las que no llegaron al umbral
        self._tracks = {}
        self._last_hit_ms = {}  # zona -> timestamp

    def update(self, marker_id: str, x: float, y: float, timestamp_ms: float):
        """x, y en píxeles. -> HitEvent o None."""
        track = self._tracks.get(marker_id)
        if track is None or timestamp_ms - track.t > config.MARKER_LOST_MS:
            self._tracks[marker_id] = _Track(y, timestamp_ms)
            return None

        dt = max(timestamp_ms - track.t, _MIN_DT_MS)
        speed = (y - track.y) * (1000.0 / config.REFERENCE_FPS) / dt
        track.y, track.t = y, timestamp_ms

        if speed > config.STOP_SPEED:  # bajando
            track.peak = max(track.peak, speed)
            track.low_x, track.low_y = x, y
            return None

        peak, track.peak = track.peak, 0.0
        if peak > 2 * config.STOP_SPEED:
            self.last_descent_speed = peak
        if peak < config.VELOCITY_THRESHOLD:
            return None

        width, height = self.frame_size
        zone = self.zones.zone_at(track.low_x / width, track.low_y / height)
        if zone is None:
            return None
        if timestamp_ms - self._last_hit_ms.get(zone, -1e12) < config.DEBOUNCE_MS:
            return None
        self._last_hit_ms[zone] = timestamp_ms
        return HitEvent(zone, speed_to_velocity(peak), peak)
