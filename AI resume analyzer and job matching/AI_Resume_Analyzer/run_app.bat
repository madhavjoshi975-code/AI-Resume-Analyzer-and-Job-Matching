@echo off
title ResumeAI - Flask Server
cd /d "%~dp0"

set "PYTHON_EXE=python"
if exist "C:\Users\pc\anaconda3\python.exe" (
    "C:\Users\pc\anaconda3\python.exe" -c "import flask, spacy, pymysql" >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_EXE=C:\Users\pc\anaconda3\python.exe"
    )
)

echo ============================================================
echo   ResumeAI - Starting Server (loading AI/NLP models...)
echo   Please wait ~15 seconds, then visit http://127.0.0.1:5000
echo ============================================================

start "" cmd /c "timeout /t 15 /nobreak >nul & start http://127.0.0.1:5000"
"%PYTHON_EXE%" -u app.py
pause
