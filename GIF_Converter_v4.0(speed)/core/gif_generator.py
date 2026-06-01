# -*- coding: utf-8 -*-
"""GIF 生成器"""

import sys
import os
import subprocess
import threading
import re

from PyQt6.QtCore import QObject, pyqtSignal

from core.ffmpeg_manager import FFmpegManager
from utils.logger import get_logger

logger = get_logger(__name__)


class GifGenerator(QObject):
    """GIF 生成器"""

    progress_updated = pyqtSignal(int)
    status_updated = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self):
        super().__init__()
        self.is_running = False
        self.is_cancelled = False
        self.process = None

    def convert(self, video_path: str, start: float, duration: float,
                fps: int, width: int, optimize: bool, loop: bool,
                output_path: str, speed: float = 1.0):
        """转换视频到 GIF"""
        self.is_cancelled = False
        print(f"[GIFGenerator] convert called: optimize={optimize}, fps={fps}, width={width}, speed={speed}")
        thread = threading.Thread(
            target=self._generate_thread,
            args=(video_path, start, duration, fps, width, optimize, loop, output_path, speed)
        )
        thread.daemon = True
        thread.start()

    def _generate_thread(self, video_path, start, duration, fps, width,
                         optimize, loop, output_path, speed: float = 1.0):
        try:
            self.is_running = True
            print(f"[GIFGenerator] _generate_thread: optimize={optimize}, speed={speed}")
            self.status_updated.emit("正在生成 GIF...")

            ffmpeg_path = FFmpegManager.get_ffmpeg_path()
            if not ffmpeg_path or not os.path.exists(ffmpeg_path):
                self.finished.emit(False, "未找到 ffmpeg")
                return

            # 计算实际截取时间（考虑倍速影响）
            # 当慢放时，需要调整开始时间和截取时长
            # 实际开始时间 = 用户期望开始时间 / 倍速
            # 实际截取时长 = 用户期望时长 / 倍速
            actual_start = start / speed if speed > 0 else start
            actual_duration = duration / speed if speed > 0 else duration

            # 构建基础滤镜
            filters = []
            
            # 添加倍速滤镜（setpts = 1/倍率）
            if speed != 1.0 and speed > 0:
                setpts_value = 1.0 / speed
                filters.append(f"setpts={setpts_value:.2f}*PTS")
            
            filters.append(f"fps={fps}")
            
            if width > 0:
                filters.append(f"scale={width}:-1")
            base_filter = ",".join(filters)

            # 设置隐藏控制台窗口的标志
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0

            if optimize:
                # ========== 优化模式：两遍编码 ==========
                print("[GIFGenerator] 使用优化模式（两遍编码）")
                self.status_updated.emit("生成调色板中...")
                
                # 第一遍：生成调色板
                palette_path = output_path.replace('.gif', '_palette.png')
                
                palette_cmd = [
                    ffmpeg_path,
                    '-i', video_path,
                    '-ss', str(actual_start),
                    '-t', str(actual_duration),
                    '-vf', f"{base_filter},palettegen=stats_mode=full",
                    '-y', palette_path
                ]
                
                logger.info(f"生成调色板: {' '.join(palette_cmd)}")
                print(f"[GIFGenerator] 调色板命令: {' '.join(palette_cmd)}")
                
                process1 = subprocess.Popen(
                    palette_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='ignore',
                    startupinfo=startupinfo,
                    creationflags=creationflags
                )
                process1.wait(timeout=120)
                
                if process1.returncode != 0:
                    stderr = process1.stderr.read() if process1.stderr else ""
                    logger.error(f"调色板生成失败: {stderr[:500]}")
                    print(f"[GIFGenerator] 调色板生成失败: {stderr[:200]}")
                    self._cleanup_temp_file(palette_path)
                    self.finished.emit(False, "调色板生成失败")
                    return
                
                print("[GIFGenerator] 调色板生成成功")
                
                # 第二遍：使用调色板生成 GIF
                gif_cmd = [
                    ffmpeg_path,
                    '-i', video_path,
                    '-i', palette_path,
                    '-ss', str(actual_start),
                    '-t', str(actual_duration),
                    '-lavfi', f"{base_filter}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=5",
                ]
                
                if loop:
                    gif_cmd.extend(['-loop', '0'])
                else:
                    gif_cmd.extend(['-loop', '1'])
                
                gif_cmd.extend(['-y', output_path])
                
                logger.info(f"生成 GIF: {' '.join(gif_cmd)}")
                print(f"[GIFGenerator] GIF命令: {' '.join(gif_cmd)}")
                self.status_updated.emit("生成 GIF 中...")
                
                process2 = subprocess.Popen(
                    gif_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='ignore',
                    startupinfo=startupinfo,
                    creationflags=creationflags
                )
                
                # 解析进度
                total_frames = int(actual_duration * fps)
                frame_pattern = re.compile(r'frame=\s*(\d+)')
                
                while process2.poll() is None:
                    if self.is_cancelled:
                        process2.kill()
                        self._cleanup_temp_file(palette_path)
                        self.finished.emit(False, "用户取消")
                        return
                    
                    line = process2.stderr.readline()
                    if not line:
                        continue
                    
                    frame_match = frame_pattern.search(line)
                    if frame_match:
                        frame = int(frame_match.group(1))
                        if total_frames > 0:
                            progress = min(int(frame / total_frames * 100), 99)
                            self.progress_updated.emit(progress)
                
                success = process2.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0
                
                # 清理临时调色板文件
                self._cleanup_temp_file(palette_path)
                
                if success:
                    self.progress_updated.emit(100)
                    print(f"[GIFGenerator] 优化模式转换成功: {output_path}")
                    self.finished.emit(True, output_path)
                else:
                    stderr = process2.stderr.read() if process2.stderr else ""
                    logger.error(f"GIF 生成失败: {stderr[:500]}")
                    print(f"[GIFGenerator] GIF生成失败: {stderr[:200]}")
                    self.finished.emit(False, "GIF 生成失败")
                return
            
            else:
                # ========== 普通模式：单遍编码 ==========
                print("[GIFGenerator] 使用普通模式（单遍编码）")
                cmd = [
                    ffmpeg_path,
                    '-i', video_path,
                    '-ss', str(actual_start),
                    '-t', str(actual_duration),
                    '-vf', base_filter,
                ]

                if loop:
                    cmd.extend(['-loop', '0'])
                else:
                    cmd.extend(['-loop', '1'])

                cmd.extend(['-y', output_path])

                logger.info(f"转换命令: {' '.join(cmd)}")
                print(f"[GIFGenerator] 命令: {' '.join(cmd)}")
                self.status_updated.emit("生成 GIF 中...")

                self.process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='ignore',
                    startupinfo=startupinfo,
                    creationflags=creationflags
                )

                # 解析进度
                total_frames = int(actual_duration * fps)
                frame_pattern = re.compile(r'frame=\s*(\d+)')

                while self.process.poll() is None:
                    if self.is_cancelled:
                        self.process.kill()
                        self.finished.emit(False, "用户取消")
                        return

                    line = self.process.stderr.readline()
                    if not line:
                        continue

                    frame_match = frame_pattern.search(line)
                    if frame_match:
                        frame = int(frame_match.group(1))
                        if total_frames > 0:
                            progress = min(int(frame / total_frames * 100), 99)
                            self.progress_updated.emit(progress)

                success = self.process.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0

                if success:
                    self.progress_updated.emit(100)
                    print(f"[GIFGenerator] 普通模式转换成功: {output_path}")
                    self.finished.emit(True, output_path)
                else:
                    stderr = self.process.stderr.read() if self.process.stderr else ""
                    logger.error(f"转换失败: {stderr[:500]}")
                    print(f"[GIFGenerator] 转换失败: {stderr[:200]}")
                    self.finished.emit(False, "转换失败")

        except Exception as e:
            logger.error(f"转换异常: {e}")
            print(f"[GIFGenerator] 异常: {e}")
            self.finished.emit(False, str(e))
        finally:
            self.is_running = False
            self.process = None

    def _cleanup_temp_file(self, path: str):
        """清理临时文件"""
        try:
            if path and os.path.exists(path):
                os.remove(path)
                print(f"[GIFGenerator] 清理临时文件: {path}")
        except Exception as e:
            logger.warning(f"清理临时文件失败: {e}")

    def cancel(self):
        self.is_cancelled = True
        if self.process:
            try:
                self.process.kill()
            except:
                pass