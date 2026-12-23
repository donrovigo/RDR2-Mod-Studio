@echo off
cd /d "D:\RDR2_ModStudio"
echo === 1. Conferindo bibliotecas ===
python -m pip install --upgrade pyinstaller customtkinter==5.2.2 pillow pystray

echo.
echo === 2. Compilando RDR2_ModStudio ===
if exist "dist\RDR2_ModStudio" rmdir /s /q "dist\RDR2_ModStudio"
python -m PyInstaller --noconfirm --noconsole --onedir --name "RDR2_ModStudio" --icon="assets\app_icon.ico" --add-data "core;core" --add-data "assets;assets" --add-data "tools;tools" --collect-all customtkinter main.py
if errorlevel 1 (
    echo [ERRO] Falha no PyInstaller!
    pause
    exit /b 1
)

echo.
echo === 3. Procurando Inno Setup 6 (ISCC.exe) ===
set "ISCC="
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if "%ISCC%"=="" (
    echo [INFO] Instalando Inno Setup 6 via winget...
    winget install --id JRSoftware.InnoSetup -e --accept-source-agreements --accept-package-agreements
    if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
    if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)

if not "%ISCC%"=="" (
    "%ISCC%" "installer.iss"
    echo.
    echo =======================================================================
    echo [SUCESSO] INSTALADOR PRONTO EM:
    echo D:\RDR2_ModStudio\dist_installer\RDR2_ModStudio_Setup_v1.4.0.exe
    echo =======================================================================
) else (
    echo [AVISO] Inno Setup 6 nao encontrado. Instale em https://jrsoftware.org/isdl.php e rode novamente.
)
pause