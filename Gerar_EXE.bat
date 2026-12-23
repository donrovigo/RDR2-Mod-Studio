@echo off
cd /d "D:\RDR2_ModStudio"
python -m pip install pyinstaller
python -m PyInstaller --noconsole --onefile --name "RDR2_ModStudio" --icon="D:\RDR2_ModStudio\assets\app_icon.ico" --add-data "core;core" --add-data "assets;assets" main.py
echo.
echo [PRONTO] Executavel unico gerado em: D:\RDR2_ModStudio\dist\RDR2_ModStudio.exe
pause
