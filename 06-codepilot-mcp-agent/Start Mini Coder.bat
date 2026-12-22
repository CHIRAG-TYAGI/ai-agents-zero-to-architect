@echo off
setlocal
cd /d "%~dp0"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
if not exist "%VENV_PY%" set "VENV_PY=python"
start "CodePilot MCP Web IDE" /D "%~dp0" "%VENV_PY%" -m uvicorn coder_web:app --host 127.0.0.1 --port 8085
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8085"
