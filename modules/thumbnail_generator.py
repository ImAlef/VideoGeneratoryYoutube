"""
Thumbnail Generator for YouTube Automation Bot
Creates attractive thumbnails using video frames and text overlays
"""

import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
import random
import colorsys
from datetime import datetime
import re

from utils.logger import log_info, log_error, log_warning
from utils.file_manager import get_thumbnail_path, get_temp_path

class ThumbnailGenerator:
    def __init__(self, config):
        """Initialize thumbnail generator"""
        self.config = config
        self.video_config = config.get('video', {})
        
        # Thumbnail dimensions (YouTube recommended)
        self.thumbnail_width = 1280
        self.thumbnail_height = 720
        
        # Font settings
        self.font_paths = self._get_font_paths()
        
        # Color schemes for thumbnails
        self.color_schemes = [
            {'bg': '#FF6B6B', 'text': '#FFFFFF', 'accent': '#4ECDC4'},  # Red & Teal
            {'bg': '#4ECDC4', 'text': '#FFFFFF', 'accent': '#FF6B6B'},  # Teal & Red
            {'bg': '#45B7D1', 'text': '#FFFFFF', 'accent': '#FFA07A'},  # Blue & Orange
            {'bg': '#96CEB4', 'text': '#FFFFFF', 'accent': '#FECA57'},  # Green & Yellow
            {'bg': '#6C5CE7', 'text': '#FFFFFF', 'accent': '#FDCB6E'},  # Purple & Yellow
            {'bg': '#FD79A8', 'text': '#FFFFFF', 'accent': '#6C5CE7'},  # Pink & Purple
            {'bg': '#E17055', 'text': '#FFFFFF', 'accent': '#00B894'},  # Orange & Green
            {'bg': '#0984E3', 'text': '#FFFFFF', 'accent': '#E84393'},  # Blue & Pink
        ]
        
        # Template styles
        self.styles = ['modern', 'bold', 'gradient', 'minimal', 'gaming', 'tech']
        
        log_info("Thumbnail Generator initialized", "THUMBNAIL_GEN")
    
    def _get_font_paths(self) -> Dict[str, str]:
        """Get available font paths"""
        font_paths = {}
        
        # Common font locations
        font_dirs = [
            "/System/Library/Fonts/",  # macOS
            "/usr/share/fonts/",       # Linux
            "C:/Windows/Fonts/",       # Windows
            "./assets/fonts/"          # Project fonts
        ]
        
        # Common font files
        font_files = {
            'bold': ['Arial-Bold.ttf', 'arial-bold.ttf', 'ArialBd.ttf', 'DejaVuSans-Bold.ttf'],
            'regular': ['Arial.ttf', 'arial.ttf', 'DejaVuSans.ttf'],
            'black': ['Arial-Black.ttf', 'arial-black.ttf', 'DejaVuSans-ExtraLight.ttf']
        }
        
        for font_type, filenames in font_files.items():
            for font_dir in font_dirs:
                if os.path.exists(font_dir):
                    for filename in filenames:
                        font_path = os.path.join(font_dir, filename)
                        if os.path.exists(font_path):
                            font_paths[font_type] = font_path
                            break
                    if font_type in font_paths:
                        break
        
        return font_paths
    
    def extract_video_frame(self, video_path: Path, timestamp: float = None) -> Optional[np.ndarray]:
        """Extract a frame from video for thumbnail"""
        try:
            cap = cv2.VideoCapture(str(video_path))
            
            if not cap.isOpened():
                log_error(f"Could not open video: {video_path}", "THUMBNAIL_GEN")
                return None
            
            # Get video info
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = frame_count / fps if fps > 0 else 0
            
            # Determine which frame to extract
            if timestamp is None:
                # Extract frame from middle third of video (usually most interesting)
                target_time = duration * random.uniform(0.3, 0.7)
            else:
                target_time = min(timestamp, duration - 1)
            
            # Set frame position
            target_frame = int(target_time * fps)
            cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
            
            # Read frame
            ret, frame = cap.read()
            cap.release()
            
            if ret:
                log_info(f"Extracted frame at {target_time:.1f}s from {video_path.name}", "THUMBNAIL_GEN")
                return frame
            else:
                log_error(f"Could not read frame from {video_path}", "THUMBNAIL_GEN")
                return None
                
        except Exception as e:
            log_error(f"Failed to extract frame from video: {video_path}", "THUMBNAIL_GEN", e)
            return None
    
    def create_background(self, style: str = 'modern') -> Image.Image:
        """Create background for thumbnail"""
        try:
            # Create base image
            img = Image.new('RGB', (self.thumbnail_width, self.thumbnail_height), 'white')
            
            if style == 'gradient':
                # Create gradient background
                color_scheme = random.choice(self.color_schemes)
                img = self._create_gradient_background(color_scheme)
            
            elif style == 'modern':
                # Modern geometric background
                img = self._create_modern_background()
            
            elif style == 'bold':
                # Bold solid color background
                color_scheme = random.choice(self.color_schemes)
                img = Image.new('RGB', (self.thumbnail_width, self.thumbnail_height), color_scheme['bg'])
            
            elif style == 'minimal':
                # Clean minimal background
                img = Image.new('RGB', (self.thumbnail_width, self.thumbnail_height), '#F8F9FA')
            
            return img
            
        except Exception as e:
            log_error(f"Failed to create background: {style}", "THUMBNAIL_GEN", e)
            # Return simple white background as fallback
            return Image.new('RGB', (self.thumbnail_width, self.thumbnail_height), 'white')
    
    def _create_gradient_background(self, color_scheme: Dict[str, str]) -> Image.Image:
        """Create gradient background"""
        img = Image.new('RGB', (self.thumbnail_width, self.thumbnail_height))
        draw = ImageDraw.Draw(img)
        
        # Convert hex colors to RGB
        start_color = tuple(int(color_scheme['bg'][1:][i:i+2], 16) for i in (0, 2, 4))
        end_color = tuple(int(color_scheme['accent'][1:][i:i+2], 16) for i in (0, 2, 4))
        
        # Create gradient
        for y in range(self.thumbnail_height):
            # Calculate blend ratio
            ratio = y / self.thumbnail_height
            
            # Interpolate colors
            r = int(start_color[0] * (1 - ratio) + end_color[0] * ratio)
            g = int(start_color[1] * (1 - ratio) + end_color[1] * ratio)
            b = int(start_color[2] * (1 - ratio) + end_color[2] * ratio)
            
            draw.line([(0, y), (self.thumbnail_width, y)], fill=(r, g, b))
        
        return img
    
    def _create_modern_background(self) -> Image.Image:
        """Create modern geometric background"""
        color_scheme = random.choice(self.color_schemes)
        img = Image.new('RGB', (self.thumbnail_width, self.thumbnail_height), color_scheme['bg'])
        draw = ImageDraw.Draw(img)
        
        # Add geometric elements
        accent_color = color_scheme['accent']
        
        # Add some circles and rectangles
        for _ in range(3):
            x = random.randint(0, self.thumbnail_width)
            y = random.randint(0, self.thumbnail_height)
            size = random.randint(50, 200)
            
            if random.choice([True, False]):
                # Circle
                draw.ellipse([x-size//2, y-size//2, x+size//2, y+size//2], 
                           fill=accent_color, outline=None)
            else:
                # Rectangle
                draw.rectangle([x-size//2, y-size//2, x+size//2, y+size//2], 
                             fill=accent_color, outline=None)
        
        # Apply blur for soft effect
        img = img.filter(ImageFilter.GaussianBlur(radius=2))
        
        return img
    
    def add_text_overlay(self, img: Image.Image, title: str, style: str = 'modern') -> Image.Image:
        """Add text overlay to thumbnail"""
        try:
            draw = ImageDraw.Draw(img)
            
            # Process title text
            title = self._process_title_text(title)
            
            # Get color scheme
            color_scheme = random.choice(self.color_schemes)
            
            # Font settings
            font_size = self._calculate_font_size(title)
            font = self._get_font('bold', font_size)
            
            # Text positioning
            text_lines = self._wrap_text(title, font, self.thumbnail_width - 100)
            total_height = len(text_lines) * font_size * 1.2
            
            # Position text (usually top or center)
            if style in ['modern', 'bold']:
                start_y = 50  # Top position
            else:
                start_y = (self.thumbnail_height - total_height) // 2  # Center
            
            # Add text with effects
            for i, line in enumerate(text_lines):
                y_pos = start_y + i * font_size * 1.2
                
                # Add shadow/outline
                self._add_text_with_effects(draw, line, 50, y_pos, font, 
                                          color_scheme['text'], style)
            
            return img
            
        except Exception as e:
            log_error("Failed to add text overlay", "THUMBNAIL_GEN", e)
            return img
    
    def _process_title_text(self, title: str) -> str:
        """Process title text for thumbnail"""
        # Remove quotes and clean up
        title = re.sub(r'^["\']|["\']$', '', title)
        
        # Capitalize important words
        words = title.split()
        processed_words = []
        
        important_words = {'AI', 'NEW', 'SECRET', 'AMAZING', 'INCREDIBLE', 'SHOCKING'}
        
        for word in words:
            if word.upper() in important_words:
                processed_words.append(word.upper())
            else:
                processed_words.append(word.title())
        
        return ' '.join(processed_words)
    
    def _calculate_font_size(self, text: str) -> int:
        """Calculate appropriate font size based on text length"""
        base_size = 80
        text_length = len(text)
        
        if text_length < 20:
            return base_size
        elif text_length < 40:
            return base_size - 10
        elif text_length < 60:
            return base_size - 20
        else:
            return base_size - 30
    
    def _get_font(self, font_type: str, size: int) -> ImageFont.FreeTypeFont:
        """Get font object"""
        try:
            font_path = self.font_paths.get(font_type)
            if font_path and os.path.exists(font_path):
                return ImageFont.truetype(font_path, size)
            else:
                # Fallback to default font
                return ImageFont.load_default()
        except:
            return ImageFont.load_default()
    
    def _wrap_text(self, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
        """Wrap text to fit within specified width"""
        words = text.split()
        lines = []
        current_line = []
        
        for word in words:
            test_line = current_line + [word]
            test_text = ' '.join(test_line)
            
            bbox = font.getbbox(test_text)
            text_width = bbox[2] - bbox[0]
            
            if text_width <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                    current_line = [word]
                else:
                    lines.append(word)  # Single word too long
        
        if current_line:
            lines.append(' '.join(current_line))
        
        return lines
    
    def _add_text_with_effects(self, draw: ImageDraw.Draw, text: str, x: int, y: int, 
                              font: ImageFont.FreeTypeFont, color: str, style: str):
        """Add text with shadow/outline effects"""
        # Add outline/shadow
        outline_width = 3
        shadow_color = '#000000'
        
        # Draw outline
        for dx in range(-outline_width, outline_width + 1):
            for dy in range(-outline_width, outline_width + 1):
                if dx != 0 or dy != 0:
                    draw.text((x + dx, y + dy), text, font=font, fill=shadow_color)
        
        # Draw main text
        draw.text((x, y), text, font=font, fill=color)
    
    def create_thumbnail(self, title: str, video_paths: List[Path] = None, 
                        style: str = None) -> Optional[Path]:
        """Create complete thumbnail"""
        try:
            if style is None:
                style = random.choice(self.styles)
            
            log_info(f"Creating thumbnail with style: {style}", "THUMBNAIL_GEN")
            
            # Create background
            if video_paths and len(video_paths) > 0:
                # Use video frame as background
                frame = self.extract_video_frame(video_paths[0])
                if frame is not None:
                    # Convert OpenCV frame to PIL
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(frame_rgb)
                    img = img.resize((self.thumbnail_width, self.thumbnail_height), Image.Resampling.LANCZOS)
                    
                    # Apply overlay for better text visibility
                    overlay = Image.new('RGBA', img.size, (0, 0, 0, 100))
                    img = img.convert('RGBA')
                    img = Image.alpha_composite(img, overlay)
                    img = img.convert('RGB')
                else:
                    img = self.create_background(style)
            else:
                img = self.create_background(style)
            
            # Add text overlay
            img = self.add_text_overlay(img, title, style)
            
            # Add additional elements based on style
            if style == 'gaming':
                img = self._add_gaming_elements(img)
            elif style == 'tech':
                img = self._add_tech_elements(img)
            
            # Generate filename
            safe_title = re.sub(r'[^\w\s-]', '', title).strip()
            safe_title = re.sub(r'[-\s]+', '_', safe_title)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"thumbnail_{safe_title[:30]}_{timestamp}.jpg"
            
            output_path = get_thumbnail_path(filename)
            
            # Save thumbnail
            img.save(output_path, 'JPEG', quality=95, optimize=True)
            
            log_info(f"Thumbnail created successfully: {output_path.name}", "THUMBNAIL_GEN")
            return output_path
            
        except Exception as e:
            log_error(f"Failed to create thumbnail for: {title}", "THUMBNAIL_GEN", e)
            return None
    
    def _add_gaming_elements(self, img: Image.Image) -> Image.Image:
        """Add gaming-style elements to thumbnail"""
        draw = ImageDraw.Draw(img)
        
        # Add corner decorations
        corner_size = 50
        accent_color = '#FF6B6B'
        
        # Top-left corner
        draw.polygon([(0, 0), (corner_size, 0), (0, corner_size)], fill=accent_color)
        
        # Bottom-right corner
        w, h = img.size
        draw.polygon([(w, h), (w-corner_size, h), (w, h-corner_size)], fill=accent_color)
        
        return img
    
    def _add_tech_elements(self, img: Image.Image) -> Image.Image:
        """Add tech-style elements to thumbnail"""
        draw = ImageDraw.Draw(img)
        
        # Add circuit-like lines
        accent_color = '#00B894'
        
        # Add some geometric lines
        for _ in range(5):
            x1 = random.randint(0, self.thumbnail_width)
            y1 = random.randint(0, self.thumbnail_height)
            x2 = x1 + random.randint(50, 200)
            y2 = y1
            
            draw.line([(x1, y1), (x2, y2)], fill=accent_color, width=3)
        
        return img
    
    def create_multiple_thumbnails(self, title: str, video_paths: List[Path] = None, 
                                 count: int = 3) -> List[Path]:
        """Create multiple thumbnail variations"""
        thumbnails = []
        
        for i in range(count):
            style = random.choice(self.styles)
            thumbnail_path = self.create_thumbnail(title, video_paths, style)
            if thumbnail_path:
                thumbnails.append(thumbnail_path)
        
        log_info(f"Created {len(thumbnails)} thumbnail variations", "THUMBNAIL_GEN")
        return thumbnails

# Factory function
def create_thumbnail_generator(config):
    """Create thumbnail generator instance"""
    return ThumbnailGenerator(config)