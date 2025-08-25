"""
Stock Video Fetcher for YouTube Automation Bot
Downloads free stock videos from Pexels and Pixabay based on keywords
"""

import os
import requests
import json
import time
import random
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
import hashlib
from urllib.parse import urlparse

from utils.logger import log_info, log_error, log_warning, log_debug
from utils.file_manager import get_temp_path, file_manager

class StockVideoFetcher:
    def __init__(self, config, api_keys):
        """Initialize stock video fetcher"""
        self.config = config
        self.api_keys = api_keys
        self.stock_config = config.get('stock_videos', {})
        
        # API settings
        self.pexels_api_key = api_keys.get('pexels', {}).get('api_key')
        self.pixabay_api_key = api_keys.get('pixabay', {}).get('api_key')
        
        # Fetch settings
        self.videos_per_topic = self.stock_config.get('videos_per_topic', 5)
        self.download_quality = self.stock_config.get('download_quality', 'hd')
        self.cache_duration = self.stock_config.get('cache_duration', 7)
        
        # Cache directory
        self.cache_dir = get_temp_path("video_cache")
        self.cache_dir.mkdir(exist_ok=True)
        
        # Rate limiting
        self.last_request_time = {}
        self.min_request_interval = 1.0  # seconds between requests
        
        # Video cache metadata
        self.cache_metadata_file = self.cache_dir / "cache_metadata.json"
        self.cache_metadata = self._load_cache_metadata()
        
        log_info("Stock Video Fetcher initialized", "STOCK_FETCHER")
    
    def _load_cache_metadata(self) -> Dict[str, Any]:
        """Load cache metadata from file"""
        try:
            if self.cache_metadata_file.exists():
                with open(self.cache_metadata_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            log_error("Failed to load cache metadata", "STOCK_FETCHER", e)
            return {}
    
    def _save_cache_metadata(self):
        """Save cache metadata to file"""
        try:
            with open(self.cache_metadata_file, 'w') as f:
                json.dump(self.cache_metadata, f, indent=2)
        except Exception as e:
            log_error("Failed to save cache metadata", "STOCK_FETCHER", e)
    
    def _rate_limit(self, source: str):
        """Implement rate limiting for API calls"""
        current_time = time.time()
        last_time = self.last_request_time.get(source, 0)
        
        time_diff = current_time - last_time
        if time_diff < self.min_request_interval:
            sleep_time = self.min_request_interval - time_diff
            time.sleep(sleep_time)
        
        self.last_request_time[source] = time.time()
    
    def search_pexels_videos(self, query: str, per_page: int = 15, orientation: str = "all") -> List[Dict[str, Any]]:
        """Search for videos on Pexels with orientation filter"""
        try:
            if not self.pexels_api_key or self.pexels_api_key == "YOUR_PEXELS_API_KEY":
                log_warning("Pexels API key not configured", "STOCK_FETCHER")
                return []
            
            self._rate_limit("pexels")
            
            url = "https://api.pexels.com/videos/search"
            headers = {"Authorization": self.pexels_api_key}
            params = {
                "query": query,
                "per_page": per_page,
                "orientation": orientation,  # FIXED: Add orientation filter
                "size": "medium"
            }
            
            log_debug(f"Searching Pexels for: {query} (orientation: {orientation})", "STOCK_FETCHER")
            
            response = requests.get(url, headers=headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                videos = []
                
                for video in data.get('videos', []):
                    # Find best quality video file
                    video_files = video.get('video_files', [])
                    best_file = self._select_best_video_file(video_files)
                    
                    if best_file:
                        videos.append({
                            'id': video['id'],
                            'source': 'pexels',
                            'url': best_file['link'],
                            'quality': best_file.get('quality', 'unknown'),
                            'width': best_file.get('width', 0),
                            'height': best_file.get('height', 0),
                            'duration': video.get('duration', 0),
                            'user': video.get('user', {}).get('name', 'Unknown'),
                            'query': query,
                            'orientation': orientation  # FIXED: Track orientation
                        })
                
                log_info(f"Found {len(videos)} {orientation} videos on Pexels for: {query}", "STOCK_FETCHER")
                return videos
            
            elif response.status_code == 429:
                log_warning("Pexels API rate limit reached", "STOCK_FETCHER")
                time.sleep(60)
                return []
            
            else:
                log_error(f"Pexels API error: {response.status_code}", "STOCK_FETCHER")
                return []
                
        except Exception as e:
            log_error(f"Failed to search Pexels videos for: {query}", "STOCK_FETCHER", e)
            return []
    
    def search_pixabay_videos(self, query: str, per_page: int = 15) -> List[Dict[str, Any]]:
        """Search for videos on Pixabay"""
        try:
            if not self.pixabay_api_key or self.pixabay_api_key == "YOUR_PIXABAY_API_KEY":
                log_warning("Pixabay API key not configured", "STOCK_FETCHER")
                return []
            
            self._rate_limit("pixabay")
            
            url = "https://pixabay.com/api/videos/"
            params = {
                "key": self.pixabay_api_key,
                "q": query,
                "per_page": per_page,
                "video_type": "all",
                "min_duration": 5,
                "safesearch": "true"
            }
            
            log_debug(f"Searching Pixabay for: {query}", "STOCK_FETCHER")
            
            response = requests.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                videos = []
                
                for video in data.get('hits', []):
                    # Get medium quality video
                    video_url = video.get('videos', {}).get('medium', {}).get('url')
                    
                    if video_url:
                        videos.append({
                            'id': video['id'],
                            'source': 'pixabay',
                            'url': video_url,
                            'quality': 'medium',
                            'width': video.get('videos', {}).get('medium', {}).get('width', 0),
                            'height': video.get('videos', {}).get('medium', {}).get('height', 0),
                            'duration': video.get('duration', 0),
                            'user': video.get('user', 'Unknown'),
                            'query': query
                        })
                
                log_info(f"Found {len(videos)} videos on Pixabay for: {query}", "STOCK_FETCHER")
                return videos
            
            else:
                log_error(f"Pixabay API error: {response.status_code}", "STOCK_FETCHER")
                return []
                
        except Exception as e:
            log_error(f"Failed to search Pixabay videos for: {query}", "STOCK_FETCHER", e)
            return []
    
    def _select_best_video_file(self, video_files: List[Dict]) -> Optional[Dict]:
        """Select the best quality video file from available options"""
        if not video_files:
            return None
        
        # Quality priority: hd, sd, mobile
        quality_priority = ['hd', 'sd', 'mobile']
        
        for quality in quality_priority:
            for file in video_files:
                if file.get('quality') == quality:
                    return file
        
        # If no preferred quality found, return first available
        return video_files[0]
    
    def download_video(self, video_info: Dict[str, Any]) -> Optional[Path]:
        """Download a single video"""
        try:
            video_url = video_info['url']
            video_id = video_info['id']
            source = video_info['source']
            
            # Generate filename
            url_hash = hashlib.md5(video_url.encode()).hexdigest()[:8]
            filename = f"{source}_{video_id}_{url_hash}.mp4"
            file_path = self.cache_dir / filename
            
            # Check if already downloaded
            if file_path.exists():
                log_debug(f"Video already cached: {filename}", "STOCK_FETCHER")
                return file_path
            
            log_info(f"Downloading video: {filename}", "STOCK_FETCHER")
            
            # Download video
            response = requests.get(video_url, stream=True, timeout=60)
            response.raise_for_status()
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            # Update cache metadata
            self.cache_metadata[str(file_path)] = {
                'video_info': video_info,
                'downloaded_at': datetime.now().isoformat(),
                'file_size': file_path.stat().st_size
            }
            self._save_cache_metadata()
            
            log_info(f"Video downloaded successfully: {filename}", "STOCK_FETCHER")
            return file_path
            
        except Exception as e:
            log_error(f"Failed to download video: {video_info.get('id', 'unknown')}", "STOCK_FETCHER", e)
            return None
    
    def fetch_videos_for_keywords(self, keywords: List[str], max_videos: int = None, video_type: str = "long") -> List[Path]:
        """Fetch videos for given keywords with strict type separation"""
        try:
            if max_videos is None:
                max_videos = self.videos_per_topic
            
            # FIXED: Strict orientation and keyword separation
            if video_type == "short":
                orientation = "portrait"
                search_prefix = "vertical mobile"
                file_prefix = "short_portrait"
                log_info(f"Fetching PORTRAIT videos for SHORTS with vertical keywords", "STOCK_FETCHER")
            else:
                orientation = "landscape" 
                search_prefix = "horizontal desktop"
                file_prefix = "long_landscape"
                log_info(f"Fetching LANDSCAPE videos for LONG FORMAT with horizontal keywords", "STOCK_FETCHER")
            
            # FIXED: Use completely different search terms for each type
            if video_type == "short":
                # Short video keywords - focus on mobile/vertical content
                search_keywords = [f"{search_prefix} {kw}" for kw in keywords[:2]]
                search_keywords.extend(["portrait phone", "vertical mobile", "smartphone vertical"])
            else:
                # Long video keywords - focus on desktop/horizontal content  
                search_keywords = [f"{search_prefix} {kw}" for kw in keywords[:2]]
                search_keywords.extend(["landscape wide", "horizontal desktop", "cinematic wide"])
            
            all_videos = []
            downloaded_paths = []
            
            # Search with type-specific terms
            for keyword in search_keywords[:3]:  # Limit to 3 searches
                log_info(f"Searching {orientation} videos for: {keyword}", "STOCK_FETCHER")
                
                try:
                    # Search Pexels with strict orientation
                    pexels_videos = self.search_pexels_videos(keyword, per_page=10, orientation=orientation)
                    
                    # FIXED: Filter by actual aspect ratio
                    filtered_videos = []
                    for vid in pexels_videos:
                        width = vid.get('width', 0)
                        height = vid.get('height', 0)
                        if width > 0 and height > 0:
                            aspect_ratio = width / height
                            if video_type == "short" and aspect_ratio < 1.0:  # Portrait (9:16)
                                filtered_videos.append(vid)
                            elif video_type == "long" and aspect_ratio > 1.0:  # Landscape (16:9)
                                filtered_videos.append(vid)
                    
                    all_videos.extend(filtered_videos)
                    log_info(f"Added {len(filtered_videos)} {orientation} videos", "STOCK_FETCHER")
                    
                except Exception as e:
                    log_error(f"Search failed for {keyword}: {str(e)}", "STOCK_FETCHER")
                
                time.sleep(1)  # Rate limiting
            
            # Remove duplicates
            unique_videos = []
            seen_ids = set()
            
            for video in all_videos:
                video_key = f"{video['source']}_{video['id']}"
                if video_key not in seen_ids:
                    unique_videos.append(video)
                    seen_ids.add(video_key)
            
            random.shuffle(unique_videos)
            
            # Download with type-specific naming
            for video in unique_videos[:max_videos]:
                try:
                    # FIXED: Type-specific filename
                    video_path = self._download_video_with_type_prefix(video, file_prefix)
                    if video_path:
                        downloaded_paths.append(video_path)
                    
                    if len(downloaded_paths) >= max_videos:
                        break
                    
                    time.sleep(0.5)
                except Exception as e:
                    log_error(f"Failed to download {video_type} video: {str(e)}", "STOCK_FETCHER")
                    continue
            
            log_info(f"Total {orientation} videos for {video_type}: {len(downloaded_paths)}", "STOCK_FETCHER")
            return downloaded_paths
            
        except Exception as e:
            log_error(f"Failed to fetch {video_type} videos: {e}", "STOCK_FETCHER", e)
            return []

    def _download_video_with_type_prefix(self, video_info: Dict[str, Any], file_prefix: str) -> Optional[Path]:
        """Download video with type-specific prefix"""
        try:
            video_url = video_info['url']
            video_id = video_info['id']
            source = video_info['source']
            
            # FIXED: Clear type-specific filename
            url_hash = hashlib.md5(video_url.encode()).hexdigest()[:8]
            filename = f"{file_prefix}_{source}_{video_id}_{url_hash}.mp4"
            file_path = self.cache_dir / filename
            
            # Ensure cache directory exists
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Check if already downloaded
            if file_path.exists():
                log_info(f"Video already cached: {filename}", "STOCK_FETCHER")
                return file_path
            
            log_info(f"Downloading {file_prefix} video: {filename}", "STOCK_FETCHER")
            
            # Download video
            response = requests.get(video_url, stream=True, timeout=60)
            response.raise_for_status()
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            log_info(f"Downloaded: {filename}", "STOCK_FETCHER")
            return file_path
            
        except Exception as e:
            log_error(f"Failed to download video: {e}", "STOCK_FETCHER", e)
            return None

    def _download_video_with_type(self, video_info: Dict[str, Any], video_type: str) -> Optional[Path]:
        """Download video with type-specific filename"""
        try:
            video_url = video_info['url']
            video_id = video_info['id']
            source = video_info['source']
            
            # FIXED: Type-specific filename
            url_hash = hashlib.md5(video_url.encode()).hexdigest()[:8]
            filename = f"{source}_{video_type}_{video_id}_{url_hash}.mp4"
            file_path = self.cache_dir / filename
            
            # Check if already downloaded
            if file_path.exists():
                log_debug(f"Video already cached: {filename}", "STOCK_FETCHER")
                return file_path
            
            log_info(f"Downloading {video_type} video: {filename}", "STOCK_FETCHER")
            
            # Download video
            response = requests.get(video_url, stream=True, timeout=60)
            response.raise_for_status()
            
            # FIXED: Ensure directory exists before writing
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            # Update cache metadata
            self.cache_metadata[str(file_path)] = {
                'video_info': video_info,
                'video_type': video_type,
                'downloaded_at': datetime.now().isoformat(),
                'file_size': file_path.stat().st_size
            }
            self._save_cache_metadata()
            
            log_info(f"{video_type.title()} video downloaded: {filename}", "STOCK_FETCHER")
            return file_path
            
        except Exception as e:
            log_error(f"Failed to download {video_type} video: {video_info.get('id', 'unknown')}", "STOCK_FETCHER", e)
            return None

    def _download_video_with_orientation(self, video_info: Dict[str, Any], orientation: str) -> Optional[Path]:
        """Download video with orientation-specific filename"""
        try:
            video_url = video_info['url']
            video_id = video_info['id']
            source = video_info['source']
            
            # Generate filename with orientation
            url_hash = hashlib.md5(video_url.encode()).hexdigest()[:8]
            filename = f"{source}_{orientation}_{video_id}_{url_hash}.mp4"
            file_path = self.cache_dir / filename
            
            # Check if already downloaded
            if file_path.exists():
                log_debug(f"Video already cached: {filename}", "STOCK_FETCHER")
                return file_path
            
            log_info(f"Downloading {orientation} video: {filename}", "STOCK_FETCHER")
            
            # Download video
            response = requests.get(video_url, stream=True, timeout=60)
            response.raise_for_status()
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            # Update cache metadata
            self.cache_metadata[str(file_path)] = {
                'video_info': video_info,
                'orientation': orientation,
                'downloaded_at': datetime.now().isoformat(),
                'file_size': file_path.stat().st_size
            }
            self._save_cache_metadata()
            
            log_info(f"{orientation.title()} video downloaded successfully: {filename}", "STOCK_FETCHER")
            return file_path
            
        except Exception as e:
            log_error(f"Failed to download {orientation} video: {video_info.get('id', 'unknown')}", "STOCK_FETCHER", e)
            return None
    
    def clean_old_cache(self):
        """Clean old cached videos"""
        try:
            cutoff_date = datetime.now() - timedelta(days=self.cache_duration)
            cleaned_count = 0
            
            for file_path_str, metadata in list(self.cache_metadata.items()):
                try:
                    downloaded_at = datetime.fromisoformat(metadata['downloaded_at'])
                    if downloaded_at < cutoff_date:
                        file_path = Path(file_path_str)
                        if file_path.exists():
                            file_path.unlink()
                        del self.cache_metadata[file_path_str]
                        cleaned_count += 1
                except:
                    # Remove invalid entries
                    del self.cache_metadata[file_path_str]
                    cleaned_count += 1
            
            if cleaned_count > 0:
                self._save_cache_metadata()
                log_info(f"Cleaned {cleaned_count} old cached videos", "STOCK_FETCHER")
            
        except Exception as e:
            log_error("Failed to clean old cache", "STOCK_FETCHER", e)
    
    def get_cache_info(self) -> Dict[str, Any]:
        """Get information about current cache"""
        try:
            total_files = len(list(self.cache_dir.glob("*.mp4")))
            total_size = sum(f.stat().st_size for f in self.cache_dir.glob("*.mp4"))
            
            return {
                'cache_dir': str(self.cache_dir),
                'total_files': total_files,
                'total_size_mb': total_size / (1024 * 1024),
                'metadata_entries': len(self.cache_metadata)
            }
            
        except Exception as e:
            log_error("Failed to get cache info", "STOCK_FETCHER", e)
            return {}
    
    def test_apis(self) -> Dict[str, bool]:
        """Test API connectivity and keys"""
        results = {}
        
        # Test Pexels
        try:
            if self.pexels_api_key and self.pexels_api_key != "YOUR_PEXELS_API_KEY":
                test_videos = self.search_pexels_videos("nature", per_page=1)
                results['pexels'] = len(test_videos) > 0
            else:
                results['pexels'] = False
        except:
            results['pexels'] = False
        
        # Test Pixabay
        try:
            if self.pixabay_api_key and self.pixabay_api_key != "YOUR_PIXABAY_API_KEY":
                test_videos = self.search_pixabay_videos("nature", per_page=1)
                results['pixabay'] = len(test_videos) > 0
            else:
                results['pixabay'] = False
        except:
            results['pixabay'] = False
        
        log_info(f"API test results: {results}", "STOCK_FETCHER")
        return results

# Factory function
def create_stock_video_fetcher(config, api_keys):
    """Create stock video fetcher instance"""
    return StockVideoFetcher(config, api_keys)