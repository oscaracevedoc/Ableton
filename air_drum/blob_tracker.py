"""Tracking por color (blob tracking) — ruta principal de baja latencia.

Sin red neuronal: solo cv2.inRange (umbral HSV) + cv2.findContours. Cuesta
unos pocos milisegundos por frame a 640x480.

BlobTracker.process(frame) devuelve las posiciones de los marcadores;
MarkerAssigner les pone un id estable entre frames, para que HitDetector no
mezcle la trayectoria de una mano con la de la otra.
"""

import math

import cv2
import numpy as np

from air_drum import config

_KERNEL = np.ones((3, 3), np.uint8)


def color_mask(hsv):
    """Máscara binaria del color configurado. Si H_low > H_high el rango da
    la vuelta (necesario para rojos, que están en ambos extremos de H)."""
    low = np.array(config.HSV_COLOR_RANGE["low"], np.uint8)
    high = np.array(config.HSV_COLOR_RANGE["high"], np.uint8)
    if low[0] <= high[0]:
        return cv2.inRange(hsv, low, high)
    upper = cv2.inRange(hsv, low, np.array([179, high[1], high[2]], np.uint8))
    lower = cv2.inRange(hsv, np.array([0, low[1], low[2]], np.uint8), high)
    return cv2.bitwise_or(upper, lower)


class BlobTracker:
    def __init__(self) -> None:
        self.last_mask = None  # la usa el modo de calibración

    def process(self, frame):
        """frame BGR -> lista de (x, y) en píxeles, de mayor a menor área."""
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = color_mask(hsv)
        mask = cv2.erode(mask, _KERNEL, iterations=1)  # quita puntos sueltos
        mask = cv2.dilate(mask, _KERNEL, iterations=2)  # rellena el marcador
        self.last_mask = mask

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        blobs = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area <= config.MIN_BLOB_AREA:
                continue
            m = cv2.moments(contour)
            blobs.append((area, m["m10"] / m["m00"], m["m01"] / m["m00"]))
        blobs.sort(reverse=True)
        return [(x, y) for _, x, y in blobs[: config.MAX_MARKERS]]


class MarkerAssigner:
    """Asocia posiciones con las del frame anterior por cercanía."""

    def __init__(self) -> None:
        self._tracks = {}  # id -> (x, y, t_ms)
        self._next_id = 0

    def assign(self, positions, timestamp_ms: float):
        """-> lista de (marker_id, x, y)."""
        self._tracks = {
            k: v for k, v in self._tracks.items()
            if timestamp_ms - v[2] <= config.MARKER_LOST_MS
        }
        pairs = sorted(
            (math.hypot(x - tx, y - ty), i, marker_id)
            for i, (x, y) in enumerate(positions)
            for marker_id, (tx, ty, _) in self._tracks.items()
        )
        ids = {}
        used = set()
        for distance, i, marker_id in pairs:
            if distance <= config.MARKER_MAX_JUMP_PX and i not in ids and marker_id not in used:
                ids[i] = marker_id
                used.add(marker_id)

        result = []
        for i, (x, y) in enumerate(positions):
            marker_id = ids.get(i)
            if marker_id is None:
                marker_id = f"m{self._next_id}"
                self._next_id += 1
            self._tracks[marker_id] = (x, y, timestamp_ms)
            result.append((marker_id, x, y))
        return result
