# -*- coding: utf-8 -*-
"""文件处理工具"""

import os
import tempfile
from datetime import datetime


def get_output_path(input_path: str, output_dir: str = None) -> str:
    """生成输出文件路径"""
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_name = f"{base_name}_gif_{timestamp}.gif"
    
    if output_dir is None:
        output_dir = os.path.dirname(input_path)
    
    os.makedirs(output_dir, exist_ok=True)
    return os.path.join(output_dir, output_name)


def get_temp_file(suffix: str = ".gif") -> str:
    """生成临时文件路径"""
    fd, path = tempfile.mkstemp(suffix=suffix, prefix="gif_preview_")
    os.close(fd)
    return path


def cleanup_temp_file(path: str):
    """清理临时文件"""
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def is_supported_video(file_path: str) -> bool:
    """检查是否为支持的视频格式"""
    supported = ['mp4', 'avi', 'mov', 'mkv', 'flv', 'webm', 'wmv', 'm4v', 'mpg', 'mpeg']
    ext = os.path.splitext(file_path)[1][1:].lower()
    result = ext in supported
    print(f"[DEBUG] is_supported_video: {file_path} -> ext={ext}, result={result}")
    return result