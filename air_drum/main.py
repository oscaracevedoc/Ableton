"""Punto de entrada: conecta capture -> hit_detector -> midi_output.

TODO: instanciar MidiOutput, ZoneManager, HitDetector, HandTracker, y
correr el loop de capture.py pasando los eventos de golpe a midi_output.
"""

from air_drum import capture


def main() -> None:
    capture.run()


if __name__ == "__main__":
    main()
