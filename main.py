"""
YouTube Automation Bot - Main Application
Automated video creation and upload system for YouTube

This bot automatically:
1. Generates engaging topics
2. Creates scripts using AI
3. Converts text to speech
4. Downloads stock videos
5. Creates final videos with subtitles
6. Generates thumbnails
7. Uploads to YouTube

Author: YouTube Automation Bot
Version: 1.0.0
"""

import sys
import os
import yaml
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.append(str(project_root))

# Import utilities
from utils.logger import log_info, log_error, log_warning, log_success, bot_logger
from utils.file_manager import file_manager, cleanup_temp_files
from utils.queue_manager import queue_manager, add_job, start_workers, stop_workers, JobPriority

# Import modules
from modules.content_generator import create_content_generator
from modules.tts_engine import create_tts_engine
from modules.stock_video_fetcher import create_stock_video_fetcher
from modules.video_creator import create_video_creator
from modules.thumbnail_generator import create_thumbnail_generator
from modules.youtube_uploader import create_youtube_uploader

class YouTubeAutomationBot:
    def __init__(self):
        """Initialize the YouTube Automation Bot"""
        self.config = None
        self.api_keys = None
        self.modules = {}  # مطمئن شو این خط هست
        self.stats = {
            'videos_created': 0,
            'videos_uploaded': 0,
            'errors': 0,
            'start_time': None,
            'end_time': None
        }
        
        # Load configuration
        self._load_config()
        
        # Initialize modules
        self._initialize_modules()
        
        log_info("YouTube Automation Bot initialized successfully!", "MAIN")
    
    def _load_config(self):
        """Load configuration files"""
        try:
            # Load main config
            config_path = project_root / "config" / "config.yaml"
            if not config_path.exists():
                raise FileNotFoundError(f"Config file not found: {config_path}")
            
            with open(config_path, 'r', encoding='utf-8') as file:
                self.config = yaml.safe_load(file)
            
            log_info("Main configuration loaded", "MAIN")
            
            # Load API keys
            api_keys_path = project_root / "config" / "api_keys.yaml"
            if api_keys_path.exists():
                with open(api_keys_path, 'r', encoding='utf-8') as file:
                    self.api_keys = yaml.safe_load(file)
                log_info("API keys configuration loaded", "MAIN")
            else:
                log_warning("API keys file not found, using empty config", "MAIN")
                self.api_keys = {}
                
        except Exception as e:
            log_error("Failed to load configuration", "MAIN", e)
            sys.exit(1)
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
        """Create multiple ambient background music tracks"""
        try:
            import numpy as np
            from scipy.io import wavfile
            
            # Create 3 different ambient tracks
            tracks = [
                {"name": "ambient_calm.wav", "base_freq": 220, "style": "calm"},
                {"name": "ambient_upbeat.wav", "base_freq": 330, "style": "upbeat"},
                {"name": "ambient_focus.wav", "base_freq": 440, "style": "focus"}
            ]
            
            for track in tracks:
                self._create_ambient_track(music_dir, track)
                
            log_info("Created 3 background music tracks", "VIDEO_CREATOR")
            
        except Exception as e:
            log_error("Failed to create background tracks", "VIDEO_CREATOR", e)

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
    def _initialize_modules(self):
        """Initialize all modules"""
        try:
            log_info("Initializing modules...", "MAIN")
            
            # Content Generator
            self.modules['content_generator'] = create_content_generator(self.config)
            log_info("✓ Content Generator initialized", "MAIN")
            
            # TTS Engine
            self.modules['tts_engine'] = create_tts_engine(self.config)
            log_info("✓ TTS Engine initialized", "MAIN")
            
            # Stock Video Fetcher
            self.modules['stock_video_fetcher'] = create_stock_video_fetcher(self.config, self.api_keys)
            log_info("✓ Stock Video Fetcher initialized", "MAIN")
            
            # Video Creator
            self.modules['video_creator'] = create_video_creator(self.config)
            log_info("✓ Video Creator initialized", "MAIN")
            
            # Thumbnail Generator
            self.modules['thumbnail_generator'] = create_thumbnail_generator(self.config)
            log_info("✓ Thumbnail Generator initialized", "MAIN")
            
            # YouTube Uploader
            self.modules['youtube_uploader'] = create_youtube_uploader(self.config, self.api_keys)
            log_info("✓ YouTube Uploader initialized", "MAIN")
            
            log_success("All modules initialized successfully!", "MAIN")
            
        except Exception as e:
            log_error("Failed to initialize modules", "MAIN", e)
            sys.exit(1)
    
    def register_job_handlers(self):
        """Register job handlers for queue management"""
        queue_manager.register_handler('create_video_pair', self._handle_video_pair_creation)
        queue_manager.register_handler('upload_video_pair', self._handle_video_pair_upload)
        log_info("Job handlers registered", "MAIN")
    
    def _handle_video_pair_creation(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle video pair creation job"""
        try:
            topic = job_data.get('topic')
            log_info(f"Processing video creation job for topic: {topic}", "MAIN")
            
            # Generate content
            content_pair = self.modules['content_generator'].create_video_pair(topic)
            
            # Generate audio for both videos
            audio_data = {}
            
            # Short video audio
            short_audio = self.modules['tts_engine'].create_script_audio(content_pair['short_video'])
            if short_audio['success']:
                audio_data['short_audio'] = short_audio
            
            # Long video audio
            long_audio = self.modules['tts_engine'].create_script_audio(content_pair['long_video'])
            if long_audio['success']:
                audio_data['long_audio'] = long_audio
            
            # Get stock videos
            # FIXED: Get separate videos for short and long
            short_keywords = content_pair['short_video'].get('keywords', [])
            long_keywords = content_pair['long_video'].get('keywords', [])

            # Get portrait videos for short
            short_video_paths = self.modules['stock_video_fetcher'].fetch_videos_for_keywords(
                short_keywords, max_videos=3, video_type="short"
            )

            # Get landscape videos for long  
            long_video_paths = self.modules['stock_video_fetcher'].fetch_videos_for_keywords(
                long_keywords, max_videos=3, video_type="long"
            )

            log_info(f"Fetched {len(short_video_paths)} portrait videos for short, {len(long_video_paths)} landscape for long", "MAIN")
            
            # Create videos
            # FIXED: Create videos with type-specific video paths
            video_results = {}

            # Create short video with portrait videos
            if short_video_paths:
                short_result = self.modules['video_creator'].create_video(
                    content_data=content_pair['short_video'],
                    audio_path=Path(audio_data['short_audio']['audio_path']),
                    video_paths=short_video_paths,
                    video_type="short"
                )
                video_results['short_video'] = short_result

            # Create long video with landscape videos
            if long_video_paths:
                long_result = self.modules['video_creator'].create_video(
                    content_data=content_pair['long_video'],
                    audio_path=Path(audio_data['long_audio']['audio_path']),
                    video_paths=long_video_paths,
                    video_type="long"
                )
                video_results['long_video'] = long_result
            
            # Generate thumbnails
            # FIXED: Generate thumbnails with error handling
            thumbnail_results = {}
            if video_results.get('short_video'):
                try:
                    short_title = content_pair['short_video'].get('metadata', {}).get('title', 'Short Video')
                    short_thumbnail = self.modules['thumbnail_generator'].create_thumbnail(
                        short_title, [video_results['short_video']], 'modern'
                    )
                    thumbnail_results['short_thumbnail'] = short_thumbnail
                except Exception as e:
                    log_error(f"Failed to create short thumbnail: {e}", "MAIN")

            if video_results.get('long_video'):
                try:
                    long_title = content_pair['long_video'].get('metadata', {}).get('title', 'Long Video')
                    long_thumbnail = self.modules['thumbnail_generator'].create_thumbnail(
                        long_title, [video_results['long_video']], 'bold'
                    )
                    thumbnail_results['long_thumbnail'] = long_thumbnail
                except Exception as e:
                    log_error(f"Failed to create long thumbnail: {e}", "MAIN")
            
            self.stats['videos_created'] += len([v for v in video_results.values() if v])
            
            return {
                'content_pair': content_pair,
                'video_results': video_results,
                'thumbnail_results': thumbnail_results,
                'topic': topic,
                'success': True
            }
            
        except Exception as e:
            log_error(f"Failed to create video pair for topic: {job_data.get('topic', 'unknown')}", "MAIN", e)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e)}
    
    def _handle_video_pair_upload(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle video pair upload job"""
        try:
            creation_result = job_data['creation_result']
            
            if not creation_result.get('success'):
                return {'success': False, 'error': 'Video creation failed'}
            
            content_pair = creation_result['content_pair']
            video_results = creation_result['video_results']
            thumbnail_results = creation_result['thumbnail_results']
            
            log_info(f"Uploading video pair for topic: {creation_result['topic']}", "MAIN")
            
            # Prepare video paths
            video_paths = {}
            if video_results.get('short_video'):
                video_paths['short_video'] = video_results['short_video']
            if video_results.get('long_video'):
                video_paths['long_video'] = video_results['long_video']
            
            # Prepare thumbnail paths
            # FIXED: Prepare data with error handling
            try:
                # Prepare video paths
                video_paths = {}
                if video_results.get('short_video'):
                    video_paths['short_video'] = video_results['short_video']
                if video_results.get('long_video'):
                    video_paths['long_video'] = video_results['long_video']
                
                # Prepare thumbnail paths
                thumbnail_paths = {}
                if thumbnail_results.get('short_thumbnail'):
                    thumbnail_paths['short_video'] = thumbnail_results['short_thumbnail']
                if thumbnail_results.get('long_thumbnail'):
                    thumbnail_paths['long_video'] = thumbnail_results['long_thumbnail']
                
                # Only upload if we have videos
                if video_paths:
                    upload_results = self.modules['youtube_uploader'].upload_video_pair(
                        video_paths, content_pair, thumbnail_paths
                    )
                    self.stats['videos_uploaded'] += len([v for v in upload_results.values() if v])
                    log_success(f"Video pair uploaded successfully", "MAIN")
                else:
                    log_error("No videos to upload", "MAIN")
                    upload_results = {}

            except Exception as e:
                log_error(f"Failed to upload video pair: {e}", "MAIN")
                upload_results = {}
            
            self.stats['videos_uploaded'] += len([v for v in upload_results.values() if v])
            
            log_success(f"Video pair uploaded successfully for topic: {creation_result['topic']}", "MAIN")
            
            return {
                'upload_results': upload_results,
                'topic': creation_result['topic'],
                'success': True
            }
            
        except Exception as e:
            log_error(f"Failed to upload video pair", "MAIN", e)
            self.stats['errors'] += 1
            return {'success': False, 'error': str(e)}
    
    def create_video_batch(self, count: int, custom_topics: List[str] = None):
        """Create a batch of video pairs"""
        try:
            log_info(f"Starting batch creation of {count} video pairs", "MAIN")
            self.stats['start_time'] = datetime.now()
            
            # Register job handlers
            self.register_job_handlers()
            
            # Start queue workers
            start_workers()
            
            # Add video creation jobs
            creation_job_ids = []
            for i in range(count):
                topic = custom_topics[i] if custom_topics and i < len(custom_topics) else None
                
                job_id = add_job(
                    'create_video_pair',
                    {'topic': topic, 'batch_index': i + 1, 'total_count': count},
                    JobPriority.NORMAL
                )
                creation_job_ids.append(job_id)
                
                log_info(f"Added video creation job {i + 1}/{count}", "MAIN")
            
            # Monitor job completion
            completed_jobs = []
            while len(completed_jobs) < count:
                time.sleep(5)  # Check every 5 seconds
                
                for job_id in creation_job_ids:
                    if job_id not in [job['id'] for job in completed_jobs]:
                        job_status = queue_manager.get_job_status(job_id)
                        if job_status and job_status['status'] == 'completed':
                            completed_jobs.append(job_status)
                            
                            # Get job result and add upload job
                            if job_id in queue_manager.completed_jobs:
                                creation_result = queue_manager.completed_jobs[job_id].result
                                
                                if creation_result and creation_result.get('success'):
                                    upload_job_id = add_job(
                                        'upload_video_pair',
                                        {'creation_result': creation_result},
                                        JobPriority.HIGH
                                    )
                                    log_info(f"Added upload job for completed video pair", "MAIN")
                
                # Log progress
                progress = len(completed_jobs)
                log_info(f"Progress: {progress}/{count} video pairs created", "MAIN")
            
            log_success(f"All {count} video pairs created and queued for upload!", "MAIN")
            
            # Wait a bit more for uploads to complete
            log_info("Waiting for uploads to complete...", "MAIN")
            time.sleep(30)
            
            # Stop workers
            stop_workers()
            
            self.stats['end_time'] = datetime.now()
            self._print_final_stats()
            
        except Exception as e:
            log_error("Failed to create video batch", "MAIN", e)
            stop_workers()
    
    def _print_final_stats(self):
        """Print final statistics"""
        try:
            if self.stats['start_time'] and self.stats['end_time']:
                duration = self.stats['end_time'] - self.stats['start_time']
                duration_str = str(duration).split('.')[0]  # Remove microseconds
            else:
                duration_str = "Unknown"
            
            print("\n" + "="*60)
            print("📊 FINAL STATISTICS")
            print("="*60)
            print(f"🎬 Videos Created: {self.stats['videos_created']}")
            print(f"📤 Videos Uploaded: {self.stats['videos_uploaded']}")
            print(f"❌ Errors: {self.stats['errors']}")
            print(f"⏱️  Total Duration: {duration_str}")
            print("="*60)
            
            # Queue statistics
            queue_stats = queue_manager.get_queue_stats()
            print(f"📋 Queue Stats:")
            print(f"   - Total Jobs: {queue_stats['stats']['total_jobs']}")
            print(f"   - Completed: {queue_stats['stats']['completed_jobs']}")
            print(f"   - Failed: {queue_stats['stats']['failed_jobs']}")
            print(f"   - Retries: {queue_stats['stats']['retry_jobs']}")
            
            # Upload statistics
            upload_stats = self.modules['youtube_uploader'].get_upload_stats()
            print(f"📺 Upload Stats:")
            print(f"   - Successful: {upload_stats['successful_uploads']}")
            print(f"   - Failed: {upload_stats['failed_uploads']}")
            
            print("="*60)
            
        except Exception as e:
            log_error("Failed to print final stats", "MAIN", e)
    
    def test_all_systems(self):
        """Test all system components"""
        print("\n🔧 TESTING ALL SYSTEMS")
        print("="*50)
        
        # Test TTS
        print("Testing TTS Engine...")
        tts_test = self.modules['tts_engine'].test_tts()
        print(f"   TTS: {'✅ PASS' if tts_test else '❌ FAIL'}")
        
        # Test APIs
        print("Testing APIs...")
        api_tests = self.modules['stock_video_fetcher'].test_apis()
        for api, result in api_tests.items():
            print(f"   {api.title()}: {'✅ PASS' if result else '❌ FAIL'}")
        
        # Test YouTube connection
        print("Testing YouTube connection...")
        youtube_test = self.modules['youtube_uploader'].test_connection()
        print(f"   YouTube: {'✅ PASS' if youtube_test else '❌ FAIL'}")
        
        print("="*50)
    
    def cleanup(self):
        """Cleanup temporary files and resources"""
        try:
            log_info("Cleaning up temporary files...", "MAIN")
            
            # Clean temporary files
            cleaned = cleanup_temp_files(max_age_hours=1)
            log_info(f"Cleaned {cleaned} temporary files", "MAIN")
            
            # Clean video cache
            self.modules['stock_video_fetcher'].clean_old_cache()
            
            log_info("Cleanup completed", "MAIN")
            
        except Exception as e:
            log_error("Failed to cleanup", "MAIN", e)

def main():
    """Main application entry point"""
    try:
        print("\n🤖 YOUTUBE AUTOMATION BOT")
        print("="*60)
        print("Automated Video Creation and Upload System")
        print("="*60)
        
        # Initialize bot
        bot = YouTubeAutomationBot()
        
        # Test systems
        test_choice = input("\nWould you like to test all systems first? (y/n): ").lower().strip()
        if test_choice == 'y':
            bot.test_all_systems()
        
        # Get number of video pairs to create
        while True:
            try:
                count = int(input("\nHow many video pairs do you want to create? "))
                if count > 0:
                    break
                else:
                    print("Please enter a positive number.")
            except ValueError:
                print("Please enter a valid number.")
        
        # Confirm before starting
        print(f"\n📋 BATCH SUMMARY:")
        print(f"   - Video pairs to create: {count}")
        print(f"   - Total videos: {count * 2} (Short + Long)")
        print(f"   - Estimated time: {count * 10} minutes")
        
        confirm = input("\nStart batch creation? (y/n): ").lower().strip()
        if confirm != 'y':
            print("Batch creation cancelled.")
            return
        
        # Start batch creation
        print(f"\n🚀 Starting batch creation of {count} video pairs...")
        bot.create_video_batch(count)
        
        print("\n✅ Batch creation completed!")
        
        # Cleanup
        cleanup_choice = input("\nClean up temporary files? (y/n): ").lower().strip()
        if cleanup_choice == 'y':
            bot.cleanup()
        
        print("\n👋 Thank you for using YouTube Automation Bot!")
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Operation cancelled by user.")
        log_info("Application stopped by user", "MAIN")
    except Exception as e:
        print(f"\n❌ Critical error: {str(e)}")
        log_error("Critical application error", "MAIN", e)
        sys.exit(1)

if __name__ == "__main__":
    main()