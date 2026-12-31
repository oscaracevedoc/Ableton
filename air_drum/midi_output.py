"""SALIDA OPCIONAL: MIDI hacia un puerto virtual (IAC Driver) para que Ableton
reciba los golpes. Solo se usa si config.MIDI_OUTPUT_ENABLED es True; mido se
importa recién al crear MidiOutput, así que desactivado no cuesta nada.
"""

import threading

from air_drum import config

NOTE_LENGTH_S = 0.05
DRUM_CHANNEL = 0  # canal 1; el Drum Rack de Ableton recibe cualquiera


class MidiOutput:
    def __init__(self, port_name: str = config.MIDI_OUTPUT_PORT_NAME) -> None:
        import mido

        self._mido = mido
        available = mido.get_output_names()
        matches = [n for n in available if n == port_name] or [
            n for n in available if port_name.lower() in n.lower()]
        if not matches:
            raise RuntimeError(
                f"No existe el puerto MIDI {port_name!r}. Disponibles: {available}")
        self._port = mido.open_output(matches[0])
        self._lock = threading.Lock()
        self._timers = {}  # nota -> Timer del note-off

    def send_note_on(self, note: int, velocity: int) -> None:
        with self._lock:
            previous = self._timers.pop(note, None)
            if previous is not None:  # redoble: cierra la nota anterior primero
                previous.cancel()
                self._send("note_off", note, 0)
            self._send("note_on", note, velocity)
            timer = threading.Timer(NOTE_LENGTH_S, self.send_note_off, args=(note,))
            timer.daemon = True
            self._timers[note] = timer
            timer.start()

    def send_note_off(self, note: int) -> None:
        with self._lock:
            if self._timers.pop(note, None) is not None:
                self._send("note_off", note, 0)

    def _send(self, kind: str, note: int, velocity: int) -> None:
        self._port.send(self._mido.Message(
            kind, note=note, velocity=velocity, channel=DRUM_CHANNEL))

    def close(self) -> None:
        for note in list(self._timers):
            self._timers[note].cancel()
            self.send_note_off(note)
        self._port.close()
