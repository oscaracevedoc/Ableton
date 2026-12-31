"""Zonas virtuales rectangulares en coordenadas normalizadas (0-1).

El layout por defecto está pensado para la vista espejo (hi-hat a la
izquierda). Para cambiarlo sin tocar código, crea air_drum/zones.json:
    [{"name": "snare", "x0": 0.36, "y0": 0.55, "x1": 0.64, "y1": 0.88}, ...]
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from air_drum import config


@dataclass
class Zone:
    name: str
    x0: float
    y0: float
    x1: float
    y1: float

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1


# Las zonas bajas no llegan al borde: el golpe se detecta al rebotar, así que
# el marcador tiene que seguir visible debajo de la zona.
DEFAULT_ZONES = [
    Zone("crash", 0.03, 0.18, 0.31, 0.48),
    Zone("tom1", 0.36, 0.18, 0.64, 0.48),
    Zone("tom2", 0.69, 0.18, 0.97, 0.48),
    Zone("hihat", 0.03, 0.55, 0.31, 0.88),
    Zone("snare", 0.36, 0.55, 0.64, 0.88),
    Zone("kick", 0.69, 0.55, 0.97, 0.88),
]


class ZoneManager:
    def __init__(self, zones: list[Zone]) -> None:
        self.zones = list(zones)

    def zone_at(self, x: float, y: float):
        """Nombre de la primera zona que contiene (x, y), o None."""
        for zone in self.zones:
            if zone.contains(x, y):
                return zone.name
        return None

    @classmethod
    def load(cls, path: Path = config.ZONES_FILE) -> "ZoneManager":
        if not path.exists():
            return cls(DEFAULT_ZONES)
        return cls([Zone(**item) for item in json.loads(path.read_text())])

    def save(self, path: Path = config.ZONES_FILE) -> None:
        path.write_text(json.dumps([asdict(z) for z in self.zones], indent=2))
