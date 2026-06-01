# -*- coding: utf-8 -*-
"""FFmpeg 管理器"""

import os
import sys
import subprocess
import shutil
from PyQt6.QtCore import QSettings


class FFmpegManager:
    """FFmpeg 管理器"""
    _ffmpeg_path = None
    
    @classmethod
    def get_settings(cls):
        """获取 QSettings 实例"""
        return QSettings("GIFConverter", "GIFConverter")
    
    @classmethod
    def find_ffmpeg(cls) -> str:
        """查找 ffmpeg 可执行文件"""
        # 1. 先从保存的配置中读取
        settings = cls.get_settings()
        saved_path = settings.value("ffmpeg_path", "")
        if saved_path and os.path.exists(saved_path):
            cls._ffmpeg_path = saved_path
            return saved_path
        
        # 2. 检查程序内置的 ffmpeg（打包后的路径）
        if getattr(sys, 'frozen', False):
            # 打包后的路径
            base_path = sys._MEIPASS
            ffmpeg_path = os.path.join(base_path, "ffmpeg", "bin", "ffmpeg.exe")
            if os.path.exists(ffmpeg_path):
                cls._ffmpeg_path = ffmpeg_path
                return ffmpeg_path
        
        # 3. 检查当前目录下的 ffmpeg
        local_ffmpeg = os.path.join(os.path.dirname(sys.executable), "ffmpeg", "bin", "ffmpeg.exe")
        if os.path.exists(local_ffmpeg):
            cls._ffmpeg_path = local_ffmpeg
            return local_ffmpeg
        
        # 4. 检查系统 PATH
        ffmpeg_path = shutil.which('ffmpeg')
        if ffmpeg_path:
            cls._ffmpeg_path = ffmpeg_path
            return ffmpeg_path
        
        return None
    
    @classmethod
    def set_ffmpeg_path(cls, path: str):
        """保存 ffmpeg 路径"""
        if os.path.exists(path):
            cls._ffmpeg_path = path
            settings = cls.get_settings()
            settings.setValue("ffmpeg_path", path)
    
    @classmethod
    def check_ffmpeg(cls) -> bool:
        """检查 ffmpeg 是否可用"""
        ffmpeg_path = cls.find_ffmpeg()
        if not ffmpeg_path:
            return False
        try:
            # 使用 CREATE_NO_WINDOW 标志避免弹出控制台窗口
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            
            result = subprocess.run(
                [ffmpeg_path, '-version'],
                capture_output=True,
                timeout=5,
                encoding='utf-8',
                errors='ignore',
                startupinfo=startupinfo,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
            )
            return result.returncode == 0
        except Exception:
            return False
    
    @classmethod
    def get_ffmpeg_path(cls) -> str:
        """获取 ffmpeg 路径"""
        return cls._ffmpeg_path or cls.find_ffmpeg()
    
    @classmethod
    def get_ffprobe_path(cls) -> str:
        """获取 ffprobe 路径"""
        ffmpeg_path = cls.get_ffmpeg_path()
        if ffmpeg_path:
            base = os.path.dirname(ffmpeg_path)
            probe_name = 'ffprobe.exe' if sys.platform == 'win32' else 'ffprobe'
            probe_path = os.path.join(base, probe_name)
            if os.path.exists(probe_path):
                return probe_path
        return None