@echo off
REM ===== Loop Streamer — Windows launcher =====
REM Dobel-klik file ini ATAU loopstreamer.exe untuk buka GUI.
REM
REM CLI:
REM   run.bat check              -> cek ffmpeg + encoder
REM   run.bat probe C:\video.mp4 -> analisa file video
REM   run.bat run --config channels.json

setlocal
cd /d "%~dp0"

REM kalau loopstreamer.exe ada di folder ini, pakai itu (portable package)
set EXE=%~dp0loopstreamer.exe

REM fallback: python + script sumber
set PY=python
if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
where py >nul 2>nul && if "%PY%"=="python" set "PY=py"

REM --- CLI mode (ada argumen) ---
if not "%~1"=="" (
  if exist "%EXE%" (
    "%EXE%" %*
  ) else (
    "%PY%" loopstreamer_launcher.py %*
  )
  goto :end
)

REM --- GUI mode (dobel-klik, nol argumen) ---
if exist "%EXE%" (
  echo [run] buka GUI...
  "%EXE%"
) else (
  echo [run] buka GUI (mode python)...
  "%PY%" loopstreamer_launcher.py
  if errorlevel 1 (
    echo.
    echo [!] GUI gagal start. Coba CLI: run.bat check
    pause
  )
)

:end
endlocal
