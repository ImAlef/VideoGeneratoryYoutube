"""
File management utility for YouTube Automation Bot
Handles file operations, directory management, and cleanup
"""

import os
import shutil
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import hashlib
import yaml

from .logger import log_info, log_error, log_warning

class FileManager:
    def __init__(self, config_path="config/config.yaml"):
        """Initialize file manager with configuration"""
        self.config = self._load_config(config_path)
        self.paths = self.config.get('paths', {})
        self.setup_directories()
    
    def _load_config(self, config_path):
        """Load configuration from YAML file"""
        try:
            with open(config_path, 'r', encoding='utf-8') as file:
                return yaml.safe_load(file)
        except FileNotFoundError:
            log_error("Config file not found, using defaults", "FILE_MANAGER")
            return {'paths': {}}
    
    def setup_directories(self):
        """Create necessary directories if they don't exist"""
        default_paths = {
            'temp_dir': 'assets/temp',
            'videos_dir': 'assets/videos',
            'audio_dir': 'assets/audio',
            'thumbnails_dir': 'assets/thumbnails',
            'logs_dir': 'logs'
        }
        
        # Use config paths or defaults
        for key, default_path in default_paths.items():
            path = self.paths.get(key, default_path)
            self.create_directory(path)
            setattr(self, key, Path(path))
    
    def create_directory(self, path: str) -> bool:
        """Create directory if it doesn't exist"""
        try:
            Path(path).mkdir(parents=True, exist_ok=True)
            log_info(f"Directory created/verified: {path}", "FILE_MANAGER")
            return True
        except Exception as e:
            log_error(f"Failed to create directory {path}", "FILE_MANAGER", e)
            return False
    
    def get_temp_path(self, filename: str) -> Path:
        """Get path for temporary file"""
        return self.temp_dir / filename
    
    def get_video_path(self, filename: str) -> Path:
        """Get path for video file"""
        return self.videos_dir / filename
    
    def get_audio_path(self, filename: str) -> Path:
        """Get path for audio file"""
        return self.audio_dir / filename
    
    def get_thumbnail_path(self, filename: str) -> Path:
        """Get path for thumbnail file"""
        return self.thumbnails_dir / filename
    
    def generate_unique_filename(self, base_name: str, extension: str, directory: Path = None) -> str:
        """Generate unique filename with timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{base_name}_{timestamp}.{extension}"
        
        if directory:
            counter = 1
            while (directory / filename).exists():
                filename = f"{base_name}_{timestamp}_{counter}.{extension}"
                counter += 1
        
        return filename
    
    def save_json(self, data: Dict[Any, Any], filename: str, directory: Path = None) -> bool:
        """Save data as JSON file"""
        try:
            if directory is None:
                directory = self.temp_dir
            
            filepath = directory / filename
            with open(filepath, 'w', encoding='utf-8') as file:
                json.dump(data, file, indent=2, ensure_ascii=False)
            
            log_info(f"JSON saved: {filepath}", "FILE_MANAGER")
            return True
        except Exception as e:
            log_error(f"Failed to save JSON {filename}", "FILE_MANAGER", e)
            return False
    
    def load_json(self, filename: str, directory: Path = None) -> Optional[Dict[Any, Any]]:
        """Load data from JSON file"""
        try:
            if directory is None:
                directory = self.temp_dir
            
            filepath = directory / filename
            with open(filepath, 'r', encoding='utf-8') as file:
                data = json.load(file)
            
            log_info(f"JSON loaded: {filepath}", "FILE_MANAGER")
            return data
        except Exception as e:
            log_error(f"Failed to load JSON {filename}", "FILE_MANAGER", e)
            return None
    
    def delete_file(self, filepath: Path) -> bool:
        """Delete a single file"""
        try:
            if filepath.exists():
                filepath.unlink()
                log_info(f"File deleted: {filepath}", "FILE_MANAGER")
                return True
            else:
                log_warning(f"File not found for deletion: {filepath}", "FILE_MANAGER")
                return False
        except Exception as e:
            log_error(f"Failed to delete file {filepath}", "FILE_MANAGER", e)
            return False
    
    def cleanup_temp_files(self, max_age_hours: int = 24) -> int:
        """Clean up temporary files older than specified hours"""
        cleaned_count = 0
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        
        try:
            for file_path in self.temp_dir.rglob("*"):
                if file_path.is_file():
                    file_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                    if file_time < cutoff_time:
                        if self.delete_file(file_path):
                            cleaned_count += 1
            
            log_info(f"Cleaned up {cleaned_count} temporary files", "FILE_MANAGER")
            return cleaned_count
        except Exception as e:
            log_error("Failed to cleanup temp files", "FILE_MANAGER", e)
            return 0
    
    def get_file_hash(self, filepath: Path) -> Optional[str]:
        """Generate MD5 hash of file"""
        try:
            hash_md5 = hashlib.md5()
            with open(filepath, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception as e:
            log_error(f"Failed to generate hash for {filepath}", "FILE_MANAGER", e)
            return None
    
    def get_directory_size(self, directory: Path) -> int:
        """Get total size of directory in bytes"""
        try:
            total_size = 0
            for file_path in directory.rglob("*"):
                if file_path.is_file():
                    total_size += file_path.stat().st_size
            return total_size
        except Exception as e:
            log_error(f"Failed to calculate directory size {directory}", "FILE_MANAGER", e)
            return 0
    
    def format_file_size(self, size_bytes: int) -> str:
        """Format file size in human readable format"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"
    
    def move_file(self, source: Path, destination: Path) -> bool:
        """Move file from source to destination"""
        try:
            # Create destination directory if it doesn't exist
            destination.parent.mkdir(parents=True, exist_ok=True)
            
            shutil.move(str(source), str(destination))
            log_info(f"File moved: {source} -> {destination}", "FILE_MANAGER")
            return True
        except Exception as e:
            log_error(f"Failed to move file {source} -> {destination}", "FILE_MANAGER", e)
            return False
    
    def copy_file(self, source: Path, destination: Path) -> bool:
        """Copy file from source to destination"""
        try:
            # Create destination directory if it doesn't exist
            destination.parent.mkdir(parents=True, exist_ok=True)
            
            shutil.copy2(str(source), str(destination))
            log_info(f"File copied: {source} -> {destination}", "FILE_MANAGER")
            return True
        except Exception as e:
            log_error(f"Failed to copy file {source} -> {destination}", "FILE_MANAGER", e)
            return False

# Global file manager instance
file_manager = FileManager()

# Export commonly used functions
def get_temp_path(filename: str) -> Path:
    return file_manager.get_temp_path(filename)

def get_video_path(filename: str) -> Path:
    return file_manager.get_video_path(filename)

def get_audio_path(filename: str) -> Path:
    return file_manager.get_audio_path(filename)

def get_thumbnail_path(filename: str) -> Path:
    return file_manager.get_thumbnail_path(filename)

def cleanup_temp_files(max_age_hours: int = 24) -> int:
    return file_manager.cleanup_temp_files(max_age_hours)