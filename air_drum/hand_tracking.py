"""Wrapper sobre MediaPipe Hands para obtener posiciones de muñeca por frame.

TODO: implementar clase HandTracker con método process(frame) -> dict de
landmarks por mano (ej. {"left": (x, y), "right": (x, y)}), usando
mediapipe.solutions.hands. Evaluar también mediapipe Pose si el tracking de
manos solo pierde la muñeca en movimientos rápidos.
"""


class HandTracker:
    def __init__(self) -> None:
        raise NotImplementedError

    def process(self, frame):
        raise NotImplementedError
