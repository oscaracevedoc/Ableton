"""Loop principal de captura de cámara + overlay visual de zonas.

TODO: abrir la webcam con cv2.VideoCapture, por cada frame llamar a
HandTracker.process, dibujar las zonas (zones.py) sobre el frame con
cv2.rectangle, resaltar brevemente una zona cuando hit_detector reporta un
HitEvent (feedback visual para calibrar), y mostrar con cv2.imshow.
Incluir modo de calibración: teclas para ajustar VELOCITY_THRESHOLD y
DEBOUNCE_MS en caliente y verlos impresos en pantalla.
"""


def run() -> None:
    raise NotImplementedError


if __name__ == "__main__":
    run()
