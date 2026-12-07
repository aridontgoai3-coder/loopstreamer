# Loop Streamer (Opsi A) — Desktop 24/7 RTMP Loop Streamer

Basis **FFmpeg**. Ringan, headless, multi-channel. Loop video + audio (crossfade)
lalu push RTMP/RTMPS ke YouTube / Facebook / TikTok / server custom.

Nol butuh Android, nol butuh emulator. Jalan native di Windows.

---

## 1. Isi paket

| File | Fungsi |
|---|---|
| `loopstreamer.py` | Engine (Python, FFmpeg-driven) |
| `run.bat` | Launcher Windows (auto-cari ffmpeg + python) |
| `channels.example.json` | Contoh config multi-channel |
| `ffmpeg/` | (opsional) taruh ffmpeg.exe portable di sini |

## 2. Butuh apa

- **Python 3.10+** (atau pakai python portable)
- **FFmpeg** — salah satu:
  - sudah ada di PATH, atau
  - taruh `ffmpeg.exe` + `ffprobe.exe` di folder ini, atau
  - taruh di `ffmpeg\bin\`

> Windows: download FFmpeg dari https://www.gyan.dev/ffmpeg/builds/ (pilih *release essentials*),
> extract, taruh `ffmpeg.exe` & `ffprobe.exe` ke folder ini.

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
python loopstreamer.py run ^
  --video C:\Videos\loop.mp4 ^
  --audio C:\Music\song.mp3 ^
  --platform youtube ^
  --key xxxx-xxxx-xxxx-xxxx ^
  --resolution 1280x720 --fps 30 --bitrate 4000k
```

## 5. Encoder (ringan)

| `encoder` | Kapan dipakai | Beban CPU |
|---|---|---|
| `auto` | **default** — pilih terbaik otomatis | — |
| `nvenc` | GPU **NVIDIA** | ~5-10% (paling ringan) |
| `qsv` | GPU **Intel** | ~5-10% |
| `vaapi` | Linux Intel/AMD | ~5-10% |
| `x264` | nol ada GPU / mau kualitas terbaik | ~40-70% |

`auto` urutan: **nvenc → qsv → vaapi → x264**.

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

- ✅ Loop video tanpa henti (`-stream_loop -1`)
- ✅ Audio playlist (concat) — crossfade decode
- ✅ Auto-reconnect + exponential backoff (2→4→8→16→30s)
- ✅ Multi-channel (banyak stream paralel, 1 proses FFmpeg per channel)
- ✅ Scale/pad otomatis ke resolusi target (`pad` / `stretch` / `crop`)
- ✅ Pilih encoder hardware otomatis
- ✅ Headless (nol jendela console kalau di-bundle .exe)

## 8. Ringkas arsitektur

```
channels.json ───► [loopstreamer.py] ───► ffmpeg proses ───► RTMP server
                       │                        │
                   baca config            loop + encode + push
                       │                        │
                   supervisor             auto-reconnect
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
