#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GIF 转换工具 - PyInstaller 打包脚本
包含 ffmpeg 和 ffprobe
"""

import os
import shutil
import subprocess

APP_NAME = "GIFConverter"
ICON_FILE = "icon.ico"
FFMPEG_DIR = "ffmpeg/bin"  # 放置 ffmpeg.exe 的目录


def build():
    # 清理
    if os.path.exists("dist"):
        shutil.rmtree("dist")
    if os.path.exists("build"):
        shutil.rmtree("build")
    
    # 检查 ffmpeg
    ffmpeg_exe = os.path.join(FFMPEG_DIR, "ffmpeg.exe")
    if not os.path.exists(ffmpeg_exe):
        print("错误: 找不到 ffmpeg.exe，请放到 ffmpeg/bin/ 目录")
        return
    
    # 打包命令
    cmd = [
        "pyinstaller",
        "--name=" + APP_NAME,
        "--windowed",
        "--onedir",
        "--icon=" + ICON_FILE,
        "--noconfirm",
        # 添加 ffmpeg
        f"--add-data={ffmpeg_exe}{os.pathsep}ffmpeg/bin",
        # 添加 ffprobe（如果存在）
        f"--add-data={os.path.join(FFMPEG_DIR, 'ffprobe.exe')}{os.pathsep}ffmpeg/bin" if os.path.exists(os.path.join(FFMPEG_DIR, "ffprobe.exe")) else "",
        # 添加样式文件
        "--add-data=ui/style.qss;ui",
        # 隐藏导入
        "--hidden-import=PyQt6.QtMultimedia",
        "--hidden-import=PyQt6.QtMultimediaWidgets",
        "main.py"
    ]
    
    # 过滤空参数
    cmd = [c for c in cmd if c]
    
    print("正在打包...")
    subprocess.run(cmd, check=True)
    
    print("\n打包完成！")
    print(f"输出位置: dist/{APP_NAME}/")
    print(f"直接运行: dist/{APP_NAME}/{APP_NAME}.exe")


if __name__ == "__main__":
    build()