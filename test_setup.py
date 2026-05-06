#!/usr/bin/env python3
"""
Quick setup test for YouTube to Viral Clips
Tests all dependencies and configurations
"""

import sys
import subprocess
import importlib
from pathlib import Path
import requests
import json

def test_python_version():
    """Test Python version"""
    print("🐍 Testing Python version...")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 10:
        print(f"   ✅ Python {version.major}.{version.minor}.{version.micro} - OK")
        return True
    else:
        print(f"   ❌ Python {version.major}.{version.minor}.{version.micro} - Need 3.10+")
        return False

def test_dependencies():
    """Test required Python packages"""
    print("\n📦 Testing Python dependencies...")
    
    required_packages = [
        'yt_dlp',
        'faster_whisper', 
        'ollama',
        'numpy',
        'PIL',
        'cv2',
        'ffmpeg',
        'dotenv'
    ]
    
    all_good = True
    for package in required_packages:
        try:
            if package == 'PIL':
                importlib.import_module('PIL')
            elif package == 'cv2':
                importlib.import_module('cv2')
            else:
                importlib.import_module(package)
            print(f"   ✅ {package} - OK")
        except ImportError:
            print(f"   ❌ {package} - Missing")
            all_good = False
    
    return all_good

def test_ffmpeg():
    """Test FFmpeg installation"""
    print("\n🎬 Testing FFmpeg...")
    try:
        result = subprocess.run(['ffmpeg', '-version'], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"   ✅ {version_line}")
            return True
        else:
            print("   ❌ FFmpeg not working properly")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError):
        print("   ❌ FFmpeg not found in PATH")
        print("   💡 Install with: brew install ffmpeg (macOS) or apt install ffmpeg (Ubuntu)")
        return False

def test_ollama():
    """Test Ollama connection"""
    print("\n🤖 Testing Ollama connection...")
    try:
        response = requests.get('http://localhost:11434/api/tags', timeout=5)
        if response.status_code == 200:
            models = response.json()
            model_names = [model['name'] for model in models['models']]
            print(f"   ✅ Ollama running - {len(model_names)} models available")
            
            # Check for recommended models
            recommended = ['llama3.2:3b', 'llama3.2', 'qwen2.5:7b']
            found_models = [m for m in recommended if m in model_names]
            
            if found_models:
                print(f"   ✅ Recommended models found: {', '.join(found_models)}")
                return True
            else:
                print(f"   ⚠️  No recommended models found")
                print(f"   💡 Install with: ollama pull llama3.2:3b")
                return False
        else:
            print(f"   ❌ Ollama responded with status {response.status_code}")
            return False
    except requests.exceptions.RequestException:
        print("   ❌ Cannot connect to Ollama")
        print("   💡 Start with: ollama serve")
        return False

def test_config():
    """Test configuration files"""
    print("\n⚙️  Testing configuration...")
    
    env_file = Path('.env')
    if env_file.exists():
        print("   ✅ .env file exists")
        
        # Read and validate key settings
        with open(env_file, 'r') as f:
            content = f.read()
            
        if 'AI_PROVIDER=ollama' in content:
            print("   ✅ AI_PROVIDER set to ollama")
        else:
            print("   ⚠️  AI_PROVIDER not set to ollama")
            
        if 'WHISPER_BACKEND=faster-whisper' in content:
            print("   ✅ WHISPER_BACKEND set to faster-whisper")
        else:
            print("   ⚠️  WHISPER_BACKEND not optimized")
            
        return True
    else:
        print("   ❌ .env file missing")
        print("   💡 Copy from .env.example or run setup again")
        return False

def test_directories():
    """Test required directories"""
    print("\n📁 Testing directories...")
    
    required_dirs = ['outputs', 'downloads', 'transcripts']
    all_good = True
    
    for dir_name in required_dirs:
        dir_path = Path(dir_name)
        if dir_path.exists():
            print(f"   ✅ {dir_name}/ directory exists")
        else:
            print(f"   ⚠️  {dir_name}/ directory missing (will be created)")
            dir_path.mkdir(exist_ok=True)
    
    return all_good

def main():
    """Run all tests"""
    print("🧪 YouTube to Viral Clips - Setup Test")
    print("=" * 50)
    
    tests = [
        ("Python Version", test_python_version),
        ("Dependencies", test_dependencies),
        ("FFmpeg", test_ffmpeg),
        ("Ollama", test_ollama),
        ("Configuration", test_config),
        ("Directories", test_directories)
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"   ❌ Error running {test_name} test: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Summary:")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status} {test_name}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! You're ready to create viral clips!")
        print("\n🚀 Try running:")
        print('   ./run.sh "https://youtube.com/watch?v=dQw4w9WgXcQ"')
    else:
        print(f"\n⚠️  {total - passed} tests failed. Please fix the issues above.")
        print("\n💡 Common fixes:")
        print("   - Install missing dependencies: pip install -r requirements.txt")
        print("   - Install FFmpeg: brew install ffmpeg (macOS)")
        print("   - Start Ollama: ollama serve")
        print("   - Download model: ollama pull llama3.2:3b")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)