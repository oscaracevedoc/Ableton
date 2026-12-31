"""Pruebas del air drum sin cámara ni tarjeta de sonido (frames sintéticos)."""

import unittest
from unittest import mock

import cv2
import numpy as np

from air_drum import capture, config
from air_drum.audio_output import AudioOutput
from air_drum.blob_tracker import BlobTracker, MarkerAssigner
from air_drum.hit_detector import HitDetector
from air_drum.zones import DEFAULT_ZONES, ZoneManager

FRAME_MS = 1000 / 30
ORANGE = (0, 140, 255)  # BGR


def frame_with(*centers):
    frame = np.zeros((480, 640, 3), np.uint8)
    for center in centers:
        cv2.circle(frame, center, 18, ORANGE, -1)
    return frame


# Golpe: baja de y=240 a y=360 (40 px/frame) y rebota. x=320 es la caja.
STROKE = [240, 240, 280, 320, 360, 330, 300]


class AirDrumTest(unittest.TestCase):
    def setUp(self):
        patches = [
            mock.patch.dict(config.HSV_COLOR_RANGE,
                            {"low": (5, 150, 150), "high": (20, 255, 255)}),
            mock.patch.object(config, "VELOCITY_THRESHOLD", 15.0),
            mock.patch.object(config, "DEBOUNCE_MS", 120),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.zones = ZoneManager(DEFAULT_ZONES)

    def run_path(self, ys, x=320, detector=None, start_ms=0.0, step_ms=FRAME_MS):
        detector = detector or HitDetector(self.zones)
        hits = []
        for i, y in enumerate(ys):
            hit = detector.update("m0", x, y, start_ms + i * step_ms)
            if hit:
                hits.append((i, hit))
        return hits

    def test_tracker_finds_two_markers_and_ignores_noise(self):
        frame = frame_with((100, 100), (500, 300))
        cv2.circle(frame, (300, 50), 3, ORANGE, -1)
        found = sorted(BlobTracker().process(frame))
        self.assertEqual(len(found), 2)
        np.testing.assert_allclose(found, [(100, 100), (500, 300)], atol=2)

    def test_ids_follow_each_hand_even_if_order_swaps(self):
        assigner = MarkerAssigner()
        first = assigner.assign([(100, 100), (500, 100)], 0)
        second = assigner.assign([(505, 140), (102, 130)], FRAME_MS)
        self.assertEqual(second[0][0], first[1][0])
        self.assertEqual(second[1][0], first[0][0])

    def test_hit_on_reversal_in_zone_of_lowest_point(self):
        hits = self.run_path(STROKE)
        self.assertEqual([(i, h.zone) for i, h in hits], [(5, "snare")])

    def test_stop_without_bounce_also_hits(self):
        self.assertEqual(len(self.run_path([240, 280, 320, 360, 360])), 1)

    def test_slow_movement_and_jitter_do_not_hit(self):
        self.assertEqual(self.run_path(list(range(240, 360, 8)) + [340]), [])
        self.assertEqual(self.run_path([360, 361, 360, 361, 360]), [])

    def test_velocity_grows_with_speed_and_stays_in_range(self):
        soft = self.run_path([300, 320, 340, 330])[0][1].velocity
        hard = self.run_path([140, 250, 360, 330])[0][1].velocity
        self.assertLess(soft, hard)
        self.assertGreaterEqual(soft, config.VELOCITY_MIN)
        self.assertEqual(hard, config.VELOCITY_MAX)

    def test_same_stroke_at_60_fps_gives_same_speed(self):
        at_30 = self.run_path(STROKE)[0][1].speed
        ys = [240, 240, 260, 280, 300, 320, 340, 360, 345]
        at_60 = self.run_path(ys, step_ms=FRAME_MS / 2)[0][1].speed
        self.assertAlmostEqual(at_30, at_60)

    def test_debounce_per_zone(self):
        detector = HitDetector(self.zones)
        quick = [300, 340, 320, 360, 320]  # dos fondos separados 67 ms
        self.assertEqual(len(self.run_path(quick, detector=detector)), 1)
        self.assertEqual(len(self.run_path(STROKE, detector=detector, start_ms=1000)), 1)

    def test_outside_zones_and_lost_marker_do_not_hit(self):
        self.assertEqual(self.run_path([380, 420, 460, 440]), [])
        detector = HitDetector(self.zones)
        detector.update("m0", 320, 100, 0)
        self.assertIsNone(detector.update("m0", 320, 360, 500))
        self.assertIsNone(detector.update("m0", 320, 340, 500 + FRAME_MS))

    def test_audio_mixes_without_blocking(self):
        audio = AudioOutput(start_stream=False)
        out = np.zeros((config.AUDIO_BLOCK_SIZE, 2), np.float32)
        audio.play("kick", 127)
        audio.play("nada", 127)
        audio._callback(out, len(out), None, None)
        loud = np.abs(out).max()
        self.assertGreater(loud, 0)
        quiet = AudioOutput(start_stream=False)
        quiet.play("kick", 40)
        quiet._callback(out, len(out), None, None)
        self.assertAlmostEqual(np.abs(out).max(), loud * 40 / 127, places=5)
        for _ in range(1000):
            quiet._callback(out, len(out), None, None)
        self.assertEqual(quiet._voices, [])

    def test_end_to_end_with_fake_camera(self):
        # La cámara entrega el frame ya sin espejar; x=320 es el centro
        frames = [frame_with((320, y)) for y in STROKE]

        class FakeReader:
            stopped = False

            def __init__(self, _camera):
                self.i = 0

            def read(self, last_seq, timeout=0.1):
                if self.i >= len(frames):
                    self.stopped = True
                    return None
                self.i += 1
                return self.i, frames[self.i - 1], self.i * FRAME_MS

            def close(self):
                pass

        audio = mock.Mock()
        with mock.patch.object(capture, "LatestFrameReader", FakeReader), \
                mock.patch.object(capture, "open_camera"), \
                mock.patch.object(capture.cv2, "imshow", create=True), \
                mock.patch.object(capture.cv2, "waitKey", return_value=255, create=True), \
                mock.patch.object(capture.cv2, "destroyAllWindows", create=True):
            capture.run(zones=self.zones, audio=audio)
        audio.play.assert_called_once()
        self.assertEqual(audio.play.call_args.args[0], "snare")


if __name__ == "__main__":
    unittest.main()
