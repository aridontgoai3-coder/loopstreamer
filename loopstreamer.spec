# -*- mode: python ; coding: utf-8 -*-
# loopstreamer.spec — PyInstaller build config
# Build: pyinstaller --clean --noconfirm loopstreamer.spec
# Output: dist/loopstreamer.exe (Windows) / dist/loopstreamer (Linux)

import sys, os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

hidden = []
hidden += collect_submodules('customtkinter')   # GUI butuh semua submodul
hidden += collect_submodules('darkdetect')

a = Analysis(
    ['loopstreamer_launcher.py'],     # entry: GUI kalau dobel-klik, CLI kalau ada argumen
    pathex=['.'],
    binaries=[],
    datas=collect_data_files('customtkinter'),   # bundle theme JSON milik customtkinter
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['unittest', 'pydoc', 'test', 'pytest'],   # JANGAN exclude tkinter/customtkinter
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='loopstreamer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,               # tetap True: dipakai CLI; GUI tetap keluar normal
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
