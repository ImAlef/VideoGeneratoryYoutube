"""
Video Creator Module for YouTube Automation Bot
Combines audio, stock videos, and subtitles to create final videos
"""

import os
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime, timedelta
import json
import random
import re

from moviepy import (
    VideoFileClip, AudioFileClip, CompositeVideoClip, 
    TextClip, concatenate_videoclips, ColorClip,
    concatenate_audioclips, CompositeAudioClip  # اضافه شده
)

from utils.logger import log_info, log_error, log_warning, log_performance
from utils.file_manager import get_video_path, get_temp_path

class VideoCreator:
    def __init__(self, config):
        """Initialize video creator"""
        self.config = config
        self.video_config = config.get('video', {})
        self.subtitle_config = config.get('subtitles', {})
        
        # Video settings
        self.fps = self.video_config.get('fps', 30)
        self.quality = self.video_config.get('quality', '1080p')
        
        # Resolution settings
        self.resolutions = config.get('resolution', {})
        self.short_resolution = (
            self.resolutions.get('short', {}).get('width', 1080),
            self.resolutions.get('short', {}).get('height', 1920)
        )
        self.long_resolution = (
            self.resolutions.get('long', {}).get('width', 1920),
            self.resolutions.get('long', {}).get('height', 1080)
        )
        
        # Subtitle settings
        self.subtitle_enabled = self.subtitle_config.get('enabled', True)
        self.font_family = self.subtitle_config.get('font_family', 'Arial-Bold')
        self.font_color = self.subtitle_config.get('font_color', 'white')
        self.outline_color = self.subtitle_config.get('outline_color', 'black')
        
        # ADDED: Ensure background music on initialization
        self._ensure_background_music()
        
        log_info("Video Creator initialized", "VIDEO_CREATOR")
    
    def create_video(self, content_data: Dict[str, Any], audio_path: Path, 
                    video_paths: List[Path], video_type: str = "long") -> Optional[Path]:
        """Create complete video from components"""
        start_time = datetime.now()
        
        try:
            log_info(f"Creating {video_type} video: {content_data.get('topic', 'Unknown')}", "VIDEO_CREATOR")
            
            # Get video specifications
            if video_type == "short":
                target_resolution = self.short_resolution
                target_duration = 60  # 1 minute
                font_size = self.subtitle_config.get('font_size_short', 48)
            else:
                target_resolution = self.long_resolution
                target_duration = content_data.get('duration', 300)  # 5 minutes default
                font_size = self.subtitle_config.get('font_size_long', 36)
            
            # Load audio
            audio_clip = AudioFileClip(str(audio_path))
            actual_duration = audio_clip.duration
            
            log_info(f"Audio duration: {actual_duration:.2f}s", "VIDEO_CREATOR")
            
            # Prepare video clips
            video_clips = self._prepare_video_clips(video_paths, actual_duration, target_resolution)
            
            if not video_clips:
                raise Exception("No valid video clips available")
            
            # Create main video composition
            main_video = self._create_video_composition(video_clips, actual_duration, target_resolution)
            
            # FIXED: Add background music + main audio
            final_video = self._add_background_music(main_video, audio_clip)
            
            # Add subtitles if enabled
            if self.subtitle_enabled:
                script_text = content_data.get('script', '')
                if script_text:
                    final_video = self._add_subtitles(final_video, script_text, font_size, video_type)
            
            # Add intro/outro effects
            final_video = self._add_intro_outro_effects(final_video)
            
            # Generate output filename
            topic = content_data.get('topic', 'unknown')
            safe_topic = re.sub(r'[^\w\s-]', '', topic).strip()
            safe_topic = re.sub(r'[-\s]+', '_', safe_topic)[:30]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{safe_topic}_{video_type}_{timestamp}.mp4"
            
            output_path = get_video_path(filename)
            
            # Export video
            log_info(f"Exporting video: {filename}", "VIDEO_CREATOR")
            
            # FIXED: Remove verbose parameter and simplify export
            final_video.write_videofile(
                str(output_path),
                fps=self.fps,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile=str(get_temp_path(f"temp_audio_{timestamp}.m4a")),
                remove_temp=True
            )
            
            # Clean up clips
            final_video.close()
            audio_clip.close()
            for clip in video_clips:
                clip.close()
            
            # Log performance
            duration = (datetime.now() - start_time).total_seconds()
            log_performance("video_creation", duration, 
                          f"type: {video_type}, duration: {actual_duration:.1f}s")
            
            log_info(f"Video created successfully: {output_path.name}", "VIDEO_CREATOR")
            return output_path
            
        except Exception as e:
            log_error(f"Failed to create {video_type} video", "VIDEO_CREATOR", e)
            return None
        
    def _add_background_music(self, video: CompositeVideoClip, main_audio: AudioFileClip) -> CompositeVideoClip:
        """Add background music to video"""
        try:
            # Check if we have background music files
            music_dir = Path("assets/music")
            music_dir.mkdir(exist_ok=True)
            
            music_files = list(music_dir.glob("*.mp3")) + list(music_dir.glob("*.wav"))
            
            if not music_files:
                # No background music available, use main audio only
                log_info("No background music found, using main audio only", "VIDEO_CREATOR")
                return video.with_audio(main_audio)
            
            # Select random background music
            import random
            music_file = random.choice(music_files)
            log_info(f"Using background music: {music_file.name}", "VIDEO_CREATOR")
            
            # Load background music
            bg_music = AudioFileClip(str(music_file))
            
            # Loop background music to match video duration
            video_duration = video.duration
            if bg_music.duration < video_duration:
                # Loop the music
                from moviepy import concatenate_audioclips
                loops_needed = int(video_duration / bg_music.duration) + 1
                bg_music_clips = [bg_music] * loops_needed
                bg_music = concatenate_audioclips(bg_music_clips)
            
            # Trim to exact video duration
            bg_music = bg_music.subclipped(0, video_duration)
            
            # FIXED: Volume control without volumex
            try:
                # Method 1: Try with_volume_scaled (newer MoviePy)
                bg_music_quiet = bg_music.with_volume_scaled(0.15)
            except AttributeError:
                try:
                    # Method 2: Try multiply_volume
                    bg_music_quiet = bg_music.multiply_volume(0.15)
                except AttributeError:
                    try:
                        # Method 3: Try volumex
                        bg_music_quiet = bg_music.volumex(0.15)
                    except AttributeError:
                        # Method 4: Use fx
                        try:
                            from moviepy.audio.fx.multiply_volume import multiply_volume
                            bg_music_quiet = bg_music.with_effects([multiply_volume(0.15)])
                        except:
                            # Fallback: no volume change
                            bg_music_quiet = bg_music
                            log_warning("Could not adjust background music volume", "VIDEO_CREATOR")
            
            # Mix main audio (voice) with background music
            from moviepy import CompositeAudioClip
            try:
                mixed_audio = CompositeAudioClip([
                    main_audio,  # Full volume for voice
                    bg_music_quiet  # Low volume for music
                ])
            except Exception as e:
                log_error(f"Failed to mix audio: {e}", "VIDEO_CREATOR")
                # Fallback to main audio only
                return video.with_audio(main_audio)
            
            # Apply to video
            final_video = video.with_audio(mixed_audio)
            
            log_info("Background music added and mixed with main audio", "VIDEO_CREATOR")
            return final_video
            
        except Exception as e:
            log_error("Failed to add background music", "VIDEO_CREATOR", e)
            # Fallback to main audio only
            return video.with_audio(main_audio)

    def _download_royalty_free_music(self):
        """Download royalty-free background music"""
        try:
            music_dir = Path("assets/music")
            music_dir.mkdir(exist_ok=True)
            
            # List of royalty-free music URLs (example - replace with actual sources)
            royalty_free_urls = [
                # Add royalty-free music URLs here
                # For now, we'll create a placeholder
            ]
            
            if not royalty_free_urls:
                log_info("Creating placeholder background music", "VIDEO_CREATOR")
                # Create a simple tone as placeholder (for testing)
                self._create_placeholder_music(music_dir)
            
        except Exception as e:
            log_error("Failed to download background music", "VIDEO_CREATOR", e)

    def _create_placeholder_music(self, music_dir: Path):
        """Create placeholder background music for testing"""
        try:
            # Create a simple ambient tone using numpy
            import numpy as np
            from scipy.io import wavfile
            
            # Generate 30 seconds of ambient background tone
            duration = 30  # seconds
            sample_rate = 44100
            
            # Create multiple sine waves for ambient effect
            t = np.linspace(0, duration, int(sample_rate * duration))
            
            # Low frequency ambient tones
            tone1 = 0.1 * np.sin(2 * np.pi * 220 * t)  # A3
            tone2 = 0.05 * np.sin(2 * np.pi * 330 * t)  # E4
            tone3 = 0.03 * np.sin(2 * np.pi * 440 * t)  # A4
            
            # Add some gentle filtering
            ambient_music = tone1 + tone2 + tone3
            
            # Fade in/out
            fade_samples = int(0.5 * sample_rate)  # 0.5 second fade
            ambient_music[:fade_samples] *= np.linspace(0, 1, fade_samples)
            ambient_music[-fade_samples:] *= np.linspace(1, 0, fade_samples)
            
            # Normalize
            ambient_music = ambient_music / np.max(np.abs(ambient_music))
            
            # Save as WAV
            output_path = music_dir / "ambient_background.wav"
            wavfile.write(str(output_path), sample_rate, (ambient_music * 32767).astype(np.int16))
            
            log_info(f"Placeholder ambient music created: {output_path.name}", "VIDEO_CREATOR")
            
        except Exception as e:
            log_error("Failed to create placeholder music", "VIDEO_CREATOR", e)
    def _prepare_video_clips(self, video_paths: List[Path], target_duration: float, 
                           target_resolution: Tuple[int, int]) -> List[VideoFileClip]:
        """Prepare and process video clips"""
        try:
            video_clips = []
            
            for video_path in video_paths:
                try:
                    # Load video clip
                    clip = VideoFileClip(str(video_path))
                    
                    # Skip very short clips
                    if clip.duration < 2:
                        clip.close()
                        continue
                    
                    # Resize to target resolution
                    clip = self._resize_to_fit(clip, target_resolution)
                    
                    # Apply basic color correction
                    clip = self._apply_color_correction(clip)
                    
                    video_clips.append(clip)
                    
                except Exception as e:
                    log_error(f"Failed to load video clip: {video_path.name} - Error: {str(e)}", "VIDEO_CREATOR", e)
                    continue
            
            if not video_clips:
                raise Exception("No valid video clips could be loaded")
            
            log_info(f"Prepared {len(video_clips)} video clips", "VIDEO_CREATOR")
            return video_clips
            
        except Exception as e:
            log_error("Failed to prepare video clips", "VIDEO_CREATOR", e)
            return []
    
    def _resize_to_fit(self, clip, target_resolution):
        """Resize video clip to fit target resolution"""
        target_width, target_height = target_resolution
        
        try:
            # Use resized instead of resize
            return clip.resized((target_width, target_height))
        except Exception as e:
            log_warning(f"Failed to resize clip: {str(e)}", "VIDEO_CREATOR")
            return clip    
            
    def _apply_color_correction(self, clip):
        """Apply basic color correction to video clip"""
        try:
            # Skip color correction for now due to MoviePy compatibility
            return clip
        except Exception as e:
            log_warning("Failed to apply color correction", "VIDEO_CREATOR")
            return clip
    
    def _create_video_composition(self, video_clips: List, target_duration: float, target_resolution: Tuple[int, int]):
        """Create main video composition from clips"""
        try:
            composed_clips = []
            current_time = 0
            clip_index = 0
            
            while current_time < target_duration and video_clips:
                # Get current clip (cycle through available clips)
                current_clip = video_clips[clip_index % len(video_clips)]
                clip_index += 1
                
                # Calculate how much duration we need
                remaining_duration = target_duration - current_time
                
                # Determine segment duration (3-8 seconds per segment)
                segment_duration = min(
                    random.uniform(3, 8),
                    current_clip.duration,
                    remaining_duration
                )
                
                # Extract random segment from clip
                start_time = random.uniform(0, max(0, current_clip.duration - segment_duration))
                
                try:
                    # Use subclipped instead of subclip
                    segment = current_clip.subclipped(start_time, start_time + segment_duration)
                except:
                    try:
                        # Fallback method
                        segment = current_clip.with_duration(segment_duration).with_start(current_time)
                    except:
                        # Last resort - use full clip with duration limit
                        segment = current_clip.with_duration(min(segment_duration, current_clip.duration))
                
                # FIXED: Skip effects for now (they're not working properly)
                # Just set start time for this segment
                segment = segment.with_start(current_time)
                
                composed_clips.append(segment)
                current_time += segment_duration
            
            if not composed_clips:
                raise Exception("No video segments created")
            
            # Create composite video
            final_composition = CompositeVideoClip(composed_clips)
            
            # Ensure exact duration
            if final_composition.duration > target_duration:
                try:
                    final_composition = final_composition.subclipped(0, target_duration)
                except:
                    final_composition = final_composition.with_duration(target_duration)
            
            log_info(f"Video composition created: {final_composition.duration:.2f}s", "VIDEO_CREATOR")
            return final_composition
            
        except Exception as e:
            log_error("Failed to create video composition", "VIDEO_CREATOR", e)
            raise
    
    def _add_subtitles(self, video: VideoFileClip, script_text: str, 
                  font_size: int, video_type: str) -> VideoFileClip:
        """Add enhanced subtitles with better styling"""
        try:
            # Clean script text
            clean_text = self._clean_script_for_subtitles(script_text)
            
            # Split into subtitle segments (synchronized with audio)
            subtitle_segments = self._create_subtitle_segments(clean_text, video.duration)
            
            subtitle_clips = []
            
            for segment in subtitle_segments:
                try:
                    # FIXED: Enhanced text styling without rgba
                    txt_clip = TextClip(
                        text=segment['text'],
                        font_size=font_size,
                        color='white',
                        stroke_color='black',
                        stroke_width=5,  # Extra thick outline for better visibility
                        method='caption',
                        size=(video.size[0]-80, video.size[1]//3),
                        text_align='center'
                    )
                    
                    # Create background box manually
                    bg_clip = self._create_text_background(txt_clip, video.size)
                    
                    # Position based on video type
                    if video_type == "short":
                        # For vertical videos, position in middle
                        text_height = txt_clip.size[1] if txt_clip.size[1] else 100
                        y_position = (video.size[1] - text_height) // 2
                        txt_clip = txt_clip.with_position(('center', y_position))
                        if bg_clip:
                            bg_clip = bg_clip.with_position(('center', y_position - 10))
                    else:
                        # For horizontal videos, position at bottom
                        text_height = txt_clip.size[1] if txt_clip.size[1] else 60
                        y_position = video.size[1] - text_height - 80
                        txt_clip = txt_clip.with_position(('center', y_position))
                        if bg_clip:
                            bg_clip = bg_clip.with_position(('center', y_position - 10))
                    
                    # Set precise timing
                    txt_clip = txt_clip.with_start(segment['start']).with_duration(segment['duration'])
                    if bg_clip:
                        bg_clip = bg_clip.with_start(segment['start']).with_duration(segment['duration'])
                    
                    # Enhanced fade effects
                    try:
                        txt_clip = txt_clip.with_effects([("fadein", 0.1), ("fadeout", 0.1)])
                        if bg_clip:
                            bg_clip = bg_clip.with_effects([("fadein", 0.1), ("fadeout", 0.1)])
                    except:
                        pass
                    
                    # Add background first, then text
                    if bg_clip:
                        subtitle_clips.extend([bg_clip, txt_clip])
                    else:
                        subtitle_clips.append(txt_clip)
                    
                except Exception as e:
                    log_warning(f"Failed to create enhanced subtitle: {segment['text'][:30]}...", "VIDEO_CREATOR")
                    continue
            
            if subtitle_clips:
                final_video = CompositeVideoClip([video] + subtitle_clips)
                log_info(f"Added {len(subtitle_clips)} enhanced subtitle segments", "VIDEO_CREATOR")
                return final_video
            else:
                log_warning("No subtitle clips created", "VIDEO_CREATOR")
                return video
                
        except Exception as e:
            log_error("Failed to add enhanced subtitles", "VIDEO_CREATOR", e)
            return video

    def _create_text_background(self, text_clip, video_size):
        """Create compact background for text"""
        try:
            from moviepy import ColorClip
            
            # Get actual text dimensions
            text_width = text_clip.size[0] if text_clip.size[0] else 300
            text_height = text_clip.size[1] if text_clip.size[1] else 60
            
            # FIXED: Minimal padding (much smaller background)
            padding_x = 15  # Small horizontal padding
            padding_y = 8   # Small vertical padding
            
            bg_width = min(text_width + padding_x, video_size[0] - 40)
            bg_height = text_height + padding_y
            
            # Create compact semi-transparent background
            bg_clip = ColorClip(size=(bg_width, bg_height), color=(0, 0, 0))
            bg_clip = bg_clip.with_opacity(0.5)  # Less opacity
            
            return bg_clip
            
        except Exception as e:
            log_warning("Failed to create compact text background", "VIDEO_CREATOR")
            return None
        
    def _clean_script_for_subtitles(self, script_text: str) -> str:
        """Clean script text for subtitles"""
        # Remove script formatting
        text = re.sub(r'HOOK.*?:', '', script_text, flags=re.IGNORECASE)
        text = re.sub(r'INTRODUCTION.*?:', '', text, flags=re.IGNORECASE)
        text = re.sub(r'MAIN CONTENT.*?:', '', text, flags=re.IGNORECASE)
        text = re.sub(r'CONCLUSION.*?:', '', text, flags=re.IGNORECASE)
        
        # Remove markdown and formatting
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'\*(.*?)\*', r'\1', text)
        text = re.sub(r'`(.*?)`', r'\1', text)
        text = re.sub(r'#{1,6}\s*', '', text)
        text = re.sub(r'\[.*?\]', '', text)
        
        # Clean up whitespace
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        return text
    
    def _ensure_background_music(self):
        """Ensure background music files exist"""
        try:
            music_dir = Path("assets/music")
            music_dir.mkdir(exist_ok=True)
            
            # Check if we have music files
            music_files = list(music_dir.glob("*.mp3")) + list(music_dir.glob("*.wav"))
            
            if not music_files:
                log_info("No background music found, creating ambient tracks", "VIDEO_CREATOR")
                self._create_multiple_background_tracks(music_dir)
            else:
                log_info(f"Found {len(music_files)} background music files", "VIDEO_CREATOR")
                
        except Exception as e:
            log_error("Failed to ensure background music", "VIDEO_CREATOR", e)

    def _create_multiple_background_tracks(self, music_dir: Path):
        """Download royalty-free background music"""
        try:
            log_info("Downloading royalty-free background music...", "VIDEO_CREATOR")
            
            # List of royalty-free music URLs from Pixabay
            royalty_free_music = [
                {
                    "url": "https://cdn.pixabay.com/audio/2022/05/27/audio_1808fbf07a.mp3",
                    "name": "calm_background.mp3"
                },
                {
                    "url": "https://cdn.pixabay.com/audio/2022/03/23/audio_4e5f0c0b90.mp3", 
                    "name": "upbeat_background.mp3"
                },
                {
                    "url": "https://cdn.pixabay.com/audio/2021/08/04/audio_12c0d2c7b8.mp3",
                    "name": "focus_background.mp3"
                }
            ]
            
            downloaded_count = 0
            
            for track in royalty_free_music:
                try:
                    output_path = music_dir / track["name"]
                    
                    # Skip if already exists
                    if output_path.exists():
                        log_info(f"Background music already exists: {track['name']}", "VIDEO_CREATOR")
                        downloaded_count += 1
                        continue
                    
                    # Download the file
                    import requests
                    response = requests.get(track["url"], stream=True, timeout=30)
                    response.raise_for_status()
                    
                    with open(output_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                    
                    log_info(f"Downloaded background music: {track['name']}", "VIDEO_CREATOR")
                    downloaded_count += 1
                    
                except Exception as e:
                    log_error(f"Failed to download {track['name']}: {e}", "VIDEO_CREATOR")
                    continue
            
            if downloaded_count == 0:
                # Fallback: create simple ambient music
                log_warning("Music download failed, creating simple ambient", "VIDEO_CREATOR")
                self._create_simple_ambient_music(music_dir)
            else:
                log_info(f"Successfully prepared {downloaded_count} background music tracks", "VIDEO_CREATOR")
            
        except Exception as e:
            log_error("Failed to prepare background music", "VIDEO_CREATOR", e)
            # Fallback: create simple ambient music
            self._create_simple_ambient_music(music_dir)

    def _create_simple_ambient_music(self, music_dir: Path):
        """Create simple, pleasant ambient music as fallback"""
        try:
            import numpy as np
            from scipy.io import wavfile
            
            log_info("Creating simple ambient background music", "VIDEO_CREATOR")
            
            # Generate 120 seconds of pleasant ambient music
            duration = 120  # 2 minutes
            sample_rate = 44100
            
            t = np.linspace(0, duration, int(sample_rate * duration))
            
            # Create pleasant chord progression in C major
            # C major triad: C4 (261.63 Hz), E4 (329.63 Hz), G4 (392.00 Hz)
            
            # Base frequencies for a pleasant sound
            c4 = 261.63
            e4 = 329.63
            g4 = 392.00
            c5 = 523.25
            
            # Create gentle, layered tones
            tone1 = 0.15 * np.sin(2 * np.pi * c4 * t)  # C4
            tone2 = 0.1 * np.sin(2 * np.pi * e4 * t)   # E4
            tone3 = 0.08 * np.sin(2 * np.pi * g4 * t)  # G4
            tone4 = 0.05 * np.sin(2 * np.pi * c5 * t)  # C5 (octave)
            
            # Add gentle modulation for movement
            modulation = 1 + 0.1 * np.sin(2 * np.pi * 0.1 * t)  # Very slow modulation
            
            # Combine all tones
            ambient_music = (tone1 + tone2 + tone3 + tone4) * modulation
            
            # Add subtle filtering effect
            # Create a gentle "breathing" effect
            breathing = 0.8 + 0.2 * np.sin(2 * np.pi * 0.05 * t)
            ambient_music *= breathing
            
            # Long fade in/out for smooth looping
            fade_duration = 5  # 5 seconds
            fade_samples = int(fade_duration * sample_rate)
            
            # Fade in
            ambient_music[:fade_samples] *= np.linspace(0, 1, fade_samples)
            # Fade out
            ambient_music[-fade_samples:] *= np.linspace(1, 0, fade_samples)
            
            # Normalize to prevent clipping
            max_amplitude = np.max(np.abs(ambient_music))
            if max_amplitude > 0:
                ambient_music = ambient_music / max_amplitude * 0.7  # Keep some headroom
            
            # Save as high-quality WAV
            output_path = music_dir / "ambient_background.wav"
            wavfile.write(str(output_path), sample_rate, (ambient_music * 32767).astype(np.int16))
            
            log_info(f"Created pleasant ambient music: ambient_background.wav", "VIDEO_CREATOR")
            
        except Exception as e:
            log_error("Failed to create simple ambient music", "VIDEO_CREATOR", e)

    def _create_ambient_track(self, music_dir: Path, track_info: dict):
        """Create a single ambient track"""
        try:
            import numpy as np
            from scipy.io import wavfile
            
            # Generate 60 seconds of ambient music
            duration = 60  # seconds
            sample_rate = 44100
            
            t = np.linspace(0, duration, int(sample_rate * duration))
            
            base_freq = track_info["base_freq"]
            style = track_info["style"]
            
            if style == "calm":
                # Calm ambient tones
                tone1 = 0.08 * np.sin(2 * np.pi * base_freq * t)
                tone2 = 0.04 * np.sin(2 * np.pi * (base_freq * 1.5) * t)
                tone3 = 0.02 * np.sin(2 * np.pi * (base_freq * 2) * t)
            elif style == "upbeat":
                # More energetic tones
                tone1 = 0.1 * np.sin(2 * np.pi * base_freq * t)
                tone2 = 0.06 * np.sin(2 * np.pi * (base_freq * 1.25) * t)
                tone3 = 0.03 * np.sin(2 * np.pi * (base_freq * 1.75) * t)
            else:  # focus
                # Clean focus tones
                tone1 = 0.06 * np.sin(2 * np.pi * base_freq * t)
                tone2 = 0.03 * np.sin(2 * np.pi * (base_freq * 1.33) * t)
                tone3 = 0.02 * np.sin(2 * np.pi * (base_freq * 2.5) * t)
            
            # Combine tones
            ambient_music = tone1 + tone2 + tone3
            
            # Add gentle volume variations
            volume_variation = 0.8 + 0.2 * np.sin(2 * np.pi * 0.1 * t)
            ambient_music *= volume_variation
            
            # Fade in/out
            fade_samples = int(2 * sample_rate)  # 2 second fade
            ambient_music[:fade_samples] *= np.linspace(0, 1, fade_samples)
            ambient_music[-fade_samples:] *= np.linspace(1, 0, fade_samples)
            
            # Normalize
            ambient_music = ambient_music / np.max(np.abs(ambient_music))
            
            # Save
            output_path = music_dir / track_info["name"]
            wavfile.write(str(output_path), sample_rate, (ambient_music * 32767).astype(np.int16))
            
            log_info(f"Created {track_info['style']} background music: {track_info['name']}", "VIDEO_CREATOR")
            
        except Exception as e:
            log_error(f"Failed to create {track_info['name']}", "VIDEO_CREATOR", e)

    def _create_subtitle_segments(self, text: str, video_duration: float) -> List[Dict[str, Any]]:
        """Create subtitle segments synchronized with audio timing"""
        import re
        
        # Split text into natural speech segments (by punctuation and pauses)
        segments_raw = re.split(r'[.!?]+|,\s+', text)
        segments_raw = [s.strip() for s in segments_raw if s.strip()]
        
        if not segments_raw:
            return []
        
        # BACK TO WORKING VERSION: 2.0 words per second works best
        words_per_second = 2.0
        
        segments = []
        current_time = 0
        
        for segment_text in segments_raw:
            if current_time >= video_duration:
                break
                
            words = segment_text.split()
            word_count = len(words)
            
            # Calculate duration based on word count + natural pauses
            base_duration = word_count / words_per_second
            pause_duration = 0.3  # Natural pause between segments
            total_duration = base_duration + pause_duration
            
            # Limit duration (1-4 seconds per segment)
            duration = max(1.0, min(4.0, total_duration))
            
            # Ensure we don't exceed video duration
            if current_time + duration > video_duration:
                duration = video_duration - current_time
            
            if duration > 0.5:
                segments.append({
                    'text': segment_text,
                    'start': current_time,
                    'duration': duration
                })
                
                # Add small gap between segments for natural timing
                current_time += duration + 0.1
        
        return segments
    
    def _add_intro_outro_effects(self, video: VideoFileClip) -> VideoFileClip:
        """Add intro and outro effects"""
        try:
            # FIXED: Skip effects for now due to compatibility issues
            log_info("Skipping intro/outro effects for testing", "VIDEO_CREATOR")
            return video
            
        except Exception as e:
            log_warning("Failed to add intro/outro effects", "VIDEO_CREATOR")
            return video
    
    def create_video_pair(self, content_pair: Dict[str, Any], audio_data: Dict[str, Any], 
                         video_paths: List[Path]) -> Dict[str, Optional[Path]]:
        """Create both short and long videos from content pair"""
        try:
            log_info(f"Creating video pair for: {content_pair.get('topic', 'Unknown')}", "VIDEO_CREATOR")
            
            results = {}
            
            # Create short video
            short_content = content_pair.get('short_video', {})
            short_audio = audio_data.get('short_audio')
            
            if short_content and short_audio:
                short_video_path = self.create_video(
                    short_content, 
                    Path(short_audio['audio_path']), 
                    video_paths, 
                    "short"
                )
                results['short_video'] = short_video_path
            
            # Create long video
            long_content = content_pair.get('long_video', {})
            long_audio = audio_data.get('long_audio')
            
            if long_content and long_audio:
                long_video_path = self.create_video(
                    long_content, 
                    Path(long_audio['audio_path']), 
                    video_paths, 
                    "long"
                )
                results['long_video'] = long_video_path
            
            log_info(f"Video pair creation completed", "VIDEO_CREATOR")
            return results
            
        except Exception as e:
            log_error("Failed to create video pair", "VIDEO_CREATOR", e)
            return {}
    
    def get_video_info(self, video_path: Path) -> Dict[str, Any]:
        """Get information about created video"""
        try:
            if not video_path.exists():
                return {}
            
            # Get file info
            file_size = video_path.stat().st_size
            
            # Get video info using OpenCV
            cap = cv2.VideoCapture(str(video_path))
            
            if cap.isOpened():
                fps = cap.get(cv2.CAP_PROP_FPS)
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                duration = frame_count / fps if fps > 0 else 0
                
                cap.release()
                
                return {
                    'path': str(video_path),
                    'filename': video_path.name,
                    'file_size': file_size,
                    'file_size_mb': file_size / (1024 * 1024),
                    'duration': duration,
                    'fps': fps,
                    'resolution': f"{width}x{height}",
                    'width': width,
                    'height': height,
                    'frame_count': frame_count
                }
            
            return {'path': str(video_path), 'filename': video_path.name, 'file_size': file_size}
            
        except Exception as e:
            log_error(f"Failed to get video info: {video_path}", "VIDEO_CREATOR", e)
            return {}

# Factory function
def create_video_creator(config):
    """Create video creator instance"""
    return VideoCreator(config)