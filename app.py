#!/usr/bin/env python3
"""
YouTube to Viral Clips - Web UI
Complete interface with all options
"""

import os
import json
import threading
import time
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for
from werkzeug.utils import secure_filename
import subprocess
import uuid
from datetime import datetime

from modules.downloader import YouTubeDownloader
from modules.transcriber import VideoTranscriber
from modules.analyzer import ViralMomentAnalyzer
from modules.video_processor import VideoProcessor
from modules.subtitle_generator import SubtitleGenerator
from utils.helpers import check_dependencies, select_moments, create_summary_report
from config import (
    SUBTITLE_TEMPLATES, AI_PROVIDER, LLM_MODEL, WHISPER_MODEL,
    DEFAULT_NUM_CLIPS, MIN_VIRAL_SCORE, VIDEO_QUALITY, OUTPUTS_DIR
)

app = Flask(__name__)
app.secret_key = 'viral-clips-secret-key'

# Global variables for progress tracking
processing_status = {}
processing_lock = threading.Lock()

class ProcessingStatus:
    def __init__(self, job_id):
        self.job_id = job_id
        self.status = "starting"
        self.progress = 0
        self.message = "Initializing..."
        self.error = None
        self.result = None
        self.start_time = datetime.now()

def update_status(job_id, status=None, progress=None, message=None, error=None, result=None):
    """Update processing status"""
    with processing_lock:
        if job_id in processing_status:
            if status: processing_status[job_id].status = status
            if progress is not None: processing_status[job_id].progress = progress
            if message: processing_status[job_id].message = message
            if error: processing_status[job_id].error = error
            if result: processing_status[job_id].result = result

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html', 
                         subtitle_styles=list(SUBTITLE_TEMPLATES.keys()),
                         ai_provider=AI_PROVIDER,
                         model_name=LLM_MODEL,
                         whisper_model=WHISPER_MODEL)

