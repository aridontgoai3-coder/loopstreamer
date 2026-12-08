#!/usr/bin/env bash
# test/verify_e2e.sh — verifikasi end-to-end: streamer → RTMP server → capture
# Jalankan: bash test/verify_e2e.sh
set -u
cd "$(dirname "$0")/.."
VPY="${VPY:-$HOME/.hermes/hermes-agent/venv/bin/python}"
PORT=1937
CAP=/tmp/loopstream_e2e_$$.flv

cleanup() {
  [ -n "${SRV:-}" ] && kill "$SRV" 2>/dev/null
  pkill -f "listen 1.*$PORT" 2>/dev/null
}
trap cleanup EXIT

echo "=== 1. start RTMP server persisten di :$PORT ==="
ffmpeg -hide_banner -loglevel error -listen 1 -f flv \
  -i "rtmp://127.0.0.1:$PORT/live/test" -c copy -f flv "$CAP" >/tmp/loopstream_srv.log 2>&1 &
SRV=$!
sleep 2
ss -tlnp 2>/dev/null | grep -q ":$PORT" && echo "  server LISTEN OK (pid $SRV)" || { echo "  server gagal listen"; exit 1; }

echo ""
echo "=== 2. stream 12 detik ==="
timeout 12 "$VPY" loopstreamer.py run \
  --video test/video.mp4 --audio test/song1.mp3 \
  --url "rtmp://127.0.0.1:$PORT/live" --key test \
  --encoder auto --resolution 320x240 --fps 15 --bitrate 500k 2>&1 | grep -vE "cmd:" | head -10

echo ""
echo "=== 3. tunggu server flush ==="
sleep 3
kill "$SRV" 2>/dev/null; sleep 1

echo ""
echo "=== 4. HASIL: capture file ==="
if [ -f "$CAP" ]; then
  SZ=$(stat -c%s "$CAP" 2>/dev/null || stat -f%z "$CAP")
  echo "  capture: $CAP ($SZ byte)"
  if [ "$SZ" -gt 10000 ]; then
    echo "  ✅ ffmpeg BERHASIL push stream (file > 10KB = ada data media)"
    ffprobe -v error -show_format -show_streams "$CAP" 2>&1 | grep -E "^codec_name|^width|^height|^duration|^bit_rate|^nb_streams" | head -8
  else
    echo "  ⚠️ file terlalu kecil — stream gagal"
  fi
else
  echo "  ❌ nol file capture — stream gagal"
fi
rm -f "$CAP"
