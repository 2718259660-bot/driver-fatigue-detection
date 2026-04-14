@echo off
title Driver Fatigue Detection System
cd /d "%~dp0"

echo ======================================================
echo   Driver Fatigue Detection System
echo ======================================================
echo.

REM Use venv Python from D: drive
set PYTHON=%~dp0venv\Scripts\python.exe

if not exist "%PYTHON%" (
    echo [ERROR] Virtual environment not found at:
    echo   %PYTHON%
    echo.
    echo Please run: python -m venv venv
    echo Then: venv\Scripts\pip install -r REQUIREMENTS.txt
    pause
    exit /b 1
)

echo [OK] Using venv Python

REM Validate setup
echo.
echo [1/3] Validating setup...
"%PYTHON%" scripts\validate_setup.py
echo.

REM Start the system
echo ======================================================
echo Starting Flask server...
echo Open http://localhost:5000 in your browser
echo Press Ctrl+C to stop
echo ======================================================
echo.
"%PYTHON%" -m src.main

pause
