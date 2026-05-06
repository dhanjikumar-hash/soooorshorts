@echo off
REM YouTube to Viral Clips - Web UI Launcher for Windows
REM Usage: run_ui.bat

echo 🎬 YouTube to Viral Clips - Web UI
echo ==================================

REM Check if virtual environment exists
if not exist "venv" (
    echo 📦 Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo 🔧 Activating virtual environment...
call venv\Scripts\activate.bat

REM Install/update dependencies
echo 📥 Installing dependencies...
pip install -q flask werkzeug

REM Check if Ollama is running
echo 🤖 Checking Ollama...
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo ⚠️  Ollama not running. Please start it manually:
    echo   ollama serve
    echo.
)

REM Start web UI
echo 🌐 Starting web interface...
echo.
echo 🎯 Open in browser: http://localhost:5000
echo 🛑 Stop server: Ctrl+C
echo.

python app.py
pause