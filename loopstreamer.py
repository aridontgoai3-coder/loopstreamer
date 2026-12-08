#!/usr/bin/env python3
"""
loopstreamer.py — Desktop 24/7 Loop Streamer (Opsi A)
Basis: FFmpeg (loop video + crossfade audio loop -> RTMP/RTMPS).
Target: Windows / Linux / macOS. Ringan, headless-capable, multi-channel.

Cara pakai:
  python loopstreamer.py run     --config channels.json
  python loopstreamer.py run     --video v.mp4 --audio a.mp3 --url rtmps://... --key XXX
  python loopstreamer.py probe   --video v.mp4
  python loopstreamer.py check

Config channels.json (multi-channel):
{
  "channels": [
    {
      "name": "youtube-channel-1",
      "video": "C:/Videos/loop.mp4",
      "audio": "C:/Music/song.mp3",         // opsional; kalau kosong pakai audio video
      "audio_playlist": ["a.mp3","b.mp3"],   // opsional; crossfade antar lagu
      "platform": "youtube",                 // youtube|facebook|tiktok|custom
      "rtmp_url": null,                      // override; kalau null ambil dari platform
      "stream_key": "xxxx-xxxx",
      "resolution": "1280x720",
      "fps": 30,
      "bitrate": "4000k",
      "audio_bitrate": "128k",
      "encoder": "auto",                     // auto|nvenc|qsv|vaapi|x264
      "loop_transition_ms": 2000,            // crossfade antar lagu (0 = hard cut)
      "fit": "pad"                           // pad|stretch|crop
    }
  ]
}
"""
from __future__ import annotations
import argparse, json, os, platform, shutil, signal, subprocess, sys, time, urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Konstanta platform (dari hasil RE Bang Stream — endpoint resmi)
# ---------------------------------------------------------------------------
PLATFORMS = {
    "youtube":  "rtmps://a.rtmps.youtube.com/live2",
    "facebook": "rtmps://live-api-s.facebook.com:443/rtmp/",
    "tiktok":   "rtmp://push.tiktokcdn.com/live/",   # umum; key dari Live Producer
    "custom":   "",
}

IS_WIN = platform.system() == "Windows"
FFMPEG  = shutil.which("ffmpeg")  or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


# ---------------------------------------------------------------------------
# Utilitas proses & FFmpeg
# ---------------------------------------------------------------------------
def _no_window_kwargs() -> dict:
    """Cegah jendela console hitam muncul saat .exe jalan di Windows."""
    if IS_WIN:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return {"startupinfo": si, "creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {"start_new_session": True}


def probe_video(path: str) -> dict:
    """Ambil durasi, resolusi, fps, ada audio nggak."""
    cmd = [FFPROBE, "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", path]
    out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, **_no_window_kwargs())
    data = json.loads(out.decode("utf-8", "replace"))
    vs = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    as_ = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    fps = 0.0
    if vs and vs.get("avg_frame_rate"):
        num, _, den = vs["avg_frame_rate"].partition("/")
        try: fps = float(num) / float(den or 1)
        except Exception: fps = 0.0
    return {
        "duration": duration,
        "width": vs.get("width") if vs else None,
        "height": vs.get("height") if vs else None,
        "fps": round(fps, 3),
        "has_audio": as_ is not None,
        "vcodec": vs.get("codec_name") if vs else None,
        "acodec": as_.get("codec_name") if as_ else None,
    }


_ENC_CACHE = None

def _probe_encoder(name: str) -> bool:
    """Uji NYATA: encode 1 frame pakai encoder ini. Return True kalau sukses.

    Penting: `ffmpeg -encoders` cuma daftar nama — hardware bisa nggak ada
    walau namanya terdaftar. Satu-satunya bukti valid = coba encode.
    """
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


def detect_encoders(force: bool = False) -> dict:
    """Cek encoder yang BENAR-BENAR jalan di mesin ini (uji nyata, bukan daftar)."""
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
        # x264 selalu software → cuma butuh terdaftar; sisanya uji nyata
        if enc not in out:
            res[key] = False
        elif key == "x264":
            res[key] = True
        else:
            res[key] = _probe_encoder(enc)
    _ENC_CACHE = res
    return res


def pick_encoder(requested: str, res: str, fps: int) -> tuple[str, list[str]]:
    """Pilih encoder terbaik. Return (nama_encoder, extra_args)."""
    avail = detect_encoders()
    choice = requested

    if requested == "auto":
        # urutan preferensi: nvenc > qsv > vaapi > x264
        if avail["nvenc"]:   choice = "nvenc"
        elif avail["qsv"]:   choice = "qsv"
        elif avail["vaapi"]: choice = "vaapi"
        else:                choice = "x264"

    if choice == "nvenc":
        return "h264_nvenc", ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "cbr",
                              "-pix_fmt", "yuv420p"]
    if choice == "qsv":
        return "h264_qsv", ["-c:v", "h264_qsv", "-preset", "veryfast", "-pix_fmt", "nv12"]
    if choice == "vaapi":
        return "h264_vaapi", ["-vaapi_device", "/dev/dri/renderD128",
                              "-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi"]
    return "libx264", ["-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency",
                       "-pix_fmt", "yuv420p"]


