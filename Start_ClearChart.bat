@echo off
title ClearChart - Medical Report Translator
cd /d "%~dp0"
echo Starting ClearChart at http://127.0.0.1:5000 ...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:5000"
python backend\app.py
pause
