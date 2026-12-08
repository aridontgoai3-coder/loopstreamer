# -*- mode: python ; coding: utf-8 -*-
# loopstreamer.spec — PyInstaller build config (DUAL BUILD)
# Build: pyinstaller --clean --noconfirm loopstreamer.spec
# Output:
#   dist/loopstreamer.exe     → GUI (windowed, NOL console hitam)  ← dobel-klik ini
#   dist/loopstreamer-cli.exe → CLI (console, buat terminal: check/probe/run)

import sys, os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

hidden = []
hidden += collect_submodules('customtkinter')   # GUI butuh semua submodul
hidden += collect_submodules('darkdetect')

datas = collect_data_files('customtkinter')     # bundle theme JSON milik customtkinter

COMMON = dict(
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # JANGAN exclude tkinter/customtkinter — GUI butuh
    excludes=['unittest', 'pydoc', 'test', 'pytest'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ============================================================
# 1) GUI BUILD — windowed, nol console hitam
# ============================================================
a_gui = Analysis(['loopstreamer_launcher.py'], **COMMON)
pyz_gui = PYZ(a_gui.pure, a_gui.zipped_data, cipher=block_cipher)

exe_gui = EXE(
    pyz_gui,
    a_gui.scripts,
    a_gui.binaries,
    a_gui.zipfiles,
    a_gui.datas,
    [],
    name='loopstreamer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                  # UPX mati: bisa rusak customtkinter theme load
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,              # NOL console hitam → dobel-klik langsung GUI
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# ============================================================
# 2) CLI BUILD — console, buat terminal
# ============================================================
a_cli = Analysis(['loopstreamer.py'], **COMMON)
pyz_cli = PYZ(a_cli.pure, a_cli.zipped_data, cipher=block_cipher)

exe_cli = EXE(
    pyz_cli,
    a_cli.scripts,
    a_cli.binaries,
    a_cli.zipfiles,
    a_cli.datas,
    [],
    name='loopstreamer-cli',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,               # CLI butuh console
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
