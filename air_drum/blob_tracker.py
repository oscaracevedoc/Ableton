"""Tracking por color (blob tracking) — ruta principal de baja latencia.

Sin red neuronal: solo cv2.inRange (umbral HSV) + cv2.findContours. Esto es
lo que hace que corra a >100 FPS en vez de los ~100-150ms de piso que tiene
un pipeline con MediaPipe/CNN.

TODO: clase BlobTracker.process(frame) -> lista de posiciones (x, y) en
píxeles de cada marcador detectado (1-2 marcadores, ej. uno por mano).
Pasos: convertir frame a HSV, cv2.inRange con config.HSV_COLOR_RANGE,
limpiar máscara (erode/dilate), cv2.findContours, quedarse con contornos de
área > config.MIN_BLOB_AREA, centro de cada uno (momentos o boundingRect).
"""


class BlobTracker:
    def __init__(self) -> None:
        raise NotImplementedError

    def process(self, frame):
        raise NotImplementedError
