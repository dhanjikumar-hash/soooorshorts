#!/bin/bash

# YouTube to Viral Clips - Quick Setup Script
# Handles all requirements automatically

set -e

echo "🎬 YouTube to Viral Clips - Automated Setup"
echo "============================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    print_error "This script is designed for macOS. For other systems, see REQUIREMENTS_CHECK.md"
    exit 1
fi

# Check if Homebrew is installed
print_status "Checking Homebrew installation..."
if ! command -v brew &> /dev/null; then
    print_warning "Homebrew not found. Installing..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    
    # Add Homebrew to PATH for this session
    if [[ -f "/opt/homebrew/bin/brew" ]]; then
        eval "$(/opt/homebrew/bin/brew shellenv)"
    elif [[ -f "/usr/local/bin/brew" ]]; then
        eval "$(/usr/local/bin/brew shellenv)"
    fi
else
    print_success "Homebrew found"
fi

# Install Python 3.11
print_status "Installing Python 3.11..."
if brew list python@3.11 &>/dev/null; then
    print_success "Python 3.11 already installed"
else
    brew install python@3.11
    print_success "Python 3.11 installed"
fi

# Install FFmpeg
print_status "Installing FFmpeg..."
if brew list ffmpeg &>/dev/null; then
    print_success "FFmpeg already installed"
else
    brew install ffmpeg
    print_success "FFmpeg installed"
fi

# Check if Ollama is installed
print_status "Checking Ollama installation..."
if ! command -v ollama &> /dev/null; then
    print_warning "Ollama not found. Installing..."
    curl -fsSL https://ollama.com/install.sh | sh
    print_success "Ollama installed"
else
    print_success "Ollama found"
fi

# Start Ollama service if not running
print_status "Starting Ollama service..."
if ! curl -s http://localhost:11434/api/tags &>/dev/null; then
    print_warning "Starting Ollama server..."
    ollama serve &
    sleep 3
fi

# Create virtual environment with Python 3.11
print_status "Creating virtual environment..."
if [[ -d "venv" ]]; then
    print_warning "Virtual environment exists, removing old one..."
    rm -rf venv
fi

# Try different Python 3.11 paths
PYTHON311=""
for path in "/opt/homebrew/bin/python3.11" "/usr/local/bin/python3.11" "python3.11" "python3"; do
    if command -v "$path" &> /dev/null; then
        version=$($path --version 2>&1 | grep -o "3\.[0-9]\+")
        if [[ "$version" == "3.11" ]] || [[ "$version" == "3.10" ]] || [[ "$version" == "3.12" ]]; then
            PYTHON311="$path"
            break
        fi
    fi
done

if [[ -z "$PYTHON311" ]]; then
    print_error "Python 3.10+ not found. Please install Python 3.11 manually."
    exit 1
fi

print_success "Using Python: $PYTHON311"
$PYTHON311 -m venv venv
source venv/bin/activate

# Upgrade pip
print_status "Upgrading pip..."
pip install --upgrade pip

# Install Python dependencies
print_status "Installing Python dependencies..."
pip install -r requirements.txt

# Download Ollama model
print_status "Downloading AI model (llama3.2:3b)..."
if ollama list | grep -q "llama3.2:3b"; then
    print_success "Model llama3.2:3b already exists"
else
    ollama pull llama3.2:3b
    print_success "Model downloaded"
fi

# Run setup test
print_status "Running setup verification..."
if python test_setup.py; then
    print_success "Setup verification passed!"
else
    print_warning "Some tests failed, but basic setup is complete"
fi

echo ""
echo "🎉 Setup Complete!"
echo "=================="
echo ""
echo "To use the tool:"
echo "1. Activate virtual environment: source venv/bin/activate"
echo "2. Run: ./run.sh \"https://youtube.com/watch?v=VIDEO_ID\""
echo ""
echo "Or test with: python main.py --url \"https://youtube.com/watch?v=dQw4w9WgXcQ\""
echo ""
print_success "Ready to create viral clips! 🚀"