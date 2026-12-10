#!/usr/bin/env python3
"""
CallPatch local server: browser UI + native sounddevice audio to BlackHole.

Opens http://127.0.0.1:8765 — UI in your browser, audio through Core Audio.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from mac_mixer import (
    Mixer,
    input_devices,
    open_chrome_microphone_settings,
    output_devices,
    set_system_default_input_blackhole,
)

HOST = "127.0.0.1"
PORT = 8765
WEB = Path(__file__).resolve().parent / "web"

mixer = Mixer()
_upload_dir = Path(tempfile.mkdtemp(prefix="callpatch-"))
_lock = threading.Lock()


def status_payload() -> dict:
    running = mixer.running
    playing = mixer.playing
    muted = mixer.mic_muted
    if not running:
        text = "Session off"
    elif playing and muted:
        text = "Playing into call · mic muted (music only to WhatsApp)"
    elif playing:
        text = "Playing into call · mic open (talk over content)"
    elif muted:
        text = "Session live · mic muted"
    else:
        text = "Session live · mic open"
    if running and mixer.monitor_warning:
        text = f"{text} · {mixer.monitor_warning}"
    return {
        "running": running,
        "playing": playing,
        "mic_muted": muted,
        "file_name": mixer.music_name or None,
        "position": mixer.position_sec,
        "duration": mixer.duration_sec,
        "status_text": text,
        "music_gain": mixer.music_gain,
        "mic_gain": mixer.mic_gain,
        "mic_level": mixer.mic_level,
        "mic_sent_level": mixer.mic_sent_level,
        "out_level": mixer.out_level,
        "out_device_name": mixer.out_device_name or None,
        "route_hint": mixer.route_hint or None,
        "monitor_enabled": mixer.monitor_enabled,
        "monitor_id": mixer.monitor_id,
        "monitor_warning": mixer.monitor_warning or None,
        "mode": mixer.mode,
        "testing_tone": mixer._tone_left > 0,
        "last_verify": mixer.last_verify or None,
    }


def list_devices(*, refresh: bool = False) -> dict:
    """Return inputs/outputs. refresh=True re-inits PortAudio (sees new Bluetooth)."""
    ended_session = False
    if refresh and mixer.running:
        # Indexes shift when Bluetooth joins — end session so the user can re-pick devices
        mixer.stop()
        ended_session = True
    # One PortAudio re-init is enough for both lists
    inputs = input_devices(refresh=refresh)
    outputs = output_devices(refresh=False)
    return {
        "inputs": [{"id": i, "name": n} for i, n in inputs],
        "outputs": [{"id": i, "name": n} for i, n in outputs],
        "session_running": mixer.running,
        "ended_session": ended_session,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:  # quieter
        if args and str(args[0]).startswith("GET /api/status"):
            return
        super().log_message(fmt, *args)

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _bytes(self, code: int, data: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        if not raw:
            return {}
        return json.loads(raw.decode())

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/status":
            self._json(200, status_payload())
            return
        if path == "/api/devices":
            from urllib.parse import parse_qs

            qs = parse_qs(urlparse(self.path).query)
            refresh = (qs.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            with _lock:
                self._json(200, list_devices(refresh=refresh))
            return

        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        file_path = (WEB / rel).resolve()
        if not str(file_path).startswith(str(WEB.resolve())) or not file_path.is_file():
            self._json(404, {"error": "Not found"})
            return
        data = file_path.read_bytes()
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
        }.get(file_path.suffix, "application/octet-stream")
        self._bytes(200, data, ctype)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            if path == "/api/session/start":
                body = self._read_json()
                mic_id = int(body["mic_id"])
                out_id = int(body["out_id"])
                monitor_id = body.get("monitor_id")
                monitor_id_i = int(monitor_id) if monitor_id is not None and monitor_id != "" else None
                monitor_enabled = bool(body.get("monitor_enabled", True))
                for i, name in input_devices():
                    if i == mic_id and "blackhole" in name.lower():
                        raise RuntimeError(
                            "Microphone cannot be BlackHole. Choose MacBook Mic or your earphones."
                        )
                with _lock:
                    if "mic_gain" in body:
                        mixer.mic_gain = float(body["mic_gain"])
                    if "music_gain" in body:
                        mixer.music_gain = float(body["music_gain"])
                    mixer.start(
                        mic_id,
                        out_id,
                        monitor_id=monitor_id_i,
                        monitor_enabled=monitor_enabled,
                    )
                self._json(200, status_payload())
                return

            if path == "/api/monitor/toggle":
                with _lock:
                    mixer.set_monitor_enabled(not mixer.monitor_enabled)
                self._json(200, status_payload())
                return

            if path == "/api/session/stop":
                with _lock:
                    mixer.stop()
                self._json(200, status_payload())
                return

            if path == "/api/shutdown":
                with _lock:
                    mixer.stop()
                self._json(200, {"ok": True, "status_text": "Shutting down"})

                def _die() -> None:
                    time.sleep(0.15)
                    try:
                        self.server.shutdown()
                    except Exception:
                        pass
                    # Ensure the process exits even if serve_forever hangs
                    os._exit(0)

                threading.Thread(target=_die, daemon=True).start()
                return

            if path == "/api/play/toggle":
                with _lock:
                    if mixer.playing:
                        mixer.pause()
                    else:
                        mixer.play()
                self._json(200, status_payload())
                return

            if path == "/api/play/stop":
                with _lock:
                    mixer.pause()
                    mixer.music_pos = 0
                self._json(200, status_payload())
                return

            if path == "/api/mic/toggle":
                with _lock:
                    mixer.set_mic_muted(not mixer.mic_muted)
                self._json(200, status_payload())
                return

            if path == "/api/test-tone":
                with _lock:
                    mixer.play_test_tone(3.0)
                self._json(
                    200,
                    {
                        **status_payload(),
                        "message": (
                            "Playing 3s beep into BlackHole. Keep the WhatsApp Chrome mic popup open — "
                            "its BlackHole level bar must move. Also watch Mac Sound → Input → BlackHole."
                        ),
                    },
                )
                return

            if path == "/api/verify-blackhole":
                with _lock:
                    result = mixer.verify_blackhole(1.5)
                self._json(200, {**status_payload(), **result})
                return

            if path == "/api/open-sound-settings":
                detail = set_system_default_input_blackhole(open_ui=True)
                self._json(200, {"ok": True, "detail": detail})
                return

            if path == "/api/open-chrome-mic-settings":
                detail = open_chrome_microphone_settings()
                self._json(200, {"ok": True, "detail": detail})
                return

            if path == "/api/music-gain":
                body = self._read_json()
                mixer.music_gain = float(body.get("value", 0.85))
                self._json(200, status_payload())
                return

            if path == "/api/mic-gain":
                body = self._read_json()
                mixer.mic_gain = float(body.get("value", 2.5))
                self._json(200, status_payload())
                return

            if path == "/api/seek":
                body = self._read_json()
                sec = float(body.get("seconds", 0))
                with _lock:
                    if mixer.music is not None:
                        mixer.music_pos = int(max(0, sec) * 48000)
                self._json(200, status_payload())
                return

            if path == "/api/file":
                content_type = self.headers.get("Content-Type", "")
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                if "multipart/form-data" not in content_type:
                    raise RuntimeError("Expected multipart file upload")
                boundary = content_type.split("boundary=")[-1].strip().encode()
                saved: Path | None = None
                for part in raw.split(b"--" + boundary):
                    if b"filename=" not in part:
                        continue
                    if part.startswith(b"\r\n"):
                        part = part[2:]
                    header, sep, data = part.partition(b"\r\n\r\n")
                    if not sep:
                        continue
                    if data.endswith(b"\r\n"):
                        data = data[:-2]
                    if data.endswith(b"--"):
                        data = data[:-2]
                    hdr = header.decode(errors="ignore")
                    name = "upload.bin"
                    for token in hdr.replace(";", "\n").splitlines():
                        token = token.strip()
                        if token.lower().startswith("filename="):
                            name = token.split("=", 1)[1].strip().strip('"') or name
                    dest = _upload_dir / Path(name).name
                    dest.write_bytes(data)
                    saved = dest
                    break
                if saved is None:
                    raise RuntimeError("No file in upload")
                with _lock:
                    mixer.load_music(saved)
                self._json(200, status_payload())
                return

            self._json(404, {"error": "Unknown endpoint"})
        except Exception as e:
            self._json(400, {"error": str(e)})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print(f"CallPatch UI: {url}")
    print("Running in the background. Quit the CallPatch Dock icon to stop.\n")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        mixer.stop()
        shutil.rmtree(_upload_dir, ignore_errors=True)
        server.server_close()


if __name__ == "__main__":
    main()
