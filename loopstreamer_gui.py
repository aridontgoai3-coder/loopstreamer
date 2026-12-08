#!/usr/bin/env python3
"""
loopstreamer_gui.py — Loop Streamer GUI (Windows/Linux/macOS)
Dobel-klik .exe → GUI muncul. CLI mode tetap ada via argv.
"""
from __future__ import annotations
import json, os, platform, subprocess, sys, threading, time
from pathlib import Path

try:
    import customtkinter as ctk
    from tkinter import filedialog, messagebox
except Exception:
    # fallback: no GUI available → print + pause biar console nol nutup
    def _fallback():
        print("GUI tidak tersedia (customtkinter belum ter-bundle).")
        print("Pakai CLI: loopstreamer.exe check|probe|run --config channels.json")
        try:
            input("\nTekan Enter untuk keluar...")
        except EOFError:
            pass
    _fallback()
    sys.exit(0)

IS_WIN = platform.system() == "Windows"
# folder tempat exe berada (buat cari ffmpeg/ffprobe + channels.json)
APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
FFMPEG = str(APP_DIR / ("ffmpeg.exe" if IS_WIN else "ffmpeg")) if (APP_DIR / ("ffmpeg.exe" if IS_WIN else "ffmpeg")).exists() else "ffmpeg"
FFPROBE = str(APP_DIR / ("ffprobe.exe" if IS_WIN else "ffprobe")) if (APP_DIR / ("ffprobe.exe" if IS_WIN else "ffprobe")).exists() else "ffprobe"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def _no_window_kwargs():
    """Cegah console hitam muncul saat spawn ffmpeg di Windows."""
    if IS_WIN:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return {"startupinfo": si, "creationflags": 0x08000000}
    return {}


def probe_video(path: str) -> dict:
    cmd = [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path]
    out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, **_no_window_kwargs())
    data = json.loads(out.decode("utf-8", "replace"))
    vs = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    as_ = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    return {
        "duration": float(data.get("format", {}).get("duration", 0) or 0),
        "width": vs.get("width") if vs else None,
        "height": vs.get("height") if vs else None,
        "has_audio": as_ is not None,
        "vcodec": vs.get("codec_name") if vs else None,
    }


def _probe_encoder(name: str) -> bool:
    """Uji NYATA: encode 1 frame pakai encoder ini."""
    extra = []
    if name == "h264_vaapi":
        extra = ["-vaapi_device", "/dev/dri/renderD128", "-vf", "format=nv12,hwupload"]
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-i", "testsrc=duration=0.1:size=256x144:rate=10"]
    cmd += extra + ["-c:v", name, "-frames:v", "1", "-f", "null", "-"]
    try:
        p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=15, **_no_window_kwargs())
        return p.returncode == 0
    except Exception:
        return False


_ENC_CACHE = None

def detect_encoders(force: bool = False) -> dict:
    global _ENC_CACHE
    if _ENC_CACHE is not None and not force:
        return _ENC_CACHE
    try:
        out = subprocess.check_output([FFMPEG, "-hide_banner", "-encoders"],
                                      stderr=subprocess.STDOUT, **_no_window_kwargs()).decode()
    except Exception:
        out = ""
    res = {}
    for key, enc in (("nvenc", "h264_nvenc"), ("qsv", "h264_qsv"),
                     ("vaapi", "h264_vaapi"), ("x264", "libx264")):
        if enc not in out:
            res[key] = False
        elif key == "x264":
            res[key] = True
        else:
            res[key] = _probe_encoder(enc)
    _ENC_CACHE = res
    return res


