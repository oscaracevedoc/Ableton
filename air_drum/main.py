"""Punto de entrada: arma los componentes según config.py y corre el loop.

    python -m air_drum.main              # batería completa
    python -m air_drum.main --no-audio   # solo calibrar cámara y golpes
    python -m air_drum.main --camera 1
"""

import argparse

from air_drum import capture, config


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Air drum con webcam")
    parser.add_argument("--camera", type=int, default=config.CAMERA_INDEX)
    parser.add_argument("--no-audio", action="store_true", help="sin sonido (calibración)")
    args = parser.parse_args(argv)

    audio = midi = None
    try:
        if not args.no_audio:
            from air_drum.audio_output import AudioOutput

            audio = AudioOutput()
            print(f"Audio listo, latencia de salida reportada: {audio.latency_ms:.1f} ms")
        if config.MIDI_OUTPUT_ENABLED:
            from air_drum.midi_output import MidiOutput

            try:
                midi = MidiOutput(config.MIDI_OUTPUT_PORT_NAME)
            except (ImportError, OSError, RuntimeError) as exc:
                print(f"MIDI desactivado: {exc}")
        capture.run(audio=audio, midi=midi, camera_index=args.camera)
    finally:
        for output in (audio, midi):
            if output is not None:
                output.close()


if __name__ == "__main__":
    main()
