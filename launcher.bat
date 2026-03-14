@echo off
setlocal enabledelayedexpansion
title Qwen Engine Blackwell - Supreme Launcher

:: --- RUTAS FIJAS ---
set COMFY_PATH=%USERPROFILE%\Documents\ComfyUI_Dev
set ENGINE_PATH=%USERPROFILE%\Documents\QwenEngine-Blackwell

echo ===============================================
echo     QWEN ENGINE BLACKWELL - SUPREME LAUNCH
echo ===============================================

:: 1. Limpieza de procesos previos
echo [SYSTEM] Limpiando procesos...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :5050') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8188') do taskkill /F /PID %%a >nul 2>&1

:: 2. Lanzar ComfyUI (Siguiendo el metodo oficial de Run_ComfyUI.bat)
echo [STAGE 1] Iniciando ComfyUI Backend...
start "ComfyUI-Backend" cmd /k "cd /d %COMFY_PATH% && call venv\Scripts\activate.bat && python main.py --port 8188 --windows-standalone-build"

:: 3. Espera de sintonizacion
echo [SYSTEM] Esperando que el backend inicialice (12s)...
timeout /t 12 >nul

:: 4. Lanzar Dashboard (Motor)
echo [STAGE 2] Iniciando Dashboard Qwen...
start "" "http://127.0.0.1:5050"
cd /d %ENGINE_PATH%
:: Usamos el python del venv de ComfyUI para el servidor tambien, asi no falla por falta de PATH
if exist "%COMFY_PATH%\venv\Scripts\python.exe" (
    "%COMFY_PATH%\venv\Scripts\python.exe" server.py
) else (
    python server.py
)

if !errorlevel! neq 0 (
    echo.
    echo [ERROR CRITICO] El servidor se detuvo.
    pause
)
pause
