"""Minimal stand-ins for Live's LOM, enough to load and drive the Remote Script."""
import sys, types


class Param:
    def __init__(self, name, value=0.0, lo=0.0, hi=1.0, quantized=False):
        self.name = self.original_name = name
        self.value, self.min, self.max, self.is_quantized = value, lo, hi, quantized

    def str_for_value(self, v):
        return "%.2f" % v


class Mixer:
    def __init__(self, sends=2):
        self.volume = Param("Track Volume", 0.85)
        self.panning = Param("Track Panning", 0.0, -1.0, 1.0)
        self.sends = [Param("Send %s" % chr(65 + i), 0.0) for i in range(sends)]
        self.crossfader = Param("Crossfader", 0.0, -1.0, 1.0)
        self.cue_volume = Param("Cue Volume", 0.85)


class Clip:
    def __init__(self, name):
        self.name, self.is_playing = name, False


class Slot:
    def __init__(self, clip=None):
        self.clip = clip
        self.fired = 0

    @property
    def has_clip(self):
        return self.clip is not None

    def fire(self, force_legato=False):
        self.fired += 1

    def stop(self):
        pass


class Device:
    def __init__(self, name, params, chains=()):
        self.name, self.class_name = name, name
        self.parameters = [Param("Device On", 1.0, 0, 1, True)] + [Param(p) for p in params]
        self.chains = list(chains)


class Chain:
    def __init__(self, name, devices):
        self.name, self.devices = name, devices


class Track:
    def __init__(self, name, clips=(), devices=(), sends=2):
        self.name = name
        self.mixer_device = Mixer(sends)
        self.clip_slots = [Slot(Clip(c) if c else None) for c in clips] or [Slot()]
        self.devices = list(devices)
        self.mute = self.solo = False
        self.can_be_armed = True
        self.arm = False
        self.has_audio_input, self.has_midi_input = True, False
        self.playing_slot_index = self.fired_slot_index = -1
        self.output_meter_left = self.output_meter_right = 0.5
        self.stopped = 0

    def stop_all_clips(self):
        self.stopped += 1


class Scene:
    def __init__(self, name):
        self.name, self.fired = name, 0

    def fire(self):
        self.fired += 1


class View:
    selected_scene = None


class Song:
    def __init__(self):
        self.tempo = 124.0
        self.is_playing = False
        self.current_song_time = 0.0
        self.signature_numerator, self.signature_denominator = 4, 4
        self.tracks = [
            Track("Deck A", ["Love Will Tear", "Blue Monday"]),
            Track("Kick", ["Kick 1"]),
            Track("FX", ["Riser 8 bars"]),
        ]
        self.return_tracks = [Track("A-Reverb", sends=0), Track("B-Delay", sends=0)]
        self.master_track = Track("Master", devices=[Device("DJ FX", ["Macro 1", "Macro 2"], [
            Chain("Filter", [Device("Auto Filter", ["Frequency"])])])], sends=0)
        self.scenes = [Scene("Intro"), Scene("Smiths Edit 124")]
        self.view = View()
        self.view.selected_scene = self.scenes[0]
        self.cue_points = []

    def stop_all_clips(self):
        pass

    def start_playing(self):
        self.is_playing = True

    def stop_playing(self):
        self.is_playing = False

    continue_playing = start_playing


class ControlSurface:
    def __init__(self, c_instance):
        self._song_obj = c_instance
        self.messages = []

    def song(self):
        return self._song_obj

    def log_message(self, m):
        self.messages.append(m)

    def show_message(self, m):
        pass

    def update_display(self):
        pass

    def disconnect(self):
        pass

    def application(self):
        raise RuntimeError("no browser in tests")


def install():
    fw = types.ModuleType("_Framework")
    cs = types.ModuleType("_Framework.ControlSurface")
    cs.ControlSurface = ControlSurface
    sys.modules["_Framework"] = fw
    sys.modules["_Framework.ControlSurface"] = cs
