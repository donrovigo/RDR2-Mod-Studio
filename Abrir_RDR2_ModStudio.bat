@echo off
cd /d "D:\RDR2_ModStudio"
net session >nul 2>&1 || (powershell -NoProfile -Command "Start-Process pythonw.exe -ArgumentList '\"D:\RDR2_ModStudio\main.py\"' -WorkingDirectory 'D:\RDR2_ModStudio' -Verb RunAs" && exit /b)
start "" pythonw.exe "D:\RDR2_ModStudio\main.py"
