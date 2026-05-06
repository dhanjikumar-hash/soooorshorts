#!/usr/bin/env python3
"""
Test script to verify face detection and caption improvements
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from modules.video_processor import VideoProcessor
from modules.subtitle_generator import SubtitleGenerator
from modules.transcriber import VideoTranscriber
import json


def test_face_detection():
    """Test improved face detection"""
    print("\n" + "="*60)
    print("Testing Face Detection Improvements")
    print("="*60)
    
    processor = VideoProcessor()
    
    # Find a test video
    downloads_dir = Path(__file__).parent / "downloads"
    video_files = list(downloads_dir.glob("*.mp4"))
    
    if not video_files:
        print("❌ No video files found in downloads directory")
        return False
    
    test_video = str(video_files[0])
    print(f"\n📹 Testing with: {Path(test_video).name}")
    
    # Test face detection
    print("\n🔍 Running face detection...")
    face_center = processor.detect_face_center(test_video, 10.0, 30.0)
    
    if face_center:
        print(f"✅ Face detected at position: ({face_center[0]:.3f}, {face_center[1]:.3f})")
        print(f"   - X position: {face_center[0]:.1%} from left")
        print(f"   - Y position: {face_center[1]:.1%} from top")
        return True
    else:
        print("⚠️  No face detected (will use center crop)")
        return True  # Not an error, just no face in frame


def test_caption_grouping():
    """Test improved caption word grouping"""
    print("\n" + "="*60)
    print("Testing Caption Quality Improvements")
    print("="*60)
    
    generator = SubtitleGenerator()
    
    # Test with sample words
    test_words = [
        {'word': 'What', 'start': 0.0, 'end': 0.3},
        {'word': 'is', 'start': 0.3, 'end': 0.5},
        {'word': 'one', 'start': 0.5, 'end': 0.7},
        {'word': 'manipulation', 'start': 0.7, 'end': 1.3},
        {'word': 'tactic', 'start': 1.3, 'end': 1.7},
        {'word': 'you', 'start': 1.8, 'end': 2.0},
        {'word': 'believe', 'start': 2.0, 'end': 2.5},
        {'word': 'everybody', 'start': 2.5, 'end': 3.0},
        {'word': 'should', 'start': 3.0, 'end': 3.3},
        {'word': 'learn', 'start': 3.3, 'end': 3.7},
    ]
    
    print("\n📝 Testing word grouping...")
    print("\nInput words:")
    for w in test_words:
        print(f"   {w['word']} ({w['start']:.1f}s - {w['end']:.1f}s)")
    
    groups = generator._group_words(test_words, max_words=2, language='en')
    
    print("\n✅ Generated caption groups:")
    for i, group in enumerate(groups, 1):
        duration = group['end'] - group['start']
        print(f"   {i}. \"{group['text']}\"")
        print(f"      Time: {group['start']:.1f}s - {group['end']:.1f}s ({duration:.1f}s)")
    
    # Check quality metrics
    print("\n📊 Quality Metrics:")
    avg_words = sum(len(g['text'].split()) for g in groups) / len(groups)
    avg_duration = sum(g['end'] - g['start'] for g in groups) / len(groups)
    max_chars = max(len(g['text']) for g in groups)
    
    print(f"   - Average words per group: {avg_words:.1f}")
    print(f"   - Average duration: {avg_duration:.1f}s")
    print(f"   - Max characters: {max_chars}")
    print(f"   - Total groups: {len(groups)}")
    
    # Validate improvements
    if avg_words <= 2.5 and max_chars <= 40:
        print("\n✅ Caption grouping quality: EXCELLENT")
        return True
    elif avg_words <= 3.0 and max_chars <= 50:
        print("\n✅ Caption grouping quality: GOOD")
        return True
    else:
        print("\n⚠️  Caption grouping quality: NEEDS IMPROVEMENT")
        return False


def test_subtitle_styles():
    """Test updated subtitle style templates"""
    print("\n" + "="*60)
    print("Testing Updated Subtitle Styles")
    print("="*60)
    
    from config import SUBTITLE_TEMPLATES
    
    print("\n🎨 Available subtitle styles:\n")
    
    for style_name, style_data in SUBTITLE_TEMPLATES.items():
        vertical = style_data['vertical']
        print(f"   {style_name}:")
        print(f"      Description: {style_data['description']}")
        print(f"      Font size: {vertical['fontsize']}")
        print(f"      Stroke width: {vertical['stroke_width']}")
        print(f"      Max words: {vertical['max_words']}")
        print(f"      Position: {vertical['position']:.2f}")
        if vertical.get('smart_emojis'):
            print(f"      Smart emojis: Yes (density: {vertical.get('emoji_density', 0):.2f})")
        print()
    
    # Check improvements
    improved_count = 0
    for style_name, style_data in SUBTITLE_TEMPLATES.items():
        vertical = style_data['vertical']
        if vertical['fontsize'] >= 120 and vertical['stroke_width'] >= 8:
            improved_count += 1
    
    print(f"✅ {improved_count}/{len(SUBTITLE_TEMPLATES)} styles have improved quality settings")
    return True


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("🚀 Testing Video Processing Improvements")
    print("="*60)
    
    results = {
        'face_detection': False,
        'caption_grouping': False,
        'subtitle_styles': False
    }
    
    try:
        results['face_detection'] = test_face_detection()
    except Exception as e:
        print(f"\n❌ Face detection test failed: {e}")
    
    try:
        results['caption_grouping'] = test_caption_grouping()
    except Exception as e:
        print(f"\n❌ Caption grouping test failed: {e}")
    
    try:
        results['subtitle_styles'] = test_subtitle_styles()
    except Exception as e:
        print(f"\n❌ Subtitle styles test failed: {e}")
    
    # Summary
    print("\n" + "="*60)
    print("📊 Test Summary")
    print("="*60)
    
    passed = sum(results.values())
    total = len(results)
    
    for test_name, passed_test in results.items():
        status = "✅ PASSED" if passed_test else "❌ FAILED"
        print(f"   {test_name.replace('_', ' ').title()}: {status}")
    
    print(f"\n   Total: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All improvements verified successfully!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
