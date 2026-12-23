@echo off
chcp 65001 >nul
cls
echo === Verificacao de privacidade antes do push ===
python -c "import pathlib, sys; p=pathlib.Path('.'); found=[f for f in p.rglob('*.py') if '985168863' in f.read_text(errors='ignore')]; sys.exit(1 if found else 0)"
if errorlevel 1 (
    echo [ERRO DE PRIVACIDADE] Telefone detectado no codigo! Push cancelado.
    pause
    exit /b 1
)

git status
set /p msg="Digite a mensagem do commit (ex: Ajuste v1.4.0): "
git add .
git commit -m "%msg%"
git push origin main
if errorlevel 1 (
    echo [ERRO] Falha ao enviar para o GitHub. Verifique sua conexao ou login.
) else (
    echo.
    echo [OK] Codigo enviado com sucesso para https://github.com/donrovigo/RDR2-Mod-Studio
)
pause
