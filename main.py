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
        print("🔄 Sequential mode: Each clip will be completed before finding the next one\n")
        
        analyzer = ViralMomentAnalyzer(provider=args.provider)
        processor = VideoProcessor()
        generator = SubtitleGenerator()
        
        if args.output_dir:
            generator.output_dir = Path(args.output_dir)
            generator.output_dir.mkdir(exist_ok=True)
        
        # Sequential processing: find → extract → subtitle → repeat
        final_clips = []
        validated_moments = []
        clip_counter = 0
        
        def on_moment_found(moment):
            """Called when a viral moment is found - process it immediately"""
            nonlocal clip_counter
            
            # Check if we already have enough clips
            if clip_counter >= args.clips:
                return
            
            # Check minimum score
            if moment['score'] < args.min_score:
                print(f"⏭️  Skipping clip (score {moment['score']:.1f} < {args.min_score})")
                return
            
            clip_counter += 1
            print(f"\n{'='*60}")
            print(f"🎯 Viral Moment #{clip_counter} Found!")
            print(f"   Score: {moment['score']:.1f}/10")
            print(f"   Reason: {moment['reason'][:80]}...")
            print(f"{'='*60}")
            
            try:
                # Step 1: Refine moment boundaries
                print(f"📐 Refining clip boundaries...")
                refined = analyzer.refine_moments([moment], transcript)
                validated = processor.validate_timestamps(video_path, refined)
                
                if not validated:
                    print(f"⚠️  Clip validation failed, skipping...")
                    return
                
                m = validated[0]
                validated_moments.append(m)
                
                # Step 2: Extract clip
                output_name = f"viral_clip_{clip_counter}_score_{m['score']:.1f}"
                print(f"✂️  Extracting clip ({m['duration']:.1f}s)...")
                
                clip_path = processor.extract_clip(
                    video_path, 
                    m['start'], 
                    m['end'],
                    output_name,
                    vertical_format=(args.format == 'vertical')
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
                
                print(f"✅ Clip extracted: {Path(clip_path).name}")
                
                # Step 3: Add subtitles (if enabled)
                if not args.no_subtitles:
                    print(f"🎨 Adding subtitles (style: {args.subtitle_style})...")
                    
                    final_path = generator.add_subtitles(
                        clip_path,
                        transcript,
                        m.get('original_start', m['start']),
                        m.get('original_end', m['end']),
                        output_name,
                        vertical_format=(args.format == 'vertical'),
                        clip_start_time=m['start'],
                        style_template=args.subtitle_style,
                        language=transcript.get('language', 'en')
                    )
                    
                    print(f"✅ Subtitles added: {Path(final_path).name}")
                    final_clips.append(final_path)
                else:
                    final_clips.append(clip_path)
                
                print(f"✨ Clip #{clip_counter} complete! Moving to next moment...\n")
                
            except Exception as e:
                print(f"❌ Error processing clip #{clip_counter}: {e}")
                import traceback
                traceback.print_exc()
        
        # Run analysis with sequential processing callback
        viral_moments = analyzer.analyze_transcript(
            transcript,
            on_moment_found=on_moment_found
        )
        
        if not final_clips:
            print("\n❌ No viral clips were created.")
            if viral_moments:
                print(f"Found {len(viral_moments)} moments but none met the criteria:")
                print(f"  - Minimum score: {args.min_score}/10")
                print(f"  - Maximum clips: {args.clips}")
                print("\nTop moments found:")
                for i, m in enumerate(viral_moments[:3], 1):
                    print(f"  {i}. Score {m['score']:.1f}: {m['reason'][:60]}...")
            else:
                print("No viral moments found in the video.")
            sys.exit(0)
        
        print(f"\n{'='*60}")
        print(f"🎉 All clips processed successfully!")
        print(f"{'='*60}")
        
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
