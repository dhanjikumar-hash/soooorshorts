import os
from pathlib import Path

# Try to load from .env file if it exists
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent / '.env'
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass  # dotenv not installed

BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
OUTPUTS_DIR = BASE_DIR / "outputs"
TRANSCRIPTS_DIR = BASE_DIR / "transcripts"

for dir_path in [DOWNLOADS_DIR, OUTPUTS_DIR, TRANSCRIPTS_DIR]:
    dir_path.mkdir(exist_ok=True)

VIDEO_QUALITY = os.getenv("VIDEO_QUALITY", "720p")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_BACKEND = os.getenv("WHISPER_BACKEND", "faster-whisper")  # Options: "faster-whisper", "openai-whisper"
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")  # Set to "cuda" on GPU VPS instances
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")  # Good CPU default for faster-whisper
WHISPER_VAD_FILTER = False  # Keep timestamps stable for clipping by default

# AI Provider Settings
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama")  # Options: "ollama", "openai", "anthropic"
LLM_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")  # For Ollama
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")  # For OpenAI
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")  # For Anthropic
AI_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.0"))  # Set to 0 for deterministic outputs
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# API Keys (set via environment variables)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

MIN_CLIP_LENGTH = 15  
MAX_CLIP_LENGTH = 60  
CLIP_BUFFER_SECONDS = 2  

SUBTITLE_STYLE = {
    "font": "Arial-Bold",
    "fontsize": 80,
    "color": "white",
    "stroke_color": "black",
    "stroke_width": 4,
    "position": ("center", 0.7),  
    "method": "caption"
}

VERTICAL_SUBTITLE_STYLE = {
    "font": "Arial-Bold",
    "fontsize": 100,
    "color": "white",
    "stroke_color": "black",
    "stroke_width": 5,
    "position": ("center", 0.7),
    "method": "caption"
}

# Available fonts for subtitle customization
AVAILABLE_FONTS = {
    "Arial Bold": "Bold and clean - Universal",
    "Impact": "Heavy and bold - Maximum impact",
    "Helvetica Bold": "Modern and sleek - Professional",
    "Futura Bold": "Geometric and stylish - Trendy",
    "Montserrat Bold": "Contemporary and readable - Popular",
    "Bebas Neue": "Tall and condensed - Attention-grabbing",
    "Oswald Bold": "Strong and modern - Viral style",
}

