"""
YouTube Uploader Module for YouTube Automation Bot
Handles automatic video uploads to YouTube using YouTube Data API v3
"""

import os
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
import pickle
import re

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
except ImportError:
    # Handle missing Google libraries gracefully
    Request = None
    Credentials = None
    InstalledAppFlow = None
    build = None
    HttpError = None
    MediaFileUpload = None

from utils.logger import log_info, log_error, log_warning, log_upload_status
from utils.file_manager import get_temp_path

class YouTubeUploader:
    def __init__(self, config, api_keys):
        """Initialize YouTube uploader"""
        self.config = config
        self.api_keys = api_keys
        self.youtube_config = config.get('youtube', {})
        
        # YouTube API settings
        self.scopes = [
            'https://www.googleapis.com/auth/youtube.upload',
            'https://www.googleapis.com/auth/youtube',
            'https://www.googleapis.com/auth/youtube.force-ssl'
        ]
        self.api_service_name = 'youtube'
        self.api_version = 'v3'
        
        # Upload settings
        self.privacy_status = self.youtube_config.get('privacy_status', 'public')
        self.category_id = self.youtube_config.get('category_id', '22')  # People & Blogs
        self.default_language = self.youtube_config.get('default_language', 'en')
        self.upload_delay = self.youtube_config.get('upload_delay', 30)
        
        # Credentials
        self.credentials_file = self.api_keys.get('youtube', {}).get('credentials_file', 'config/youtube_credentials.json')
        self.token_file = get_temp_path('youtube_token.pickle')
        
        # YouTube service
        self.youtube_service = None
        self._initialize_youtube_service()
        
        # Upload statistics
        self.upload_stats = {
            'total_uploads': 0,
            'successful_uploads': 0,
            'failed_uploads': 0,
            'last_upload': None
        }
        
        log_info("YouTube Uploader initialized", "YOUTUBE_UPLOADER")
    
    def _initialize_youtube_service(self):
        """Initialize YouTube API service with authentication"""
        try:
            if not all([Request, Credentials, InstalledAppFlow, build]):
                raise ImportError("Google API libraries not installed")
            
            creds = None
            
            # Load existing token
            if self.token_file.exists():
                try:
                    with open(self.token_file, 'rb') as token:
                        creds = pickle.load(token)
                except Exception as e:
                    log_warning("Failed to load existing token", "YOUTUBE_UPLOADER")
            
            # If no valid credentials, get new ones
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    try:
                        creds.refresh(Request())
                        log_info("YouTube credentials refreshed", "YOUTUBE_UPLOADER")
                    except Exception as e:
                        log_warning("Failed to refresh credentials", "YOUTUBE_UPLOADER")
                        creds = None
                
                if not creds:
                    # Run OAuth flow
                    if not os.path.exists(self.credentials_file):
                        log_error(f"YouTube credentials file not found: {self.credentials_file}", "YOUTUBE_UPLOADER")
                        return
                    
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_file, self.scopes
                    )
                    creds = flow.run_local_server(port=0)
                    log_info("New YouTube credentials obtained", "YOUTUBE_UPLOADER")
                
                # Save credentials
                with open(self.token_file, 'wb') as token:
                    pickle.dump(creds, token)
            
            # Build YouTube service
            self.youtube_service = build(self.api_service_name, self.api_version, credentials=creds)
            log_info("YouTube API service initialized", "YOUTUBE_UPLOADER")
            
        except ImportError as e:
            log_error("Google API libraries not installed. Run: pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client", "YOUTUBE_UPLOADER")
        except Exception as e:
            log_error("Failed to initialize YouTube service", "YOUTUBE_UPLOADER", e)
    
    def upload_video(self, video_path: Path, metadata: Dict[str, Any], 
                thumbnail_path: Optional[Path] = None, video_type: str = "long") -> Optional[str]:
        """Upload video to YouTube with enhanced metadata"""
        try:
            if not self.youtube_service:
                log_error("YouTube service not initialized", "YOUTUBE_UPLOADER")
                return None
            
            if not video_path.exists():
                log_error(f"Video file not found: {video_path}", "YOUTUBE_UPLOADER")
                return None
            
            title = metadata.get('title', 'Untitled Video')
            description = metadata.get('description', '')
            tags = metadata.get('tags', [])
            
            log_info(f"Uploading {video_type} video: {title}", "YOUTUBE_UPLOADER")
            
            # ENHANCED: Auto-generate better metadata
            enhanced_metadata = self._enhance_metadata(metadata, video_type)
            
            # Prepare upload metadata
            body = {
                'snippet': {
                    'title': enhanced_metadata['title'],
                    'description': enhanced_metadata['description'],
                    'tags': enhanced_metadata['tags'],
                    'categoryId': self._get_category_id(video_type),
                    'defaultLanguage': self.default_language,
                    'defaultAudioLanguage': self.default_language
                },
                'status': {
                    'privacyStatus': self.privacy_status,
                    'selfDeclaredMadeForKids': False,
                    'embeddable': True,
                    'publicStatsViewable': True
                }
            }
            
            # Add video type specific settings
            if video_type == "short":
                # YouTube Shorts specific settings
                body['snippet']['description'] += "\n\n#Shorts #YouTubeShorts"
            
            # Create media upload
            media = MediaFileUpload(
                str(video_path),
                chunksize=-1,
                resumable=True,
                mimetype='video/*'
            )
            
            # Execute upload
            insert_request = self.youtube_service.videos().insert(
                part=','.join(body.keys()),
                body=body,
                media_body=media
            )
            
            video_id = self._execute_upload(insert_request, title)
            
            if video_id:
                # Upload thumbnail if provided
                if thumbnail_path and thumbnail_path.exists():
                    self._upload_thumbnail(video_id, thumbnail_path)
                
                # Set additional settings
                self._set_video_settings(video_id, video_type)
                
                # Update statistics
                self.upload_stats['successful_uploads'] += 1
                self.upload_stats['last_upload'] = datetime.now().isoformat()
                
                log_upload_status(title, "YouTube", "SUCCESS", video_id)
                
                # Wait before next upload to avoid rate limits
                time.sleep(self.upload_delay)
                
                return video_id
            else:
                self.upload_stats['failed_uploads'] += 1
                log_upload_status(title, "YouTube", "FAILED")
                return None
                
        except Exception as e:
            self.upload_stats['failed_uploads'] += 1
            log_error(f"Failed to upload video: {video_path.name}", "YOUTUBE_UPLOADER", e)
            log_upload_status(metadata.get('title', 'Unknown'), "YouTube", "ERROR")
            return None
        finally:
            self.upload_stats['total_uploads'] += 1

    def _enhance_metadata(self, metadata: Dict[str, Any], video_type: str) -> Dict[str, Any]:
        """Enhance metadata for better YouTube optimization"""
        try:
            title = metadata.get('title', 'Amazing Video')
            description = metadata.get('description', '')
            tags = metadata.get('tags', [])
            
            # ENHANCED: Better title formatting
            enhanced_title = self._optimize_title(title, video_type)
            
            # ENHANCED: Better description with SEO
            enhanced_description = self._create_seo_description(description, title, video_type)
            
            # ENHANCED: Better tags
            enhanced_tags = self._optimize_tags(tags, title, video_type)
            
            return {
                'title': enhanced_title,
                'description': enhanced_description,
                'tags': enhanced_tags
            }
            
        except Exception as e:
            log_error("Failed to enhance metadata", "YOUTUBE_UPLOADER", e)
            return metadata

    def _optimize_title(self, title: str, video_type: str) -> str:
        """Optimize title for YouTube"""
        title = self._clean_title(title)
        
        # Add emojis for better CTR
        if video_type == "short":
            if not any(emoji in title for emoji in ['🔥', '⚡', '🚀', '✨']):
                title = f"🔥 {title}"
        else:
            if not any(emoji in title for emoji in ['🎯', '📚', '🔍', '💡']):
                title = f"💡 {title}"
        
        return title[:100]  # YouTube limit

    def _create_seo_description(self, description: str, title: str, video_type: str) -> str:
        """Create SEO-optimized description"""
        # Clean existing description
        description = self._clean_description(description)
        
        # Add structured description
        seo_description = f"""🎯 {title}

    {description}

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    📌 What you'll learn:
    - Amazing insights about this topic
    - Practical knowledge you can use
    - Expert perspectives and analysis

    🔔 Subscribe to Mister AI for more amazing content!
    👍 Like this video if you found it helpful!
    💬 Comment below with your thoughts!

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    🏷️ Tags: """
        
        if video_type == "short":
            seo_description += "\n\n#Shorts #YouTubeShorts #Viral #QuickFacts"
        else:
            seo_description += "\n\n#Educational #Learning #MisterAI #Knowledge"
        
        seo_description += "\n\n⚠️ This content is for educational and entertainment purposes only."
        
        return seo_description[:5000]  # YouTube limit

    def _optimize_tags(self, tags: List[str], title: str, video_type: str) -> List[str]:
        """Optimize tags for better discoverability"""
        # Start with existing tags
        optimized_tags = self._clean_tags(tags)
        
        # Add video type specific tags
        if video_type == "short":
            base_tags = ["shorts", "youtube shorts", "viral", "quick facts", "amazing facts"]
        else:
            base_tags = ["educational", "learning", "tutorial", "explained", "mister ai"]
        
        # Add title-based tags
        title_words = title.lower().split()
        title_tags = [word for word in title_words if len(word) > 3]
        
        # Combine and deduplicate
        all_tags = optimized_tags + base_tags + title_tags[:5]
        unique_tags = []
        for tag in all_tags:
            if tag.lower() not in [t.lower() for t in unique_tags]:
                unique_tags.append(tag)
        
        return unique_tags[:15]  # YouTube recommends max 15 tags

    def _get_category_id(self, video_type: str) -> str:
        """Get appropriate category ID based on video type"""
        if video_type == "short":
            return "24"  # Entertainment
        else:
            return "27"  # Education
        
    def _set_video_settings(self, video_id: str, video_type: str):
        """Set additional video settings after upload"""
        try:
            # For now, just log the settings
            log_info(f"Video {video_id} uploaded as {video_type}", "YOUTUBE_UPLOADER")
            
            # TODO: Add captions, end screens, cards, etc.
            
        except Exception as e:
            log_warning(f"Failed to set additional settings for {video_id}", "YOUTUBE_UPLOADER")
    
    def _execute_upload(self, insert_request, title: str) -> Optional[str]:
        """Execute the upload request with retry logic"""
        max_retries = 3
        retriable_exceptions = (HttpError,) if HttpError else ()
        retriable_status_codes = [500, 502, 503, 504]
        
        for retry in range(max_retries + 1):
            try:
                response = None
                
                while response is None:
                    try:
                        status, response = insert_request.next_chunk()
                        if status:
                            progress = int(status.progress() * 100)
                            log_info(f"Upload progress: {progress}% - {title}", "YOUTUBE_UPLOADER")
                    
                    except HttpError as e:
                        if e.resp.status in retriable_status_codes:
                            log_warning(f"Retriable error {e.resp.status}, retrying...", "YOUTUBE_UPLOADER")
                            response = None
                        else:
                            raise
                    
                    except Exception as e:
                        log_error(f"Unexpected error during upload: {str(e)}", "YOUTUBE_UPLOADER")
                        raise
                
                if response:
                    video_id = response.get('id')
                    if video_id:
                        log_info(f"Video uploaded successfully: {video_id}", "YOUTUBE_UPLOADER")
                        return video_id
                    else:
                        log_error("Upload completed but no video ID returned", "YOUTUBE_UPLOADER")
                        return None
                        
            except retriable_exceptions as e:
                if retry < max_retries:
                    wait_time = 2 ** retry
                    log_warning(f"Upload failed, retrying in {wait_time} seconds... (attempt {retry + 1})", "YOUTUBE_UPLOADER")
                    time.sleep(wait_time)
                else:
                    log_error(f"Upload failed after {max_retries} retries", "YOUTUBE_UPLOADER", e)
                    return None
            
            except Exception as e:
                log_error(f"Non-retriable error during upload", "YOUTUBE_UPLOADER", e)
                return None
        
        return None
    
    def _upload_thumbnail(self, video_id: str, thumbnail_path: Path) -> bool:
        """Upload thumbnail for video"""
        try:
            if not thumbnail_path.exists():
                log_warning(f"Thumbnail file not found: {thumbnail_path}", "YOUTUBE_UPLOADER")
                return False
            
            log_info(f"Uploading thumbnail for video: {video_id}", "YOUTUBE_UPLOADER")
            
            thumbnail_upload = MediaFileUpload(
                str(thumbnail_path),
                mimetype='image/jpeg'
            )
            
            self.youtube_service.thumbnails().set(
                videoId=video_id,
                media_body=thumbnail_upload
            ).execute()
            
            log_info(f"Thumbnail uploaded successfully for video: {video_id}", "YOUTUBE_UPLOADER")
            return True
            
        except Exception as e:
            log_error(f"Failed to upload thumbnail for video: {video_id}", "YOUTUBE_UPLOADER", e)
            return False
    
    def _clean_title(self, title: str) -> str:
        """Clean and validate video title"""
        # YouTube title limit is 100 characters
        title = title.strip()
        if len(title) > 100:
            title = title[:97] + "..."
        
        # Remove problematic characters
        title = re.sub(r'[<>]', '', title)
        
        return title
    
    def _clean_description(self, description: str) -> str:
        """Clean and validate video description"""
        # YouTube description limit is 5000 characters
        description = description.strip()
        if len(description) > 5000:
            description = description[:4997] + "..."
        
        # Add disclaimer and engagement prompts
        footer = "\n\n" + \
                "🔔 Subscribe for more amazing content!\n" + \
                "👍 Like this video if you found it helpful!\n" + \
                "💬 Leave a comment with your thoughts!\n\n" + \
                "This content is for educational and entertainment purposes only."
        
        if len(description) + len(footer) <= 5000:
            description += footer
        
        return description
    
    def _clean_tags(self, tags: List[str]) -> List[str]:
        """Clean and validate video tags"""
        cleaned_tags = []
        
        for tag in tags:
            if isinstance(tag, str):
                # Clean tag
                tag = tag.strip().lower()
                tag = re.sub(r'[^a-zA-Z0-9\s-]', '', tag)
                
                # Skip empty or very short tags
                if len(tag) < 2:
                    continue
                
                # Limit tag length (YouTube limit is 500 characters total)
                if len(tag) > 30:
                    tag = tag[:30]
                
                cleaned_tags.append(tag)
        
        # Limit total number of tags
        return cleaned_tags[:15]
    
    def upload_video_pair(self, video_paths: Dict[str, Path], 
                         content_pair: Dict[str, Any],
                         thumbnail_paths: Dict[str, Path] = None) -> Dict[str, Optional[str]]:
        """Upload both short and long videos"""
        try:
            results = {}
            
            # Upload short video
            if 'short_video' in video_paths and video_paths['short_video']:
                short_metadata = content_pair.get('short_video', {}).get('metadata', {})
                short_thumbnail = thumbnail_paths.get('short_video') if thumbnail_paths else None
                
                short_video_id = self.upload_video(
                    video_paths['short_video'],
                    short_metadata,
                    short_thumbnail
                )
                results['short_video_id'] = short_video_id
            
            # Upload long video
            if 'long_video' in video_paths and video_paths['long_video']:
                long_metadata = content_pair.get('long_video', {}).get('metadata', {})
                long_thumbnail = thumbnail_paths.get('long_video') if thumbnail_paths else None
                
                long_video_id = self.upload_video(
                    video_paths['long_video'],
                    long_metadata,
                    long_thumbnail
                )
                results['long_video_id'] = long_video_id
            
            log_info(f"Video pair upload completed", "YOUTUBE_UPLOADER")
            return results
            
        except Exception as e:
            log_error("Failed to upload video pair", "YOUTUBE_UPLOADER", e)
            return {}
    
    def get_upload_stats(self) -> Dict[str, Any]:
        """Get upload statistics"""
        return self.upload_stats.copy()
    
    def get_video_info(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Get information about uploaded video"""
        try:
            if not self.youtube_service:
                return None
            
            response = self.youtube_service.videos().list(
                part='snippet,status,statistics',
                id=video_id
            ).execute()
            
            if response['items']:
                video = response['items'][0]
                return {
                    'id': video_id,
                    'title': video['snippet']['title'],
                    'description': video['snippet']['description'],
                    'published_at': video['snippet']['publishedAt'],
                    'privacy_status': video['status']['privacyStatus'],
                    'view_count': video.get('statistics', {}).get('viewCount', 0),
                    'like_count': video.get('statistics', {}).get('likeCount', 0),
                    'comment_count': video.get('statistics', {}).get('commentCount', 0),
                    'url': f"https://www.youtube.com/watch?v={video_id}"
                }
            
            return None
            
        except Exception as e:
            log_error(f"Failed to get video info: {video_id}", "YOUTUBE_UPLOADER", e)
            return None
    
    def test_connection(self) -> bool:
        """Test YouTube API connection"""
        try:
            if not self.youtube_service:
                return False
            
            # Try to get channel info
            response = self.youtube_service.channels().list(
                part='snippet',
                mine=True
            ).execute()
            
            if response['items']:
                channel = response['items'][0]
                channel_title = channel['snippet']['title']
                log_info(f"YouTube API connection successful - Channel: {channel_title}", "YOUTUBE_UPLOADER")
                return True
            
            return False
            
        except Exception as e:
            log_error("YouTube API connection test failed", "YOUTUBE_UPLOADER", e)
            return False

# Factory function
def create_youtube_uploader(config, api_keys):
    """Create YouTube uploader instance"""
    return YouTubeUploader(config, api_keys)