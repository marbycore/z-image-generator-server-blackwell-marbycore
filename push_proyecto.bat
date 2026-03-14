@echo off
echo ===============================================
echo     AUTO-PUSH TO GITHUB: MARBYCORE EDITION
echo ===============================================
git init
git add .
git commit -m "Initial commit: Qwen Engine Blackwell Supreme Edition by Marbycore"
git branch -M main
:: Intentamos añadir el remoto, ignoramos el error si ya existe
git remote add origin https://github.com/marbycore/z-image-generator-server-blackwell-marbycore.git 2>nul
echo.
echo [SYSTEM] Forzando sincronizacion con el repositorio...
:: Usamos -f para sobreescribir el README/LICENSE generado por GitHub
git push -f origin main
echo.
echo ===============================================
echo     PUSH FINALIZADO CON EXITO
echo ===============================================
pause
