"""
Text-to-Speech Engine for YouTube Automation Bot
Converts scripts to American English audio using pyttsx3
"""

import os
import pyttsx3
from pathlib import Path
from typing import Optional, Dict, Any, List
import re
from datetime import datetime
import tempfile

from utils.logger import log_info, log_error, log_warning
from utils.file_manager import get_audio_path, get_temp_path

class TTSEngine:
    def __init__(self, config):
        """Initialize TTS engine with configuration"""
        self.config = config
        self.tts_config = config.get('tts', {})
        
        # TTS settings
        self.voice_speed = self.tts_config.get('voice_speed', 1.0)
        self.voice_pitch = self.tts_config.get('voice_pitch', 0.0)
        self.language = self.tts_config.get('language', 'en')
        
        # Initialize TTS engine
        self.tts_engine = None
        self._initialize_tts()
        
        log_info("TTS Engine initialized with pyttsx3", "TTS_ENGINE")
    
    def _initialize_tts(self):
        """Initialize the TTS engine"""
        try:
            self.tts_engine = pyttsx3.init()
            
            # Set voice properties
            voices = self.tts_engine.getProperty('voices')
            
            # Try to find English voice
            english_voice = None
            for voice in voices:
                if 'english' in voice.name.lower() or 'en' in voice.id.lower():
                    english_voice = voice
                    break
            
            if english_voice:
                self.tts_engine.setProperty('voice', english_voice.id)
                log_info(f"Using voice: {english_voice.name}", "TTS_ENGINE")
            else:
                # Use default voice
                if voices:
                    self.tts_engine.setProperty('voice', voices[0].id)
                    log_info(f"Using default voice: {voices[0].name}", "TTS_ENGINE")
            
            # Set speech rate (words per minute)
            rate = self.tts_engine.getProperty('rate')
            new_rate = int(rate * self.voice_speed)
            self.tts_engine.setProperty('rate', new_rate)
            
            # Set volume
            self.tts_engine.setProperty('volume', 0.9)
            
            log_info("TTS engine initialized successfully", "TTS_ENGINE")
            
        except Exception as e:
            log_error("Failed to initialize TTS engine", "TTS_ENGINE", e)
            raise
    
    def text_to_speech(self, text: str, output_filename: str) -> Optional[Path]:
        """Convert text to speech and save as audio file"""
        try:
            if not self.tts_engine:
                raise Exception("TTS engine not initialized")
            
            # Clean and prepare text
            cleaned_text = self._prepare_text(text)
            
            if not cleaned_text.strip():
                log_warning("Empty text provided for TTS", "TTS_ENGINE")
                return None
            
            # Generate output path
            output_path = get_audio_path(output_filename)
            
            log_info(f"Converting text to speech: {len(cleaned_text)} characters", "TTS_ENGINE")
            
            # Convert text to speech
            # Use absolute path for pyttsx3
            abs_output_path = output_path.resolve()
            self.tts_engine.save_to_file(cleaned_text, str(abs_output_path))
            self.tts_engine.runAndWait()
            
            # Verify file was created
            if output_path.exists():
                file_size = output_path.stat().st_size
                duration = self._estimate_duration(cleaned_text)
                
                log_info(f"Audio generated: {output_path.name} "
                        f"(size: {file_size} bytes, estimated duration: {duration:.2f}s)", "TTS_ENGINE")
                
                return output_path
            else:
                raise Exception("Audio file was not created")
                
        except Exception as e:
            log_error(f"Failed to convert text to speech: {str(e)}", "TTS_ENGINE", e)
            return None
    
    def _prepare_text(self, text: str) -> str:
        """Clean and prepare text for TTS"""
        try:
            # Remove markdown formatting
            text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)  # Bold
            text = re.sub(r'\*(.*?)\*', r'\1', text)      # Italic
            text = re.sub(r'`(.*?)`', r'\1', text)        # Code
            
            # Remove script formatting markers
            text = re.sub(r'HOOK.*?:', '', text, flags=re.IGNORECASE)
            text = re.sub(r'INTRODUCTION.*?:', '', text, flags=re.IGNORECASE)
            text = re.sub(r'MAIN CONTENT.*?:', '', text, flags=re.IGNORECASE)
            text = re.sub(r'CONCLUSION.*?:', '', text, flags=re.IGNORECASE)
            
            # Remove brackets and section headers
            text = re.sub(r'\[.*?\]', '', text)
            text = re.sub(r'#{1,6}\s*.*?\n', '', text)
            
            # FIXED: Specific pronunciation fixes
            text = re.sub(r'\bMister AI\b', 'Mister A I', text, flags=re.IGNORECASE)
            text = re.sub(r'\bArtificial Intelligence\b', 'A I', text, flags=re.IGNORECASE)
            text = re.sub(r'\bAI\b', 'A I', text)
            
            # Fix common pronunciation issues
            text = re.sub(r'\b(\d+)%', r'\1 percent', text)
            text = re.sub(r'\b(\d+)\$', r'\1 dollars', text)
            text = re.sub(r'\$(\d+)', r'\1 dollars', text)
            text = re.sub(r'\b(\d+)k\b', r'\1 thousand', text, flags=re.IGNORECASE)
            text = re.sub(r'\b(\d+)m\b', r'\1 million', text, flags=re.IGNORECASE)
            text = re.sub(r'\b(\d+)b\b', r'\1 billion', text, flags=re.IGNORECASE)
            
            # Replace abbreviations
            abbreviations = {
                'CEO': 'C E O',
                'USA': 'United States',
                'UK': 'United Kingdom',
                'vs': 'versus',
                'etc': 'etcetera',
                'Dr.': 'Doctor',
                'Mr.': 'Mister',
                'Mrs.': 'Missus',
                'Prof.': 'Professor'
            }
            
            for abbr, full in abbreviations.items():
                text = re.sub(r'\b' + re.escape(abbr) + r'\b', full, text, flags=re.IGNORECASE)
            
            # Clean up whitespace and punctuation
            text = re.sub(r'\s+', ' ', text)  # Multiple spaces to single
            text = re.sub(r'\n+', '. ', text)  # Newlines to periods
            text = text.strip()
            
            # Ensure proper sentence endings
            if text and not text.endswith(('.', '!', '?')):
                text += '.'
            
            return text
            
        except Exception as e:
            log_error("Failed to prepare text for TTS", "TTS_ENGINE", e)
            return text
    
    def _estimate_duration(self, text: str) -> float:
        """Estimate audio duration based on text length"""
        # Average speaking rate: 150-160 words per minute
        words = len(text.split())
        duration = (words / 150) * 60  # Convert to seconds
        return max(duration, 1.0)  # Minimum 1 second
    
    def create_script_audio(self, script_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create audio file from script data"""
        try:
            script_text = script_data.get('script', '')
            topic = script_data.get('topic', 'unknown')
            video_type = script_data.get('video_type', 'long')
            
           # FIXED: Generate short filename to avoid Windows path limits
            safe_topic = re.sub(r'[^\w\s-]', '', topic).strip()
            safe_topic = re.sub(r'[-\s]+', '_', safe_topic)
            # FIXED: Limit topic to 30 characters
            safe_topic = safe_topic[:30]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{safe_topic}_{video_type}_{timestamp}.wav"
            
            # Convert to speech
            audio_path = self.text_to_speech(script_text, filename)
            
            if audio_path:
                # Get audio info
                duration = self._estimate_duration(script_text)
                file_size = audio_path.stat().st_size
                
                result = {
                    'audio_path': str(audio_path),
                    'filename': audio_path.name,
                    'duration': duration,
                    'file_size': file_size,
                    'sample_rate': 22050,  # pyttsx3 default
                    'success': True,
                    'topic': topic,
                    'video_type': video_type,
                    'created_at': datetime.now().isoformat()
                }
                
                log_info(f"Audio created successfully for {topic} ({video_type})", "TTS_ENGINE")
                return result
            else:
                raise Exception("Failed to generate audio")
                
        except Exception as e:
            log_error(f"Failed to create audio from script", "TTS_ENGINE", e)
            return {
                'success': False,
                'error': str(e),
                'topic': script_data.get('topic', 'unknown'),
                'video_type': script_data.get('video_type', 'unknown')
            }
    
    def get_available_voices(self) -> List[str]:
        """Get list of available voices"""
        try:
            if not self.tts_engine:
                return []
            
            voices = self.tts_engine.getProperty('voices')
            return [voice.name for voice in voices] if voices else []
        except:
            return []
    
    def test_tts(self) -> bool:
        """Test TTS functionality"""
        try:
            test_text = "Hello, this is a test of the text to speech system."
            test_filename = f"tts_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
            
            result = self.text_to_speech(test_text, test_filename)
            
            if result and result.exists():
                # Clean up test file
                result.unlink()
                log_info("TTS test passed", "TTS_ENGINE")
                return True
            else:
                log_error("TTS test failed", "TTS_ENGINE")
                return False
                
        except Exception as e:
            log_error("TTS test failed with exception", "TTS_ENGINE", e)
            return False

# Factory function
def create_tts_engine(config):
    """Create TTS engine instance"""
    return TTSEngine(config)