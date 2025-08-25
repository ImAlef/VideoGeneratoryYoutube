"""
Logging utility for YouTube Automation Bot
Handles all logging operations with file rotation and console output
"""

import os
import sys
from datetime import datetime
from pathlib import Path
from loguru import logger
import yaml

class BotLogger:
    def __init__(self, config_path="config/config.yaml"):
        """Initialize logger with configuration"""
        self.config = self._load_config(config_path)
        self.setup_logger()
    
    def _load_config(self, config_path):
        """Load logging configuration"""
        try:
            with open(config_path, 'r', encoding='utf-8') as file:
                config = yaml.safe_load(file)
                return config.get('logging', {})
        except FileNotFoundError:
            # Default config if file not found
            return {
                'level': 'INFO',
                'max_file_size': '10MB',
                'backup_count': 5,
                'console_output': True
            }
    
    def setup_logger(self):
        """Setup logger configuration"""
        # Remove default logger
        logger.remove()
        
        # Create logs directory if not exists
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)
        
        # Console output
        if self.config.get('console_output', True):
            logger.add(
                sys.stdout,
                format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                       "<level>{level: <8}</level> | "
                       "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
                       "<level>{message}</level>",
                level=self.config.get('level', 'INFO'),
                colorize=True
            )
        
        # File output - Main log
        logger.add(
            "logs/bot.log",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
            level=self.config.get('level', 'INFO'),
            rotation=self.config.get('max_file_size', '10MB'),
            retention=f"{self.config.get('backup_count', 5)} days",
            compression="zip"
        )
        
        # Error log file
        logger.add(
            "logs/errors.log",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
            level="ERROR",
            rotation="1MB",
            retention="30 days"
        )
        
        # Performance log
        logger.add(
            "logs/performance.log",
            format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
            filter=lambda record: "PERFORMANCE" in record["extra"],
            rotation="5MB",
            retention="7 days"
        )
    
    def get_logger(self, name=None):
        """Get logger instance"""
        if name:
            return logger.bind(name=name)
        return logger
    
    def log_performance(self, operation, duration, details=None):
        """Log performance metrics"""
        perf_logger = logger.bind(PERFORMANCE=True)
        message = f"OPERATION: {operation} | DURATION: {duration:.2f}s"
        if details:
            message += f" | DETAILS: {details}"
        perf_logger.info(message)
    
    def log_video_creation(self, video_type, topic, status, duration=None):
        """Log video creation events"""
        message = f"VIDEO_CREATION | TYPE: {video_type} | TOPIC: {topic} | STATUS: {status}"
        if duration:
            message += f" | DURATION: {duration:.2f}s"
        logger.info(message)
    
    def log_upload_status(self, video_title, platform, status, video_id=None):
        """Log upload status"""
        message = f"UPLOAD | PLATFORM: {platform} | TITLE: {video_title} | STATUS: {status}"
        if video_id:
            message += f" | VIDEO_ID: {video_id}"
        logger.info(message)

# Global logger instance
bot_logger = BotLogger()
main_logger = bot_logger.get_logger("MAIN")

# Export functions for easy use
def log_info(message, module="GENERAL"):
    logger.bind(name=module).info(message)

def log_error(message, module="GENERAL", exception=None):
    if exception:
        logger.bind(name=module).error(f"{message} | ERROR: {str(exception)}")
    else:
        logger.bind(name=module).error(message)

def log_warning(message, module="GENERAL"):
    logger.bind(name=module).warning(message)

def log_debug(message, module="GENERAL"):
    logger.bind(name=module).debug(message)

def log_success(message, module="GENERAL"):
    logger.bind(name=module).success(message)

# Performance logging
def log_performance(operation, duration, details=None):
    bot_logger.log_performance(operation, duration, details)

# Specialized logging functions
def log_video_creation(video_type, topic, status, duration=None):
    bot_logger.log_video_creation(video_type, topic, status, duration)

def log_upload_status(video_title, platform, status, video_id=None):
    bot_logger.log_upload_status(video_title, platform, status, video_id)