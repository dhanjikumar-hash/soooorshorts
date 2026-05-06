#!/bin/bash

# YouTube to Viral Clips - Easy Run Script
# Usage: ./run.sh "https://youtube.com/watch?v=VIDEO_ID"

set -e

echo "🎬 YouTube to Viral Clips - Local AI Setup"
echo "=========================================="

# Check if URL is provided
if [ -z "$1" ]; then
    echo "❌ Error: Please provide a YouTube URL"
    echo "Usage: ./run.sh \"https://youtube.com/watch?v=VIDEO_ID\""
    exit 1
fi

URL="$1"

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
    echo "Current Python version: $(python3 --version 2>/dev/null || echo 'Not found')"
    echo ""
    echo "Please install Python 3.10+ first:"
    echo "  brew install python@3.11"
    echo ""
    echo "Or run the automated setup:"
    echo "  ./quick_setup.sh"
    exit 1
fi

echo "✅ Using Python: $PYTHON_CMD"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    $PYTHON_CMD -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "⚙️  Creating .env file from template..."
    cp .env.example .env 2>/dev/null || echo "Warning: .env.example not found, using default .env"
fi

# Check if Ollama is running
echo "🤖 Checking Ollama connection..."
if ! curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "❌ Ollama is not running!"
    echo "Please start Ollama first:"
    echo "  ollama serve"
    echo ""
    echo "And make sure you have a model installed:"
    echo "  ollama pull llama3.2:3b"
    exit 1
fi

# Check if model exists
MODEL=$(grep OLLAMA_MODEL .env | cut -d'=' -f2 | tr -d ' ')
if [ -z "$MODEL" ]; then
    MODEL="llama3.2:3b"
fi

echo "🔍 Checking if model $MODEL is available..."
if ! ollama list | grep -q "$MODEL"; then
    echo "📥 Model $MODEL not found. Downloading..."
    ollama pull "$MODEL"
fi

# Run the main script
echo "🚀 Starting viral clip extraction..."
echo "URL: $URL"
echo ""

python main.py --url "$URL" --provider ollama --format vertical --clips 5

echo ""
echo "✅ Done! Check the outputs/ directory for your viral clips."