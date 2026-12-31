"""Definición y gestión de zonas virtuales (kick, snare, hi-hat, etc.).

TODO: clase Zone (rect en coords normalizadas 0-1) y ZoneManager que recibe
una posición (x, y) y devuelve qué zona contiene ese punto, o None.
Cargar/guardar layout de zonas desde JSON para poder calibrar sin tocar código.
"""


class Zone:
    def __init__(self, name: str, x0: float, y0: float, x1: float, y1: float) -> None:
        raise NotImplementedError

    def contains(self, x: float, y: float) -> bool:
        raise NotImplementedError


class ZoneManager:
    def __init__(self, zones: list[Zone]) -> None:
        raise NotImplementedError

    def zone_at(self, x: float, y: float):
        raise NotImplementedError
