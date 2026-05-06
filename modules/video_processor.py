import ffmpeg
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import time

from config import OUTPUTS_DIR, VIDEO_CODEC, AUDIO_CODEC, CLIP_BUFFER_SECONDS, MAX_PARALLEL_CLIPS
from utils.video_metadata import get_video_info as load_video_info

# Load OpenCV face detector (built-in, no extra install needed)
_FACE_CASCADE = None

def _get_face_cascade():
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        _FACE_CASCADE = cv2.CascadeClassifier(cascade_path)
    return _FACE_CASCADE


class VideoProcessor:
    def __init__(self, output_dir: Path = OUTPUTS_DIR):
        self.output_dir = output_dir
        self.output_dir.mkdir(exist_ok=True)

    def detect_face_center(self, video_path: str, start_time: float, duration: float) -> Optional[Tuple[float, float]]:
        """
        Enhanced face detection with multiple cascades and better tracking.
        Extract frames via FFmpeg, run improved OpenCV face detection,
        return weighted average face center as (x_ratio, y_ratio).
        Returns None if no face found → fallback to center crop.
        """
        import subprocess
        import tempfile
        import os

        try:
            face_cascade = _get_face_cascade()
            if face_cascade.empty():
                return None

            # Load profile face cascade for better side-view detection
            profile_cascade_path = cv2.data.haarcascades + 'haarcascade_profileface.xml'
            profile_cascade = cv2.CascadeClassifier(profile_cascade_path)

            # Find FFmpeg binary
            ffmpeg_bin = None
            for candidate in ['ffmpeg',
                               '/usr/local/opt/ffmpeg/bin/ffmpeg',
                               '/opt/homebrew/bin/ffmpeg',
                               '/usr/bin/ffmpeg']:
                try:
                    subprocess.run([candidate, '-version'],
                                   capture_output=True, timeout=3)
                    ffmpeg_bin = candidate
                    break
                except FileNotFoundError:
                    continue

            if ffmpeg_bin is None:
                print("   ⚠️  FFmpeg not found for face detection — using center crop")
                return None

            # Sample more frames for better accuracy (up to 8 frames)
            sample_count = min(8, max(3, int(duration * 0.5)))
            timestamps = [
                start_time + (i + 0.5) * duration / sample_count
                for i in range(sample_count)
            ]

            face_detections = []  # Store (cx, cy, confidence_score)

            for ts in timestamps:
                tmp = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
                tmp.close()

                try:
                    result = subprocess.run(
                        [ffmpeg_bin, '-y',
                         '-ss', str(ts),
                         '-i', video_path,
                         '-vframes', '1',
                         '-q:v', '2',
                         tmp.name],
                        capture_output=True, timeout=10
                    )
                except Exception:
                    if os.path.exists(tmp.name):
                        os.unlink(tmp.name)
                    continue

                if not os.path.exists(tmp.name) or os.path.getsize(tmp.name) == 0:
                    if os.path.exists(tmp.name):
                        os.unlink(tmp.name)
                    continue

                frame = cv2.imread(tmp.name)
                os.unlink(tmp.name)

                if frame is None:
                    continue

                h, w = frame.shape[:2]
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                
                # Apply histogram equalization for better detection in varying lighting
                gray = cv2.equalizeHist(gray)

                # Try frontal face detection with multiple scale factors
                faces = []
                for scale_factor in [1.05, 1.1, 1.15]:
                    detected = face_cascade.detectMultiScale(
                        gray,
                        scaleFactor=scale_factor,
                        minNeighbors=5,
                        minSize=(max(40, int(w * 0.08)), max(40, int(h * 0.08))),
                        flags=cv2.CASCADE_SCALE_IMAGE
                    )
                    if len(detected) > 0:
                        faces = detected
                        break

                # If no frontal face, try profile detection
                if len(faces) == 0 and not profile_cascade.empty():
                    faces = profile_cascade.detectMultiScale(
                        gray,
                        scaleFactor=1.1,
                        minNeighbors=4,
                        minSize=(max(40, int(w * 0.08)), max(40, int(h * 0.08)))
                    )

                if len(faces) > 0:
                    # Find the largest face (most likely the speaker)
                    largest = max(faces, key=lambda f: f[2] * f[3])
                    x, y, fw, fh = largest
                    
                    # Calculate center
                    cx = (x + fw / 2) / w
                    cy = (y + fh / 2) / h
                    
                    # Calculate confidence based on face size (larger = more confident)
                    face_area = (fw * fh) / (w * h)
                    confidence = min(1.0, face_area * 10)  # Normalize
                    
                    face_detections.append((cx, cy, confidence))

            if not face_detections:
                return None

            # Use weighted average based on confidence scores
            total_weight = sum(conf for _, _, conf in face_detections)
            if total_weight == 0:
                return None
                
            weighted_cx = sum(cx * conf for cx, cy, conf in face_detections) / total_weight
            weighted_cy = sum(cy * conf for cx, cy, conf in face_detections) / total_weight
            
            # Filter outliers: remove detections too far from weighted average
            filtered_detections = []
            for cx, cy, conf in face_detections:
                distance = ((cx - weighted_cx) ** 2 + (cy - weighted_cy) ** 2) ** 0.5
                if distance < 0.2:  # Within 20% of frame
                    filtered_detections.append((cx, cy, conf))
            
            # Recalculate with filtered detections
            if filtered_detections:
                total_weight = sum(conf for _, _, conf in filtered_detections)
                avg_cx = sum(cx * conf for cx, cy, conf in filtered_detections) / total_weight
                avg_cy = sum(cy * conf for cx, cy, conf in filtered_detections) / total_weight
            else:
                avg_cx = weighted_cx
                avg_cy = weighted_cy

            print(f"   🎯 Face detected at ({avg_cx:.2f}, {avg_cy:.2f}) from {len(face_detections)} frames — smart crop active")
            return float(avg_cx), float(avg_cy)

        except Exception as e:
            print(f"   ⚠️  Face detection error: {e} — using center crop")
            return None

    def _compute_crop(self, width: int, height: int,
                      face_center: Optional[Tuple[float, float]],
                      aspect_ratio: str = "9:16") -> Tuple[int, int, int, int]:
        """
        Compute (new_width, new_height, x_offset, y_offset) for specified aspect ratio crop.
        Uses face_center when available, otherwise centers the crop.
        
        Supported aspect ratios:
        - "9:16" (vertical - TikTok, Reels, Shorts)
        - "1:1" (square - Instagram)
        - "4:5" (portrait - Instagram Feed)
        - "16:9" (horizontal - YouTube)
        """
        # Parse aspect ratio
        aspect_map = {
            "9:16": 9 / 16,
            "1:1": 1.0,
            "4:5": 4 / 5,
            "16:9": 16 / 9,
        }
        target_aspect = aspect_map.get(aspect_ratio, 9 / 16)
        current_aspect = width / height

        if current_aspect > target_aspect:
            # Landscape → crop width
            new_width  = int(height * target_aspect)
            new_height = height
            
            if face_center:
                # Center horizontally on face
                cx_px = int(face_center[0] * width)
                x_offset = cx_px - new_width // 2
                # Clamp so crop stays inside frame
                x_offset = max(0, min(x_offset, width - new_width))
            else:
                # Center crop
                x_offset = (width - new_width) // 2
            
            y_offset = 0
        else:
            # Portrait / square → crop height
            new_width  = width
            new_height = int(width / target_aspect)
            x_offset   = 0
            
            if face_center:
                # IMPROVED: Center vertically on face with bias towards upper body
                # Face should be in upper-middle portion (around 35-40% from top)
                cy_px = int(face_center[1] * height)
                
                # Target: face at 35% from top of cropped frame
                target_face_position = 0.35
                y_offset = cy_px - int(new_height * target_face_position)
                
                # Clamp to keep crop inside frame
                y_offset = max(0, min(y_offset, height - new_height))
                
                # Additional check: if face is too close to top, adjust
                if cy_px < new_height * 0.2:
                    # Face is very high, start from top
                    y_offset = 0
                elif cy_px > height - new_height * 0.3:
                    # Face is very low, align to bottom
                    y_offset = height - new_height
            else:
                # Center crop
                y_offset = (height - new_height) // 2

        return new_width, new_height, x_offset, y_offset
        
    def extract_clip(self, video_path: str, start_time: float, end_time: float, 
                    output_name: Optional[str] = None, vertical_format: bool = True,
                    aspect_ratio: str = "9:16") -> str:
        """
        Extract a clip from video with optional smart cropping.
        
        Args:
            video_path: Path to source video
            start_time: Start time in seconds
            end_time: End time in seconds
            output_name: Optional output filename (without extension)
            vertical_format: If True, apply cropping based on aspect_ratio
            aspect_ratio: Target aspect ratio ("9:16", "1:1", "4:5", "16:9")
        """
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")
        
        duration = end_time - start_time
        
        if output_name:
            output_filename = f"{output_name}.mp4"
        else:
            output_filename = f"{video_path.stem}_clip_{int(start_time)}_{int(end_time)}.mp4"
        
        output_path = self.output_dir / output_filename
        
        try:
            input_stream = ffmpeg.input(str(video_path), ss=start_time, t=duration)
            
            if vertical_format:
                video_info = load_video_info(str(video_path))
                width  = int(video_info['width'])
                height = int(video_info['height'])

                # --- Face detection for smart crop ---
                face_center = self.detect_face_center(str(video_path), start_time, duration)
                new_width, new_height, x_offset, y_offset = self._compute_crop(
                    width, height, face_center, aspect_ratio
                )

                if face_center:
                    print(f"   ✅ Smart face-crop ({aspect_ratio}): offset=({x_offset},{y_offset}) size={new_width}x{new_height}")
                else:
                    print(f"   ℹ️  Center crop ({aspect_ratio}, no face): offset=({x_offset},{y_offset})")

                video = input_stream.video
                audio = input_stream.audio
                video = ffmpeg.filter(video, 'crop', new_width, new_height, x_offset, y_offset)
                
                # Scale to standard sizes based on aspect ratio
                scale_map = {
                    "9:16": (1080, 1920),  # Vertical
                    "1:1": (1080, 1080),   # Square
                    "4:5": (1080, 1350),   # Portrait
                    "16:9": (1920, 1080),  # Horizontal
                }
                scale_w, scale_h = scale_map.get(aspect_ratio, (1080, 1920))
                video = ffmpeg.filter(video, 'scale', scale_w, scale_h)

                stream = ffmpeg.output(
                    video, audio,
                    str(output_path),
                    vcodec=VIDEO_CODEC,
                    acodec=AUDIO_CODEC,
                    preset='medium',
                    crf=23,
                    **{'b:a': '128k'}
                )
            else:
                stream = ffmpeg.output(
                    input_stream,
                    str(output_path),
                    vcodec=VIDEO_CODEC,
                    acodec=AUDIO_CODEC,
                    preset='medium',
                    crf=23,
                    **{'b:a': '128k'}
                )
            
            ffmpeg.run(stream, overwrite_output=True, quiet=True)
            
            if not output_path.exists():
                raise Exception("Output file was not created")
            
            return str(output_path)
            
        except ffmpeg.Error as e:
            error_msg = e.stderr.decode() if e.stderr else str(e)
            raise Exception(f"FFmpeg error: {error_msg}")
        except Exception as e:
            raise Exception(f"Error extracting clip: {str(e)}")
    
    def extract_multiple_clips(self, video_path: str, moments: List[Dict], 
                             prefix: str = "viral_clip") -> List[str]:
        """Extract multiple clips sequentially (old method)"""
        output_paths = []
        
        for i, moment in enumerate(moments):
            try:
                output_name = f"{prefix}_{i+1}_score_{moment['score']:.1f}"
                output_path = self.extract_clip(
                    video_path,
                    moment['start'],
                    moment['end'],
                    output_name
                )
                output_paths.append(output_path)
                
                metadata_path = Path(output_path).with_suffix('.json')
                import json
                with open(metadata_path, 'w') as f:
                    json.dump({
                        'original_video': str(video_path),
                        'start_time': moment['start'],
                        'end_time': moment['end'],
                        'duration': moment['duration'],
                        'score': moment['score'],
                        'reason': moment['reason'],
                        'text_preview': moment.get('text', '')
                    }, f, indent=2)
                    
            except Exception as e:
                # Failed to extract clip
                continue
        
        return output_paths
    
    def extract_multiple_clips_parallel(self, video_path: str, moments: List[Dict], 
                                      prefix: str = "viral_clip", 
                                      progress_callback=None) -> List[str]:
        """Extract multiple clips in parallel for faster processing"""
        output_paths = []
        completed_count = 0
        lock = threading.Lock()
        
        def extract_single_clip(i, moment):
            nonlocal completed_count
            try:
                output_name = f"{prefix}_{i+1}_score_{moment['score']:.1f}"
                output_path = self.extract_clip(
                    video_path,
                    moment['start'],
                    moment['end'],
                    output_name
                )
                
                # Save metadata
                metadata_path = Path(output_path).with_suffix('.json')
                import json
                with open(metadata_path, 'w') as f:
                    json.dump({
                        'original_video': str(video_path),
                        'start_time': moment['start'],
                        'end_time': moment['end'],
                        'duration': moment['duration'],
                        'score': moment['score'],
                        'reason': moment['reason'],
                        'text_preview': moment.get('text', ''),
                        'clip_index': i + 1
                    }, f, indent=2)
                
                with lock:
                    completed_count += 1
                    if progress_callback:
                        progress_callback(completed_count, len(moments))
                
                return output_path
                
            except Exception as e:
                print(f"Failed to extract clip {i+1}: {e}")
                with lock:
                    completed_count += 1
                    if progress_callback:
                        progress_callback(completed_count, len(moments))
                return None
        
        # Use ThreadPoolExecutor for parallel processing
        max_workers = min(MAX_PARALLEL_CLIPS, len(moments))
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all clip extraction tasks
            future_to_index = {
                executor.submit(extract_single_clip, i, moment): i 
                for i, moment in enumerate(moments)
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_index):
                result = future.result()
                if result:
                    output_paths.append(result)
        
        # Sort output paths by clip index to maintain order
        output_paths.sort(key=lambda x: int(Path(x).stem.split('_')[-1].split('.')[0]) if '_' in Path(x).stem else 0)
        
        return output_paths
    
    def get_video_info(self, video_path: str) -> Dict:
        try:
            return load_video_info(video_path)
        except Exception as e:
            raise Exception(f"Error getting video info: {str(e)}")
    
    def validate_timestamps(self, video_path: str, moments: List[Dict]) -> List[Dict]:
        video_info = self.get_video_info(video_path)
        video_duration = video_info['duration']
        
        valid_moments = []
        for moment in moments:
            if moment['start'] < 0:
                moment['start'] = 0
            if moment['end'] > video_duration:
                moment['end'] = video_duration
            
            if moment['start'] < moment['end']:
                moment['duration'] = moment['end'] - moment['start']
                valid_moments.append(moment)
            else:
                # Skip invalid moment
                pass
        
        return valid_moments


if __name__ == "__main__":
    processor = VideoProcessor()
    
    video_path = input("Enter video file path: ")
    start_time = float(input("Enter start time (seconds): "))
    end_time = float(input("Enter end time (seconds): "))
    
    try:
        output_path = processor.extract_clip(video_path, start_time, end_time)
        output_path = processor.extract_clip(video_path, start_time, end_time)
    except Exception as e:
        pass
