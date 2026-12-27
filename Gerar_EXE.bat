@echo off
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller customtkinter==5.2.2 pillow pystray
python -m PyInstaller --noconfirm --noconsole --onefile --name "RDR2_ModStudio" --icon="assets\app_icon.ico" --add-data "core;core" --add-data "assets;assets" --add-data "tools;tools" --collect-all customtkinter main.py
echo.
echo [PRONTO] Executavel unico gerado em: %~dp0dist\RDR2_ModStudio.exe
pause