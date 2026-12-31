"""Genera samples de batería PLACEHOLDER (síntesis básica) en air_drum/samples/.

    python -m air_drum.make_placeholder_samples          # solo los que falten
    python -m air_drum.make_placeholder_samples --force  # sobrescribe
"""

import sys

import numpy as np
import soundfile as sf

from air_drum import config

SR = config.AUDIO_SAMPLE_RATE


def _time(seconds):
    return np.arange(int(SR * seconds)) / SR


def _tone(t, start_hz, end_hz, sweep):
    freq = end_hz + (start_hz - end_hz) * np.exp(-t / sweep)
    return np.sin(2 * np.pi * np.cumsum(freq) / SR)


def _noise(t, rng, brightness=0):
    noise = rng.uniform(-1, 1, len(t))
    for _ in range(brightness):  # cada diferencia es un pasa-altos simple
        noise = np.diff(noise, prepend=0.0)
    return noise / np.max(np.abs(noise))


def synthesize():
    rng = np.random.default_rng(7)

    def env(t, tau):
        return np.exp(-t / tau)

    t = _time(0.35)
    kick = _tone(t, 150, 48, 0.04) * env(t, 0.11)
    t = _time(0.25)
    snare = 0.5 * _tone(t, 260, 180, 0.02) * env(t, 0.06) + 0.8 * _noise(t, rng, 1) * env(t, 0.07)
    t = _time(0.09)
    hihat = _noise(t, rng, 3) * env(t, 0.02)
    t = _time(1.3)
    crash = _noise(t, rng, 2) * env(t, 0.38)
    t = _time(0.4)
    tom1 = _tone(t, 260, 165, 0.06) * env(t, 0.12)
    tom2 = _tone(t, 190, 110, 0.06) * env(t, 0.14)

    sounds = {"kick": kick, "snare": snare, "hihat": hihat,
              "crash": crash, "tom1": tom1, "tom2": tom2}
    fade = int(0.005 * SR)
    for name, data in sounds.items():
        data = 0.8 * data / np.max(np.abs(data))
        data[-fade:] *= np.linspace(1, 0, fade)  # evita el "clic" al final
        sounds[name] = data.astype(np.float32)
    return sounds


def main(force: bool = False) -> None:
    config.SAMPLES_DIR.mkdir(exist_ok=True)
    for zone, data in synthesize().items():
        path = config.SAMPLES_DIR / config.ZONE_TO_SAMPLE[zone]
        if path.exists() and not force:
            print(f"ya existe, no lo toco: {path.name}")
            continue
        sf.write(path, data, SR, subtype="PCM_16")
        print(f"generado: {path.name}")


if __name__ == "__main__":
    main(force="--force" in sys.argv[1:])
