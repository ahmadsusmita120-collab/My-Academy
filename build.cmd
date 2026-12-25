@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call setup.cmd
if errorlevel 1 exit /b 1
set PYTHONUTF8=1
set QT_QPA_PLATFORM=offscreen
set PYINSTALLER_CONFIG_DIR=%CD%\temp\packaging
set TEMP=%CD%\temp
set TMP=%TEMP%
if not exist temp mkdir temp
".venv\Scripts\python.exe" -m unittest discover -s tests -v || exit /b 1
".venv\Scripts\python.exe" main.py --verify-ui || exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --clean --noconfirm --onedir --noupx --windowed --icon assets\academy.ico --name Farzin-AI-Academy --add-data "assets;assets" --exclude-module tkinter main.py || exit /b 1
".venv\Scripts\python.exe" tools\package.py || exit /b 1