# Subtitle style templates
SUBTITLE_TEMPLATES = {
    "Classic": {
        "description": "White text with black outline - High Quality",
        "horizontal": {
            "font_name": "Arial Bold",
            "fontsize": 85,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 6,
            "position": 0.85,
            "max_words": 2
        },
        "vertical": {
            "font_name": "Arial Bold",
            "fontsize": 120,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 8,
            "position": 0.72,
            "max_words": 2
        }
    },
    "Bold Yellow": {
        "description": "Yellow text with thick black outline - Viral Style",
        "horizontal": {
            "font_name": "Impact",
            "fontsize": 90,
            "color": (255, 255, 0),
            "stroke_color": (0, 0, 0),
            "stroke_width": 8,
            "position": 0.85,
            "max_words": 2
        },
        "vertical": {
            "font_name": "Impact",
            "fontsize": 130,
            "color": (255, 255, 0),
            "stroke_color": (0, 0, 0),
            "stroke_width": 10,
            "position": 0.72,
            "max_words": 2
        }
    },
    "Submagic Yellow": {
        "description": "Bold yellow captions with smart emojis - Premium Quality",
        "horizontal": {
            "font_name": "Montserrat Bold",
            "fontsize": 95,
            "color": (255, 255, 0),
            "stroke_color": (0, 0, 0),
            "stroke_width": 9,
            "position": 0.84,
            "max_words": 2,
            "smart_emojis": True,
            "emoji_density": 0.35
        },
        "vertical": {
            "font_name": "Montserrat Bold",
            "fontsize": 135,
            "color": (255, 255, 0),
            "stroke_color": (0, 0, 0),
            "stroke_width": 11,
            "position": 0.72,
            "max_words": 2,
            "smart_emojis": True,
            "emoji_density": 0.35
        }
    },
    "Minimal": {
        "description": "Clean white text with subtle outline",
        "horizontal": {
            "font_name": "Helvetica Bold",
            "fontsize": 70,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 3,
            "position": 0.9,
            "max_words": 3
        },
        "vertical": {
            "font_name": "Helvetica Bold",
            "fontsize": 90,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 4,
            "position": 0.8,
            "max_words": 2
        }
    },
    "TikTok Style": {
        "description": "Large white text with colored shadow - Trending",
        "horizontal": {
            "font_name": "Bebas Neue",
            "fontsize": 95,
            "color": (255, 255, 255),
            "stroke_color": (255, 0, 100),
            "stroke_width": 6,
            "position": 0.85,
            "max_words": 2
        },
        "vertical": {
            "font_name": "Bebas Neue",
            "fontsize": 130,
            "color": (255, 255, 255),
            "stroke_color": (255, 0, 100),
            "stroke_width": 7,
            "position": 0.8,
            "max_words": 2
        }
    },
    "Neon": {
        "description": "Cyan text with purple glow - Eye-catching",
        "horizontal": {
            "font_name": "Futura Bold",
            "fontsize": 90,
            "color": (0, 255, 255),
            "stroke_color": (128, 0, 255),
            "stroke_width": 7,
            "position": 0.85,
            "max_words": 2
        },
        "vertical": {
            "font_name": "Futura Bold",
            "fontsize": 115,
            "color": (0, 255, 255),
            "stroke_color": (128, 0, 255),
            "stroke_width": 8,
            "position": 0.72,
            "max_words": 2
        }
    },
    "Ultra Bold": {
        "description": "Extra thick white text - Maximum Impact",
        "horizontal": {
            "font_name": "Oswald Bold",
            "fontsize": 105,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 12,
            "position": 0.85,
            "max_words": 2
        },
        "vertical": {
            "font_name": "Oswald Bold",
            "fontsize": 150,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 15,
            "position": 0.8,
            "max_words": 1
        }
    },
    "Viral Bold": {
        "description": "Massive white text - Extreme Attention",
        "horizontal": {
            "font_name": "Impact",
            "fontsize": 115,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 16,
            "position": 0.85,
            "max_words": 1
        },
        "vertical": {
            "font_name": "Impact",
            "fontsize": 170,
            "color": (255, 255, 255),
            "stroke_color": (0, 0, 0),
            "stroke_width": 20,
            "position": 0.8,
            "max_words": 1
        }
    }
}

VIRAL_ANALYSIS_PROMPT = """Analyze this transcript segment for viral potential. 
Score from 0-10 based on: humor, emotion, surprisingness, quotability.
Provide a brief explanation of why this could go viral.

Transcript:
{transcript}

Response format:
Score: [0-10]
Reason: [Brief explanation]
"""

MAX_VIDEO_SIZE_MB = 500
SUPPORTED_FORMATS = [".mp4", ".webm", ".mkv"]
OUTPUT_FORMAT = "mp4"
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"

WHISPER_LANGUAGE = None  
WHISPER_TASK = "transcribe"  
WHISPER_BEAM_SIZE = 2
WHISPER_BEST_OF = 2
WHISPER_TEMPERATURE = (0.0, 0.2)

DEFAULT_NUM_CLIPS = int(os.getenv("MAX_CLIPS", "5"))
MIN_VIRAL_SCORE = float(os.getenv("MIN_VIRAL_SCORE", "6.0"))

# Parallel Processing Settings
MAX_PARALLEL_CLIPS = int(os.getenv("MAX_PARALLEL_CLIPS", "4"))
MAX_PARALLEL_SUBTITLES = int(os.getenv("MAX_PARALLEL_SUBTITLES", "2"))
ANALYSIS_BATCH_SIZE = int(os.getenv("ANALYSIS_BATCH_SIZE", "8"))
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "4"))

# Analysis Settings
CHUNK_STRATEGY = "sliding"  # Options: "smart", "sliding", "semantic", "fixed"
CHUNK_DURATION = 30  # For fixed strategy
SLIDING_WINDOW_SIZE = 45  # For sliding strategy
SLIDING_OVERLAP = 15  # For sliding strategy
ANALYSIS_PREFILTER_ENABLED = True
ANALYSIS_CANDIDATE_RATIO = 0.45
ANALYSIS_MIN_CANDIDATES = 24
ANALYSIS_EXPANSION_BATCH = 12
ANALYSIS_TARGET_MOMENTS = 5

VIDEO_INFO_CACHE_SIZE = 128
