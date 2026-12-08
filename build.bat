@echo off
REM Builds dist\BSSStickerTracker.exe (single file, no console window).
REM First time: pip install -r requirements.txt -r requirements-dev.txt
cd /d "%~dp0"

python -m PyInstaller --noconfirm BSSStickerTracker.spec
if errorlevel 1 (
  echo.
  echo BUILD FAILED - see the messages above.
  pause
  exit /b 1
)

echo.
echo Done: %~dp0dist\BSSStickerTracker.exe
pause
