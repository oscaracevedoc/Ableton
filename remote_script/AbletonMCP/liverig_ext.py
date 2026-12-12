# LiveRig extension for the AbletonMCP Remote Script.
#
# Runs inside Ableton Live 11 (Python 3.7). Every command below executes on
# Live's main thread through the upstream command queue; sequences advance from
# update_display(), which Live calls roughly every 100 ms. That tick is the time
# resolution of ramps and scheduled steps: fine for filter sweeps, throws and
# crossfades. For a sample-accurate cut, fire a clip that carries an envelope.
from __future__ import absolute_import, print_function, unicode_literals

import math
import time
import traceback

LIVERIG_EXT_VERSION = "1.0.0"

_clock = getattr(time, "monotonic", time.time)

# name -> (method, mutating). Realtime commands are registered as non-mutating
# on purpose: a fader move must not open an undo step or read the safety file
# on every tick. deny_commands in safety.json still blocks them.
RIG_COMMANDS = {
    "rig_info": ("_rig_info", False),
    "rig_get_state": ("_rig_get_state", False),
    "rig_get": ("_rig_get", False),
    "rig_set": ("_rig_set", False),
    "rig_fire": ("_rig_fire", False),
    "rig_tempo": ("_rig_tempo", False),
    "rig_sequence": ("_rig_sequence", False),
    "rig_cancel_sequence": ("_rig_cancel_sequence", False),
    "rig_snapshot": ("_rig_snapshot", False),
    "rig_list_targets": ("_rig_list_targets", False),
    "rig_project_info": ("_rig_project_info", False),
}

MAX_OPS = 256
MAX_SEQUENCES = 16
MAX_STEPS = 256
MAX_TRACKS_REPORTED = 128


def register(upstream):
    """Add the rig_* commands to the upstream dispatch tables (in place)."""
    for name, entry in RIG_COMMANDS.items():
        upstream.INTEGRATION_COMMANDS[name] = entry
        if name not in upstream.SCRIPT_CAPABILITIES:
            upstream.SCRIPT_CAPABILITIES.append(name)


