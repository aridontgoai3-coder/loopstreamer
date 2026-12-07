#!/usr/bin/env bash
# build-linux.sh — build binary Linux (ELF) buat uji spec lokal
set -e
cd "$(dirname "$0")"
PY=~/.hermes/hermes-agent/venv/bin/python
echo "[1/3] pyinstaller..."
$PY -m pip install --quiet pyinstaller
echo "[2/3] build..."
$PY -m PyInstaller --clean --noconfirm loopstreamer.spec
echo "[3/3] hasil:"
ls -la dist/
echo "coba: ./dist/loopstreamer check"
