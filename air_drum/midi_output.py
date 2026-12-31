"""Salida MIDI hacia un puerto virtual (IAC Driver) para que Ableton reciba
las notas de golpe. No reproduce audio aquí: solo manda Note On/Off.

TODO: clase MidiOutput usando mido + python-rtmidi, abriendo
config.MIDI_OUTPUT_PORT_NAME, con send_note_on(note, velocity) /
send_note_off(note) y un note-off automático corto después del note-on
(los Drum Racks suelen disparar el sample completo con solo el Note On,
pero igual conviene mandar el off para no dejar notas colgadas).
"""


class MidiOutput:
    def __init__(self, port_name: str) -> None:
        raise NotImplementedError

    def send_note_on(self, note: int, velocity: int) -> None:
        raise NotImplementedError

    def send_note_off(self, note: int) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError
