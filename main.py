#!/usr/bin/env python3

import argparse
import sys
import threading
from pathlib import Path
from typing import List, Optional
import json

from modules.downloader import YouTubeDownloader
from modules.transcriber import VideoTranscriber
from modules.analyzer import ViralMomentAnalyzer
from modules.video_processor import VideoProcessor
from modules.subtitle_generator import SubtitleGenerator
from utils.helpers import (
    check_dependencies, 
    select_moments, 
    estimate_processing_time,
    create_summary_report,
    format_time,
    ProgressBar
)
from config import VIDEO_QUALITY, DEFAULT_NUM_CLIPS


def main():
    parser = argparse.ArgumentParser(
        description="YouTube Video Viral Moment Extractor - Automatically extract viral moments with animated subtitles",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --url "https://youtube.com/watch?v=..." 
  python main.py --url "https://youtube.com/watch?v=..." --quality 1080p --clips 3
  python main.py --url "https://youtube.com/watch?v=..." --no-subtitles
  python main.py --file "path/to/video.mp4" --clips 5
        """
    )
    
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--url', type=str, help='YouTube video URL')
    input_group.add_argument('--file', type=str, help='Local video file path')
    
    parser.add_argument('--quality', type=str, default=VIDEO_QUALITY, 
                       choices=['360p', '480p', '720p', '1080p'],
                       help='Video download quality (default: %(default)s)')
    parser.add_argument('--clips', type=int, default=DEFAULT_NUM_CLIPS,
                       help='Maximum number of clips to generate (default: %(default)s)')
    parser.add_argument('--no-subtitles', action='store_true',
                       help='Skip adding subtitles to clips')
    parser.add_argument('--force-transcribe', action='store_true',
                       help='Force re-transcription even if transcript exists')
    parser.add_argument('--output-dir', type=str,
                       help='Custom output directory for clips')
    parser.add_argument('--format', type=str, default='vertical',
                       choices=['vertical', 'horizontal'],
                       help='Output format: vertical (9:16) for social media or horizontal (16:9) (default: vertical)')
    parser.add_argument('--subtitle-style', type=str, default='Classic',
                       choices=['Classic', 'Bold Yellow', 'Submagic Yellow', 'Minimal', 'TikTok Style', 'Neon', 'Ultra Bold', 'Viral Bold'],
                       help='Subtitle style template (default: Classic)')
    parser.add_argument('--min-score', type=float, default=7.0,
                       help='Minimum virality score (0-10) to extract clips (default: %(default)s)')
    parser.add_argument('--provider', type=str, default='ollama',
                       choices=['ollama', 'openai', 'anthropic'],
                       help='AI provider for viral detection (default: %(default)s)')
    
    args = parser.parse_args()
    
    print("\n🎬 YouTube Video Viral Moment Extractor")
    print("=" * 50)
    
    if not check_dependencies(provider=args.provider):
        print("\n❌ Please install missing dependencies and try again.")
        sys.exit(1)
    
    try:
        if args.url:
            print(f"\n📥 Downloading video from YouTube...")
            downloader = YouTubeDownloader()
            video_metadata = downloader.download(args.url, args.quality)
            video_path = video_metadata['filepath']
            print(f"✅ Downloaded: {video_metadata['title']}")
        else:
            video_path = args.file
            if not Path(video_path).exists():
                raise FileNotFoundError(f"Video file not found: {video_path}")
            
            processor = VideoProcessor()
            video_info = processor.get_video_info(video_path)
            video_metadata = {
                'title': Path(video_path).stem,
                'duration': video_info['duration'],
                'filepath': video_path,
                'url': 'Local file'
            }
            print(f"✅ Using local file: {Path(video_path).name}")
        
        print(f"\n🎧 Transcribing audio with Whisper...")
        print(f"Estimated time: {format_time(video_metadata['duration'] * 0.3)}")
        
        transcriber = VideoTranscriber()
        transcript = transcriber.transcribe(video_path, force=args.force_transcribe)
        print(f"✅ Transcription complete: {len(transcript['segments'])} segments")
        
        print(f"\n🤖 Analyzing transcript for viral moments (provider: {args.provider})...")
        analyzer = ViralMomentAnalyzer(provider=args.provider)

        # --- Streaming pipeline setup ---
        processor_stream = VideoProcessor()
        stream_lock = threading.Lock()
        streamed_clips = []          # clips extracted while analysis still runs
        clip_counter = [0]

        def on_moment_found(moment):
            """Called immediately when a chunk scores above threshold."""
            with stream_lock:
                clip_counter[0] += 1
                idx = clip_counter[0]

            print(f"\n🚀 [Streaming] Clip {idx} queued (score {moment['score']:.1f}) — extracting now...")
            try:
                refined = analyzer.refine_moments([moment], transcript)
                validated = processor_stream.validate_timestamps(video_path, refined)
                if not validated:
                    return
                m = validated[0]
                output_name = f"viral_clip_{idx}_score_{m['score']:.1f}"
                clip_path = processor_stream.extract_clip(
                    video_path, m['start'], m['end'],
                    output_name,
                    vertical_format=(args.format == 'vertical')
                )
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
                with stream_lock:
                    streamed_clips.append((clip_path, m))
                print(f"✅ [Streaming] Clip {idx} ready: {Path(clip_path).name}")
            except Exception as e:
                print(f"⚠️  [Streaming] Clip {idx} failed: {e}")

        # Run analysis — clips are extracted in background as each chunk qualifies
        viral_moments = analyzer.analyze_transcript(
            transcript,
            on_moment_found=on_moment_found
        )
        
        if not viral_moments:
            if streamed_clips:
                print(f"\n⚠️  Analysis threshold not met but {len(streamed_clips)} clips were streamed.")
            else:
                print("\n❌ No viral moments found with sufficient score.")
                print("Try a different video or adjust the viral score threshold.")
                sys.exit(0)

        print(f"✅ Found {len(viral_moments)} potential viral moments!")

        # Use streamed clips (already extracted during analysis)
        with stream_lock:
            clip_paths   = [c[0] for c in streamed_clips]
            validated_moments = [c[1] for c in streamed_clips]

        # If we need more clips than were streamed, top up from remaining moments
        if len(clip_paths) < args.clips:
            already_streamed_starts = {m['start'] for m in validated_moments}
            remaining = [
                m for m in viral_moments
                if m['start'] not in already_streamed_starts
                   and m['score'] >= args.min_score
            ]
            remaining = select_moments(remaining, args.clips - len(clip_paths))

            if remaining:
                print(f"\n✂️  Extracting {len(remaining)} additional clips...")
                processor_extra = VideoProcessor()
                extra_refined   = analyzer.refine_moments(remaining, transcript)
                extra_validated = processor_extra.validate_timestamps(video_path, extra_refined)

                def extra_progress(done, total):
                    print(f"Extra clips: {done}/{total}")

                extra_paths = processor_extra.extract_multiple_clips_parallel(
                    video_path, extra_validated, "viral_clip_extra", extra_progress
                )
                clip_paths.extend(extra_paths)
                validated_moments.extend(extra_validated)

        print(f"\n✅ Total clips ready: {len(clip_paths)}")
        
        # Filter by minimum score
        high_scoring_moments = [m for m in viral_moments if m['score'] >= args.min_score]
        
        if not high_scoring_moments:
            print(f"\n⚠️ No moments reached the minimum score of {args.min_score}/10.")
            print(f"Showing top {min(3, len(viral_moments))} moments instead:")
            high_scoring_moments = viral_moments[:min(3, len(viral_moments))]
        else:
            print(f"✅ {len(high_scoring_moments)} moments with score ≥ {args.min_score}/10")
        
        selected_moments = select_moments(high_scoring_moments, args.clips)
        
        if not selected_moments:
            print("\n❌ No moments selected.")
            sys.exit(0)
        
        print(f"\n✂️  Extracting {len(selected_moments)} clips...")
        processor = VideoProcessor()
        
        refined_moments = analyzer.refine_moments(selected_moments, transcript)
        validated_moments = processor.validate_timestamps(video_path, refined_moments)
        
        # Use parallel clip extraction for faster processing
        print(f"🚀 Using parallel processing ({min(len(validated_moments), 4)} workers)")
        
        def progress_callback(completed, total):
            progress_percent = (completed / total) * 100
            print(f"Progress: {completed}/{total} clips ({progress_percent:.1f}%)")
        
        # Extract all clips in parallel
        clip_paths = processor.extract_multiple_clips_parallel(
            video_path, 
            validated_moments, 
            "viral_clip",
            progress_callback
        )
        
        print(f"✅ Extracted {len(clip_paths)} clips successfully!")
        
        if not args.no_subtitles and clip_paths:
            print(f"\n🎨 Adding animated subtitles to clips in parallel...")
            generator = SubtitleGenerator()
            
            if args.output_dir:
                generator.output_dir = Path(args.output_dir)
                generator.output_dir.mkdir(exist_ok=True)
            
            # Prepare metadata for parallel processing
            metadata_list = []
            for clip_path in clip_paths:
                try:
                    metadata_path = Path(clip_path).with_suffix('.json')
                    with open(metadata_path, 'r') as f:
                        metadata = json.load(f)
                    metadata_list.append(metadata)
                except Exception as e:
                    print(f"Warning: Could not load metadata for {clip_path}: {e}")
                    metadata_list.append({})
            
            # Use parallel subtitle processing
            print(f"🚀 Using parallel subtitle processing ({min(len(clip_paths), 2)} workers)")
            
            def subtitle_progress_callback(completed, total):
                progress_percent = (completed / total) * 100
                print(f"Subtitle Progress: {completed}/{total} clips ({progress_percent:.1f}%)")
            
            final_clips = SubtitleGenerator.process_clip_subtitles_batch(
                clip_paths,
                transcript,
                metadata_list,
                args.subtitle_style,
                subtitle_progress_callback
            )
            
            print(f"✅ Added subtitles to {len(final_clips)} clips!")
        else:
            final_clips = clip_paths
        
        summary_path = create_summary_report(video_metadata, validated_moments, final_clips)
        
        print("\n🎉 Processing complete!")
        print(f"📁 Output directory: {Path(final_clips[0]).parent if final_clips else 'outputs/'}")
        print(f"📊 Generated {len(final_clips)} viral clips")
        
        if final_clips:
            print("\n📹 Generated clips:")
            for i, clip in enumerate(final_clips):
                print(f"   {i+1}. {Path(clip).name}")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Process interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
