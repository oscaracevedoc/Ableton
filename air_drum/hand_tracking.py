"""MODO ALTERNATIVO (no es la ruta principal): wrapper sobre MediaPipe Hands
para trackear la mano desnuda, sin marcador de color.

Más cómodo (no requiere cinta/marcador) pero con más latencia: el piso de
un pipeline con red neuronal ronda ~100-150ms, contra ~30-80ms de
blob_tracker.py. Úsalo solo si blob_tracker.py no es una opción.

TODO: implementar clase HandTracker con método process(frame) -> dict de
landmarks por mano (ej. {"left": (x, y), "right": (x, y)}), usando
mediapipe.solutions.hands.
"""


class HandTracker:
    def __init__(self) -> None:
        raise NotImplementedError

    def process(self, frame):
        raise NotImplementedError
