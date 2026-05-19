# -*- coding: utf-8 -*-
"""配置管理"""

from PyQt6.QtCore import QSettings


class Settings:
    """配置管理类"""
    
    def __init__(self):
        self.settings = QSettings("GIFConverter", "GIFConverter")
    
    def get(self, key: str, default=None):
        """获取配置"""
        return self.settings.value(key, default)
    
    def set(self, key: str, value):
        """设置配置"""
        self.settings.setValue(key, value)
    
    def get_last_output_path(self) -> str:
        """获取上次输出路径"""
        return self.get("last_output_path", "")
    
    def set_last_output_path(self, path: str):
        """设置上次输出路径"""
        self.set("last_output_path", path)
    
    def get_last_fps(self) -> int:
        """获取上次帧率"""
        return int(self.get("last_fps", 15))
    
    def set_last_fps(self, fps: int):
        """设置上次帧率"""
        self.set("last_fps", fps)
    
    def get_last_width(self) -> int:
        """获取上次宽度"""
        return int(self.get("last_width", 640))
    
    def set_last_width(self, width: int):
        """设置上次宽度"""
        self.set("last_width", width)
    
    def get_last_optimize(self) -> bool:
        """获取上次优化设置"""
        return self.get("last_optimize", False) == "true"
    
    def set_last_optimize(self, optimize: bool):
        """设置上次优化设置"""
        self.set("last_optimize", "true" if optimize else "false")
    
    def get_last_loop(self) -> bool:
        """获取上次循环设置"""
        return self.get("last_loop", True) == "true"
    
    def set_last_loop(self, loop: bool):
        """设置上次循环设置"""
        self.set("last_loop", "true" if loop else "false")