"""
Content Generation Module for YouTube Automation Bot
Generates topics, scripts, titles, descriptions, and tags using Llama 3
"""

import json
import random
import requests
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import re

from utils.logger import log_info, log_error, log_warning, log_debug
from utils.file_manager import file_manager

class ContentGenerator:
    def __init__(self, config):
        """Initialize content generator with configuration"""
        self.config = config
        self.ai_config = config.get('ai_model', {})
        self.content_config = config.get('content', {})
        self.video_config = config.get('video', {})
        
        # Ollama settings
        self.base_url = self.ai_config.get('base_url', 'http://localhost:11434')
        self.model_name = self.ai_config.get('name', 'llama3-local')
        self.temperature = self.ai_config.get('temperature', 0.7)
        self.max_tokens = self.ai_config.get('max_tokens', 2000)
        
        # Content categories for topic generation
        self.content_categories = [
            "Technology & Innovation", "Science & Discovery", "Health & Wellness",
            "Business & Entrepreneurship", "Travel & Adventure", "Food & Cooking",
            "Art & Creativity", "Sports & Fitness", "Education & Learning",
            "Entertainment & Pop Culture", "Nature & Environment", "Psychology & Mind",
            "History & Culture", "Future Trends", "DIY & Crafts", "Music & Performance"
        ]
        
        log_info("Content Generator initialized", "CONTENT_GEN")
    
    def generate_random_topic(self) -> str:
        """Generate a random engaging topic"""
        try:
            category = random.choice(self.content_categories)
            
            prompt = f"""Generate a single, highly engaging and viral YouTube video topic about {category}.
            
            Requirements:
            - Must be trending and clickable
            - Should appeal to a broad audience
            - Must be informative yet entertaining
            - Should be suitable for both short and long-form content
            - Include specific numbers, facts, or intriguing elements
            
            Examples of good topics:
            - "5 AI Technologies That Will Change Everything in 2025"
            - "The Secret Psychology Behind Why We Procrastinate"
            - "What Happens Inside Your Body During 24 Hours of Fasting"
            
            Generate only ONE topic, no explanations. Just the topic title."""
            
            response = self._call_ollama(prompt)
            topic = response.strip().strip('"').strip("'")

            # FIXED: Clean up topic and limit length
            topic = re.sub(r'^\*+\s*\*+', '', topic)  # Remove markdown stars
            topic = re.sub(r'\*+.*$', '', topic)      # Remove everything after stars
            topic = topic.split('\n')[0]              # Take only first line
            topic = topic.strip()

            # Limit length for filename safety
            if len(topic) > 60:
                topic = topic[:60].strip()

            log_info(f"Generated topic: {topic}", "CONTENT_GEN")
            return topic
            
        except Exception as e:
            log_error("Failed to generate random topic", "CONTENT_GEN", e)
            # Fallback topics
            fallback_topics = [
                "10 Amazing Facts That Will Blow Your Mind",
                "The Future of Technology in 2025",
                "Secrets of Successful People You Need to Know"
            ]
            return random.choice(fallback_topics)
    
    def generate_script(self, topic: str, video_type: str = "long") -> Dict[str, str]:
        """Generate script for video (short or long)"""
        try:
            if video_type == "short":
                duration = "45-60 seconds"
                word_count = "120-150 words"
                style = "fast-paced, hook-heavy, designed for mobile viewing"
            else:
                duration = "3-5 minutes"  # FIXED: More realistic for automation
                word_count = "500-800 words"  # FIXED: Longer script for longer video
                style = "detailed, informative, well-structured with examples"
            
            prompt = f"""Create a compelling YouTube video script about: "{topic}"

Video Type: {video_type.upper()}
Target Duration: {duration}
Target Length: {word_count}
Style: {style}

IMPORTANT REQUIREMENTS:
- For LONG videos: Include detailed explanations, multiple examples, and comprehensive coverage
- For SHORT videos: Focus on one main point with maximum impact
- Start with "Hello everyone! I'm Mister AI" for both types
- End with clear call-to-action

Structure the script as follows:

HOOK (first 5-10 seconds):
- Start with "Hello everyone! I'm Mister AI"
- Follow with a powerful statement, question, or shocking fact
- Make viewers want to keep watching

INTRODUCTION:
- Brief overview of what they'll learn
- Build curiosity and excitement

MAIN CONTENT:
{"- Provide 3-5 detailed sections with examples and explanations" if video_type == "long" else "- One focused main point with supporting details"}
- Include specific facts, statistics, or actionable insights
- Use conversational language that flows naturally
- {"Add transitions between sections" if video_type == "long" else "Keep momentum high throughout"}

CONCLUSION:
- Summarize key points
- Strong call-to-action for likes, comments, and subscription
- {"Thank viewers for watching the full video" if video_type == "long" else "Encourage immediate action"}

Writing Guidelines:
- Write for spoken delivery, not reading
- Include natural pauses and emphasis points
- Make it suitable for American English narration
- {"Aim for approximately 150 words per minute of target duration" if video_type == "long" else "Pack maximum value into minimal time"}

Return the complete script ready for text-to-speech conversion."""

            script = self._call_ollama(prompt)

            # Clean unwanted intro/outro text
            script = self._clean_script_content(script)
            
            # Add proper ending for long videos
            if video_type == "long":
                script = self._add_long_video_ending(script)

            # Extract keywords for stock video search
            keywords = self._extract_keywords(topic, script)

            result = {
                'script': script,
                'topic': topic,
                'video_type': video_type,
                'keywords': keywords,
                'word_count': len(script.split()),
                'generated_at': datetime.now().isoformat()
            }

            log_info(f"Generated {video_type} script for topic: {topic} ({len(script.split())} words)", "CONTENT_GEN")
            return result

        except Exception as e:
            log_error(f"Failed to generate script for topic: {topic}", "CONTENT_GEN", e)
            raise

    def _add_long_video_ending(self, script: str) -> str:
        """Add call-to-action ending for long videos"""
        try:
            # Check if script already has call-to-action
            script_lower = script.lower()
            has_cta = any(phrase in script_lower[-200:] for phrase in [
                'subscribe', 'like this video', 'comment below', 'bell icon'
            ])
            
            if not has_cta:
                ending = " If you enjoyed this video, please give it a thumbs up and subscribe to our channel for more amazing content. Don't forget to hit the bell icon for notifications, and let me know in the comments what you'd like to see next!"
                script = script.rstrip() + ending
                log_info("Added call-to-action ending for long video", "CONTENT_GEN")
            else:
                log_info("Script already has call-to-action ending", "CONTENT_GEN")
            
            return script
            
        except Exception as e:
            log_error("Failed to add long video ending", "CONTENT_GEN", e)
            return script
    def _clean_script_content(self, script: str) -> str:
        """Clean unwanted intro/outro content from script"""
        try:
            # Remove code execution mentions
            script = re.sub(r'.*?code.*?execut.*?\n', '', script, flags=re.IGNORECASE)
            script = re.sub(r'.*?run.*?code.*?\n', '', script, flags=re.IGNORECASE)
            script = re.sub(r'.*?implement.*?code.*?\n', '', script, flags=re.IGNORECASE)
            
            # Remove unwanted tip/suggestion endings (but keep subscribe mentions for long videos)
            script = re.sub(r'\n.*?tips?.*?for.*?\n.*$', '', script, flags=re.IGNORECASE | re.DOTALL)
            script = re.sub(r'\n.*?suggest.*?other.*?\n.*$', '', script, flags=re.IGNORECASE | re.DOTALL)
            script = re.sub(r'\n.*?recommend.*?check.*?\n.*$', '', script, flags=re.IGNORECASE | re.DOTALL)
            
            # Remove meta instructions but keep subscribe calls
            script = re.sub(r'\n.*?remember.*?script.*$', '', script, flags=re.IGNORECASE | re.DOTALL)
            script = re.sub(r'\n.*?note.*?content.*$', '', script, flags=re.IGNORECASE | re.DOTALL)
            script = re.sub(r'\n.*?disclaimer.*$', '', script, flags=re.IGNORECASE | re.DOTALL)
            
            # Remove section headers that might be generated
            script = re.sub(r'^(HOOK|INTRODUCTION|MAIN CONTENT|CONCLUSION).*?:\s*', '', script, flags=re.IGNORECASE | re.MULTILINE)
            
            # Add Mister AI intro
            script = self._add_mister_ai_intro(script)
            
            return script.strip()
            
        except Exception as e:
            log_error("Failed to clean script content", "CONTENT_GEN", e)
            return script

    def _add_mister_ai_intro(self, script: str) -> str:
        """Add Mister AI intro to script"""
        try:
            intro = "Hello everyone! I'm Mister AI, and welcome to our amazing channel. "
            
            # Check if script already has proper intro
            script_lower = script.lower()
            has_mister_ai = 'mister ai' in script_lower[:300]
            
            if not has_mister_ai:
                # Remove any existing generic intro first
                script = re.sub(
                    r'^(hello|hi|welcome|greetings).*?[.!?]\s*', 
                    '', 
                    script, 
                    flags=re.IGNORECASE
                ).strip()
                
                # Add Mister AI intro
                script = intro + script
                log_info("Added Mister AI intro to script", "CONTENT_GEN")
            else:
                log_info("Script already has Mister AI intro", "CONTENT_GEN")
            
            return script
            
        except Exception as e:
            log_error("Failed to add intro", "CONTENT_GEN", e)
            return script
    def generate_youtube_metadata(self, topic: str, script: str, video_type: str = "long") -> Dict[str, str]:
        """Generate title, description, and tags for YouTube"""
        try:
            prompt = f"""Based on this video topic and script, create YouTube metadata:
            
            Topic: "{topic}"
            Video Type: {video_type}
            Script Preview: {script[:500]}...
            
            Generate:
            
            1. TITLE (under 60 characters):
            - Must be click-worthy and SEO optimized
            - Include numbers, power words, or emotional triggers
            - Should rank well in YouTube search
            
            2. DESCRIPTION (200-300 words):
            - Compelling opening that hooks viewers
            - Brief overview of video content
            - Include relevant keywords naturally
            - Call-to-action for engagement
            - Add generic channel subscription request
            - Include disclaimer about educational content
            
            3. TAGS (15-20 tags):
            - Mix of broad and specific keywords
            - Include trending and evergreen terms
            - Separate with commas
            
            Format your response as:
            TITLE: [title here]
            
            DESCRIPTION: [description here]
            
            TAGS: [tag1, tag2, tag3, ...]
            """
            
            response = self._call_ollama(prompt)
            metadata = self._parse_metadata_response(response)
            
            log_info(f"Generated metadata for: {topic}", "CONTENT_GEN")
            return metadata
            
        except Exception as e:
            log_error(f"Failed to generate metadata for: {topic}", "CONTENT_GEN", e)
            # Return fallback metadata
            return {
                'title': topic[:60],
                'description': f"Learn about {topic} in this informative video!",
                'tags': topic.split()[:10]
            }
    
    def _call_ollama(self, prompt: str) -> str:
        """Make API call to Ollama"""
        try:
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=300
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('response', '').strip()
            else:
                raise Exception(f"Ollama API error: {response.status_code}")
                
        except Exception as e:
            log_error("Failed to call Ollama API", "CONTENT_GEN", e)
            raise
    
    def _extract_keywords(self, topic: str, script: str) -> List[str]:
        """Extract keywords for stock video search"""
        try:
            # Simple keyword extraction
            text = f"{topic} {script}".lower()
            
            # Remove common words
            stop_words = {
                'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
                'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
                'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
                'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these',
                'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him',
                'her', 'us', 'them', 'my', 'your', 'his', 'her', 'its', 'our', 'their'
            }
            
            # Extract words
            words = re.findall(r'\b[a-z]+\b', text)
            keywords = [word for word in words if len(word) > 3 and word not in stop_words]
            
            # Get most frequent words
            word_freq = {}
            for word in keywords:
                word_freq[word] = word_freq.get(word, 0) + 1
            
            # Sort by frequency and return top keywords
            sorted_keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
            return [word for word, freq in sorted_keywords[:10]]
            
        except Exception as e:
            log_error("Failed to extract keywords", "CONTENT_GEN", e)
            return []
    
    def _parse_metadata_response(self, response: str) -> Dict[str, str]:
        """Parse metadata response from AI"""
        try:
            metadata = {}
            
            # Extract title
            title_match = re.search(r'TITLE:\s*(.+)', response, re.IGNORECASE)
            if title_match:
                metadata['title'] = title_match.group(1).strip()
            
            # Extract description
            desc_match = re.search(r'DESCRIPTION:\s*(.+?)(?=TAGS:|$)', response, re.IGNORECASE | re.DOTALL)
            if desc_match:
                metadata['description'] = desc_match.group(1).strip()
            
            # Extract tags
            tags_match = re.search(r'TAGS:\s*(.+)', response, re.IGNORECASE | re.DOTALL)
            if tags_match:
                tags_text = tags_match.group(1).strip()
                # Split by comma and clean up
                tags = [tag.strip() for tag in tags_text.split(',')]
                metadata['tags'] = [tag for tag in tags if tag]
            
            return metadata
            
        except Exception as e:
            log_error("Failed to parse metadata response", "CONTENT_GEN", e)
            return {}
    
    def create_video_pair(self, custom_topic: Optional[str] = None) -> Dict[str, Dict]:
        """Create both short and long video content for the same topic"""
        try:
            # Generate or use provided topic
            topic = custom_topic or self.generate_random_topic()
            
            log_info(f"Creating video pair for topic: {topic}", "CONTENT_GEN")
            
            # Generate scripts
            short_content = self.generate_script(topic, "short")
            long_content = self.generate_script(topic, "long")
            
            # Generate metadata for both
            short_metadata = self.generate_youtube_metadata(topic, short_content['script'], "short")
            long_metadata = self.generate_youtube_metadata(topic, long_content['script'], "long")
            
            # Combine everything
            video_pair = {
                'topic': topic,
                'short_video': {
                    **short_content,
                    'metadata': short_metadata
                },
                'long_video': {
                    **long_content,
                    'metadata': long_metadata
                },
                'created_at': datetime.now().isoformat()
            }
            
            # Save to file for reference
            filename = f"content_pair_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            file_manager.save_json(video_pair, filename)
            
            log_info(f"Video pair created successfully: {topic}", "CONTENT_GEN")
            return video_pair
            
        except Exception as e:
            log_error(f"Failed to create video pair", "CONTENT_GEN", e)
            raise

# Factory function
def create_content_generator(config):
    """Create content generator instance"""
    return ContentGenerator(config)