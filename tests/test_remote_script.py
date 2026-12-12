import os, sys, json, socket, time
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "remote_script"))
import fake_live
fake_live.install()

import AbletonMCP  # noqa: E402
from AbletonMCP import liverig_ext  # noqa: E402


@pytest.fixture
def script(monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_SAFETY_CONFIG", "")
    monkeypatch.setattr(AbletonMCP._upstream.AbletonMCP, "start_server", lambda self: None)
    monkeypatch.setattr(AbletonMCP._upstream.AbletonMCP, "_setup_passive_listeners", lambda self: None)
    s = AbletonMCP.create_instance(fake_live.Song())
    yield s


def run(s, type_, **params):
    return s._execute_command({"type": type_, "params": params})


def test_handshake_keeps_upstream_version_and_adds_capabilities(script):
    info = run(script, "get_script_info")["result"]
    assert info["script_version"] == "1.9.0"
    for cap in ("search_browser", "create_locator", "get_tracks_overview", "rig_set", "rig_sequence"):
        assert cap in info["capabilities"]


def test_tracks_overview_works(script):
    r = run(script, "get_tracks_overview")
    assert r["status"] == "success", r
    assert r["result"]["tracks"][0]["name"] == "Deck A"


def test_rig_set_by_name_and_batch(script):
    song = script._song
    r = run(script, "rig_set", ops=[
        {"target": {"track": "Deck A", "param": "volume"}, "value": 0.5},
        {"target": {"track": "Deck A", "param": "send:A"}, "value": 1.0},
        {"target": {"track": "Deck A", "param": "send:B-Delay"}, "value": 0.25},
        {"target": {"track": "master", "device": "DJ FX", "param": "Macro 1"}, "value": 0.3},
        {"target": {"track": "master", "device": "Auto Filter", "param": "Frequency"}, "value": 0.7},
        {"target": {"track": "Kick", "param": "mute"}, "toggle": True},
        {"target": {"track": "Nope", "param": "volume"}, "value": 0.1},
    ])
    assert r["status"] == "success"
    assert r["result"]["applied"] == 6 and len(r["result"]["errors"]) == 1
    t = song.tracks[0].mixer_device
    assert t.volume.value == 0.5 and t.sends[0].value == 1.0 and t.sends[1].value == 0.25
    assert song.master_track.devices[0].parameters[1].value == pytest.approx(0.3)
    assert song.master_track.devices[0].chains[0].devices[0].parameters[1].value == pytest.approx(0.7)
    assert song.tracks[1].mute is True


def test_pan_normalised(script):
    run(script, "rig_set", ops=[{"target": {"track": 0, "param": "pan"}, "value": 0.0}])
    assert script._song.tracks[0].mixer_device.panning.value == -1.0


def test_fire_clip_and_scene_by_name(script):
    run(script, "rig_fire", clip={"track": "Deck A", "slot": "blue monday"})
    assert script._song.tracks[0].clip_slots[1].fired == 1
    run(script, "rig_fire", scene="Smiths Edit 124")
    assert script._song.scenes[1].fired == 1


def test_sequence_ramp_and_restore(script, monkeypatch):
    now = [100.0]
    monkeypatch.setattr(liverig_ext, "_clock", lambda: now[0])
    song = script._song
    song.tempo = 120.0  # 0.5 s per beat
    send = song.tracks[0].mixer_device.sends[0]
    kick = song.tracks[1]
    r = run(script, "rig_sequence", id="drop", steps=[
        {"at": 0, "op": "ramp", "target": {"track": "Deck A", "param": "send:A"}, "to": 1.0, "duration": 4},
        {"at": 0, "op": "fire_clip", "track": "FX", "slot": 0},
        {"at": 3, "op": "set", "target": {"track": "Kick", "param": "mute"}, "value": 1},
        {"at": 4, "op": "restore_all", "duration": 0},
    ])
    assert r["status"] == "success", r
    assert song.tracks[2].clip_slots[0].fired == 1
    now[0] = 101.0; script.update_display()          # beat 2: half way
    assert send.value == pytest.approx(0.5)
    now[0] = 101.6; script.update_display()          # beat 3.2: kick cut
    assert kick.mute is True
    now[0] = 102.1; script.update_display()          # beat 4.2: restored
    script.update_display()
    assert kick.mute is False and send.value == pytest.approx(0.0)
    assert script._rig_sequences == {}


def test_sequence_quantized_start(script, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(liverig_ext, "_clock", lambda: now[0])
    song = script._song
    song.tempo, song.is_playing, song.current_song_time = 120.0, True, 2.0
    r = run(script, "rig_sequence", quantize=4, steps=[
        {"at": 0, "op": "set", "target": {"track": 0, "param": "volume"}, "value": 0.1}])
    assert r["result"]["starts_in"] == pytest.approx(1.0)
    script.update_display()
    assert song.tracks[0].mixer_device.volume.value == 0.85
    now[0] = 1.01; script.update_display()
    assert song.tracks[0].mixer_device.volume.value == pytest.approx(0.1)


def test_manual_write_cancels_ramp(script, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(liverig_ext, "_clock", lambda: now[0])
    run(script, "rig_sequence", unit="seconds", steps=[
        {"at": 0, "op": "ramp", "target": {"track": 0, "param": "volume"}, "to": 0.0, "duration": 10}])
    run(script, "rig_set", ops=[{"target": {"track": 0, "param": "volume"}, "value": 0.7}])
    now[0] = 5; script.update_display()
    assert script._song.tracks[0].mixer_device.volume.value == 0.7


def test_state_and_snapshot(script):
    st = run(script, "rig_get_state", scenes=True)["result"]
    assert st["tempo"] == 124.0 and st["scenes"][1] == "Smiths Edit 124"
    snap = run(script, "rig_snapshot")["result"]["values"]
    assert {"target": {"track": "Deck A", "param": "volume"}, "value": 0.85} in snap


def test_bad_step_rejected_upfront(script):
    r = run(script, "rig_sequence", steps=[{"at": 0, "op": "set", "target": {"track": "Ghost"}, "value": 1}])
    assert r["status"] == "error"


def test_python37_syntax():
    import ast
    base = os.path.join(HERE, "..", "remote_script", "AbletonMCP")
    for name in os.listdir(base):
        if name.endswith(".py"):
            ast.parse(open(os.path.join(base, name)).read(), feature_version=(3, 7))
