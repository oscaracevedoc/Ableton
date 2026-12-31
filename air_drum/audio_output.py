"""Reproducción de audio directa, de baja latencia — ruta principal de sonido.

Los .wav se cargan en memoria al arrancar y queda un único stream abierto. El
callback de PortAudio (su propio hilo) mezcla las voces activas; play() solo
encola, así que ni el video espera al audio ni el audio al video.
"""

from collections import deque
from pathlib import Path

import numpy as np
import soundfile as sf

from air_drum import config

CHANNELS = 2
MAX_VOICES = 32


def load_sample(path: Path) -> np.ndarray:
    data, rate = sf.read(path, dtype="float32", always_2d=True)
    if rate != config.AUDIO_SAMPLE_RATE:
        # Interpolación lineal: suficiente para percusión, sin dependencias extra
        size = int(round(len(data) * config.AUDIO_SAMPLE_RATE / rate))
        source = np.arange(len(data)) / rate
        target = np.arange(size) / config.AUDIO_SAMPLE_RATE
        data = np.stack(
            [np.interp(target, source, data[:, c]) for c in range(data.shape[1])],
            axis=1).astype(np.float32)
    if data.shape[1] == 1:
        data = np.repeat(data, CHANNELS, axis=1)
    return data[:, :CHANNELS]


class AudioOutput:
    def __init__(self, samples_dir: Path = config.SAMPLES_DIR, start_stream: bool = True) -> None:
        self._samples = {}
        for zone, filename in config.ZONE_TO_SAMPLE.items():
            path = Path(samples_dir) / filename
            if not path.exists():
                raise FileNotFoundError(
                    f"Falta {path}. Genera placeholders con: "
                    "python -m air_drum.make_placeholder_samples")
            self._samples[zone] = load_sample(path)

        self._pending = deque()  # append/popleft son seguros entre hilos
        self._voices = []  # [sample, posición, ganancia]; solo las toca el callback
        self._stream = None
        if start_stream:
            import sounddevice as sd  # requiere PortAudio

            self._stream = sd.OutputStream(
                samplerate=config.AUDIO_SAMPLE_RATE, blocksize=config.AUDIO_BLOCK_SIZE,
                channels=CHANNELS, dtype="float32", latency="low", callback=self._callback)
            self._stream.start()

    @property
    def latency_ms(self) -> float:
        """Latencia de salida que reporta el driver (0 si no hay stream)."""
        return 0.0 if self._stream is None else self._stream.latency * 1000.0

    def play(self, zone: str, velocity: int) -> None:
        sample = self._samples.get(zone)
        if sample is None:
            return
        gain = min(max(velocity, 0), 127) / 127.0
        self._pending.append([sample, 0, gain])

    def _callback(self, outdata, frames, time_info, status) -> None:
        while self._pending:
            self._voices.append(self._pending.popleft())
        del self._voices[:-MAX_VOICES]

        outdata.fill(0)
        alive = []
        for voice in self._voices:
            sample, position, gain = voice
            chunk = sample[position:position + frames]
            outdata[:len(chunk)] += chunk * gain
            voice[1] = position + len(chunk)
            if voice[1] < len(sample):
                alive.append(voice)
        self._voices = alive
        np.clip(outdata, -1.0, 1.0, out=outdata)

    def close(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