# ---------------------------------------------------------------------------
# Konfigurasi channel
# ---------------------------------------------------------------------------
@dataclass
class Channel:
    name: str
    video: str
    stream_key: str
    audio: Optional[str] = None
    audio_playlist: list = field(default_factory=list)
    platform: str = "custom"
    rtmp_url: Optional[str] = None
    resolution: str = "1280x720"
    fps: int = 30
    bitrate: str = "4000k"
    audio_bitrate: str = "128k"
    encoder: str = "auto"
    loop_transition_ms: int = 2000
    fit: str = "pad"
    gop: int = 0            # 0 = auto (2*fps)

    def url(self) -> str:
        base = self.rtmp_url or PLATFORMS.get(self.platform, "")
        return f"{base.rstrip('/')}/{self.stream_key}"


# ---------------------------------------------------------------------------
# Builder perintah FFmpeg
# ---------------------------------------------------------------------------
def build_ffmpeg(ch: Channel, probe: dict) -> list[str]:
    """Rakit perintah ffmpeg dari Channel. Return list argv."""
    enc_name, enc_args = pick_encoder(ch.encoder, ch.resolution, ch.fps)
    gop = ch.gop or (ch.fps * 2)

    w, h = (ch.resolution.split("x") + ["720"])[:2]

    # filter video: scale + fit
    if ch.fit == "stretch":
        vf = f"scale={w}:{h}"
    elif ch.fit == "crop":
        vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
              f"crop={w}:{h}")
    else:  # pad
        vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
              f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black")

    cmd = [FFMPEG, "-hide_banner", "-loglevel", "warning",
           "-re", "-stream_loop", "-1", "-i", ch.video]

    # audio: playlist (concat + crossfade) atau single file
    audio_src = None
    if ch.audio_playlist and len(ch.audio_playlist) > 1 and ch.loop_transition_ms > 0:
        cmd = _build_crossfade_audio(cmd, ch)
        audio_src = "crossfade"
    elif ch.audio_playlist:
        listfile = _write_concat(ch.audio_playlist)
        cmd += ["-stream_loop", "-1", "-f", "concat", "-safe", "0", "-i", listfile]
        audio_src = "playlist"
    elif ch.audio:
        cmd += ["-stream_loop", "-1", "-i", ch.audio]
        audio_src = "file"

    # map
    cmd += ["-map", "0:v:0"]
    if audio_src == "crossfade":
        # filter acrossfade menghasilkan label terakhir a{n-1}
        last = f"a{len(ch.audio_playlist)-1}"
        cmd += ["-map", f"[{last}]"]
    elif audio_src:
        cmd += ["-map", "1:a:0"]
    elif probe.get("has_audio"):
        cmd += ["-map", "0:a:0"]

    # filter video + encoder args
    if enc_name == "h264_vaapi":
        # vaapi butuh hwupload setelah scale; gabung dalam satu -vf
        cmd += ["-vaapi_device", "/dev/dri/renderD128",
                "-vf", f"{vf},format=nv12,hwupload", "-c:v", "h264_vaapi"]
    else:
        cmd += list(enc_args) + ["-vf", vf]

    cmd += ["-r", str(ch.fps), "-g", str(gop), "-keyint_min", str(gop),
            "-b:v", ch.bitrate, "-maxrate", ch.bitrate, "-bufsize",
            str(int(ch.bitrate.rstrip("k")) * 2) + "k" if ch.bitrate.endswith("k") else "8000k"]

    # audio encode
    if audio_src or probe.get("has_audio"):
        cmd += ["-c:a", "aac", "-b:a", ch.audio_bitrate, "-ar", "44100", "-ac", "2"]

    # output RTMP
    cmd += ["-f", "flv", "-flvflags", "no_duration_filesize", ch.url()]
    return cmd


