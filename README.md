# YouTube to Viral Clips - 100% Local AI

🎬 **Transform any YouTube video into viral short clips using completely local AI - no API keys needed!**

This is a free, open-source alternative to Submagic that runs entirely on your computer using Ollama (local LLM) and Whisper (local transcription).

## ✨ Features

- 🤖 **100% Local AI** - Uses Ollama + Whisper (no cloud APIs)
- 🎯 **Viral Moment Detection** - AI analyzes content for engagement potential
- 📱 **Social Media Ready** - Outputs vertical (9:16) clips for TikTok/Reels/Shorts
- 🎨 **Animated Subtitles** - Beautiful, customizable subtitle styles
- 🌍 **Multi-language** - Supports Hindi, English, and 99+ languages
- ⚡ **Fast Processing** - Optimized for speed with local models
- 🎛️ **Fully Customizable** - Control every aspect via configuration

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.10+
- FFmpeg
- Ollama

### 2. One-Command Setup
```bash
# Clone and setup
git clone https://github.com/guillaumegay13/youtube-to-viral-clips.git
cd youtube-to-viral-clips

# Install Ollama and model
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b

# Run setup test
python test_setup.py
```

### 3. Create Viral Clips
```bash
# Easy method
./run.sh "https://youtube.com/watch?v=VIDEO_ID"

# Manual method  
python main.py --url "https://youtube.com/watch?v=VIDEO_ID"
```

## 📖 Complete Setup Guide

For detailed installation instructions, see **[SETUP_GUIDE.md](SETUP_GUIDE.md)**

## 🎨 Subtitle Styles

- **Classic**: White text with black outline
- **Bold Yellow**: Yellow text with thick outline
- **Submagic Yellow**: Bold yellow with smart emojis
- **TikTok Style**: Large white text with colored shadow
- **Neon**: Cyan text with purple glow
- **Ultra Bold**: Extra thick white text
- **Viral Bold**: Massive text for maximum impact

## 🔧 Configuration

All settings are configurable via `.env` file:

```env
# AI Settings
AI_PROVIDER=ollama
OLLAMA_MODEL=llama3.2:3b

# Whisper Settings  
WHISPER_MODEL=small
WHISPER_BACKEND=faster-whisper

# Clip Settings
MAX_CLIPS=5
MIN_VIRAL_SCORE=6.0
OUTPUT_FORMAT=vertical
SUBTITLE_STYLE=Classic
```

## 💡 For Developers

Ready-to-use prompt for IDE AI assistants: **[IDE_AI_PROMPT.md](IDE_AI_PROMPT.md)**

## 🌍 Language Support

Optimized for:
- **English** - Full support
- **Hindi** - Excellent (use `qwen2.5:7b` model)
- **Spanish, French, German** - Good support
- **99+ languages** - Whisper supports most languages

## 📁 Output

```
outputs/
├── viral_clip_1_score_8.5.mp4     # Raw clip
├── viral_clip_1_final.mp4         # With subtitles
├── viral_clip_2_score_7.8.mp4
└── summary_report.json             # Analysis summary
```

## 🎯 Best Models

### For Speed (Recommended)
- `llama3.2:3b` - Fast, 2GB RAM
- `WHISPER_MODEL=small` - Good accuracy

### For Quality
- `llama3.1:8b` - Best results, 4.7GB RAM  
- `WHISPER_MODEL=medium` - High accuracy

### For Hindi/Multilingual
- `qwen2.5:7b` - Excellent multilingual, 4.4GB RAM

## 🐛 Troubleshooting

### Common Issues

**"Ollama connection failed"**
```bash
ollama serve
```

**"Model not found"**
```bash
ollama pull llama3.2:3b
```

**"FFmpeg not found"**
```bash
# macOS
brew install ffmpeg

# Ubuntu
sudo apt install ffmpeg
```

**"No viral moments found"**
- Try different video with more engaging content
- Lower score threshold: `--min-score 5.0`

## 🔄 Advanced Usage

```bash
# Custom settings
python main.py --url "URL" --clips 3 --subtitle-style "Bold Yellow" --format horizontal

# Process local file
python main.py --file "video.mp4" --clips 5

# Skip subtitles (faster)
python main.py --url "URL" --no-subtitles

# Different quality
python main.py --url "URL" --quality 480p
```

## 🤝 Contributing

Pull requests welcome! For major changes, please open an issue first.

## 📄 License

MIT License - see [LICENSE](LICENSE) file.

## 🙏 Acknowledgments

- [Ollama](https://ollama.com) - Local LLM inference
- [OpenAI Whisper](https://github.com/openai/whisper) - Speech recognition
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) - YouTube downloading
- [faster-whisper](https://github.com/guillaumekln/faster-whisper) - Optimized Whisper

---

**Made with ❤️ for creators who want to own their AI tools**
