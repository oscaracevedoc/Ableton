"""Loop principal de captura de cámara + overlay visual de zonas.

Por cada frame: BlobTracker.process -> HitDetector.update -> si hay golpe,
audio y MIDI primero; el dibujo va después para no retrasar el sonido.

La cámara se lee en un hilo aparte que guarda solo el último frame: si el
procesamiento o la ventana se atrasan, se descartan frames viejos en vez de
acumular latencia en el buffer de la cámara.

Teclas: q/Esc salir | m máscara HSV | +/- umbral | ,/. debounce | s guardar
"""

import threading
import time

import cv2

from air_drum import config
from air_drum.blob_tracker import BlobTracker, MarkerAssigner
from air_drum.hit_detector import HitDetector
from air_drum.zones import ZoneManager

WINDOW = "Air Drum"
MASK_WINDOW = "Mascara HSV"
FLASH_MS = 150
_SLIDERS = (
    ("H min", "low", 0, 179), ("H max", "high", 0, 179),
    ("S min", "low", 1, 255), ("S max", "high", 1, 255),
    ("V min", "low", 2, 255), ("V max", "high", 2, 255),
)


def now_ms() -> float:
    return time.perf_counter() * 1000.0


class LatestFrameReader:
    def __init__(self, capture) -> None:
        self._capture = capture
        self._cond = threading.Condition()
        self._item = None  # (secuencia, frame, t_ms)
        self.stopped = False
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        seq = 0
        while not self.stopped:
            ok, frame = self._capture.read()
            timestamp = now_ms()
            with self._cond:
                if not ok:
                    self.stopped = True
                else:
                    seq += 1
                    self._item = (seq, frame, timestamp)
                self._cond.notify_all()

    def read(self, last_seq: int, timeout: float = 0.1):
        """Espera un frame más nuevo que last_seq; None si no llega."""
        with self._cond:
            self._cond.wait_for(
                lambda: self.stopped or (self._item and self._item[0] > last_seq), timeout)
            if self._item and self._item[0] > last_seq:
                return self._item
            return None

    def close(self) -> None:
        self.stopped = True
        self._thread.join(timeout=1.0)
        self._capture.release()


def open_camera(index: int):
    camera = cv2.VideoCapture(index)
    if not camera.isOpened():
        raise RuntimeError(
            f"No pude abrir la cámara {index}. Prueba --camera 1, y en macOS revisa "
            "Ajustes > Privacidad y seguridad > Cámara para tu terminal.")
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
    camera.set(cv2.CAP_PROP_FPS, config.CAMERA_FPS)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return camera


def prepare_frame(frame):
    height, width = frame.shape[:2]
    if height != config.FRAME_HEIGHT:
        new_width = round(width * config.FRAME_HEIGHT / height)
        frame = cv2.resize(frame, (new_width, config.FRAME_HEIGHT))
    if config.MIRROR:
        frame = cv2.flip(frame, 1)
    return frame


