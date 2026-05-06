#!/bin/bash

# YouTube to Viral Clips - Web UI Launcher
# Usage: ./run_ui.sh

echo "🎬 YouTube to Viral Clips - Web UI"
echo "=================================="

# Find suitable Python version
PYTHON_CMD=""
for cmd in python3.11 python3.10 python3.12 python3; do
    if command -v "$cmd" &> /dev/null; then
        version=$($cmd --version 2>&1 | grep -o "3\.[0-9]\+")
        if [[ "$version" == "3.10" ]] || [[ "$version" == "3.11" ]] || [[ "$version" == "3.12" ]]; then
            PYTHON_CMD="$cmd"
            break
        fi
    fi
done

if [ -z "$PYTHON_CMD" ]; then
    echo "❌ Error: Python 3.10+ not found"
    echo "Please run: ./quick_setup.sh"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    $PYTHON_CMD -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install/update dependencies
echo "📥 Installing dependencies..."
pip install -q flask werkzeug

# Check if Ollama is running
echo "🤖 Checking Ollama..."
if ! curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "⚠️  Ollama not running. Starting in background..."
    ollama serve &
    sleep 3
fi

# Start web UI
echo "🌐 Starting web interface..."
echo ""
echo "🎯 Open in browser: http://localhost:5000"
echo "🛑 Stop server: Ctrl+C"
echo ""

$PYTHON_CMD app.py