@app.route('/api/system-check')
def system_check():
    """Check system requirements"""
    try:
        # Check dependencies
        deps_ok = check_dependencies(provider=AI_PROVIDER)
        
        # Check Ollama models
        models = []
        try:
            import ollama
            from config import OLLAMA_HOST
            client = ollama.Client(host=OLLAMA_HOST)
            model_list = client.list()
            models = [model['name'] for model in model_list['models']]
        except:
            pass
        
        # Check FFmpeg
        ffmpeg_ok = False
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, timeout=5)
            ffmpeg_ok = True
        except:
            pass
        
        return jsonify({
            'dependencies_ok': deps_ok,
            'ffmpeg_ok': ffmpeg_ok,
            'ollama_models': models,
            'recommended_model': LLM_MODEL in models
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/process', methods=['POST'])
def process_video():
    """Process video to create viral clips"""
    try:
        data = request.get_json()
        
        # Generate unique job ID
        job_id = str(uuid.uuid4())
        
        # Initialize status
        processing_status[job_id] = ProcessingStatus(job_id)
        
        # Start processing in background thread
        thread = threading.Thread(target=process_video_background, args=(job_id, data))
        thread.daemon = True
        thread.start()
        
        return jsonify({'job_id': job_id, 'status': 'started'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def process_video_background(job_id, data):
    """Background video processing"""
    try:
        # Extract parameters
        url = data.get('url', '').strip()
        file_path = data.get('file_path', '').strip()
        quality = data.get('quality', VIDEO_QUALITY)
        num_clips = int(data.get('num_clips', DEFAULT_NUM_CLIPS))
        min_score = float(data.get('min_score', MIN_VIRAL_SCORE))
        subtitle_style = data.get('subtitle_style', 'Classic')
        output_format = data.get('output_format', 'vertical')
        add_subtitles = data.get('add_subtitles', True)
        ai_provider = data.get('ai_provider', AI_PROVIDER)
        
        update_status(job_id, "downloading", 10, "Downloading video...")
        
        # Download or use local file
        if url:
            downloader = YouTubeDownloader()
            video_metadata = downloader.download(url, quality)
            video_path = video_metadata['filepath']
        elif file_path and Path(file_path).exists():
            video_path = file_path
            processor = VideoProcessor()
            video_info = processor.get_video_info(video_path)
            video_metadata = {
                'title': Path(video_path).stem,
                'duration': video_info['duration'],
                'filepath': video_path,
                'url': 'Local file'
            }
        else:
            raise ValueError("Please provide a valid YouTube URL or file path")
        
        update_status(job_id, "transcribing", 25, "Transcribing audio with Whisper...")
        
        # Transcribe
        transcriber = VideoTranscriber()
        transcript = transcriber.transcribe(video_path)
        
        update_status(job_id, "analyzing", 50, f"Analyzing content for viral moments using {ai_provider}...")
        
        # Analyze for viral moments
        analyzer = ViralMomentAnalyzer(provider=ai_provider)
        viral_moments = analyzer.analyze_transcript(transcript)
        
        if not viral_moments:
            update_status(job_id, "error", 0, error="No viral moments found. Try a different video or lower the minimum score.")
            return
        
        # Filter by minimum score
        high_scoring_moments = [m for m in viral_moments if m['score'] >= min_score]
        
        if not high_scoring_moments:
            high_scoring_moments = viral_moments[:min(3, len(viral_moments))]
        
        selected_moments = select_moments(high_scoring_moments, num_clips)
        
        update_status(job_id, "extracting", 70, f"Extracting {len(selected_moments)} clips...")
        
        # Extract clips
        processor = VideoProcessor()
        refined_moments = analyzer.refine_moments(selected_moments, transcript)
        validated_moments = processor.validate_timestamps(video_path, refined_moments)
        
        clip_paths = []
        for i, moment in enumerate(validated_moments):
            try:
                output_name = f"viral_clip_{i+1}_score_{moment['score']:.1f}_{job_id[:8]}"
                clip_path = processor.extract_clip(
                    video_path,
                    moment['start'],
                    moment['end'],
                    output_name,
                    vertical_format=(output_format == 'vertical')
                )
                clip_paths.append(clip_path)
                
                # Save metadata
                metadata_path = Path(clip_path).with_suffix('.json')
                with open(metadata_path, 'w') as f:
                    json.dump({
                        'original_video': str(video_path),
                        'start_time': moment['start'],
                        'end_time': moment['end'],
                        'duration': moment['duration'],
                        'score': moment['score'],
                        'reason': moment['reason'],
                        'title': moment.get('title', f"Viral Clip {i+1}"),
                        'job_id': job_id
                    }, f, indent=2)
                
            except Exception as e:
                print(f"Failed to extract clip {i+1}: {e}")
        
        final_clips = clip_paths
        
        if add_subtitles and clip_paths:
            update_status(job_id, "subtitles", 85, "Adding animated subtitles...")
            
            generator = SubtitleGenerator()
            final_clips = []
            
            for clip_path in clip_paths:
                try:
                    metadata_path = Path(clip_path).with_suffix('.json')
                    with open(metadata_path, 'r') as f:
                        metadata = json.load(f)
                    
                    output_name = Path(clip_path).stem
                    subtitled_path = generator.add_subtitles(
                        clip_path,
                        transcript,
                        metadata.get('original_start', metadata['start_time']),
                        metadata.get('original_end', metadata['end_time']),
                        output_name,
                        vertical_format=(output_format == 'vertical'),
                        clip_start_time=metadata['start_time'],
                        style_template=subtitle_style
                    )
                    final_clips.append(subtitled_path)
                except Exception as e:
                    print(f"Failed to add subtitles: {e}")
                    final_clips.append(clip_path)
        
        # Create summary report
        summary_path = create_summary_report(video_metadata, validated_moments, final_clips)
        
        # Prepare result
        result = {
            'video_title': video_metadata['title'],
            'clips_generated': len(final_clips),
            'clips': []
        }
        
        for i, clip_path in enumerate(final_clips):
            clip_info = {
                'filename': Path(clip_path).name,
                'path': str(clip_path),
                'size_mb': round(Path(clip_path).stat().st_size / (1024*1024), 2),
                'moment': validated_moments[i] if i < len(validated_moments) else {}
            }
            result['clips'].append(clip_info)
        
        update_status(job_id, "completed", 100, "Processing complete!", result=result)
        
    except Exception as e:
        update_status(job_id, "error", 0, error=str(e))

@app.route('/api/status/<job_id>')
def get_status(job_id):
    """Get processing status"""
    with processing_lock:
        if job_id not in processing_status:
            return jsonify({'error': 'Job not found'}), 404
        
        status = processing_status[job_id]
        return jsonify({
            'job_id': job_id,
            'status': status.status,
            'progress': status.progress,
            'message': status.message,
            'error': status.error,
            'result': status.result,
            'elapsed_time': str(datetime.now() - status.start_time).split('.')[0]
        })

@app.route('/api/download/<path:filename>')
def download_file(filename):
    """Download generated clip"""
    try:
        file_path = OUTPUTS_DIR / filename
        if file_path.exists():
            return send_file(file_path, as_attachment=True)
        else:
            return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Upload local video file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check file extension
        allowed_extensions = {'.mp4', '.avi', '.mov', '.mkv', '.webm'}
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in allowed_extensions:
            return jsonify({'error': f'Unsupported file type. Allowed: {", ".join(allowed_extensions)}'}), 400
        
        # Save file
        filename = secure_filename(file.filename)
        upload_dir = Path('uploads')
        upload_dir.mkdir(exist_ok=True)
        
        file_path = upload_dir / filename
        file.save(file_path)
        
        return jsonify({
            'filename': filename,
            'path': str(file_path),
            'size_mb': round(file_path.stat().st_size / (1024*1024), 2)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/models')
def get_models():
    """Get available Ollama models"""
    try:
        import ollama
        from config import OLLAMA_HOST
        client = ollama.Client(host=OLLAMA_HOST)
        models = client.list()
        return jsonify({
            'models': [model['name'] for model in models['models']],
            'current': LLM_MODEL
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/install-model', methods=['POST'])
def install_model():
    """Install Ollama model"""
    try:
        data = request.get_json()
        model_name = data.get('model_name', 'llama3.2:3b')
        
        # Start model download in background
        def download_model():
            try:
                import ollama
                from config import OLLAMA_HOST
                client = ollama.Client(host=OLLAMA_HOST)
                client.pull(model_name)
            except Exception as e:
                print(f"Model download failed: {e}")
        
        thread = threading.Thread(target=download_model)
        thread.daemon = True
        thread.start()
        
        return jsonify({'message': f'Started downloading {model_name}'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Create necessary directories
    Path('uploads').mkdir(exist_ok=True)
    OUTPUTS_DIR.mkdir(exist_ok=True)
    
    print("🎬 YouTube to Viral Clips - Web UI")
    print("=" * 50)
    print("🌐 Starting web server...")
    print("📱 Open: http://localhost:5000")
    print("🛑 Stop: Ctrl+C")
    print("=" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)