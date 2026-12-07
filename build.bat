@echo off
REM ================================================================
REM  build.bat — bikin loopstreamer.exe self-contained
REM  Syarat: Python 3.10+ terinstall (python.org)
REM  Jalankan: double-click. Hasil: dist\loopstreamer.exe
REM ================================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo [1/5] cek python...
where python >nul 2>nul
if errorlevel 1 (
  echo [!] Python tidak ditemukan. Install dulu dari https://www.python.org/downloads/
  echo     Centang "Add Python to PATH" saat install.
  pause & exit /b 1
)
python --version

echo [2/5] install pyinstaller...
python -m pip install --quiet --upgrade pip pyinstaller
if errorlevel 1 ( echo [!] gagal install pyinstaller & pause & exit /b 1 )

echo [3/5] cari ffmpeg.exe...
if exist "dist\ffmpeg.exe" (
  echo     pakai dist\ffmpeg.exe yang sudah ada
) else if exist "ffmpeg.exe" (
  copy /y ffmpeg.exe dist\ffmpeg.exe >nul 2>nul
) else (
  echo     [!] ffmpeg.exe tidak ada di folder ini.
  echo     Download dari: https://www.gyan.dev/ffmpeg/builds/  ^(release essentials^)
  echo     Extract, taruh ffmpeg.exe + ffprobe.exe di folder ini, lalu ulang.
  pause & exit /b 1
)

echo [4/5] build exe (butuh 1-2 menit)...
python -m PyInstaller --clean --noconfirm loopstreamer.spec
if errorlevel 1 ( echo [!] build gagal & pause & exit /b 1 )

echo [5/5] rakit paket portable...
copy /y ffmpeg.exe  dist\ffmpeg.exe  >nul 2>nul
copy /y ffprobe.exe dist\ffprobe.exe >nul 2>nul
copy /y channels.example.json dist\channels.example.json >nul 2>nul
copy /y README.md dist\README.md >nul 2>nul

echo.
echo ================================================================
echo  SELESAI.  Paket portable ada di:  dist\
echo ----------------------------------------------------------------
echo    dist\loopstreamer.exe     ^<- program utama
echo    dist\ffmpeg.exe/ffprobe.exe ^<- engine (sudah dibundle)
echo    dist\channels.example.json  ^<- copy jadi channels.json
echo    dist\README.md              ^<- panduan
echo ================================================================
echo.
echo  Coba:  dist\loopstreamer.exe check
echo.
pause
