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
        self.geometry("520x560")
        self.minsize(480, 520)
        self.configure(bg="#16352d")

        self.mixer = Mixer()
        self.mixer.on_music_ended = self._on_music_ended
        self.inputs = input_devices()
        self.outputs = output_devices()

        self._build()
        self._select_defaults()
        self.after(200, self._tick)

        self.protocol("WM_DELETE_WINDOW", self._quit)

    def _build(self) -> None:
        pad = {"padx": 16, "pady": 6}
        title = tk.Label(
            self,
            text="CallPatch",
            font=("Helvetica", 28, "bold"),
            fg="#f5efe4",
            bg="#16352d",
        )
        title.pack(anchor="w", padx=16, pady=(18, 2))

        sub = tk.Label(
            self,
            text="Play audio into WhatsApp. Mute your mic here — music still goes through.",
            font=("Helvetica", 12),
            fg="#d7cfc2",
            bg="#16352d",
            wraplength=470,
            justify="left",
        )
        sub.pack(anchor="w", padx=16, pady=(0, 10))

        panel = tk.Frame(self, bg="#f5efe4", highlightthickness=0)
        panel.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        tk.Label(panel, text="Route", font=("Helvetica", 14, "bold"), bg="#f5efe4", fg="#14221e").pack(
            anchor="w", **pad
        )

        tk.Label(panel, text="Your microphone", bg="#f5efe4", fg="#3d524b").pack(anchor="w", padx=16)
        self.mic_var = tk.StringVar()
        self.mic_menu = ttk.Combobox(panel, textvariable=self.mic_var, state="readonly", width=48)
        self.mic_menu["values"] = [f"{i}: {n}" for i, n in self.inputs]
        self.mic_menu.pack(anchor="w", padx=16, pady=(2, 8))

        tk.Label(panel, text="Call output (BlackHole / Multi-Output)", bg="#f5efe4", fg="#3d524b").pack(
            anchor="w", padx=16
        )
        self.out_var = tk.StringVar()
        self.out_menu = ttk.Combobox(panel, textvariable=self.out_var, state="readonly", width=48)
        self.out_menu["values"] = [f"{i}: {n}" for i, n in self.outputs]
        self.out_menu.pack(anchor="w", padx=16, pady=(2, 8))

        tip = tk.Label(
            panel,
            text="Mac Sound → Input must be BlackHole. Prefer Multi-Output (Headphones + BlackHole) as output.",
            bg="#f5efe4",
            fg="#6a4a1d",
            wraplength=450,
            justify="left",
        )
        tip.pack(anchor="w", padx=16, pady=(0, 8))

        self.session_btn = tk.Button(
            panel,
            text="Start session",
            command=self._toggle_session,
            bg="#c45c26",
            fg="white",
            activebackground="#9a4014",
            activeforeground="white",
            relief="flat",
            padx=14,
            pady=8,
            font=("Helvetica", 12, "bold"),
        )
        self.session_btn.pack(anchor="w", padx=16, pady=(4, 12))

        ttk.Separator(panel).pack(fill="x", padx=16, pady=4)

        tk.Label(panel, text="Meeting audio", font=("Helvetica", 14, "bold"), bg="#f5efe4", fg="#14221e").pack(
            anchor="w", **pad
        )

        file_row = tk.Frame(panel, bg="#f5efe4")
        file_row.pack(fill="x", padx=16, pady=4)
        tk.Button(file_row, text="Choose file…", command=self._choose_file, relief="flat", bg="#16352d", fg="#f5efe4", padx=10, pady=6).pack(
            side="left"
        )
        self.file_label = tk.Label(file_row, text="No file loaded", bg="#f5efe4", fg="#3d524b", anchor="w")
        self.file_label.pack(side="left", padx=10)

        btn_row = tk.Frame(panel, bg="#f5efe4")
        btn_row.pack(fill="x", padx=16, pady=8)
        self.play_btn = tk.Button(
            btn_row,
            text="Play into call",
            command=self._toggle_play,
            bg="#c45c26",
            fg="white",
            relief="flat",
            padx=12,
            pady=8,
            font=("Helvetica", 12, "bold"),
            state="disabled",
        )
        self.play_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = tk.Button(btn_row, text="Stop", command=self._stop_music, relief="flat", padx=12, pady=8, state="disabled")
        self.stop_btn.pack(side="left", padx=(0, 8))
        self.mute_btn = tk.Button(
            btn_row,
            text="Mute my mic",
            command=self._toggle_mute,
            bg="#1f7a4c",
            fg="white",
            relief="flat",
            padx=12,
            pady=8,
            state="disabled",
        )
        self.mute_btn.pack(side="left")

        self.time_label = tk.Label(panel, text="0:00 / 0:00", bg="#f5efe4", fg="#3d524b")
        self.time_label.pack(anchor="w", padx=16)
        self._seeking = False
        self.seek = ttk.Scale(panel, from_=0, to=0, orient="horizontal")
        self.seek.pack(fill="x", padx=16, pady=(2, 8))
        self.seek.bind("<ButtonPress-1>", lambda _e: setattr(self, "_seeking", True))
        self.seek.bind("<ButtonRelease-1>", self._seek_release)

        tk.Label(panel, text="Music level", bg="#f5efe4", fg="#3d524b").pack(anchor="w", padx=16)
        self.music_vol = ttk.Scale(panel, from_=0, to=2, orient="horizontal", command=self._music_vol)
        self.music_vol.set(0.85)
        self.music_vol.pack(fill="x", padx=16, pady=(0, 8))

        self.status = tk.Label(panel, text="Session off", bg="#f5efe4", fg="#1f7a4c", font=("Helvetica", 11, "bold"))
        self.status.pack(anchor="w", padx=16, pady=(8, 12))

    def _select_defaults(self) -> None:
        if self.inputs:
            idx = prefer_index(
                self.inputs,
                prefer=["macbook", "built-in", "microphone", "usb", "headset", "airpods"],
                exclude=["blackhole"],
            )
            for i, (dev_i, name) in enumerate(self.inputs):
                if dev_i == idx:
                    self.mic_menu.current(i)
                    break
        if self.outputs:
            idx = prefer_index(
                self.outputs,
                prefer=["multi-output", "multi output", "blackhole"],
            )
            for i, (dev_i, name) in enumerate(self.outputs):
                if dev_i == idx:
                    self.out_menu.current(i)
                    break

    def _parse_device(self, value: str) -> int:
        return int(value.split(":", 1)[0].strip())

    def _toggle_session(self) -> None:
        if self.mixer.running:
            self.mixer.stop()
            self.session_btn.configure(text="Start session", bg="#c45c26")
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

        self.session_btn.configure(text="End session", bg="#a33b2d")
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
        self.seek.configure(to=max(self.mixer.duration_sec, 0.1))
        self.seek.set(0)
        self._update_time()

    def _toggle_play(self) -> None:
        if not self.mixer.running:
            messagebox.showinfo("Start session first", "Click Start session before playing.")
            return
        try:
            if self.mixer.playing:
                self.mixer.pause()
                self.play_btn.configure(text="Play into call")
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
            self.mute_btn.configure(text="Mic muted — music still on", bg="#5c6b66")
            self.status.configure(text="Session live · mic muted · music still on")
        else:
            self.mute_btn.configure(text="Mute my mic", bg="#1f7a4c")
            self.status.configure(text="Session live · mic open")

    def _music_vol(self, value: str) -> None:
        self.mixer.music_gain = float(value)

    def _seek_release(self, _event=None) -> None:
        self._seeking = False
        if self.mixer.music is None:
            return
        sec = float(self.seek.get())
        self.mixer.music_pos = int(sec * 48000)
        self._update_time()

    def _on_music_ended(self) -> None:
        self.after(0, lambda: self.play_btn.configure(text="Play into call"))

    def _fmt(self, sec: float) -> str:
        s = max(0, int(sec))
        return f"{s // 60}:{s % 60:02d}"

    def _update_time(self) -> None:
        self.time_label.configure(
            text=f"{self._fmt(self.mixer.position_sec)} / {self._fmt(self.mixer.duration_sec)}"
        )

    def _tick(self) -> None:
        if self.mixer.music is not None and self.mixer.playing and not self._seeking:
            self.seek.set(self.mixer.position_sec)
            self._update_time()
            if self.mixer.mic_muted:
                self.status.configure(text="Session live · mic muted · music playing")
            elif self.mixer.running:
                self.status.configure(text="Session live · mic open · music playing")
        self.after(250, self._tick)

    def _quit(self) -> None:
        self.mixer.stop()
        self.destroy()


def main() -> None:
    app = CallPatchApp()
    app.mainloop()


if __name__ == "__main__":
    main()
