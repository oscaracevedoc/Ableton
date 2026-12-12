#!/usr/bin/env python3
"""Comprueba la conexión con el Remote Script (puerto 9877) sin dependencias.

Uso: python3 scripts/check_ableton.py
"""
import json
import socket
import sys

HOST, PORT = "127.0.0.1", 9877


def call(sock, type_, **params):
    sock.sendall(json.dumps({"type": type_, "params": params}).encode())
    buf = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            raise ConnectionError("Ableton cerró la conexión")
        buf += chunk
        try:
            return json.loads(buf.decode())
        except ValueError:
            continue


def main():
    try:
        sock = socket.create_connection((HOST, PORT), timeout=5)
    except OSError as e:
        print("No conecta con Ableton en %s:%d (%s)." % (HOST, PORT, e))
        print("¿Está Live abierto y AbletonMCP elegido como Control Surface?")
        return 1
    with sock:
        info = call(sock, "get_script_info").get("result", {})
        caps = set(info.get("capabilities", []))
        print("Remote Script v%s, %d capacidades" % (info.get("script_version"), len(caps)))
        ok = True
        for cap in ("search_browser", "create_locator", "get_tracks_overview", "rig_set", "rig_sequence"):
            mark = "OK " if cap in caps else "FALTA"
            ok &= cap in caps
            print("  [%s] %s" % (mark, cap))
        if "rig_info" in caps:
            print("  extensión LiveRig:", call(sock, "rig_info")["result"]["liverig_ext_version"])
        ov = call(sock, "get_tracks_overview")
        if ov.get("status") == "success":
            r = ov["result"]
            print("Set abierto: %d pistas, %.1f BPM" % (r["track_count"], r["tempo"]))
            for t in r["tracks"]:
                print("   %2d  %s" % (t["track_index"], t["name"]))
        else:
            print("get_tracks_overview falló:", ov)
            ok = False
        return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
