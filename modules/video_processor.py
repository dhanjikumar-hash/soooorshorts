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
        Sample frames from the clip and return the average face center
        as (x_ratio, y_ratio) — both in range [0, 1] relative to frame size.
        Returns None if no face found (fallback to center crop).
        """
        try:
            cap = cv2.VideoCapture(str(video_path))
            if not cap.isOpened():
                return None

            fps = cap.get(cv2.CAP_PROP_FPS) or 25
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            vid_width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            vid_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            # Sample up to 6 frames spread across the clip
            start_frame = int(start_time * fps)
            end_frame   = min(start_frame + int(duration * fps), total_frames - 1)
            sample_count = min(6, max(1, end_frame - start_frame))
            sample_frames = [
                start_frame + int(i * (end_frame - start_frame) / sample_count)
                for i in range(sample_count)
            ]

            face_cascade = _get_face_cascade()
            cx_list, cy_list = [], []

            for frame_idx in sample_frames:
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ret, frame = cap.read()
                if not ret:
                    continue

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=1.1,
                    minNeighbors=4,
                    minSize=(40, 40)
                )

                if len(faces) > 0:
                    # Pick the largest face (most prominent speaker)
                    largest = max(faces, key=lambda f: f[2] * f[3])
                    x, y, w, h = largest
                    cx_list.append((x + w / 2) / vid_width)
                    cy_list.append((y + h / 2) / vid_height)

            cap.release()

            if not cx_list:
                return None  # No face found → use center crop

            avg_cx = float(np.mean(cx_list))
            avg_cy = float(np.mean(cy_list))
            print(f"   🎯 Face detected at ({avg_cx:.2f}, {avg_cy:.2f}) — using smart crop")
            return avg_cx, avg_cy

        except Exception as e:
            print(f"   ⚠️  Face detection failed: {e} — falling back to center crop")
            return None

    def _compute_crop(self, width: int, height: int,
                      face_center: Optional[Tuple[float, float]]) -> Tuple[int, int, int, int]:
        """
        Compute (new_width, new_height, x_offset, y_offset) for a 9:16 crop.
        Uses face_center when available, otherwise centers the crop.
        """
        target_aspect = 9 / 16
        current_aspect = width / height

        if current_aspect > target_aspect:
            # Landscape → crop width
            new_width  = int(height * target_aspect)
            new_height = height
            if face_center:
                cx_px = int(face_center[0] * width)
                x_offset = cx_px - new_width // 2
                # Clamp so crop stays inside frame
                x_offset = max(0, min(x_offset, width - new_width))
            else:
                x_offset = (width - new_width) // 2
            y_offset = 0
        else:
            # Portrait / square → crop height
            new_width  = width
            new_height = int(width / target_aspect)
            x_offset   = 0
            if face_center:
                cy_px = int(face_center[1] * height)
                y_offset = cy_px - new_height // 2
                y_offset = max(0, min(y_offset, height - new_height))
            else:
                y_offset = (height - new_height) // 2

        return new_width, new_height, x_offset, y_offset
        
    def extract_clip(self, video_path: str, start_time: float, end_time: float, 
                    output_name: Optional[str] = None, vertical_format: bool = True) -> str:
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
                    width, height, face_center
                )

                if face_center:
                    print(f"   ✅ Smart face-crop: offset=({x_offset},{y_offset}) size={new_width}x{new_height}")
                else:
                    print(f"   ℹ️  Center crop (no face): offset=({x_offset},{y_offset})")

                video = input_stream.video
                audio = input_stream.audio
                video = ffmpeg.filter(video, 'crop', new_width, new_height, x_offset, y_offset)
                video = ffmpeg.filter(video, 'scale', 1080, 1920)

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
