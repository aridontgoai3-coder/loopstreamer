@echo off
REM ===== Loop Streamer — Windows launcher =====
REM Jalankan: run.bat            (pakai channels.json)
REM           run.bat check      (cek ffmpeg + encoder)
REM           run.bat probe C:\video.mp4

setlocal
cd /d "%~dp0"

REM cari ffmpeg portable di folder ini dulu, kalau nggak ada pakai yg di PATH
set FFMPEG_BIN=ffmpeg
if exist "%~dp0ffmpeg\bin\ffmpeg.exe" set "FFMPEG_BIN=%~dp0ffmpeg\bin\ffmpeg.exe"
if exist "%~dp0ffmpeg.exe" set "FFMPEG_BIN=%~dp0ffmpeg.exe"

REM cari python: python.exe portable -> py -> python
set PY=python
if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
where py >nul 2>nul && if "%PY%"=="python" set "PY=py"

if "%~1"=="check" ( "%PY%" loopstreamer.py check & goto :end )
if "%~1"=="probe" ( "%PY%" loopstreamer.py probe --video "%~2" & goto :end )

if exist "channels.json" (
  echo [run] pakai channels.json ...
  "%PY%" loopstreamer.py run --config channels.json
) else (
  echo [!] channels.json nggak ada. Copy channels.example.json jadi channels.json dulu.
  pause
)

:end
endlocal
