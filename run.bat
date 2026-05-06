@echo off
REM YouTube to Viral Clips - Easy Run Script for Windows
REM Usage: run.bat "https://youtube.com/watch?v=VIDEO_ID"

echo 🎬 YouTube to Viral Clips - Local AI Setup
echo ==========================================

REM Check if URL is provided
if "%~1"=="" (
    echo ❌ Error: Please provide a YouTube URL
    echo Usage: run.bat "https://youtube.com/watch?v=VIDEO_ID"
    pause
    exit /b 1
)

set URL=%~1

REM Check if virtual environment exists
if not exist "venv" (
    echo 📦 Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo 🔧 Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo 📥 Installing dependencies...
pip install -r requirements.txt

REM Check if .env exists
if not exist ".env" (
    echo ⚙️  Creating .env file from template...
    copy .env.example .env >nul 2>&1 || echo Warning: .env.example not found, using default .env
)

REM Check if Ollama is running
echo 🤖 Checking Ollama connection...
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo ❌ Ollama is not running!
    echo Please start Ollama first:
    echo   ollama serve
    echo.
    echo And make sure you have a model installed:
    echo   ollama pull llama3.2:3b
    pause
    exit /b 1
)

REM Run the main script
echo 🚀 Starting viral clip extraction...
echo URL: %URL%
echo.

python main.py --url "%URL%" --provider ollama --format vertical --clips 5

echo.
echo ✅ Done! Check the outputs/ directory for your viral clips.
pause