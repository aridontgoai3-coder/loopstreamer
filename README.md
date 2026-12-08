# Loop Streamer — Desktop 24/7 RTMP Loop Streamer

Basis **FFmpeg**. Ringan, multi-channel. Loop video + audio (crossfade)
lalu push RTMP/RTMPS ke YouTube / Facebook / TikTok / server custom.

**GUI dobel-klik** + CLI. Nol butuh Android, nol butuh emulator. Jalan native di Windows.

> Padanan desktop dari **Bang Stream** (Android) — fitur looping editor + stream
> dipindah ke PC. Endpoint platform diambil dari hasil RE APK aslinya.

---

## 0. Cara cepat (GUI)

```
1. Extract zip
2. Dobel-klik loopstreamer.exe  → GUI muncul
3. Pilih video → pilih platform → paste stream key → ▶ START
```

Nol argumen = GUI. Ada argumen = CLI (`loopstreamer.exe check`).

## 1. Isi paket

| File | Fungsi |
|---|---|
| `loopstreamer.exe` | App (GUI + CLI, portable) |
| `ffmpeg.exe` / `ffprobe.exe` | Engine media (sudah terbundel) |
| `run.bat` | Launcher alternatif (GUI/CLI) |
| `channels.example.json` | Contoh config multi-channel |
| `loopstreamer.py` / `_gui.py` / `_launcher.py` | Sumber (kalau mau jalan pakai Python) |

## 2. Butuh apa

**Nol install** kalau pakai paket portable — semua sudah di dalam zip.

Kalau jalan dari sumber:
- **Python 3.10+** (atau pakai python portable)
- **FFmpeg** — salah satu: sudah ada di PATH, `ffmpeg.exe` di folder ini, atau `ffmpeg\bin\`

> Windows: download FFmpeg dari https://www.gyan.dev/ffmpeg/builds/ (pilih *release essentials*).

## 3. Pakai cepat

```bat
:: cek ffmpeg + encoder yang tersedia
run.bat check

:: analisa file video
run.bat probe C:\Videos\loop.mp4

:: copy config contoh, isi stream_key
copy channels.example.json channels.json
notepad channels.json

:: jalan!
run.bat
```

## 4. Mode satu channel (tanpa config)

```bat
loopstreamer.exe run ^
  --video C:\Videos\loop.mp4 ^
  --audio C:\Music\song.mp3 ^
  --platform youtube ^
  --key xxxx-xxxx-xxxx-xxxx ^
  --resolution 1280x720 --fps 30 --bitrate 4000k ^
  --overlay-text "LIVE 24/7" --overlay-pos br --stats 30
```

## 5. Encoder (ringan)

| `encoder` | Kapan dipakai | Beban CPU |
|---|---|---|
| `auto` | **default** — pilih terbaik otomatis | — |
| `nvenc` | GPU **NVIDIA** | ~5-10% (paling ringan) |
| `qsv` | GPU **Intel** | ~5-10% |
| `vaapi` | Linux Intel/AMD | ~5-10% |
| `x264` | nol ada GPU / mau kualitas terbaik | ~40-70% |

`auto` **uji nyata** (encode 1 frame) baru pilih — bukan cuma baca daftar nama.
Jadi nol bakal pilih nvenc di mesin yang nol punya GPU (itu bikin stream crash).

## 6. Endpoint platform (dari hasil RE Bang Stream)

| platform | RTMP |
|---|---|
| `youtube` | `rtmps://a.rtmps.youtube.com/live2` |
| `facebook` | `rtmps://live-api-s.facebook.com:443/rtmp/` |
| `tiktok` | pakai `custom` + URL dari TikTok Live Producer |
| `custom` | isi `rtmp_url` + `stream_key` sendiri |

> **stream_key**: YouTube → Studio > Go Live > Stream key. Facebook → Live Producer.
> Jangan share key ini (siapa pun bisa stream ke channel kamu).

## 7. Fitur

- ✅ **GUI CustomTkinter** — dobel-klik langsung jalan, log live, START/STOP
- ✅ **Overlay** — teks + gambar watermark, 4 posisi (tl/tr/bl/br), opacity diatur
- ✅ **Monitor stats** — uptime + PID + status tiap N detik
- ✅ Loop video tanpa henti (`-stream_loop -1`)
- ✅ Audio playlist (concat) — crossfade antar lagu
- ✅ Auto-reconnect + exponential backoff (2→4→8→16→30s)
- ✅ Multi-channel (banyak stream paralel, 1 proses FFmpeg per channel)
- ✅ Scale/pad otomatis ke resolusi target (`pad` / `stretch` / `crop`)
- ✅ Encoder auto-detect **uji nyata**
- ✅ Headless (nol jendela console hitam)

## 8. Ringkas arsitektur

```
channels.json ───► [loopstreamer.py] ───► ffmpeg proses ───► RTMP server
     atau              │                        │
   GUI form        baca config            loop + overlay +
                   supervisor            encode + push
                   (reconnect loop)
```

## 9. Troubleshooting

| Gejala | Fix |
|---|---|
| `ffmpeg not found` | taruh `ffmpeg.exe` di folder ini |
| `Connection refused` | URL/key salah, atau server RTMP down |
| Video buram / di-pinggir item | `fit` = `crop` atau `stretch` |
| CPU berat | ganti `encoder` ke `nvenc`/`qsv` (kalau ada GPU) |
| Stream putus terus | cek bitrate (YouTube 1080p30 butuh ~4500k) |
| Windows Defender komplain | normal buat PyInstaller unsigned → More info → Run anyway |
| GUI nol muncul (dobel-klik) | cek `ffmpeg.exe` ada di folder yang sama dengan `.exe` |
