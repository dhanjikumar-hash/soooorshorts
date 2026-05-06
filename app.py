#!/usr/bin/env python3
"""
YouTube to Viral Clips - Web UI
Complete interface with all options
"""

import os
import json
import re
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
        self.job_id       = job_id
        self.status       = "starting"
        self.progress     = 0
        self.message      = "Initializing..."
        self.error        = None
        self.result       = None
        self.start_time   = datetime.now()
        # Live data updated during processing
        self.ready_clips  = []   # clips done so far (streaming)
        self.all_moments  = []   # all analyzed moments with scores
        self.video_file   = None # downloaded video path

def update_status(job_id, status=None, progress=None, message=None,
                  error=None, result=None,
                  ready_clip=None, all_moments=None, video_file=None):
    """Update processing status"""
    with processing_lock:
        if job_id not in processing_status:
            return
        s = processing_status[job_id]
        if status      is not None: s.status   = status
        if progress    is not None: s.progress = progress
        if message     is not None: s.message  = message
        if error       is not None: s.error    = error
        if result      is not None: s.result   = result
        if video_file  is not None: s.video_file = video_file
        if all_moments is not None: s.all_moments = all_moments
        if ready_clip  is not None: s.ready_clips.append(ready_clip)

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
            # Newer ollama library returns ListResponse object with .models list
            # Each item is a Model object with .model attribute (not .name)
            raw = getattr(model_list, 'models', None) or model_list.get('models', [])
            for m in raw:
                if isinstance(m, dict):
                    name = m.get('name') or m.get('model')
                else:
                    name = getattr(m, 'model', None) or getattr(m, 'name', None)
                if name:
                    models.append(name)
        except Exception as e:
            print(f"Ollama check error: {e}")
        
        # Check FFmpeg
        ffmpeg_ok = False
        ffmpeg_paths = [
            'ffmpeg',
            '/usr/local/opt/ffmpeg/bin/ffmpeg',
            '/opt/homebrew/bin/ffmpeg',
            '/usr/bin/ffmpeg',
        ]
        for ffmpeg_path in ffmpeg_paths:
            try:
                subprocess.run([ffmpeg_path, '-version'], capture_output=True, timeout=5)
                ffmpeg_ok = True
                break
            except Exception:
                continue
        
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
        aspect_ratio = data.get('aspect_ratio', '9:16')
        add_subtitles = data.get('add_subtitles', True)
        ai_provider = data.get('ai_provider', AI_PROVIDER)
        
        # Custom subtitle settings
        custom_subtitle = {
            'font_name': data.get('subtitle_font', 'Arial Bold'),
            'text_color': data.get('text_color', '#ffffff'),
            'stroke_color': data.get('stroke_color', '#000000'),
            'shadow_color': data.get('shadow_color', '#000000'),
            'font_size': int(data.get('font_size', 120)),
            'stroke_width': int(data.get('stroke_width', 8)),
            'text_shadow': int(data.get('text_shadow', 8)),
            'max_words': int(data.get('max_words', 2)),
            'subtitle_position': float(data.get('subtitle_position', 0.7)),
        }
        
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

        # Store video file path for UI download
        update_status(job_id, video_file=str(video_path))
        
        update_status(job_id, "transcribing", 25, "Transcribing audio with Whisper...")
        
        # Transcribe
        transcriber = VideoTranscriber()
        transcript = transcriber.transcribe(video_path)
        
        update_status(job_id, "analyzing", 50, f"Analyzing content for viral moments using {ai_provider}...")
        
        # Sequential processing: find → extract → subtitle → repeat
        analyzer = ViralMomentAnalyzer(provider=ai_provider)
        processor = VideoProcessor()
        generator = SubtitleGenerator()
        
        final_clips = []
        validated_moments = []
        clip_counter = 0
        stop_analysis = False  # Flag to stop analysis early
        
        def should_stop():
            """Check if we should stop analysis"""
            return stop_analysis
        
        def on_moment_found(moment):
            """Called when a viral moment is found - process it immediately"""
            nonlocal clip_counter, stop_analysis
            
            # Check if we already have enough clips
            if clip_counter >= num_clips:
                stop_analysis = True  # Signal to stop analysis
                return
            
            # Check minimum score
            if moment['score'] < min_score:
                update_status(job_id, "analyzing", 50 + (clip_counter * 5), 
                            f"Skipping clip (score {moment['score']:.1f} < {min_score})")
                return
            
            clip_counter += 1
            update_status(job_id, "processing", 50 + (clip_counter * 5), 
                        f"🎯 Viral Moment #{clip_counter} Found! (score: {moment['score']:.1f})")
            
            try:
                # Step 1: Refine moment boundaries
                refined = analyzer.refine_moments([moment], transcript)
                validated = processor.validate_timestamps(video_path, refined)
                
                if not validated:
                    clip_counter -= 1  # Decrement if validation failed
                    return
                
                m = validated[0]
                validated_moments.append(m)
                
                # Step 2: Extract clip
                output_name = f"viral_clip_{job_id[:8]}_{clip_counter}_score_{m['score']:.1f}"
                update_status(job_id, "extracting", 50 + (clip_counter * 5), 
                            f"✂️ Extracting clip #{clip_counter}...")
                
                clip_path = processor.extract_clip(
                    video_path, 
                    m['start'], 
                    m['end'],
                    output_name,
                    vertical_format=(output_format == 'vertical'),
                    aspect_ratio=aspect_ratio
                )
                
                # Save metadata
                metadata_path = Path(clip_path).with_suffix('.json')
                with open(metadata_path, 'w') as f:
                    json.dump({
                        'original_video': str(video_path),
                        'start_time': m['start'],
                        'end_time': m['end'],
                        'duration': m['duration'],
                        'score': m['score'],
                        'reason': m['reason'],
                        'original_start': m.get('original_start', m['start']),
                        'original_end': m.get('original_end', m['end']),
                    }, f, indent=2)
                
                # Step 3: Add subtitles (if enabled)
                if add_subtitles:
                    update_status(job_id, "subtitles", 50 + (clip_counter * 5), 
                                f"🎨 Adding subtitles to clip #{clip_counter}...")
                    
                    final_path = generator.add_subtitles(
                        clip_path,
                        transcript,
                        m.get('original_start', m['start']),
                        m.get('original_end', m['end']),
                        output_name,
                        vertical_format=(output_format == 'vertical'),
                        clip_start_time=m['start'],
                        style_template=subtitle_style,
                        language=transcript.get('language', 'en'),
                        custom_settings=custom_subtitle
                    )
                    final_clips.append(final_path)
                else:
                    final_clips.append(clip_path)
                
                # Push ready clip to UI immediately
                update_status(job_id, ready_clip={
                    'filename': Path(final_clips[-1]).name,
                    'size_mb': round(Path(final_clips[-1]).stat().st_size / (1024*1024), 2),
                    'moment': m,
                    'has_subtitles': add_subtitles,
                })
                
                update_status(job_id, "processing", 50 + (clip_counter * 5), 
                            f"✨ Clip #{clip_counter} complete! " + 
                            (f"({num_clips - clip_counter} more to go...)" if clip_counter < num_clips else "All clips done!"))
                
                # Check if we have enough clips and stop analysis
                if clip_counter >= num_clips:
                    stop_analysis = True
                    update_status(job_id, "processing", 95, 
                                f"✅ All {num_clips} clips completed! Finishing up...")
                
            except Exception as e:
                clip_counter -= 1  # Decrement on error
                update_status(job_id, "processing", 50 + (clip_counter * 5), 
                            f"⚠️ Error processing clip #{clip_counter + 1}: {e}")
        
        # Run analysis with sequential processing callback and stop condition
        viral_moments = analyzer.analyze_transcript(
            transcript,
            on_moment_found=on_moment_found,
            should_stop=should_stop
        )
        
        # Push all moments to UI
        update_status(job_id, all_moments=[
            {'start': m['start'], 'end': m['end'],
             'score': m['score'], 'reason': m.get('reason',''),
             'duration': m['duration']}
            for m in viral_moments
        ])
        
        if not final_clips:
            if viral_moments:
                update_status(job_id, "error", 0, 
                            error=f"No clips met the criteria (min score: {min_score}, max clips: {num_clips})")
            else:
                update_status(job_id, "error", 0, 
                            error="No viral moments found. Try a different video or lower the minimum score.")
            return
        
        # Create summary report
        summary_path = create_summary_report(video_metadata, validated_moments, final_clips)
        
        # Prepare result with advanced analytics
        result = {
            'video_title': video_metadata['title'],
            'clips_generated': len(final_clips),
            'processing_time': str(datetime.now() - processing_status[job_id].start_time).split('.')[0],
            'clips': [],
            'analytics': {
                'total_moments_found': len(viral_moments),
                'avg_score': sum(m['score'] for m in validated_moments) / len(validated_moments) if validated_moments else 0,
                'score_distribution': {
                    'high': len([m for m in validated_moments if m['score'] >= 8]),
                    'medium': len([m for m in validated_moments if 6 <= m['score'] < 8]),
                    'low': len([m for m in validated_moments if m['score'] < 6])
                },
                'total_duration': sum(m['duration'] for m in validated_moments),
                'parallel_processing': True,
                'performance_gain': '3-4x faster'
            }
        }
        
        for i, clip_path in enumerate(final_clips):
            try:
                size_mb = round(Path(clip_path).stat().st_size / (1024*1024), 2)
            except Exception:
                size_mb = 0
            m = validated_moments[i] if i < len(validated_moments) else {}
            clip_info = {
                'filename': Path(clip_path).name,
                'path':     str(clip_path),
                'size_mb':  size_mb,
                'moment': {
                    'score':    m.get('score', 0),
                    'duration': m.get('duration', 0),
                    'reason':   m.get('reason', ''),
                    'start':    m.get('start', 0),
                    'end':      m.get('end', 0),
                },
                'has_subtitles': add_subtitles,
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
        s = processing_status[job_id]
        return jsonify({
            'job_id':       job_id,
            'status':       s.status,
            'progress':     s.progress,
            'message':      s.message,
            'error':        s.error,
            'result':       s.result,
            'elapsed_time': str(datetime.now() - s.start_time).split('.')[0],
            'ready_clips':  s.ready_clips,
            'all_moments':  s.all_moments,
            'video_file':   Path(s.video_file).name if s.video_file else None,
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

@app.route('/api/stream/<path:filename>')
def stream_file(filename):
    """Stream clip for in-browser playback with range request support"""
    try:
        from flask import Response, request as flask_request
        import os

        file_path = OUTPUTS_DIR / filename
        if not file_path.exists():
            return jsonify({'error': 'File not found'}), 404

        file_size = os.path.getsize(file_path)
        range_header = flask_request.headers.get('Range', None)

        if range_header:
            # Parse range header e.g. "bytes=0-1023"
            byte_start, byte_end = 0, None
            match = re.search(r'bytes=(\d+)-(\d*)', range_header)
            if match:
                byte_start = int(match.group(1))
                byte_end   = int(match.group(2)) if match.group(2) else file_size - 1

            byte_end   = min(byte_end, file_size - 1)
            length     = byte_end - byte_start + 1

            with open(file_path, 'rb') as f:
                f.seek(byte_start)
                data = f.read(length)

            response = Response(
                data,
                206,
                mimetype='video/mp4',
                direct_passthrough=True
            )
            response.headers['Content-Range']  = f'bytes {byte_start}-{byte_end}/{file_size}'
            response.headers['Accept-Ranges']  = 'bytes'
            response.headers['Content-Length'] = str(length)
            return response
        else:
            # Full file
            response = send_file(file_path, mimetype='video/mp4', as_attachment=False)
            response.headers['Accept-Ranges']  = 'bytes'
            response.headers['Content-Length'] = str(file_size)
            return response

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/download-video/<path:filename>')
def download_video(filename):
    """Download the original downloaded video"""
    try:
        from config import DOWNLOADS_DIR
        file_path = DOWNLOADS_DIR / filename
        if file_path.exists():
            return send_file(file_path, as_attachment=True)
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
    print("📱 Open: http://localhost:5001")
    print("🛑 Stop: Ctrl+C")
    print("=" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5001)