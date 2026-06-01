# -*- coding: utf-8 -*-
"""视频处理器 - 获取视频信息"""

import os
import sys
import subprocess
import json
import re

from core.ffmpeg_manager import FFmpegManager
from utils.logger import get_logger

logger = get_logger(__name__)


class VideoProcessor:
    """视频处理器"""
    
    def __init__(self):
        self.ffmpeg_path = FFmpegManager.get_ffmpeg_path()
        self.ffprobe_path = FFmpegManager.get_ffprobe_path()
        logger.info(f"ffmpeg路径: {self.ffmpeg_path}")
        logger.info(f"ffprobe路径: {self.ffprobe_path}")
    
    def get_video_info(self, video_path: str) -> dict:
        """获取视频信息"""
        default_info = {
            'width': 1920,
            'height': 1080,
            'fps': 30.0,
            'duration': 0,
            'format': 'UNKNOWN',
        }
        
        if not os.path.exists(video_path):
            logger.error(f"文件不存在: {video_path}")
            return default_info
        
        # 尝试使用 ffprobe
        if self.ffprobe_path and os.path.exists(self.ffprobe_path):
            info = self._get_info_with_ffprobe(video_path)
            if info:
                return info
        
        # 备用方法：使用 ffmpeg
        if self.ffmpeg_path and os.path.exists(self.ffmpeg_path):
            info = self._get_info_with_ffmpeg(video_path)
            if info:
                return info
        
        logger.warning("使用默认视频信息")
        return default_info
    
    def _get_info_with_ffprobe(self, video_path: str) -> dict:
        """使用 ffprobe 获取信息"""
        try:
            cmd = [
                self.ffprobe_path,
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                '-show_streams',
                video_path
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                encoding='utf-8',
                errors='ignore'
            )
            
            if result.returncode != 0 or not result.stdout:
                return None
            
            data = json.loads(result.stdout)
            
            # 查找视频流
            video_stream = None
            for stream in data.get('streams', []):
                if stream.get('codec_type') == 'video':
                    video_stream = stream
                    break
            
            if not video_stream:
                return None
            
            width = video_stream.get('width', 0)
            height = video_stream.get('height', 0)
            
            # 解析帧率
            fps_str = video_stream.get('r_frame_rate', '0/1')
            if '/' in fps_str:
                num, den = fps_str.split('/')
                fps = float(num) / float(den) if float(den) != 0 else 0
            else:
                fps = float(fps_str) if fps_str else 0
            
            # 时长
            duration = float(data.get('format', {}).get('duration', 0))
            if duration == 0:
                duration = float(video_stream.get('duration', 0))
            
            # 格式
            file_format = data.get('format', {}).get('format_name', 'unknown').split(',')[0]
            
            logger.info(f"获取视频信息成功: {width}x{height}, {fps}fps, {duration}s")
            
            return {
                'width': width,
                'height': height,
                'fps': round(fps, 2),
                'duration': duration,
                'format': file_format.upper(),
            }
        except Exception as e:
            logger.error(f"ffprobe 获取信息失败: {e}")
            return None
    
    def _get_info_with_ffmpeg(self, video_path: str) -> dict:
        """使用 ffmpeg 备用方法获取信息"""
        try:
            cmd = [self.ffmpeg_path, '-i', video_path]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                encoding='utf-8',
                errors='ignore'
            )
            
            output = result.stderr
            
            # 解析分辨率
            resolution_match = re.search(r'(\d{3,})x(\d{3,})', output)
            width, height = 1920, 1080
            if resolution_match:
                width = int(resolution_match.group(1))
                height = int(resolution_match.group(2))
            
            # 解析帧率
            fps_match = re.search(r'(\d+(?:\.\d+)?)\s*fps', output)
            fps = 30.0
            if fps_match:
                fps = float(fps_match.group(1))
            
            # 解析时长
            duration_match = re.search(r'Duration:\s*(\d{2}):(\d{2}):(\d{2}\.\d{2})', output)
            duration = 0
            if duration_match:
                hours = int(duration_match.group(1))
                minutes = int(duration_match.group(2))
                seconds = float(duration_match.group(3))
                duration = hours * 3600 + minutes * 60 + seconds
            
            # 解析格式
            format_match = re.search(r'Input #0,\s*(\w+)', output)
            file_format = format_match.group(1) if format_match else 'UNKNOWN'
            
            logger.info(f"备用方法获取信息成功: {width}x{height}, {fps}fps, {duration}s")
            
            return {
                'width': width,
                'height': height,
                'fps': round(fps, 2),
                'duration': duration,
                'format': file_format.upper(),
            }
        except Exception as e:
            logger.error(f"ffmpeg 备用方法获取信息失败: {e}")
            return None