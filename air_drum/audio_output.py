"""Reproducción de audio directa, de baja latencia — ruta principal de sonido.

No pasa por Ableton: cada zona tiene un .wav precargado en memoria, y al
detectarse un golpe se dispara con un buffer chico (config.AUDIO_BLOCK_SIZE)
vía sounddevice, para minimizar la distancia entre el golpe físico y el
sonido.

TODO: clase AudioOutput que:
- precarga todos los .wav de config.ZONE_TO_SAMPLE (air_drum/samples/) con
  soundfile, a config.AUDIO_SAMPLE_RATE
- abre un stream de salida con sounddevice.OutputStream(blocksize=config.AUDIO_BLOCK_SIZE)
- play(zone, velocity) mezcla el sample de esa zona en el buffer activo,
  escalando el volumen según velocity (0-127 -> ganancia 0-1), sin bloquear
  el hilo de captura de video (usar una cola/mezcla no bloqueante)
"""


class AudioOutput:
    def __init__(self) -> None:
        raise NotImplementedError

    def play(self, zone: str, velocity: int) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError
