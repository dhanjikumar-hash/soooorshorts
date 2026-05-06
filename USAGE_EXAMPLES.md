# Usage Examples

## Quick Start

### 1. Test the Improvements

```bash
cd youtube-to-viral-clips
python test_improvements.py
```

Expected output:
```
🚀 Testing Video Processing Improvements
============================================================

✅ Face detected at position: (0.72, 0.34)
✅ Caption grouping quality: EXCELLENT
✅ 5/8 styles have improved quality settings

🎉 All improvements verified successfully!
```

---

## Basic Usage

### Process a YouTube Video

```bash
# Using the command line
python main.py

# Follow the prompts:
# 1. Enter YouTube URL
# 2. Choose subtitle style (Classic, Bold Yellow, etc.)
# 3. Wait for processing
# 4. Find clips in outputs/ directory
```

### Using the Web Interface

```bash
# Start the web server
python app.py

# Open browser to http://localhost:5000
# Upload video or paste YouTube URL
# Select options and process
```

---

## Advanced Usage

### Custom Subtitle Styles

Edit `config.py` to customize subtitle appearance:

```python
# Example: Create your own style
SUBTITLE_TEMPLATES["My Custom Style"] = {
    "description": "My custom caption style",
    "vertical": {
        "fontsize": 140,           # Larger text
        "color": (255, 100, 100),  # Pink text
        "stroke_color": (0, 0, 0), # Black outline
        "stroke_width": 12,        # Thick outline
        "position": 0.75,          # Lower position
        "max_words": 2,            # 2 words max
        "smart_emojis": True,      # Enable emojis
        "emoji_density": 0.3       # 30% of captions
    }
}
```

### Adjust Face Detection Sensitivity

In `modules/video_processor.py`, you can adjust:

```python
# Sample more frames for better accuracy (slower)
sample_count = min(10, max(3, int(duration * 0.5)))  # Default: 8

# Adjust minimum face size
minSize=(max(60, int(w * 0.10)), max(60, int(h * 0.10)))  # Default: 8%

# Adjust outlier filtering threshold
if distance < 0.15:  # Default: 0.2 (20%)
    filtered_detections.append((cx, cy, conf))
```

### Fine-tune Caption Timing

In `modules/subtitle_generator.py`, adjust timing thresholds:

```python
# Very tight gap - always group
if time_gap < 0.10:  # Default: 0.15
    should_continue = True

# Small gap - group if reasonable length
elif time_gap < 0.20 and potential_length < 30:  # Default: 0.25, 35
    should_continue = True

# Medium gap - group short words only
elif word_clean in short_words and time_gap < 0.30:  # Default: 0.35
    should_continue = True
```

---

## Use Cases

### 1. Podcast Clips

**Best Settings:**
- Style: "Classic" or "Minimal"
- Max words: 2-3
- Position: 0.72 (lower third)

```python
# In config.py
SUBTITLE_TEMPLATES["Podcast Style"] = {
    "vertical": {
        "fontsize": 110,
        "color": (255, 255, 255),
        "stroke_color": (0, 0, 0),
        "stroke_width": 7,
        "position": 0.72,
        "max_words": 3
    }
}
```

### 2. Viral Social Media Clips

**Best Settings:**
- Style: "Bold Yellow" or "Submagic Yellow"
- Max words: 1-2
- Smart emojis: Enabled

```python
# Already configured as "Submagic Yellow"
# Just select it when processing
```

### 3. Educational Content

**Best Settings:**
- Style: "Classic" or "Ultra Bold"
- Max words: 2-3
- Position: 0.80 (bottom)

```python
SUBTITLE_TEMPLATES["Educational"] = {
    "vertical": {
        "fontsize": 115,
        "color": (255, 255, 255),
        "stroke_color": (0, 50, 100),  # Dark blue outline
        "stroke_width": 8,
        "position": 0.80,
        "max_words": 3
    }
}
```

### 4. Interview Clips

**Best Settings:**
- Style: "Classic" or "TikTok Style"
- Face detection: Enabled (default)
- Max words: 2

```python
# Use default "Classic" style
# Face detection will automatically center on speaker
```

---

## Batch Processing

### Process Multiple Videos

```python
#!/usr/bin/env python3
"""Batch process multiple videos"""

from pathlib import Path
from modules.downloader import VideoDownloader
from modules.transcriber import VideoTranscriber
from modules.analyzer import ViralMomentAnalyzer
from modules.video_processor import VideoProcessor
from modules.subtitle_generator import SubtitleGenerator

# List of YouTube URLs
urls = [
    "https://youtube.com/watch?v=VIDEO1",
    "https://youtube.com/watch?v=VIDEO2",
    "https://youtube.com/watch?v=VIDEO3",
]

downloader = VideoDownloader()
transcriber = VideoTranscriber()
analyzer = ViralMomentAnalyzer()
processor = VideoProcessor()
subtitle_gen = SubtitleGenerator()

for url in urls:
    print(f"\nProcessing: {url}")
    
    # Download
    video_path = downloader.download(url)
    
    # Transcribe
    transcript = transcriber.transcribe(video_path)
    
    # Analyze
    moments = analyzer.analyze_transcript(transcript)
    
    # Extract clips
    for i, moment in enumerate(moments[:3]):  # Top 3 clips
        clip_path = processor.extract_clip(
            video_path,
            moment['start'],
            moment['end'],
            output_name=f"clip_{i+1}"
        )
        
        # Add subtitles
        final_path = subtitle_gen.add_subtitles(
            clip_path,
            transcript,
            moment['start'],
            moment['end'],
            style_template="Bold Yellow"
        )
        
        print(f"  ✅ Created: {final_path}")
```

---

## Troubleshooting Examples

### Issue: Face Not Detected

```python
# Check if face detection is working
from modules.video_processor import VideoProcessor

processor = VideoProcessor()
face_center = processor.detect_face_center(
    "path/to/video.mp4",
    start_time=10.0,
    duration=30.0
)

if face_center:
    print(f"Face found at: {face_center}")
else:
    print("No face detected - will use center crop")
    # This is normal for videos without clear faces
```

### Issue: Captions Too Large

```python
# Reduce font size in config.py
SUBTITLE_TEMPLATES["Classic"]["vertical"]["fontsize"] = 100  # Default: 120

# Or reduce stroke width
SUBTITLE_TEMPLATES["Classic"]["vertical"]["stroke_width"] = 6  # Default: 8
```

### Issue: Captions Breaking Awkwardly

```python
# Adjust max_words
SUBTITLE_TEMPLATES["Classic"]["vertical"]["max_words"] = 3  # Default: 2

# Or adjust timing in subtitle_generator.py
# Increase time gap threshold to group more words together
if time_gap < 0.40:  # Default: 0.35
    should_continue = True
```

### Issue: Wrong Person Tracked

```python
# This happens when multiple people are in frame
# The system tracks the largest face (usually the speaker)
# If wrong person is larger, you can:

# 1. Manually specify crop position
processor._compute_crop(
    width, height,
    face_center=(0.5, 0.4)  # Manually set position
)

# 2. Or disable face detection for this clip
processor.extract_clip(
    video_path,
    start_time,
    end_time,
    vertical_format=True  # Will use center crop
)
```

---

## Performance Optimization

### Speed Up Processing

```python
# In config.py

# Reduce parallel workers if running out of memory
MAX_PARALLEL_CLIPS = 2  # Default: 4
MAX_PARALLEL_SUBTITLES = 1  # Default: 2

# Use faster Whisper model
WHISPER_MODEL = "tiny"  # Default: "small"
# Options: tiny, base, small, medium, large

# Reduce face detection frames
# In video_processor.py
sample_count = min(5, max(3, int(duration * 0.5)))  # Default: 8
```

### Improve Quality (Slower)

```python
# In config.py

# Use larger Whisper model
WHISPER_MODEL = "medium"  # Default: "small"

# Increase parallel workers (if you have CPU/RAM)
MAX_PARALLEL_CLIPS = 8  # Default: 4

# In video_processor.py
# Sample more frames for face detection
sample_count = min(12, max(5, int(duration * 0.5)))  # Default: 8

# In subtitle_generator.py
# Use even higher quality encoding
cmd = [
    ffmpeg_bin, '-y',
    '-framerate', str(fps),
    '-i', overlay_path,
    '-c:v', 'libx264',
    '-preset', 'slower',  # Default: 'slow'
    '-crf', '12',  # Default: 15
    output_path
]
```

---

## Integration Examples

### Use as Python Library

```python
from youtube_to_viral_clips import (
    VideoDownloader,
    VideoTranscriber,
    ViralMomentAnalyzer,
    VideoProcessor,
    SubtitleGenerator
)

# Initialize components
downloader = VideoDownloader()
transcriber = VideoTranscriber()
analyzer = ViralMomentAnalyzer()
processor = VideoProcessor()
subtitle_gen = SubtitleGenerator()

# Process video
video_path = downloader.download("https://youtube.com/watch?v=...")
transcript = transcriber.transcribe(video_path)
moments = analyzer.analyze_transcript(transcript)

# Create clips with subtitles
for moment in moments[:5]:
    clip_path = processor.extract_clip(
        video_path,
        moment['start'],
        moment['end']
    )
    
    final_path = subtitle_gen.add_subtitles(
        clip_path,
        transcript,
        moment['start'],
        moment['end'],
        style_template="Bold Yellow"
    )
```

### Custom Workflow

```python
# Custom workflow with your own logic
import json
from pathlib import Path

def process_video_custom(video_path, output_dir):
    """Custom processing workflow"""
    
    # 1. Transcribe
    transcriber = VideoTranscriber()
    transcript = transcriber.transcribe(video_path)
    
    # 2. Find viral moments
    analyzer = ViralMomentAnalyzer()
    moments = analyzer.analyze_transcript(transcript)
    
    # 3. Filter by your criteria
    top_moments = [
        m for m in moments
        if m['score'] >= 8.0 and m['duration'] >= 20
    ][:3]
    
    # 4. Extract and subtitle
    processor = VideoProcessor()
    subtitle_gen = SubtitleGenerator()
    
    results = []
    for i, moment in enumerate(top_moments):
        # Extract clip
        clip_path = processor.extract_clip(
            video_path,
            moment['start'],
            moment['end'],
            output_name=f"viral_clip_{i+1}"
        )
        
        # Add subtitles
        final_path = subtitle_gen.add_subtitles(
            clip_path,
            transcript,
            moment['start'],
            moment['end'],
            style_template="Submagic Yellow"
        )
        
        results.append({
            'clip': final_path,
            'score': moment['score'],
            'reason': moment['reason']
        })
    
    # 5. Save metadata
    with open(output_dir / 'results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    return results
```

---

## Testing Examples

### Test Face Detection on Your Videos

```python
#!/usr/bin/env python3
"""Test face detection on your videos"""

from pathlib import Path
from modules.video_processor import VideoProcessor

processor = VideoProcessor()

# Test all videos in downloads folder
downloads_dir = Path("downloads")
for video_file in downloads_dir.glob("*.mp4"):
    print(f"\nTesting: {video_file.name}")
    
    # Test at different timestamps
    for start_time in [10, 30, 60, 120]:
        face_center = processor.detect_face_center(
            str(video_file),
            start_time,
            duration=30.0
        )
        
        if face_center:
            print(f"  {start_time}s: Face at ({face_center[0]:.2f}, {face_center[1]:.2f})")
        else:
            print(f"  {start_time}s: No face detected")
```

### Test Caption Quality

```python
#!/usr/bin/env python3
"""Test caption quality with different settings"""

from modules.subtitle_generator import SubtitleGenerator

generator = SubtitleGenerator()

# Test words
test_words = [
    {'word': 'This', 'start': 0.0, 'end': 0.2},
    {'word': 'is', 'start': 0.2, 'end': 0.3},
    {'word': 'a', 'start': 0.3, 'end': 0.4},
    {'word': 'test', 'start': 0.4, 'end': 0.7},
]

# Test different max_words settings
for max_words in [1, 2, 3, 4]:
    print(f"\nmax_words={max_words}:")
    groups = generator._group_words(test_words, max_words=max_words)
    for group in groups:
        print(f"  \"{group['text']}\"")
```

---

## Best Practices

### 1. Video Quality
- Use 720p or higher source videos
- Ensure good lighting for face detection
- Clear audio for better transcription

### 2. Caption Styling
- Use 1-2 words per caption for viral content
- Use 2-3 words for educational content
- Keep font size 120-140 for mobile viewing
- Use thick strokes (8-12px) for better contrast

### 3. Face Detection
- Works best with frontal or profile shots
- Ensure speaker is the largest face in frame
- Good lighting improves detection accuracy

### 4. Performance
- Process videos in batches during off-hours
- Use smaller Whisper model for faster processing
- Enable parallel processing for multiple clips

---

## Support

For more help:
- Read IMPROVEMENTS.md for technical details
- Check VISUAL_COMPARISON.md for before/after examples
- Run test_improvements.py to verify setup
- Check CHANGELOG.md for recent changes

---

**Happy clipping! 🎬✨**