PLATFORMS = {
    "youtube":  "rtmps://a.rtmps.youtube.com/live2",
    "facebook": "rtmps://live-api-s.facebook.com:443/rtmp/",
    "tiktok":   "rtmp://push.tiktokcdn.com/live/",
    "custom":   "",
}


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Loop Streamer — 24/7 RTMP")
        self.geometry("780x780")
        self.proc = None
        self._build()
        self._refresh_engine()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- layout ----------
    def _build(self):
        pad = {"padx": 12, "pady": 6}

        ctk.CTkLabel(self, text="🎥  Loop Streamer", font=ctk.CTkFont(size=22, weight="bold")).pack(anchor="w", **pad)
        self.lbl_engine = ctk.CTkLabel(self, text="cek engine...", text_color="gray70", anchor="w")
        self.lbl_engine.pack(anchor="w", padx=12)

        frm = ctk.CTkFrame(self)
        frm.pack(fill="x", **pad)

        # video
        ctk.CTkLabel(frm, text="Video (mp4)").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        self.e_video = ctk.CTkEntry(frm, width=430, placeholder_text="C:/Videos/loop.mp4")
        self.e_video.grid(row=0, column=1, padx=4, pady=6)
        ctk.CTkButton(frm, text="Pilih", width=70, command=self._pick_video).grid(row=0, column=2, padx=4)

        # audio (opsional)
        ctk.CTkLabel(frm, text="Audio (opsional)").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        self.e_audio = ctk.CTkEntry(frm, width=430, placeholder_text="C:/Music/song.mp3 (kosong = audio video)")
        self.e_audio.grid(row=1, column=1, padx=4, pady=6)
        ctk.CTkButton(frm, text="Pilih", width=70, command=self._pick_audio).grid(row=1, column=2, padx=4)

        # platform
        ctk.CTkLabel(frm, text="Platform").grid(row=2, column=0, sticky="w", padx=8, pady=6)
        self.opt_platform = ctk.CTkOptionMenu(frm, values=list(PLATFORMS.keys()), width=200,
                                              command=self._on_platform)
        self.opt_platform.grid(row=2, column=1, sticky="w", padx=4, pady=6)

        # rtmp url
        ctk.CTkLabel(frm, text="RTMP URL").grid(row=3, column=0, sticky="w", padx=8, pady=6)
        self.e_url = ctk.CTkEntry(frm, width=430, placeholder_text="rtmps://a.rtmps.youtube.com/live2")
        self.e_url.grid(row=3, column=1, padx=4, pady=6)

        # stream key
        ctk.CTkLabel(frm, text="Stream Key").grid(row=4, column=0, sticky="w", padx=8, pady=6)
        self.e_key = ctk.CTkEntry(frm, width=430, show="*", placeholder_text="xxxx-xxxx-xxxx")
        self.e_key.grid(row=4, column=1, padx=4, pady=6)
        self.sw_key = ctk.CTkSwitch(frm, text="lihat", command=self._toggle_key)
        self.sw_key.grid(row=4, column=2, padx=4)

        # resolusi + fps
        ctk.CTkLabel(frm, text="Resolusi / FPS").grid(row=5, column=0, sticky="w", padx=8, pady=6)
        sub = ctk.CTkFrame(frm, fg_color="transparent")
        sub.grid(row=5, column=1, sticky="w", padx=4)
        self.e_res = ctk.CTkEntry(sub, width=120, placeholder_text="1280x720")
        self.e_res.insert(0, "1280x720")
        self.e_res.pack(side="left")
        self.e_fps = ctk.CTkEntry(sub, width=80, placeholder_text="30")
        self.e_fps.insert(0, "30")
        self.e_fps.pack(side="left", padx=8)

        # bitrate + encoder
        ctk.CTkLabel(frm, text="Bitrate / Encoder").grid(row=6, column=0, sticky="w", padx=8, pady=6)
        sub2 = ctk.CTkFrame(frm, fg_color="transparent")
        sub2.grid(row=6, column=1, sticky="w", padx=4)
        self.e_bitrate = ctk.CTkEntry(sub2, width=120, placeholder_text="4000k")
        self.e_bitrate.insert(0, "4000k")
        self.e_bitrate.pack(side="left")
        self.opt_enc = ctk.CTkOptionMenu(sub2, values=["auto", "nvenc", "qsv", "vaapi", "x264"], width=120)
        self.opt_enc.pack(side="left", padx=8)

        # overlay text (fitur Bang-Stream)
        ctk.CTkLabel(frm, text="Overlay teks").grid(row=7, column=0, sticky="w", padx=8, pady=6)
        subo = ctk.CTkFrame(frm, fg_color="transparent")
        subo.grid(row=7, column=1, sticky="w", padx=4)
        self.e_ovtext = ctk.CTkEntry(subo, width=200, placeholder_text="LIVE NOW (opsional)")
        self.e_ovtext.pack(side="left")
        self.opt_ovpos = ctk.CTkOptionMenu(subo, values=["tl", "tr", "bl", "br"], width=70)
        self.opt_ovpos.set("br")
        self.opt_ovpos.pack(side="left", padx=6)
        self.e_ovsize = ctk.CTkEntry(subo, width=60, placeholder_text="24")
        self.e_ovsize.insert(0, "24")
        self.e_ovsize.pack(side="left")

        # overlay gambar
        ctk.CTkLabel(frm, text="Overlay gambar").grid(row=8, column=0, sticky="w", padx=8, pady=6)
        subi = ctk.CTkFrame(frm, fg_color="transparent")
        subi.grid(row=8, column=1, sticky="w", padx=4)
        self.e_ovimg = ctk.CTkEntry(subi, width=340, placeholder_text="C:/logo.png (opsional)")
        self.e_ovimg.pack(side="left")
        ctk.CTkButton(subi, text="Pilih", width=70, command=self._pick_overlay_img).pack(side="left", padx=4)

        # stats interval
        ctk.CTkLabel(frm, text="Monitor stats (detik)").grid(row=9, column=0, sticky="w", padx=8, pady=6)
        self.e_stats = ctk.CTkEntry(frm, width=80, placeholder_text="0 = off")
        self.e_stats.insert(0, "15")
        self.e_stats.grid(row=9, column=1, sticky="w", padx=4, pady=6)

        # tombol aksi
        act = ctk.CTkFrame(self, fg_color="transparent")
        act.pack(fill="x", **pad)
        self.btn_probe = ctk.CTkButton(act, text="🔍 Cek Video", width=130, command=self._do_probe)
        self.btn_probe.pack(side="left", padx=4)
        self.btn_save = ctk.CTkButton(act, text="💾 Simpan Config", width=140, command=self._save_config)
        self.btn_save.pack(side="left", padx=4)
        self.btn_start = ctk.CTkButton(act, text="▶  START STREAM", width=160,
                                       fg_color="#1f9d55", hover_color="#17804a", command=self._start)
        self.btn_start.pack(side="left", padx=4)
        self.btn_stop = ctk.CTkButton(act, text="■  STOP", width=110, fg_color="#b03030",
                                      hover_color="#8a2424", state="disabled", command=self._stop)
        self.btn_stop.pack(side="left", padx=4)

        # log
        ctk.CTkLabel(self, text="Log", anchor="w").pack(anchor="w", padx=12)
        self.txt = ctk.CTkTextbox(self, height=200, font=ctk.CTkFont(family="Consolas", size=12))
        self.txt.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    # ---------- helpers ----------
    def _log(self, msg: str):
        self.txt.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.txt.see("end")

    def _refresh_engine(self):
        enc = detect_encoders()
        ok = any(enc.values())
        self.lbl_engine.configure(
            text=("✅ engine siap — ffmpeg OK, encoder: " + ", ".join(k for k, v in enc.items() if v))
            if ok else "⚠️ ffmpeg/ffprobe nol ketemu — taruh di folder yang sama dengan .exe",
            text_color="#5ac878" if ok else "#e08040")
        self._log(f"ffmpeg: {FFMPEG}")
        self._log(f"encoder tersedia: {enc}")

    def _toggle_key(self):
        self.e_key.configure(show="" if self.sw_key.get() else "*")

    def _on_platform(self, choice):
        url = PLATFORMS.get(choice, "")
        self.e_url.delete(0, "end")
        self.e_url.insert(0, url)

    def _pick_video(self):
        p = filedialog.askopenfilename(title="Pilih video",
                                       filetypes=[("Video", "*.mp4 *.mkv *.mov *.avi"), ("Semua", "*.*")])
        if p:
            self.e_video.delete(0, "end"); self.e_video.insert(0, p)
            self._do_probe()

    def _pick_audio(self):
        p = filedialog.askopenfilename(title="Pilih audio (opsional)",
                                       filetypes=[("Audio", "*.mp3 *.m4a *.aac *.wav *.opus"), ("Semua", "*.*")])
        if p:
            self.e_audio.delete(0, "end"); self.e_audio.insert(0, p)

    def _pick_overlay_img(self):
        p = filedialog.askopenfilename(title="Pilih gambar overlay",
                                       filetypes=[("Gambar", "*.png *.jpg *.jpeg *.webp"), ("Semua", "*.*")])
        if p:
            self.e_ovimg.delete(0, "end"); self.e_ovimg.insert(0, p)

    def _values(self) -> dict:
        return {
            "video": self.e_video.get().strip(),
            "audio": self.e_audio.get().strip() or None,
            "platform": self.opt_platform.get(),
            "rtmp_url": self.e_url.get().strip() or None,
            "stream_key": self.e_key.get().strip(),
            "resolution": self.e_res.get().strip() or "1280x720",
            "fps": int(self.e_fps.get().strip() or 30),
            "bitrate": self.e_bitrate.get().strip() or "4000k",
            "encoder": self.opt_enc.get(),
            "overlay_text": self.e_ovtext.get().strip() or None,
            "overlay_image": self.e_ovimg.get().strip() or None,
            "overlay_pos": self.opt_ovpos.get(),
            "overlay_fontsize": int(self.e_ovsize.get().strip() or 24),
            "stats_interval": int(self.e_stats.get().strip() or 0),
            "name": "gui-channel",
        }

    def _build_cmd(self, v: dict) -> list:
        """Pakai builder dari core (nol duplikasi) — dukung overlay + crossfade + stats."""
        from loopstreamer import Channel, build_ffmpeg
        ch = Channel(
            name=v["name"], video=v["video"], audio=v["audio"],
            platform=v["platform"], rtmp_url=v["rtmp_url"],
            stream_key=v["stream_key"], resolution=v["resolution"],
            fps=v["fps"], bitrate=v["bitrate"], encoder=v["encoder"],
            overlay_text=v.get("overlay_text"), overlay_image=v.get("overlay_image"),
            overlay_pos=v.get("overlay_pos", "br"),
            overlay_fontsize=v.get("overlay_fontsize", 24),
            stats_interval=v.get("stats_interval", 0),
        )
        try:
            probe = probe_video(v["video"])
        except Exception:
            probe = {"has_audio": True}
        return build_ffmpeg(ch, probe)

    def _do_probe(self):
        v = self.e_video.get().strip()
        if not v or not os.path.exists(v):
            self._log("⚠️ video belum dipilih / nol ada"); return
        try:
            info = probe_video(v)
            self._log(f"probe: {info}")
        except Exception as e:
            self._log(f"probe error: {e}")

    def _save_config(self):
        v = self._values()
        cfg = {"channels": [v]}
        p = filedialog.asksaveasfilename(title="Simpan channels.json", defaultextension=".json",
                                         initialfile="channels.json")
        if p:
            Path(p).write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            self._log(f"config disimpan: {p}")

    def _start(self):
        if self.proc and self.proc.poll() is None:
            self._log("stream sudah jalan"); return
        v = self._values()
        if not v["video"] or not os.path.exists(v["video"]):
            messagebox.showerror("Error", "Video belum dipilih / file nol ada."); return
        if not v["stream_key"]:
            messagebox.showerror("Error", "Stream key kosong."); return
        cmd = self._build_cmd(v)
        self._log("CMD: " + " ".join(cmd))
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, **_no_window_kwargs())
        except Exception as e:
            self._log(f"gagal start: {e}"); return
        self._log(f"stream mulai (pid {self.proc.pid}) → {self.opt_platform.get()}")
        self.btn_start.configure(state="disabled"); self.btn_stop.configure(state="normal")
        threading.Thread(target=self._tail, daemon=True).start()

    def _tail(self):
        p = self.proc
        if not p: return
        try:
            for line in iter(p.stdout.readline, b""):
                if not line: break
                self.txt.insert("end", line.decode("utf-8", "replace"))
                self.txt.see("end")
        except Exception:
            pass
        rc = p.wait()
        self._log(f"stream berhenti (rc={rc})")
        self.btn_start.configure(state="normal"); self.btn_stop.configure(state="disabled")

    def _stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"q"); self.proc.stdin.flush()
            except Exception:
                pass
            try:
                self.proc.terminate()
            except Exception:
                pass
            self._log("stop dikirim...")
        self.btn_start.configure(state="normal"); self.btn_stop.configure(state="disabled")

    def _on_close(self):
        self._stop()
        self.destroy()


def main():
    # Kalau ada argumen CLI → teruskan ke CLI mode
    if len(sys.argv) > 1:
        from loopstreamer import main as cli_main
        cli_main()
        return
    # Kalau nol argumen → GUI
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
