#!/usr/bin/env python3
"""CallPatch desktop UI for Mac — load files, play into BlackHole, mute mic."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from mac_mixer import Mixer, input_devices, output_devices, prefer_index


class CallPatchApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("CallPatch")
        self.geometry("560x640")
        self.minsize(520, 600)

        # Force a light, readable panel on macOS (dark mode often washes custom colors).
        self.configure(bg="#f4f1ea")
        try:
            self.tk.call("tk", "scaling", 1.25)
        except tk.TclError:
            pass

        self.mixer = Mixer()
        self.mixer.on_music_ended = self._on_music_ended
        self.inputs = input_devices()
        self.outputs = output_devices()
        self._seeking = False

        self._build()
        self._select_defaults()
        self.after(200, self._tick)
        self.protocol("WM_DELETE_WINDOW", self._quit)

    def _build(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)

        ttk.Label(root, text="CallPatch", font=("Helvetica", 26, "bold")).pack(anchor="w")
        ttk.Label(
            root,
            text="Play audio into WhatsApp. Mute your mic here — music still goes through.",
            wraplength=500,
        ).pack(anchor="w", pady=(4, 12))

        box = ttk.LabelFrame(root, text="1. Route audio", padding=12)
        box.pack(fill="x", pady=(0, 12))

        ttk.Label(box, text="Your microphone (not BlackHole)").pack(anchor="w")
        self.mic_var = tk.StringVar()
        self.mic_menu = ttk.Combobox(box, textvariable=self.mic_var, state="readonly")
        self.mic_menu["values"] = [f"{i}: {n}" for i, n in self.inputs]
        self.mic_menu.pack(fill="x", pady=(2, 8))

        ttk.Label(box, text="Call output (BlackHole or Multi-Output)").pack(anchor="w")
        self.out_var = tk.StringVar()
        self.out_menu = ttk.Combobox(box, textvariable=self.out_var, state="readonly")
        self.out_menu["values"] = [f"{i}: {n}" for i, n in self.outputs]
        self.out_menu.pack(fill="x", pady=(2, 8))

        ttk.Label(
            box,
            text="Also set: System Settings → Sound → Input → BlackHole 2ch, then quit/reopen WhatsApp.",
            wraplength=480,
        ).pack(anchor="w", pady=(0, 8))

        self.session_btn = ttk.Button(box, text="Start session", command=self._toggle_session)
        self.session_btn.pack(anchor="w")

        meet = ttk.LabelFrame(root, text="2. Meeting audio", padding=12)
        meet.pack(fill="both", expand=True)

        file_row = ttk.Frame(meet)
        file_row.pack(fill="x", pady=(0, 8))
        ttk.Button(file_row, text="Choose file…", command=self._choose_file).pack(side="left")
        self.file_label = ttk.Label(file_row, text="No file loaded", wraplength=360)
        self.file_label.pack(side="left", padx=10)

        # Big, obvious playback clock
        self.time_label = ttk.Label(meet, text="0:00 / 0:00", font=("Helvetica", 28, "bold"))
        self.time_label.pack(anchor="w", pady=(4, 2))

        self.seek = ttk.Scale(meet, from_=0, to=1, orient="horizontal")
        self.seek.pack(fill="x", pady=(0, 10))
        self.seek.bind("<ButtonPress-1>", lambda _e: setattr(self, "_seeking", True))
        self.seek.bind("<ButtonRelease-1>", self._seek_release)

        btn_row = ttk.Frame(meet)
        btn_row.pack(fill="x", pady=(0, 8))
        self.play_btn = ttk.Button(btn_row, text="Play into call", command=self._toggle_play, state="disabled")
        self.play_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ttk.Button(btn_row, text="Stop", command=self._stop_music, state="disabled")
        self.stop_btn.pack(side="left", padx=(0, 8))
        self.mute_btn = ttk.Button(btn_row, text="Mute my mic", command=self._toggle_mute, state="disabled")
        self.mute_btn.pack(side="left")

        ttk.Label(meet, text="Music level").pack(anchor="w")
        self.music_vol = ttk.Scale(meet, from_=0, to=2, orient="horizontal", command=self._music_vol)
        self.music_vol.set(0.85)
        self.music_vol.pack(fill="x", pady=(0, 10))

        self.status = ttk.Label(meet, text="Session off", font=("Helvetica", 12, "bold"))
        self.status.pack(anchor="w", pady=(4, 0))

        self.hint = ttk.Label(
            meet,
            text="While playing: open Sound → Input. BlackHole’s meter must move. If it moves but WhatsApp is silent, quit/reopen WhatsApp.",
            wraplength=480,
        )
        self.hint.pack(anchor="w", pady=(8, 0))

    def _select_defaults(self) -> None:
        if self.inputs:
            idx = prefer_index(
                self.inputs,
                prefer=["macbook", "built-in", "microphone", "usb", "headset", "airpods"],
                exclude=["blackhole"],
            )
            for i, (dev_i, _name) in enumerate(self.inputs):
                if dev_i == idx:
                    self.mic_menu.current(i)
                    break
        if self.outputs:
            idx = prefer_index(self.outputs, prefer=["multi-output", "multi output", "blackhole"])
            for i, (dev_i, _name) in enumerate(self.outputs):
                if dev_i == idx:
                    self.out_menu.current(i)
                    break

    def _parse_device(self, value: str) -> int:
        return int(value.split(":", 1)[0].strip())

    def _toggle_session(self) -> None:
        if self.mixer.running:
            self.mixer.stop()
            self.session_btn.configure(text="Start session")
            self.play_btn.configure(state="disabled")
            self.stop_btn.configure(state="disabled")
            self.mute_btn.configure(state="disabled")
            self.mic_menu.configure(state="readonly")
            self.out_menu.configure(state="readonly")
            self.status.configure(text="Session off")
            return

        try:
            mic = self._parse_device(self.mic_var.get())
            out = self._parse_device(self.out_var.get())
            if "blackhole" in self.mic_var.get().lower():
                messagebox.showerror(
                    "Wrong microphone",
                    "Microphone must be MacBook Pro Microphone (or a headset), not BlackHole.",
                )
                return
            self.mixer.start(mic, out)
        except Exception as e:
            messagebox.showerror("Could not start session", str(e))
            return

        self.session_btn.configure(text="End session")
        self.play_btn.configure(state="normal")
        self.stop_btn.configure(state="normal")
        self.mute_btn.configure(state="normal")
        self.mic_menu.configure(state="disabled")
        self.out_menu.configure(state="disabled")
        self.status.configure(text="Session live · mic open")

    def _choose_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose meeting audio",
            filetypes=[
                ("Audio / video", "*.mp3 *.wav *.m4a *.aac *.mp4 *.mov *.mkv *.flac *.ogg"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        try:
            self.mixer.load_music(Path(path))
        except Exception as e:
            messagebox.showerror("Could not load file", str(e))
            return
        self.file_label.configure(text=self.mixer.music_name)
        dur = max(self.mixer.duration_sec, 0.1)
        self.seek.configure(to=dur)
        self.seek.set(0)
        self._update_time()
        messagebox.showinfo(
            "File loaded",
            f"Loaded {self.mixer.music_name}\nDuration {self._fmt(self.mixer.duration_sec)}\n\n"
            "Click Start session (if needed), then Play into call.\n"
            "Watch the big timer under the file name.",
        )

    def _toggle_play(self) -> None:
        if not self.mixer.running:
            messagebox.showinfo("Start session first", "Click Start session before playing.")
            return
        try:
            if self.mixer.playing:
                self.mixer.pause()
                self.play_btn.configure(text="Play into call")
                self.status.configure(
                    text="Session live · paused"
                    + (" · mic muted" if self.mixer.mic_muted else " · mic open")
                )
            else:
                self.mixer.play()
                self.play_btn.configure(text="Pause")
        except Exception as e:
            messagebox.showerror("Playback", str(e))

    def _stop_music(self) -> None:
        self.mixer.pause()
        self.mixer.music_pos = 0
        self.seek.set(0)
        self.play_btn.configure(text="Play into call")
        self._update_time()

    def _toggle_mute(self) -> None:
        self.mixer.set_mic_muted(not self.mixer.mic_muted)
        if self.mixer.mic_muted:
            self.mute_btn.configure(text="Mic muted — music still on")
        else:
            self.mute_btn.configure(text="Mute my mic")

    def _music_vol(self, value: str) -> None:
        self.mixer.music_gain = float(value)

    def _seek_release(self, _event=None) -> None:
        self._seeking = False
        if self.mixer.music is None:
            return
        self.mixer.music_pos = int(float(self.seek.get()) * 48000)
        self._update_time()

    def _on_music_ended(self) -> None:
        self.after(
            0,
            lambda: (
                self.play_btn.configure(text="Play into call"),
                self.status.configure(text="Session live · music ended"),
            ),
        )

    def _fmt(self, sec: float) -> str:
        s = max(0, int(sec))
        return f"{s // 60}:{s % 60:02d}"

    def _update_time(self) -> None:
        self.time_label.configure(
            text=f"{self._fmt(self.mixer.position_sec)} / {self._fmt(self.mixer.duration_sec)}"
        )

    def _tick(self) -> None:
        if self.mixer.music is not None and not self._seeking:
            if self.mixer.playing:
                self.seek.set(self.mixer.position_sec)
            self._update_time()
            if self.mixer.running and self.mixer.playing:
                muted = "mic muted" if self.mixer.mic_muted else "mic open"
                self.status.configure(
                    text=f"Playing into call · {muted} · {self._fmt(self.mixer.position_sec)}"
                )
        self.after(200, self._tick)

    def _quit(self) -> None:
        self.mixer.stop()
        self.destroy()


def main() -> None:
    app = CallPatchApp()
    app.mainloop()


if __name__ == "__main__":
    main()