def draw_overlay(frame, zones, markers, flashes, t_ms, hud_lines) -> None:
    height, width = frame.shape[:2]
    for zone in zones.zones:
        p0 = (int(zone.x0 * width), int(zone.y0 * height))
        p1 = (int(zone.x1 * width), int(zone.y1 * height))
        if flashes.get(zone.name, 0) > t_ms:
            cv2.rectangle(frame, p0, p1, (0, 220, 255), -1)
        cv2.rectangle(frame, p0, p1, (255, 255, 255), 2)
        cv2.putText(frame, zone.name, (p0[0] + 6, p0[1] + 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    for _, x, y in markers:
        cv2.circle(frame, (int(x), int(y)), 9, (0, 255, 0), 2)
    for i, text in enumerate(hud_lines):
        origin = (8, 20 + 20 * i)
        cv2.putText(frame, text, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
        cv2.putText(frame, text, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)


def open_mask_window() -> None:
    cv2.namedWindow(MASK_WINDOW)
    for label, bound, channel, maximum in _SLIDERS:
        cv2.createTrackbar(label, MASK_WINDOW, int(config.HSV_COLOR_RANGE[bound][channel]),
                           maximum, lambda _value: None)


def read_mask_sliders() -> None:
    values = {k: list(v) for k, v in config.HSV_COLOR_RANGE.items()}
    for label, bound, channel, _ in _SLIDERS:
        position = cv2.getTrackbarPos(label, MASK_WINDOW)
        if position >= 0:
            values[bound][channel] = position
    for bound, value in values.items():
        config.HSV_COLOR_RANGE[bound] = tuple(value)


def handle_key(key: int) -> bool:
    """Ajustes en caliente. Devuelve False si hay que salir."""
    if key in (ord("q"), 27):
        return False
    if key in (ord("+"), ord("=")):
        config.VELOCITY_THRESHOLD += 1.0
    elif key == ord("-"):
        config.VELOCITY_THRESHOLD = max(1.0, config.VELOCITY_THRESHOLD - 1.0)
    elif key == ord("."):
        config.DEBOUNCE_MS += 10
    elif key == ord(","):
        config.DEBOUNCE_MS = max(0, config.DEBOUNCE_MS - 10)
    elif key == ord("s"):
        config.save_calibration()
        print(f"Calibración guardada en {config.CALIBRATION_FILE}")
    return True


def run(tracker=None, zones=None, detector=None, audio=None, midi=None,
        camera_index: int = config.CAMERA_INDEX) -> None:
    """audio y midi son opcionales: sin ellos sirve para calibrar en silencio."""
    tracker = tracker or BlobTracker()
    zones = zones or ZoneManager.load()
    detector = detector or HitDetector(zones)
    assigner = MarkerAssigner()
    reader = LatestFrameReader(open_camera(camera_index))

    flashes = {}
    show_mask = False
    last_hit = "-"
    last_seq, last_t, fps = 0, None, 0.0
    try:
        while True:
            item = reader.read(last_seq)
            if item is None:
                if reader.stopped:
                    print("La cámara dejó de entregar frames.")
                    break
                if not handle_key(cv2.waitKey(1) & 0xFF):
                    break
                continue
            last_seq, raw, t_ms = item
            frame = prepare_frame(raw)
            detector.frame_size = (frame.shape[1], frame.shape[0])

            markers = assigner.assign(tracker.process(frame), t_ms)
            for marker_id, x, y in markers:
                hit = detector.update(marker_id, x, y, t_ms)
                if hit is None:
                    continue
                if audio is not None:
                    audio.play(hit.zone, hit.velocity)
                if midi is not None:
                    midi.send_note_on(config.ZONE_TO_MIDI_NOTE[hit.zone], hit.velocity)
                flashes[hit.zone] = t_ms + FLASH_MS
                last_hit = f"{hit.zone} vel={hit.velocity} rapidez={hit.speed:.1f}"

            if last_t is not None and t_ms > last_t:
                instant = 1000.0 / (t_ms - last_t)
                fps = instant if fps == 0 else 0.9 * fps + 0.1 * instant
            last_t = t_ms

            draw_overlay(frame, zones, markers, flashes, t_ms, [
                f"FPS {fps:.0f}  marcadores {len(markers)}",
                f"umbral {config.VELOCITY_THRESHOLD:.0f} (+/-)  "
                f"debounce {config.DEBOUNCE_MS} ms (,/.)",
                f"ultima bajada {detector.last_descent_speed:.1f}  golpe: {last_hit}",
                "m: mascara  s: guardar  q: salir",
            ])
            cv2.imshow(WINDOW, frame)
            if show_mask:
                cv2.imshow(MASK_WINDOW, tracker.last_mask)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("m"):
                show_mask = not show_mask
                if show_mask:
                    open_mask_window()
                else:
                    cv2.destroyWindow(MASK_WINDOW)
            elif not handle_key(key):
                break
            if show_mask:
                read_mask_sliders()
    except KeyboardInterrupt:
        pass
    finally:
        reader.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
