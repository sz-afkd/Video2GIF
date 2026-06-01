# -*- coding: utf-8 -*-
"""时间处理工具"""


def time_str_to_seconds(time_str: str) -> float:
    """将时间字符串转换为秒数"""
    time_str = time_str.strip()
    
    try:
        return float(time_str)
    except ValueError:
        pass
    
    parts = time_str.split(':')
    
    if len(parts) == 3:
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = float(parts[2])
        return hours * 3600 + minutes * 60 + seconds
    elif len(parts) == 2:
        minutes = int(parts[0])
        seconds = float(parts[1])
        return minutes * 60 + seconds
    else:
        raise ValueError(f"无效的时间格式: {time_str}")


def seconds_to_time_str(seconds: float) -> str:
    """将秒数转换为时间字符串 HH:MM:SS"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def format_duration(seconds: float) -> str:
    """格式化时长显示"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"