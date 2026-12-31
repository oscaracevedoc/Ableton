"""Punto de entrada: conecta capture -> hit_detector -> audio_output
(+ midi_output opcional).

TODO: instanciar AudioOutput, ZoneManager, HitDetector, BlobTracker (o
HandTracker en modo alternativo), y si config.MIDI_OUTPUT_ENABLED también
MidiOutput; correr el loop de capture.py pasando los eventos de golpe a
ambas salidas.
"""

from air_drum import capture


def main() -> None:
    capture.run()


if __name__ == "__main__":
    main()