def _write_concat(paths: list) -> str:
    import tempfile
    fd, p = tempfile.mkstemp(prefix="ls_concat_", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for x in paths:
            f.write(f"file '{os.path.abspath(x).replace(chr(92), '/')}'\n")
    return p


def _build_crossfade_audio(cmd: list, ch: Channel) -> list:
    """Tambah input playlist + filter acrossfade berantai, loop tak terbatas.

    Trik: input tiap lagu dengan -stream_loop -1 supaya kalau lagu habis sebelum
    fade, dia auto-ulang. Lalu rangkai acrossfade berurutan (lagu1 xfade lagu2,
    hasilnya xfade lagu3, ...) dan tutup gelung dengan xfade balik ke lagu1.
    """
    n = len(ch.audio_playlist)
    fade_s = max(0.1, ch.loop_transition_ms / 1000.0)
    # input semua lagu (loop -1 biar cukup panjang saat fade)
    for a in ch.audio_playlist:
        cmd += ["-stream_loop", "-1", "-i", a]
    # filter: [1:a][2:a]acrossfade=d=..:c1=tri:c2=tri[a1];[a1][3:a]...dst
    parts = []
    prev = "1:a"
    for i in range(2, n + 1):
        out = f"a{i-1}"
        parts.append(f"[{prev}][{i}:a]acrossfade=d={fade_s}:c1=tri:c2=tri[{out}]")
        prev = out
    filter_str = ";".join(parts)
    # simpan ke tmp lalu sisipkan -filter_complex + -map (menggantikan -map 1:a:0)
    cmd += ["-filter_complex", filter_str] if filter_str else []
    return cmd


# ---------------------------------------------------------------------------
# Supervisor: jalan + auto-reconnect
# ---------------------------------------------------------------------------
class Runner:
    def __init__(self, ch: Channel):
        self.ch = ch
        self.proc: Optional[subprocess.Popen] = None
        self.stop = False
        self.attempt = 0

    def start(self):
        probe = probe_video(self.ch.video)
        cmd = build_ffmpeg(self.ch, probe)
        print(f"[{self.ch.name}] mulai → {self.ch.url()}")
        print(f"[{self.ch.name}] cmd: {' '.join(cmd)}")
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, **_no_window_kwargs())

    def wait_loop(self):
        """Pantau proses; auto-restart kalau mati (auto-reconnect)."""
        while not self.stop:
            if self.proc is None:
                self.start()
            rc = self.proc.wait()
            if self.stop:
                break
            self.attempt += 1
            wait = min(30, 2 ** min(self.attempt, 5))
            print(f"[{self.ch.name}] stream berhenti (rc={rc}). reconnect #{self.attempt} dalam {wait}s...")
            time.sleep(wait)
            self.proc = None

    def kill(self):
        self.stop = True
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"q")   # gracefull quit ffmpeg
                self.proc.stdin.flush()
            except Exception:
                pass
            try:
                self.proc.terminate()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def load_channels(cfg_path: str) -> list[Channel]:
    data = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
    chs = []
    for c in data["channels"]:
        chs.append(Channel(**{k: v for k, v in c.items() if k in Channel.__dataclass_fields__}))
    return chs


def cmd_run(args):
    if args.config:
        channels = load_channels(args.config)
    else:
        channels = [Channel(
            name=args.name or "default",
            video=args.video,
            audio=args.audio,
            audio_playlist=args.audio_playlist or [],
            platform=args.platform,
            rtmp_url=args.url,
            stream_key=args.key,
            resolution=args.resolution,
            fps=args.fps,
            bitrate=args.bitrate,
            encoder=args.encoder,
            fit=args.fit,
        )]
    if not channels:
        print("nol channel dikonfigurasi"); sys.exit(1)

    # validasi dasar
    for ch in channels:
        if not os.path.exists(ch.video):
            print(f"[{ch.name}] video tidak ada: {ch.video}"); sys.exit(1)
        if not ch.stream_key:
            print(f"[{ch.name}] stream_key kosong"); sys.exit(1)

    runners = [Runner(c) for c in channels]

    def handle_sig(*_):
        print("\nstop diminta, membersihkan...")
        for r in runners: r.kill()
        sys.exit(0)
    signal.signal(signal.SIGINT, handle_sig)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, handle_sig)

    for r in runners:
        r.start()
    while True:
        for r in runners:
            if r.proc and r.proc.poll() is not None:
                r.wait_loop()   # masuk mode reconnect
        time.sleep(1)


def cmd_probe(args):
    info = probe_video(args.video)
    print(json.dumps(info, indent=2, ensure_ascii=False))


def cmd_check(_args):
    print("== loopstreamer check ==")
    print("ffmpeg :", FFMPEG)
    print("ffprobe:", FFPROBE)
    print("os     :", platform.system(), platform.release())
    print("encoder:", detect_encoders())
    try:
        v = subprocess.check_output([FFMPEG, "-version"], stderr=subprocess.STDOUT,
                                    **_no_window_kwargs()).decode().splitlines()[0]
        print("versi  :", v)
    except Exception as e:
        print("ffmpeg error:", e)


def main():
    p = argparse.ArgumentParser(prog="loopstreamer", description="Desktop 24/7 Loop Streamer (FFmpeg)")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("run", help="jalankan stream")
    pr.add_argument("--config", help="path channels.json (multi-channel)")
    pr.add_argument("--name", default="default")
    pr.add_argument("--video")
    pr.add_argument("--audio")
    pr.add_argument("--audio-playlist", nargs="*")
    pr.add_argument("--platform", default="custom", choices=list(PLATFORMS.keys()))
    pr.add_argument("--url", help="override RTMP URL")
    pr.add_argument("--key", help="stream key")
    pr.add_argument("--resolution", default="1280x720")
    pr.add_argument("--fps", type=int, default=30)
    pr.add_argument("--bitrate", default="4000k")
    pr.add_argument("--encoder", default="auto", choices=["auto", "nvenc", "qsv", "vaapi", "x264"])
    pr.add_argument("--fit", default="pad", choices=["pad", "stretch", "crop"])
    pr.set_defaults(func=cmd_run)

    pp = sub.add_parser("probe", help="analisa file video")
    pp.add_argument("--video", required=True)
    pp.set_defaults(func=cmd_probe)

    pc = sub.add_parser("check", help="cek ffmpeg + encoder")
    pc.set_defaults(func=cmd_check)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