def _num(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(label + " must be a number")
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        raise ValueError(label + " must be finite")
    return value


def _clamp01(x):
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x


def shape(curve, t):
    """Map linear progress t in [0,1] through a ramp curve."""
    t = _clamp01(t)
    if curve == "exp":        # slow start, fast end (risers, filter opens)
        return t * t
    if curve == "log":        # fast start, slow end (fade outs)
        return 1.0 - (1.0 - t) * (1.0 - t)
    if curve == "scurve":
        return t * t * (3.0 - 2.0 * t)
    return t


class _Target(object):
    """A resolved, writable value in the set, normalised to 0..1."""

    def __init__(self, key, kind, owner, attr=None, param=None):
        self.key = key
        self.kind = kind          # "param" or "bool"
        self.owner = owner
        self.attr = attr
        self.param = param

    def get(self):
        if self.kind == "bool":
            return 1.0 if getattr(self.owner, self.attr) else 0.0
        p = self.param
        span = float(p.max - p.min)
        return 0.0 if span == 0 else (float(p.value) - float(p.min)) / span

    def set(self, norm):
        norm = _clamp01(norm)
        if self.kind == "bool":
            want = norm >= 0.5
            if bool(getattr(self.owner, self.attr)) != want:
                setattr(self.owner, self.attr, want)
            return
        p = self.param
        value = float(p.min) + norm * float(p.max - p.min)
        if getattr(p, "is_quantized", False):
            value = float(int(round(value)))
        if abs(float(p.value) - value) > 1e-7:
            p.value = value

    def describe(self):
        out = {"key": self.key, "kind": self.kind, "value": self.get()}
        if self.param is not None:
            out["raw"] = float(self.param.value)
            out["min"] = float(self.param.min)
            out["max"] = float(self.param.max)
            try:
                out["display"] = str(self.param.str_for_value(self.param.value))
            except Exception:
                pass
        return out


class _Sequence(object):
    def __init__(self, seq_id, steps, start, seconds_per_beat, unit):
        self.id = seq_id
        self.steps = steps                    # sorted by "at"
        self.start = start                    # wall clock of t=0
        self.spb = seconds_per_beat
        self.unit = unit
        self.next_step = 0
        self.ramps = []                       # active ramps
        self.saved = {}                       # target key -> (target, value at first touch)
        self.done = False

    def to_seconds(self, amount):
        return amount * self.spb if self.unit == "beats" else amount


class LiveRigMixin(object):
    """Mixed in front of the upstream AbletonMCP ControlSurface."""

    # -- lifecycle ---------------------------------------------------------

    def _rig_init(self):
        if getattr(self, "_rig_ready", False):
            return
        self._rig_ready = True
        self._rig_sequences = {}
        self._rig_seq_counter = 0

    def update_display(self):
        super(LiveRigMixin, self).update_display()
        self._rig_init()
        try:
            self._rig_tick(_clock())
        except Exception as error:
            self.log_message("LiveRig tick error: " + str(error))
            self.log_message(traceback.format_exc())

    def disconnect(self):
        self._rig_init()
        self._rig_sequences = {}
        super(LiveRigMixin, self).disconnect()

    # -- target resolution ---------------------------------------------------

    def _rig_track(self, spec):
        """spec: int index, name, "master", "return:<name|index>", or dict."""
        song = self._song
        kind = "track"
        ref = spec
        if isinstance(spec, dict):
            kind = spec.get("type", "track")
            ref = spec.get("track", spec.get("name", spec.get("index")))
        elif isinstance(spec, str):
            low = spec.lower()
            if low == "master":
                kind, ref = "master", None
            elif low.startswith("return:"):
                kind, ref = "return", spec.split(":", 1)[1]
        if kind == "master":
            return song.master_track
        pool = song.return_tracks if kind == "return" else song.tracks
        if isinstance(ref, bool):
            raise ValueError("track reference must be an index or a name")
        if isinstance(ref, int):
            if not 0 <= ref < len(pool):
                raise IndexError("track index {0} out of range".format(ref))
            return pool[ref]
        if isinstance(ref, str):
            if kind == "return" and ref.isdigit():
                return pool[int(ref)]
            for track in pool:
                if track.name == ref:
                    return track
            low = ref.lower()
            for track in pool:
                if track.name.lower() == low:
                    return track
            if kind == "return" and len(ref) == 1 and ref.isalpha():
                # Live names returns "A-Reverb": accept the bare letter.
                for track in pool:
                    if track.name.upper().startswith(ref.upper() + "-"):
                        return track
        raise ValueError("track not found: {0!r}".format(spec))

    def _rig_find_device(self, devices, ref, depth=0):
        devices = list(devices)
        if isinstance(ref, int) and not isinstance(ref, bool):
            if not 0 <= ref < len(devices):
                raise IndexError("device index {0} out of range".format(ref))
            return devices[ref]
        if "/" in ref:
            head, rest = ref.split("/", 1)
            parent = self._rig_find_device(devices, head, depth)
            for chain in getattr(parent, "chains", ()):
                found = self._rig_try_device(chain.devices, rest, depth + 1)
                if found is not None:
                    return found
            raise ValueError("device not found: {0!r}".format(ref))
        found = self._rig_try_device(devices, ref, depth)
        if found is None:
            raise ValueError("device not found: {0!r}".format(ref))
        return found

    def _rig_try_device(self, devices, name, depth):
        low = name.lower()
        for device in devices:
            if device.name == name or device.name.lower() == low:
                return device
        if depth >= 4:
            return None
        for device in devices:          # search inside racks
            for chain in getattr(device, "chains", ()):
                found = self._rig_try_device(chain.devices, name, depth + 1)
                if found is not None:
                    return found
        return None

    def _rig_param(self, params, ref):
        params = list(params)
        if isinstance(ref, int) and not isinstance(ref, bool):
            if not 0 <= ref < len(params):
                raise IndexError("parameter index {0} out of range".format(ref))
            return params[ref]
        low = str(ref).lower()
        for p in params:
            if p.name == ref or p.name.lower() == low:
                return p
        for p in params:                 # "Macro 1" also matches a renamed macro "Filter (Macro 1)"
            if low in p.original_name.lower() if hasattr(p, "original_name") else False:
                return p
        raise ValueError("parameter not found: {0!r}".format(ref))

    def _rig_target(self, spec):
        """Resolve a target dict into a _Target.

        {"track": T, "param": "volume"|"pan"|"send:<i|name>"|"mute"|"solo"|"arm"|"crossfader"|"cue_volume"}
        {"track": T, "device": "<name|index|Rack/Inner>", "param": "<name|index>"}
        {"track": T, "device": D, "param": "on"}   (device on/off)
        """
        if not isinstance(spec, dict):
            raise ValueError("target must be an object")
        cache = getattr(self, "_rig_target_cache", None)
        if cache is None:
            cache = self._rig_target_cache = {}
        key = repr(sorted((k, repr(v)) for k, v in spec.items()))
        hit = cache.get(key)
        if hit is not None:
            try:
                hit.get()            # still alive?
                return hit
            except Exception:
                cache.pop(key, None)
        target = self._rig_resolve(spec, key)
        if len(cache) > 512:
            cache.clear()
        cache[key] = target
        return target

    def _rig_resolve(self, spec, key):
        track = self._rig_track(spec.get("track", "master"))
        param = spec.get("param", "volume")
        if "device" in spec:
            device = self._rig_find_device(track.devices, spec["device"])
            if param in ("on", "device_on"):
                return _Target(key, "param", device, param=device.parameters[0])
            return _Target(key, "param", device, param=self._rig_param(device.parameters, param))
        mixer = track.mixer_device
        if param == "volume":
            return _Target(key, "param", mixer, param=mixer.volume)
        if param == "pan":
            return _Target(key, "param", mixer, param=mixer.panning)
        if param == "crossfader":
            return _Target(key, "param", mixer, param=self._song.master_track.mixer_device.crossfader)
        if param == "cue_volume":
            return _Target(key, "param", mixer, param=self._song.master_track.mixer_device.cue_volume)
        if isinstance(param, str) and param.startswith("send:"):
            ref = param.split(":", 1)[1]
            sends = list(mixer.sends)
            if ref.isdigit():
                index = int(ref)
            elif len(ref) == 1 and ref.isalpha():
                index = ord(ref.upper()) - ord("A")
            else:
                names = [t.name.lower() for t in self._song.return_tracks]
                if ref.lower() not in names:
                    raise ValueError("return track not found: " + ref)
                index = names.index(ref.lower())
            if not 0 <= index < len(sends):
                raise IndexError("send {0} out of range".format(ref))
            return _Target(key, "param", mixer, param=sends[index])
        if param in ("mute", "solo", "arm"):
            if param == "arm" and not getattr(track, "can_be_armed", False):
                raise ValueError("track cannot be armed")
            return _Target(key, "bool", track, attr=param)
        raise ValueError("unknown param {0!r}".format(param))

    # -- commands ------------------------------------------------------------

    def _rig_info(self, params):
        return {"liverig_ext_version": LIVERIG_EXT_VERSION, "commands": sorted(RIG_COMMANDS)}

    def _rig_get(self, params):
        targets = params.get("targets", [])
        if not isinstance(targets, list) or len(targets) > MAX_OPS:
            raise ValueError("targets must be a list of at most {0}".format(MAX_OPS))
        out = []
        for spec in targets:
            try:
                out.append(self._rig_target(spec).describe())
            except Exception as error:
                out.append({"error": str(error), "target": spec})
        return {"values": out}

    def _rig_set(self, params):
        """Apply many writes in one round trip. Errors are reported per op."""
        ops = params.get("ops", [])
        if not isinstance(ops, list) or len(ops) > MAX_OPS:
            raise ValueError("ops must be a list of at most {0}".format(MAX_OPS))
        self._rig_init()
        errors = []
        for i, op in enumerate(ops):
            try:
                target = self._rig_target(op["target"])
                if op.get("toggle"):
                    target.set(0.0 if target.get() >= 0.5 else 1.0)
                elif "delta" in op:
                    target.set(target.get() + _num(op["delta"], "delta"))
                else:
                    target.set(_num(op["value"], "value"))
                if not op.get("keep_sequences"):
                    self._rig_release(target.key)
            except Exception as error:
                errors.append({"index": i, "error": str(error)})
        return {"applied": len(ops) - len(errors), "errors": errors}

    def _rig_release(self, key):
        """A manual write wins over any ramp running on the same target."""
        for seq in self._rig_sequences.values():
            seq.ramps = [r for r in seq.ramps if r["target"].key != key]

    def _rig_slot(self, track, ref):
        slots = list(track.clip_slots)
        if isinstance(ref, int) and not isinstance(ref, bool):
            if not 0 <= ref < len(slots):
                raise IndexError("clip slot out of range")
            return slots[ref]
        low = str(ref).lower()
        for slot in slots:
            if slot.has_clip and slot.clip.name.lower() == low:
                return slot
        raise ValueError("clip not found: {0!r}".format(ref))

    def _rig_scene(self, ref):
        scenes = list(self._song.scenes)
        if isinstance(ref, int) and not isinstance(ref, bool):
            if not 0 <= ref < len(scenes):
                raise IndexError("scene out of range")
            return scenes[ref]
        low = str(ref).lower()
        for scene in scenes:
            if scene.name.lower() == low or scene.name.lower().startswith(low + " "):
                return scene
        raise ValueError("scene not found: {0!r}".format(ref))

    def _rig_fire(self, params):
        """{"clip": {"track", "slot"}} | {"scene": ref} | {"stop_track": T} | {"stop_all": true}"""
        if "clip" in params:
            spec = params["clip"]
            slot = self._rig_slot(self._rig_track(spec["track"]), spec.get("slot", 0))
            if spec.get("toggle") and slot.has_clip and slot.clip.is_playing:
                slot.stop()
                return {"stopped": True}
            if not spec.get("legato"):
                slot.fire()
            else:
                slot.fire(force_legato=True)
            return {"fired": "clip", "name": slot.clip.name if slot.has_clip else None}
        if "scene" in params:
            scene = self._rig_scene(params["scene"])
            scene.fire()
            return {"fired": "scene", "name": scene.name}
        if "stop_track" in params:
            self._rig_track(params["stop_track"]).stop_all_clips()
            return {"stopped": "track"}
        if params.get("stop_all"):
            self._song.stop_all_clips()
            return {"stopped": "all"}
        if "transport" in params:
            action = params["transport"]
            if action == "play":
                self._song.start_playing()
            elif action == "continue":
                self._song.continue_playing()
            elif action == "stop":
                self._song.stop_playing()
            else:
                raise ValueError("transport must be play, continue or stop")
            return {"transport": action}
        raise ValueError("nothing to fire")

    def _rig_tempo(self, params):
        song = self._song
        if "bpm" in params:
            bpm = _num(params["bpm"], "bpm")
        elif "nudge" in params:
            bpm = float(song.tempo) + _num(params["nudge"], "nudge")
        else:
            return {"tempo": float(song.tempo)}
        bpm = max(20.0, min(999.0, bpm))
        song.tempo = bpm
        return {"tempo": float(song.tempo)}

    def _rig_meter(self, track, side):
        try:
            return float(getattr(track, "output_meter_" + side))
        except Exception:
            return 0.0

    def _rig_get_state(self, params):
        song = self._song
        state = {
            "tempo": float(song.tempo),
            "is_playing": bool(song.is_playing),
            "song_time": float(song.current_song_time),
            "signature": [int(song.signature_numerator), int(song.signature_denominator)],
            "crossfader": float(song.master_track.mixer_device.crossfader.value),
            "master": {"meter_l": self._rig_meter(song.master_track, "left"),
                       "meter_r": self._rig_meter(song.master_track, "right"),
                       "volume": float(song.master_track.mixer_device.volume.value)},
            "sequences": sorted(getattr(self, "_rig_sequences", {}).keys()),
        }
        try:
            state["selected_scene"] = list(song.scenes).index(song.view.selected_scene)
        except Exception:
            state["selected_scene"] = None
        if params.get("tracks", True):
            tracks = []
            for i, track in enumerate(list(song.tracks)[:MAX_TRACKS_REPORTED]):
                playing = getattr(track, "playing_slot_index", -1)
                info = {"index": i, "name": track.name,
                        "volume": float(track.mixer_device.volume.value),
                        "mute": bool(track.mute), "solo": bool(track.solo),
                        "playing_slot": int(playing),
                        "fired_slot": int(getattr(track, "fired_slot_index", -1)),
                        "meter_l": self._rig_meter(track, "left"),
                        "meter_r": self._rig_meter(track, "right")}
                if playing >= 0:
                    try:
                        clip = track.clip_slots[playing].clip
                        info["playing_clip"] = clip.name
                    except Exception:
                        pass
                tracks.append(info)
            state["tracks"] = tracks
            state["returns"] = [{"index": i, "name": t.name,
                                 "volume": float(t.mixer_device.volume.value)}
                                for i, t in enumerate(song.return_tracks)]
        if params.get("scenes"):
            state["scenes"] = [s.name for s in list(song.scenes)[:256]]
        return state

    def _rig_snapshot(self, params):
        """Read the current value of many targets, or a default mixer snapshot."""
        targets = params.get("targets")
        if targets is None:
            targets = []
            song = self._song
            for track in song.tracks:
                if getattr(track, "is_foldable", False) and False:
                    continue
                spec = {"track": track.name}
                targets.append(dict(spec, param="volume"))
                targets.append(dict(spec, param="pan"))
                targets.append(dict(spec, param="mute"))
                for s in range(len(track.mixer_device.sends)):
                    targets.append(dict(spec, param="send:{0}".format(s)))
            for track in song.return_tracks:
                targets.append({"track": "return:" + track.name, "param": "volume"})
            targets.append({"track": "master", "param": "volume"})
        values = []
        for spec in targets[:1024]:
            try:
                values.append({"target": spec, "value": self._rig_target(spec).get()})
            except Exception as error:
                values.append({"target": spec, "error": str(error)})
        return {"values": values, "tempo": float(self._song.tempo)}

    def _rig_list_targets(self, params):
        """Track/device/parameter names, for writing mappings by name."""
        song = self._song
        include_params = bool(params.get("parameters", False))

        def devices(devs, depth=0):
            out = []
            for d in devs:
                item = {"name": d.name, "class": d.class_name}
                if include_params:
                    item["parameters"] = [p.name for p in d.parameters]
                chains = getattr(d, "chains", ())
                if chains and depth < 3:
                    item["chains"] = [{"name": c.name, "devices": devices(c.devices, depth + 1)} for c in chains]
                out.append(item)
            return out

        def track_info(t):
            return {"name": t.name, "devices": devices(t.devices)}
        return {"tracks": [track_info(t) for t in song.tracks],
                "returns": [track_info(t) for t in song.return_tracks],
                "master": track_info(song.master_track),
                "scenes": [s.name for s in song.scenes]}

    def _rig_project_info(self, params):
        song = self._song
        info = {"file_path": None, "name": None}
        for attr in ("file_path", "path"):
            try:
                value = getattr(song, attr)
                if value:
                    info["file_path"] = str(value)
                    break
            except Exception:
                pass
        try:
            info["name"] = str(song.name)
        except Exception:
            pass
        return info

    # -- sequences -------------------------------------------------------------

    def _rig_sequence(self, params):
        """Start a timed sequence of steps (drop macro, scene crossfade...).

        params: {"id": "drop", "unit": "beats"|"seconds", "quantize": 0|1|4 (beats),
                 "replace": true, "steps": [ {"at": 0, "op": ..., ...}, ... ]}
        ops: set {target, value} | ramp {target, to, from?, duration, curve?}
             restore {target, duration?, curve?} | restore_all {duration?}
             fire_clip {track, slot} | fire_scene {scene} | stop_track {track}
             tempo {bpm} | tempo_ramp {to, duration}
        """
        self._rig_init()
        steps = params.get("steps")
        if not isinstance(steps, list) or not steps or len(steps) > MAX_STEPS:
            raise ValueError("steps must be a non-empty list of at most {0}".format(MAX_STEPS))
        unit = params.get("unit", "beats")
        if unit not in ("beats", "seconds"):
            raise ValueError("unit must be beats or seconds")
        seq_id = params.get("id")
        if not seq_id:
            self._rig_seq_counter += 1
            seq_id = "seq{0}".format(self._rig_seq_counter)
        seq_id = str(seq_id)[:64]
        if seq_id in self._rig_sequences:
            if params.get("replace", True):
                self._rig_finish(self._rig_sequences.pop(seq_id), restore=params.get("restore_previous", False))
            else:
                raise ValueError("sequence {0} is already running".format(seq_id))
        if len(self._rig_sequences) >= MAX_SEQUENCES:
            raise ValueError("too many sequences running")
        checked = []
        for step in steps:
            if not isinstance(step, dict) or "op" not in step:
                raise ValueError("each step needs an op")
            step = dict(step)
            step["at"] = _num(step.get("at", 0), "at")
            if "target" in step:
                self._rig_target(step["target"])      # fail early on bad names
            checked.append(step)
        checked.sort(key=lambda s: s["at"])
        song = self._song
        spb = 60.0 / float(song.tempo)
        now = _clock()
        delay = 0.0
        quantize = _num(params.get("quantize", 0), "quantize")
        if quantize > 0 and song.is_playing:
            pos = float(song.current_song_time)
            nxt = math.ceil(pos / quantize - 1e-6) * quantize
            delay = max(0.0, (nxt - pos) * spb)
        seq = _Sequence(seq_id, checked, now + delay, spb, unit)
        self._rig_sequences[seq_id] = seq
        self._rig_tick(now)
        return {"id": seq_id, "starts_in": delay, "steps": len(checked)}

    def _rig_cancel_sequence(self, params):
        self._rig_init()
        ids = [params["id"]] if params.get("id") else list(self._rig_sequences)
        restore = params.get("restore", True)
        cancelled = []
        for seq_id in ids:
            seq = self._rig_sequences.pop(seq_id, None)
            if seq is not None:
                self._rig_finish(seq, restore=restore)
                cancelled.append(seq_id)
        return {"cancelled": cancelled}

    def _rig_finish(self, seq, restore):
        seq.done = True
        seq.ramps = []
        if restore:
            for target, value in seq.saved.values():
                try:
                    target.set(value)
                except Exception:
                    pass

    def _rig_touch(self, seq, target):
        if target.key not in seq.saved:
            seq.saved[target.key] = (target, target.get())
        # one ramp per target across all sequences: the newest wins
        for other in self._rig_sequences.values():
            other.ramps = [r for r in other.ramps if r["target"].key != target.key]

    def _rig_tick(self, now):
        sequences = getattr(self, "_rig_sequences", None)
        if not sequences:
            return
        for seq_id in list(sequences):
            seq = sequences.get(seq_id)
            if seq is None:
                continue
            elapsed = now - seq.start
            while seq.next_step < len(seq.steps) and elapsed >= seq.to_seconds(seq.steps[seq.next_step]["at"]):
                step = seq.steps[seq.next_step]
                seq.next_step += 1
                try:
                    self._rig_run_step(seq, step, seq.start + seq.to_seconds(step["at"]))
                except Exception as error:
                    self.log_message("LiveRig step {0} failed: {1}".format(step.get("op"), error))
            alive = []
            for ramp in seq.ramps:
                t = 1.0 if ramp["duration"] <= 0 else (now - ramp["start"]) / ramp["duration"]
                value = ramp["from"] + (ramp["to"] - ramp["from"]) * shape(ramp["curve"], t)
                try:
                    if ramp.get("tempo"):
                        self._song.tempo = value
                    else:
                        ramp["target"].set(value)
                except Exception as error:
                    self.log_message("LiveRig ramp failed: " + str(error))
                    continue
                if t < 1.0:
                    alive.append(ramp)
            seq.ramps = alive
            if seq.next_step >= len(seq.steps) and not seq.ramps:
                sequences.pop(seq_id, None)

    def _rig_run_step(self, seq, step, step_time):
        op = step["op"]
        if op in ("set", "ramp", "restore"):
            target = self._rig_target(step["target"])
            self._rig_touch(seq, target)
            if op == "set":
                target.set(_num(step["value"], "value"))
                return
            if op == "restore":
                to = seq.saved[target.key][1]
                start = target.get()
            else:
                to = _num(step["to"], "to")
                start = _num(step["from"], "from") if "from" in step else target.get()
            seq.ramps.append({"target": target, "from": start, "to": to, "start": step_time,
                              "duration": seq.to_seconds(_num(step.get("duration", 0), "duration")),
                              "curve": step.get("curve", "linear")})
        elif op == "restore_all":
            duration = seq.to_seconds(_num(step.get("duration", 0), "duration"))
            for target, value in list(seq.saved.values()):
                seq.ramps.append({"target": target, "from": target.get(), "to": value,
                                  "start": step_time, "duration": duration,
                                  "curve": step.get("curve", "linear")})
        elif op == "fire_clip":
            self._rig_fire({"clip": {"track": step["track"], "slot": step.get("slot", 0),
                                     "legato": step.get("legato", False)}})
        elif op == "fire_scene":
            self._rig_fire({"scene": step["scene"]})
        elif op == "stop_track":
            self._rig_fire({"stop_track": step["track"]})
        elif op == "tempo":
            self._rig_tempo({"bpm": step["bpm"]})
        elif op == "tempo_ramp":
            seq.ramps.append({"tempo": True, "target": _TempoKey, "from": float(self._song.tempo),
                              "to": _num(step["to"], "to"), "start": step_time,
                              "duration": seq.to_seconds(_num(step.get("duration", 0), "duration")),
                              "curve": step.get("curve", "linear")})
        else:
            raise ValueError("unknown op " + str(op))


class _TempoKey(object):
    key = "__tempo__"
