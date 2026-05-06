import ffmpeg
from pathlib import Path
from typing import List, Dict, Optional
import tempfile
import os
import re
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import threading
import multiprocessing

from config import SUBTITLE_STYLE, VERTICAL_SUBTITLE_STYLE, OUTPUTS_DIR, SUBTITLE_TEMPLATES, MAX_PARALLEL_SUBTITLES
from modules.transcriber import VideoTranscriber
from utils.video_metadata import get_video_info


class SubtitleGenerator:
    # FFmpeg/libass on many systems fails to render modern color emojis.
    # We map them to symbol glyphs that reliably render in ASS subtitles.
    EMOJI_ASS_FALLBACKS = {
        "🔥": ("⚡", "Apple Symbols"),
        "💰": ("$", None),
        "😂": ("☺", "Apple Symbols"),
        "🤯": ("⚠", "Apple Symbols"),
        "💡": ("☀", "Apple Symbols"),
        "🚀": ("▶", "Apple Symbols"),
        "⚠": ("⚠", "Apple Symbols"),
        "⚡": ("⚡", "Apple Symbols"),
        "❤": ("♥", None),
        "🤔": ("☯", "Apple Symbols"),
        "✅": ("✔", "Zapf Dingbats"),
        "❌": ("✖", "Zapf Dingbats"),
    }

    def __init__(self, output_dir: Path = OUTPUTS_DIR):
        self.output_dir = output_dir
        self.output_dir.mkdir(exist_ok=True)
        self.transcriber = VideoTranscriber()
        
    def add_subtitles(self, video_path: str, transcript: Dict,
                     start_time: float, end_time: float,
                     output_name: Optional[str] = None, vertical_format: bool = True,
                     clip_start_time: Optional[float] = None, style_template: str = "Classic",
                     language: str = "en", custom_settings: Optional[Dict] = None) -> str:
        """Subtitle generation using Pillow overlay (no libass required)"""
        import subprocess
        from PIL import Image, ImageDraw, ImageFont

        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        if output_name:
            output_filename = f"{output_name}_subtitled.mp4"
        else:
            output_filename = f"{video_path.stem}_subtitled.mp4"

        output_path = self.output_dir / output_filename

        # Find FFmpeg binary
        ffmpeg_bin = None
        for candidate in ['ffmpeg',
                           '/usr/local/opt/ffmpeg/bin/ffmpeg',
                           '/opt/homebrew/bin/ffmpeg',
                           '/usr/bin/ffmpeg']:
            try:
                subprocess.run([candidate, '-version'], capture_output=True, timeout=3)
                ffmpeg_bin = candidate
                break
            except FileNotFoundError:
                continue
        if not ffmpeg_bin:
            raise Exception("FFmpeg not found")

        try:
            video_info = get_video_info(str(video_path))
            duration    = float(video_info.get('duration', 0.0))
            video_width = int(video_info.get('width', 1080))
            video_height= int(video_info.get('height', 1920))
            fps         = float(video_info.get('fps', 25.0))

            # Get style settings
            if style_template in SUBTITLE_TEMPLATES:
                template      = SUBTITLE_TEMPLATES[style_template]
                style_settings= template['vertical'] if vertical_format else template['horizontal']
            else:
                style_settings= {
                    'fontsize': 100, 'color': (255,255,255),
                    'stroke_color': (0,0,0), 'stroke_width': 5,
                    'position': 0.7, 'max_words': 2
                }
            
            # Override with custom settings if provided
            if custom_settings:
                if 'font_name' in custom_settings:
                    style_settings['font_name'] = custom_settings['font_name']
                if 'font_size' in custom_settings:
                    style_settings['fontsize'] = custom_settings['font_size']
                if 'text_color' in custom_settings:
                    # Convert hex to RGB
                    hex_color = custom_settings['text_color'].lstrip('#')
                    style_settings['color'] = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
                if 'stroke_color' in custom_settings:
                    # Convert hex to RGB
                    hex_color = custom_settings['stroke_color'].lstrip('#')
                    style_settings['stroke_color'] = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
                if 'shadow_color' in custom_settings:
                    # Convert hex to RGB
                    hex_color = custom_settings['shadow_color'].lstrip('#')
                    style_settings['shadow_color'] = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
                if 'stroke_width' in custom_settings:
                    style_settings['stroke_width'] = custom_settings['stroke_width']
                if 'text_shadow' in custom_settings:
                    style_settings['text_shadow'] = custom_settings['text_shadow']
                if 'max_words' in custom_settings:
                    style_settings['max_words'] = custom_settings['max_words']
                if 'subtitle_position' in custom_settings:
                    style_settings['position'] = custom_settings['subtitle_position']

            video_offset = clip_start_time if clip_start_time is not None else start_time

            words = self.transcriber.get_words_in_range(
                transcript, video_offset, video_offset + duration
            )
            actual_language = transcript.get('language', language)
            max_words   = style_settings.get('max_words', 2)
            word_groups = self._group_words(words, max_words, actual_language)

            if style_settings.get('smart_emojis', False):
                word_groups = self._add_smart_emojis(
                    word_groups, language=actual_language,
                    density=float(style_settings.get('emoji_density', 0.4))
                )

            overlay_path = self._render_subtitle_overlay(
                word_groups, style_settings, video_width, video_height,
                duration, fps, video_offset, ffmpeg_bin
            )

            # Overlay subtitle video on top of clip
            # Use colorkey to make black transparent, then overlay
            cmd = [
                ffmpeg_bin, '-y',
                '-i', str(video_path),
                '-i', overlay_path,
                '-filter_complex',
                '[1:v]colorkey=0x000000:0.01:0.1[ck];[0:v][ck]overlay=0:0[v]',
                '-map', '[v]',
                '-map', '0:a',
                '-c:v', 'libx264',
                '-c:a', 'copy',
                '-preset', 'medium',
                '-crf', '20',
                str(output_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            os.unlink(overlay_path)

            if result.returncode != 0:
                raise Exception(f"FFmpeg overlay failed: {result.stderr[-300:]}")

            return str(output_path)

        except Exception as e:
            raise Exception(f"Error adding subtitles: {str(e)}")

    def _render_subtitle_overlay(self, word_groups: List[Dict], style_settings: Dict,
                                  width: int, height: int, duration: float, fps: float,
                                  video_offset: float, ffmpeg_bin: str) -> str:
        """Render high-quality subtitle text onto transparent frames with improved rendering."""
        import subprocess, tempfile, struct, zlib
        from PIL import Image, ImageDraw, ImageFont

        total_frames = max(1, int(duration * fps))
        fontsize     = int(style_settings.get('fontsize', 100) * height / 1920)
        text_color   = style_settings.get('color', (255, 255, 255))
        stroke_color = style_settings.get('stroke_color', (0, 0, 0))
        stroke_width = max(1, int(style_settings.get('stroke_width', 5) * height / 1920))
        y_pos        = float(style_settings.get('position', 0.7))
        
        # Shadow settings (new)
        shadow_color = style_settings.get('shadow_color', (0, 0, 0))
        shadow_spread = int(style_settings.get('text_shadow', 8) * height / 1920)

        # Try to load a high-quality bold font with anti-aliasing support
        font = None
        font_name = style_settings.get('font_name', 'Arial Bold')
        
        # Extended font library with multiple styles
        font_library = {
            'Arial Bold': [
                '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
                '/Library/Fonts/Arial Bold.ttf',
                'C:\\Windows\\Fonts\\arialbd.ttf',
            ],
            'Arial': [
                '/System/Library/Fonts/Supplemental/Arial.ttf',
                '/Library/Fonts/Arial.ttf',
                'C:\\Windows\\Fonts\\arial.ttf',
            ],
            'Impact': [
                '/System/Library/Fonts/Supplemental/Impact.ttf',
                '/Library/Fonts/Impact.ttf',
                'C:\\Windows\\Fonts\\impact.ttf',
            ],
            'Helvetica Bold': [
                '/System/Library/Fonts/Helvetica.ttc',
                '/System/Library/Fonts/HelveticaNeue.ttc',
            ],
            'Futura Bold': [
                '/System/Library/Fonts/Supplemental/Futura.ttc',
                '/Library/Fonts/Futura.ttc',
            ],
            'Montserrat Bold': [
                '/Library/Fonts/Montserrat-Bold.ttf',
                '/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf',
            ],
            'Bebas Neue': [
                '/Library/Fonts/BebasNeue-Regular.ttf',
                '/usr/share/fonts/truetype/bebas-neue/BebasNeue-Regular.ttf',
            ],
            'Oswald Bold': [
                '/Library/Fonts/Oswald-Bold.ttf',
                '/usr/share/fonts/truetype/oswald/Oswald-Bold.ttf',
            ],
        }
        
        # Try to load the requested font
        font_paths = font_library.get(font_name, [])
        
        # Add fallback fonts
        font_paths.extend([
            '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
            '/System/Library/Fonts/Supplemental/Arial.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
            '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
            'C:\\Windows\\Fonts\\arialbd.ttf',
            'C:\\Windows\\Fonts\\arial.ttf',
        ])
        
        for font_path in font_paths:
            try:
                font = ImageFont.truetype(font_path, fontsize)
                print(f"   ✓ Using font: {font_path}")
                break
            except Exception:
                continue
        
        if font is None:
            print("   ⚠️  No TrueType font found, using default font")
            font = ImageFont.load_default()

        # Build frame index → text mapping
        frame_text = {}
        for group in word_groups:
            g_start = group['start'] - video_offset
            g_end   = group['end']   - video_offset
            f_start = max(0, int(g_start * fps))
            f_end   = min(total_frames, int(g_end * fps) + 1)
            for f in range(f_start, f_end):
                frame_text[f] = group['text']

        # Write frames as PNG sequence to a temp dir
        tmp_dir = tempfile.mkdtemp()
        try:
            for frame_idx in range(total_frames):
                # Use RGB with black background (will be keyed out)
                img = Image.new('RGB', (width, height), (0, 0, 0))  # Black background
                text = frame_text.get(frame_idx)
                
                if text:
                    # Create a high-quality drawing context with anti-aliasing
                    # Use RGBA for better quality, then convert to RGB
                    temp_img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
                    draw = ImageDraw.Draw(temp_img)
                    
                    # Measure text with better accuracy
                    try:
                        bbox = draw.textbbox((0, 0), text, font=font)
                        tw = bbox[2] - bbox[0]
                        th = bbox[3] - bbox[1]
                    except AttributeError:
                        tw, th = draw.textsize(text, font=font)

                    # Center horizontally, position vertically based on y_pos
                    x = (width - tw) // 2
                    y = int(height * y_pos) - th // 2

                    # SHADOW LAYER (drawn first, behind everything)
                    if shadow_spread > 0:
                        shadow_layer = Image.new('RGBA', (width, height), (0, 0, 0, 0))
                        shadow_draw = ImageDraw.Draw(shadow_layer)
                        
                        # First: Draw strong center shadow for solid base
                        center_alpha = min(255, int(240 * (shadow_spread / 60)))  # Scale with spread
                        shadow_rgba_center = shadow_color + (center_alpha,)
                        shadow_draw.text(
                            (x, y),
                            text,
                            font=font,
                            fill=shadow_rgba_center
                        )
                        
                        # Then: Multi-layer shadow spreading outward from center
                        num_layers = max(4, int(shadow_spread / 2))
                        for layer in range(num_layers):
                            spread = int((layer + 1) * (shadow_spread / num_layers))
                            # Stronger alpha for bigger shadows
                            alpha = int(220 * (1 - (layer / num_layers)))
                            alpha = max(0, min(255, alpha))
                            shadow_rgba = shadow_color + (alpha,)
                            
                            # More directions for smoother spread on large shadows
                            num_directions = 16 if shadow_spread > 30 else 12
                            for angle in range(0, 360, 360 // num_directions):
                                import math
                                offset_x = int(spread * 0.7 * math.cos(math.radians(angle)))
                                offset_y = int(spread * math.sin(math.radians(angle)))
                                shadow_draw.text(
                                    (x + offset_x, y + offset_y),
                                    text,
                                    font=font,
                                    fill=shadow_rgba
                                )
                        
                        # Composite shadow layer
                        temp_img = Image.alpha_composite(temp_img, shadow_layer)

                    # IMPROVED STROKE RENDERING for smooth edges
                    if stroke_width > 0:
                        # Multi-pass stroke with alpha blending for smooth edges
                        # Create a separate layer for stroke
                        stroke_layer = Image.new('RGBA', (width, height), (0, 0, 0, 0))
                        stroke_draw = ImageDraw.Draw(stroke_layer)
                        
                        # Calculate stroke passes based on width
                        stroke_passes = int(stroke_width * 1.5)
                        
                        # Draw stroke with gradual falloff for smooth edges
                        for offset_x in range(-stroke_passes, stroke_passes + 1):
                            for offset_y in range(-stroke_passes, stroke_passes + 1):
                                if offset_x == 0 and offset_y == 0:
                                    continue
                                
                                # Calculate distance from center
                                distance = (offset_x**2 + offset_y**2) ** 0.5
                                
                                if distance <= stroke_width:
                                    # Calculate alpha based on distance for smooth falloff
                                    alpha = int(255 * (1 - (distance / (stroke_width + 1))))
                                    alpha = max(0, min(255, alpha))
                                    
                                    # Draw stroke with alpha
                                    stroke_rgba = stroke_color + (alpha,)
                                    stroke_draw.text(
                                        (x + offset_x, y + offset_y), 
                                        text, 
                                        font=font, 
                                        fill=stroke_rgba
                                    )
                        
                        # Composite stroke layer onto main image
                        temp_img = Image.alpha_composite(temp_img, stroke_layer)
                    
                    # Draw main text on top with full opacity
                    draw = ImageDraw.Draw(temp_img)
                    text_rgba = text_color + (255,)
                    draw.text((x, y), text, font=font, fill=text_rgba)
                    
                    # Convert RGBA to RGB with black background (for colorkey)
                    img.paste(temp_img, (0, 0), temp_img)

                # Save as PNG
                frame_path = os.path.join(tmp_dir, f'frame_{frame_idx:06d}.png')
                img.save(frame_path, 'PNG')

            # Encode PNG sequence to video with alpha channel
            overlay_file = tempfile.NamedTemporaryFile(suffix='_overlay.mp4', delete=False)
            overlay_file.close()

            # Use higher quality encoding for subtitles
            cmd = [
                ffmpeg_bin, '-y',
                '-framerate', str(fps),
                '-i', os.path.join(tmp_dir, 'frame_%06d.png'),
                '-c:v', 'libx264',
                '-preset', 'slow',  # Better quality
                '-crf', '15',  # Higher quality
                '-pix_fmt', 'yuv420p',
                '-vf', 'format=yuv420p',  # Ensure compatibility
                overlay_file.name
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise Exception(f"Overlay encode failed: {result.stderr[-200:]}")

            return overlay_file.name

        finally:
            # Clean up PNG frames
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)
    
    def _group_words(self, words: List[Dict], max_words: int = 3, language: str = "en") -> List[Dict]:
        """Enhanced word grouping for better readability and natural phrasing"""
        if not words:
            return []
        
        # Common short words that should be grouped with the next word
        if language == "fr":
            # French short words
            short_words = {
                'le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', 'à', 'au', 'aux',
                'et', 'ou', 'mais', 'donc', 'or', 'ni', 'car', 'que', 'qui', 'où',
                'ce', 'ces', 'cet', 'cette', 'mon', 'ma', 'mes', 'ton', 'ta', 'tes',
                'son', 'sa', 'ses', 'notre', 'nos', 'votre', 'vos', 'leur', 'leurs',
                'je', 'tu', 'il', 'elle', 'on', 'nous', 'vous', 'ils', 'elles',
                'me', 'te', 'se', 'ne', 'y', 'en', 'lui', 'leur',
                'est', 'sont', 'suis', 'es', 'êtes', 'sommes', 'ai', 'as', 'a',
                'ont', 'avons', 'avez', "j'ai", "c'est", "n'est", "qu'est",
                'd\'un', 'd\'une', 'l\'un', 'l\'une', 'jusqu\'à', 'qu\'il', 'qu\'elle'
            }
            # Words that should end a phrase
            phrase_enders = {'.', '!', '?', ',', ';'}
        else:
            # English short words
            short_words = {
                'the', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
                'and', 'or', 'but', 'is', 'are', 'was', 'were', 'be', 'been',
                'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
                'could', 'should', 'may', 'might', 'can', "can't", "don't",
                "won't", "isn't", "aren't", "wasn't", "weren't", "i'm", "you're",
                "he's", "she's", "it's", "we're", "they're", "i've", "you've",
                "we've", "they've", "i'll", "you'll", "he'll", "she'll", "we'll",
                'my', 'your', 'his', 'her', 'its', 'our', 'their', 'this', 'that',
                'these', 'those', 'so', 'if', 'as', 'by', 'up', 'out', 'just'
            }
            # Words that should end a phrase
            phrase_enders = {'.', '!', '?', ',', ';'}
        
        # Pre-merge apostrophe fragments (e.g. "l'" + "homme" → "l'homme")
        merged_words = []
        i = 0
        while i < len(words):
            w = dict(words[i])  # shallow copy
            clean = w['word'].strip()
            # If word ends with apostrophe and next word follows, merge them
            if clean.endswith("'") and i + 1 < len(words):
                nxt = words[i + 1]
                w['word'] = clean + nxt['word'].strip()
                w['end'] = nxt['end']
                merged_words.append(w)
                i += 2
                continue
            # If word is just an apostrophe or starts with one (e.g. "'homme")
            # and previous merged word ended with letter, merge back
            if clean.startswith("'") and merged_words:
                prev = merged_words[-1]
                prev['word'] = prev['word'].strip() + clean
                prev['end'] = w['end']
                i += 1
                continue
            merged_words.append(w)
            i += 1

        words = merged_words

        groups = []
        current_group = []
        current_start = None
        current_end = None

        for i, word in enumerate(words):
            word_text = word['word'].strip()
            word_lower = word_text.lower()
            
            # Remove punctuation for comparison but keep it in display
            word_clean = re.sub(r'[^\w\s\']', '', word_lower)

            # Start a new group if needed
            if current_start is None:
                current_start = word['start']

            # Clean word text - remove backslashes and extra spaces
            clean_word = word_text.replace('\\', '')

            current_group.append(clean_word)
            current_end = word['end']

            # Decide if we should continue grouping
            should_continue = False
            
            # Check for natural phrase breaks
            has_punctuation = any(p in word_text for p in phrase_enders)

            # Check if current word is a short word that should stay with next
            if i < len(words) - 1 and not has_punctuation:
                next_word = words[i + 1]
                next_word_lower = next_word['word'].strip().lower()
                next_word_clean = re.sub(r'[^\w\s\']', '', next_word_lower)
                time_gap = next_word['start'] - word['end']

                # Calculate total length if we add next word
                potential_text = ' '.join(current_group + [next_word['word'].strip()])
                potential_length = len(potential_text)

                # Continue if:
                # 1. Current word is a short word AND time gap is small
                # 2. OR current group is small AND next word would create natural phrase
                # 3. AND we haven't exceeded max_words
                # 4. AND total character count is reasonable
                if len(current_group) < max_words:
                    # Short word should stay with next
                    if word_clean in short_words and time_gap < 0.35:
                        should_continue = True
                    # Next word is short, keep together
                    elif next_word_clean in short_words and time_gap < 0.3:
                        should_continue = True
                    # Small gap and reasonable length
                    elif time_gap < 0.25 and potential_length < 35:
                        should_continue = True
                    # Very small gap, definitely keep together
                    elif time_gap < 0.15 and potential_length < 40:
                        should_continue = True
            
            # Create group if we shouldn't continue or it's the last word
            if not should_continue or i == len(words) - 1:
                final_text = ' '.join(current_group)
                # Clean up extra spaces and formatting
                final_text = re.sub(r'\s+', ' ', final_text).strip()
                
                groups.append({
                    'text': final_text,
                    'start': current_start,
                    'end': current_end
                })
                current_group = []
                current_start = None
                current_end = None
        
        return groups

    def _add_smart_emojis(self, word_groups: List[Dict], language: str = "en", density: float = 0.4) -> List[Dict]:
        """Append context-aware emojis to a controlled subset of subtitle groups."""
        if not word_groups:
            return word_groups

        density = max(0.0, min(1.0, density))
        max_emoji_groups = int(len(word_groups) * density)
        if max_emoji_groups == 0 and density > 0:
            max_emoji_groups = 1

        enriched_groups = []
        used_emoji_groups = 0
        last_emoji = None

        for group in word_groups:
            enriched_group = dict(group)
            text = enriched_group.get('text', '').strip()

            if (
                used_emoji_groups >= max_emoji_groups
                or not text
                or self._contains_emoji(text)
                or len(text.split()) <= 1
            ):
                enriched_groups.append(enriched_group)
                continue

            emoji = self._pick_emoji_for_text(text, language, avoid_emoji=last_emoji)
            if emoji:
                enriched_group['text'] = f"{text} {emoji}"
                used_emoji_groups += 1
                last_emoji = emoji

            enriched_groups.append(enriched_group)

        return enriched_groups

    def _pick_emoji_for_text(self, text: str, language: str = "en", avoid_emoji: Optional[str] = None) -> Optional[str]:
        """Map subtitle text to an emoji using lightweight keyword rules."""
        normalized = re.sub(r"[^\w\s']", " ", text.lower(), flags=re.UNICODE)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        tokens = set(normalized.split())

        phrase_rules = [
            ("🤯", ["mind blown", "no way", "c est fou", "impossible"]),
            ("💡", ["pro tip", "top tip", "petit conseil", "astuce rapide"]),
            ("💰", ["make money", "earn money", "gagner de l argent"]),
        ]

        for emoji, phrases in phrase_rules:
            if avoid_emoji == emoji:
                continue
            if any(phrase in normalized for phrase in phrases):
                return emoji

        keyword_rules = [
            ("😂", {
                "funny", "joke", "hilarious", "laugh", "lol", "haha",
                "drôle", "blague", "mdr", "rire"
            }),
            ("🔥", {
                "viral", "insane", "crazy", "wild", "amazing", "epic", "best", "fire",
                "incroyable", "dingue", "ouf", "énorme"
            }),
            ("🤯", {
                "shocking", "unbelievable", "unexpected", "secret", "truth",
                "choquant", "hallucinant", "surprenant"
            }),
            ("💡", {
                "tip", "tips", "hack", "lesson", "learn", "advice", "strategy",
                "astuce", "conseil", "apprendre", "stratégie", "leçon"
            }),
            ("💰", {
                "money", "cash", "profit", "income", "revenue", "dollar", "million", "business",
                "argent", "revenu", "euros", "euro", "entreprise"
            }),
            ("🚀", {
                "grow", "growth", "scale", "launch", "boost", "explode", "success",
                "croissance", "lancer", "boost", "succès"
            }),
            ("⚠️", {
                "warning", "danger", "risk", "mistake", "avoid", "careful",
                "attention", "danger", "risque", "erreur", "évite", "evite"
            }),
            ("❤️", {
                "love", "heart", "beautiful", "amour", "aime", "coeur", "cœur"
            }),
            ("⚡", {
                "fast", "quick", "instant", "now", "today", "rapidement", "vite", "maintenant"
            }),
        ]

        for emoji, keywords in keyword_rules:
            if avoid_emoji == emoji:
                continue
            if tokens.intersection(keywords):
                return emoji

        if avoid_emoji != "🤔" and "?" in text:
            return "🤔"
        if avoid_emoji != "🔥" and "!" in text:
            return "🔥"

        return None

    def _contains_emoji(self, text: str) -> bool:
        """Detect if text already contains at least one emoji character."""
        for char in text:
            code_point = ord(char)
            if (
                0x1F300 <= code_point <= 0x1FAFF
                or 0x2600 <= code_point <= 0x26FF
                or 0x2700 <= code_point <= 0x27BF
            ):
                return True
        return False

    def add_subtitles_to_multiple_clips(self, clip_data_list: List[Dict], 
                                      transcript: Dict, 
                                      style_template: str = "Classic",
                                      progress_callback=None) -> List[str]:
        """Add subtitles to multiple clips in parallel for faster processing"""
        
        def process_single_clip(clip_data):
            try:
                result = self.add_subtitles(
                    clip_data['video_path'],
                    transcript,
                    clip_data['start_time'],
                    clip_data['end_time'],
                    clip_data.get('output_name'),
                    clip_data.get('vertical_format', True),
                    clip_data.get('clip_start_time'),
                    style_template,
                    clip_data.get('language', 'en')
                )
                return result
            except Exception as e:
                print(f"Failed to add subtitles to {clip_data.get('output_name', 'clip')}: {e}")
                return None
        
        # Use ThreadPoolExecutor for I/O bound subtitle processing
        max_workers = min(MAX_PARALLEL_SUBTITLES, len(clip_data_list))
        completed_clips = []
        completed_count = 0
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all subtitle tasks
            future_to_clip = {
                executor.submit(process_single_clip, clip_data): i 
                for i, clip_data in enumerate(clip_data_list)
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_clip):
                result = future.result()
                if result:
                    completed_clips.append(result)
                
                completed_count += 1
                if progress_callback:
                    progress_callback(completed_count, len(clip_data_list))
        
        return completed_clips

    @staticmethod
    def process_clip_subtitles_batch(clip_paths: List[str], 
                                   transcript: Dict,
                                   metadata_list: List[Dict],
                                   style_template: str = "Classic",
                                   progress_callback=None) -> List[str]:
        """Static method for batch processing subtitles with metadata"""
        generator = SubtitleGenerator()
        
        # Prepare clip data for parallel processing
        clip_data_list = []
        for i, clip_path in enumerate(clip_paths):
            metadata = metadata_list[i] if i < len(metadata_list) else {}
            
            clip_data = {
                'video_path': clip_path,
                'start_time': metadata.get('original_start', metadata.get('start_time', 0)),
                'end_time': metadata.get('original_end', metadata.get('end_time', 60)),
                'output_name': Path(clip_path).stem,
                'vertical_format': True,
                'clip_start_time': metadata.get('start_time', 0),
                'language': 'en'
            }
            clip_data_list.append(clip_data)
        
        return generator.add_subtitles_to_multiple_clips(
            clip_data_list, 
            transcript, 
            style_template,
            progress_callback
        )


if __name__ == "__main__":
    # Test the subtitle generator
    generator = SubtitleGenerator()
