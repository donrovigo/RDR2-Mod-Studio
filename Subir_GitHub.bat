@echo off
cd /d "D:\RDR2_ModStudio"
where git >nul 2>&1 || (
    echo [ERRO] Git nao encontrado! Instale com: winget install Git.Git
    pause
    exit /b 1
)

echo === Verificacao de privacidade antes do push ===
findstr /s /i /m "985168863" *.py *.md *.iss *.json >nul 2>&1
if not errorlevel 1 (
    echo [BLOQUEADO] Encontrado numero de telefone pessoal em algum arquivo! Remova antes de subir.
    findstr /s /i /n "985168863" *.py *.md *.iss *.json
    pause
    exit /b 1
)

if not exist ".git" (
    git init -b main
    git remote add origin https://github.com/donrovigo/RDR2-Mod-Studio.git
)
git add .
git status
echo.
set /p MSG=Digite a mensagem do commit (ex: Release v1.4.0): 
if "%MSG%"=="" set "MSG=Release v1.4.0"
git commit -m "%MSG%"
git pull --rebase origin main --allow-unrelated-histories
git push -u origin main
echo.
echo [OK] Codigo enviado para https://github.com/donrovigo/RDR2-Mod-Studio
pause