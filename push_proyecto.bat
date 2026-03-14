@echo off
echo ===============================================
echo     AUTO-PUSH TO GITHUB: MARBYCORE EDITION
echo ===============================================
git init
git add .
git commit -m "Initial commit: Qwen Engine Blackwell Supreme Edition by Marbycore"
git branch -M main
git remote add origin https://github.com/marbycore/z-image-generator-server-blackwell-marbycore.git
echo.
echo [SYSTEM] Intentando subir a GitHub...
git push -u origin main
echo.
echo ===============================================
echo     PUSH FINALIZADO
echo ===============================================
pause
