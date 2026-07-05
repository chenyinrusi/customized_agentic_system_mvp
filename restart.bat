@echo off
title Agentic System MVP — Restart
cd /d "%~dp0"

echo ========================================
echo  Agentic System MVP — Restart Script
echo ========================================
echo.

:: ── Find and kill processes on target ports ──
set PORTS=8020 3000
for %%P in (%PORTS%) do (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%%P "') do (
        if not "%%a"=="" (
            echo [KILL] Port %%P - PID %%a
            taskkill /F /PID %%a >nul 2>&1
        )
    )
)

:: Wait a moment for ports to free
timeout /t 2 /nobreak >nul
echo [OK] Ports 8020 ^(backend^) and 3000 ^(frontend^) are free.
echo.

:: ── Start backend ──
echo [START] Backend — http://127.0.0.1:8020
start "MVP Backend" cmd /c "python run_backend.py"
timeout /t 2 /nobreak >nul

:: ── Start frontend ──
echo [START] Frontend — http://localhost:3000
start "MVP Frontend" cmd /c "cd /d "%~dp0frontend" && npm run dev"

echo.
echo ========================================
echo  Both services are starting.
echo  Frontend: http://localhost:3000
echo  Backend:  http://127.0.0.1:8020
echo ========================================
pause
