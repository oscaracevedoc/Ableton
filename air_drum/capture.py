"""Loop principal de captura de cámara + overlay visual de zonas.

TODO: abrir la webcam con cv2.VideoCapture, por cada frame llamar a
BlobTracker.process (o HandTracker.process en el modo alternativo), pasar
cada posición a HitDetector.update, y cuando devuelva un HitEvent llamar a
AudioOutput.play(zone, velocity) de inmediato (ruta principal) y, si
config.MIDI_OUTPUT_ENABLED, también a MidiOutput.send_note_on.
Dibujar las zonas (zones.py) sobre el frame con cv2.rectangle, resaltar
brevemente una zona al detectar el golpe (feedback visual para calibrar), y
mostrar con cv2.imshow.
Incluir modo de calibración: tecla para mostrar la máscara HSV en vivo
(ajustar config.HSV_COLOR_RANGE mirando que solo el marcador quede blanco),
y teclas para subir/bajar VELOCITY_THRESHOLD / DEBOUNCE_MS en caliente.
Importante: no bloquear el loop de video esperando al audio — AudioOutput
debe ser no bloqueante.
"""


def run() -> None:
    raise NotImplementedError


if __name__ == "__main__":
    run()
