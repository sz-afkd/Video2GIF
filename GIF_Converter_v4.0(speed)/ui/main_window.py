# -*- coding: utf-8 -*-
"""主窗口"""

import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMessageBox, QFileDialog, QApplication
)
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QKeyEvent, QDragEnterEvent, QDropEvent

from ui.widgets import (
    VideoInfoBar, VideoPreviewWidget, PlaybackControls,
    TimeSelectionBar, RightConfigPanel
)
from core.video_processor import VideoProcessor
from core.gif_generator import GifGenerator
from core.ffmpeg_manager import FFmpegManager
from utils.time_utils import seconds_to_time_str
from utils.file_utils import is_supported_video
from utils.logger import get_logger
from config.settings import Settings

logger = get_logger(__name__)

def generate_output_filename(input_path: str) -> str:
    """生成不重复的输出文件名"""
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return f"{base_name}_{timestamp}.gif"


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("GIF 转换工具")
        self.setMinimumSize(1200, 800)
        
        # 启用拖拽
        self.setAcceptDrops(True)

        self.load_stylesheet()

        self.video_processor = VideoProcessor()
        self.gif_generator = GifGenerator()
        self.settings = Settings()
        self.current_video_info = None
        self.is_converting = False

        self.setup_ui()
        self.connect_signals()

        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_playback_display)
        self.update_timer.start(100)

        last_output = self.settings.get("last_output_path")
        if last_output:
            self.config_panel.set_output_path(last_output)

        self.check_ffmpeg()
        
        # 安装全局事件过滤器来捕获拖拽
        QApplication.instance().installEventFilter(self)

    def load_stylesheet(self):
        try:
            style_path = os.path.join(os.path.dirname(__file__), "style.qss")
            with open(style_path, "r", encoding="utf-8") as f:
                self.setStyleSheet(f.read())
        except Exception as e:
            logger.warning(f"加载样式表失败: {e}")

    def setup_ui(self):
        # 确保整个窗口接受拖拽
        self.setAcceptDrops(True)
        
        central = QWidget()
        self.setCentralWidget(central)
        central.setAcceptDrops(True)
        
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(8)
        main_layout.setContentsMargins(10, 10, 10, 10)

        self.info_bar = VideoInfoBar()
        main_layout.addWidget(self.info_bar)

        content_layout = QHBoxLayout()
        content_layout.setSpacing(15)
        content_layout.setStretch(0, 3)
        content_layout.setStretch(1, 2)

        self.video_preview = VideoPreviewWidget()
        content_layout.addWidget(self.video_preview, stretch=3)

        self.config_panel = RightConfigPanel()
        content_layout.addWidget(self.config_panel, stretch=2)

        main_layout.addLayout(content_layout, stretch=1)

        self.playback = PlaybackControls()
        main_layout.addWidget(self.playback)

        self.time_bar = TimeSelectionBar()
        main_layout.addWidget(self.time_bar)

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def connect_signals(self):
        print("[DEBUG] MainWindow.connect_signals 被调用")
        print("[DEBUG] 连接 video_dropped 信号到 load_video")
        self.video_preview.video_dropped.connect(self.load_video)

        self.playback.play_clicked.connect(self.video_preview.play)
        self.playback.pause_clicked.connect(self.video_preview.pause)
        self.playback.seek_back_1.connect(lambda: self.seek_relative(-1000))
        self.playback.seek_forward_1.connect(lambda: self.seek_relative(1000))
        self.playback.prev_frame.connect(self.seek_prev_frame)
        self.playback.next_frame.connect(self.seek_next_frame)
        self.playback.position_changed.connect(self.video_preview.seek)

        self.time_bar.btn_set_start.clicked.connect(self.time_bar.set_start_from_current)
        self.time_bar.btn_set_end.clicked.connect(self.time_bar.set_end_from_current)

        self.config_panel.output_path_changed.connect(self.on_output_path_changed)
        self.config_panel.open_folder_requested.connect(self.open_output_folder)

        self.config_panel.convert_clicked.connect(self.convert_gif)
        self.config_panel.cancel_requested.connect(self.cancel_convert)

        self.gif_generator.progress_updated.connect(self.config_panel.set_progress)
        self.gif_generator.status_updated.connect(self.on_status_updated)
        self.gif_generator.finished.connect(self.on_convert_finished)

        print("[DEBUG] 所有信号连接完成")

    def eventFilter(self, obj, event):
        """全局事件过滤器 - 捕获拖拽事件"""
        if event.type() == event.Type.DragEnter:
            print("[DEBUG] 全局 DragEnter 事件")
            if event.mimeData().hasUrls():
                event.accept()
                return True
        elif event.type() == event.Type.Drop:
            print("[DEBUG] 全局 Drop 事件")
            urls = event.mimeData().urls()
            if urls:
                file_path = urls[0].toLocalFile()
                print(f"[DEBUG] 文件路径: {file_path}")
                if is_supported_video(file_path):
                    self.load_video(file_path)
                else:
                    QMessageBox.warning(self, "不支持格式", "请选择支持的视频格式")
            return True
        elif event.type() == event.Type.DragLeave:
            print("[DEBUG] 全局 DragLeave 事件")
        return super().eventFilter(obj, event)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            print("[DEBUG] MainWindow.dragEnterEvent 被触发")
            event.accept()

    def dropEvent(self, event: QDropEvent):
        print("[DEBUG] MainWindow.dropEvent 被触发")
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            print(f"[DEBUG] 文件路径: {file_path}")
            if is_supported_video(file_path):
                self.load_video(file_path)
            else:
                QMessageBox.warning(self, "不支持格式", "请选择支持的视频格式")

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Space:
            if self.video_preview.is_playing():
                self.video_preview.pause()
                self.playback.set_playing(False)
            else:
                self.video_preview.play()
                self.playback.set_playing(True)
        elif event.key() == Qt.Key.Key_Left:
            self.seek_prev_frame()
        elif event.key() == Qt.Key.Key_Right:
            self.seek_next_frame()
        else:
            super().keyPressEvent(event)

    def seek_relative(self, delta_ms: int):
        new_pos = self.video_preview.get_position() + delta_ms
        new_pos = max(0, min(new_pos, self.video_preview.get_duration()))
        self.video_preview.seek(new_pos)

    def seek_prev_frame(self):
        if self.current_video_info:
            fps = self.current_video_info.get('fps', 30)
            frame_time = int(1000 / fps)
            self.seek_relative(-frame_time)

    def seek_next_frame(self):
        if self.current_video_info:
            fps = self.current_video_info.get('fps', 30)
            frame_time = int(1000 / fps)
            self.seek_relative(frame_time)

    def update_playback_display(self):
        if self.current_video_info:
            position = self.video_preview.get_position()
            duration = self.video_preview.get_duration()
            if duration > 0:
                self.playback.update_position(position)
                self.playback.set_time_display(position, duration)
                self.time_bar.set_current_position(position / 1000)

    def on_output_path_changed(self, path: str):
        self.settings.set("last_output_path", path)

    def open_output_folder(self):
        output_path = self.config_panel.get_output_path()
        if output_path:
            folder = os.path.dirname(output_path)
            if os.path.exists(folder):
                os.startfile(folder)

    def check_ffmpeg(self):
        if not FFmpegManager.check_ffmpeg():
            result = QMessageBox.warning(
                self, "缺少依赖",
                "未检测到 ffmpeg！\n\n"
                "请选择 ffmpeg.exe 所在位置，\n"
                "程序将记住此路径。",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
            )
            if result == QMessageBox.StandardButton.Ok:
                file_path, _ = QFileDialog.getOpenFileName(
                    self, "选择 ffmpeg.exe", 
                    "C:/", 
                    "Executable (*.exe)"
                )
                if file_path:
                    FFmpegManager.set_ffmpeg_path(file_path)
                    # 验证是否可用
                    if FFmpegManager.check_ffmpeg():
                        QMessageBox.information(self, "成功", "ffmpeg 设置成功！")
                    else:
                        QMessageBox.warning(self, "失败", "选择的 ffmpeg 无效，请重新选择")
                        self.check_ffmpeg()  # 重新选择
                else:
                    QMessageBox.warning(self, "警告", "未选择 ffmpeg，转换功能将不可用")

    def load_video(self, path: str):
        """加载视频"""
        print(f"[DEBUG] MainWindow.load_video 被调用, path={path}")
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

            # 彻底清理旧视频
            print("[DEBUG] 开始清理旧视频...")
            if hasattr(self, 'video_preview'):
                if self.video_preview.is_playing():
                    self.video_preview.pause()
                self.video_preview.media_player.stop()
                self.video_preview.media_player.setSource(QUrl())
                self.video_preview.video_widget.hide()
                self.video_preview.placeholder.show()
                self.video_preview.current_video_path = None

            # 重置播放控制栏
            self.playback.set_playing(False)
            self.playback.set_duration(0)
            self.playback.update_position(0)
            self.playback.set_time_display(0, 0)
            self.playback.enable_controls(False)

            # 重置时间选取
            self.time_bar.start_time.setText("00:00:00")
            self.time_bar.end_time.setText("00:00:05")
            self.time_bar.set_current_position(0)

            # 清除旧视频信息
            self.current_video_info = None
            self.config_panel.clear_status()

            print("[DEBUG] 清理完成，开始加载新视频...")

            # 加载新视频
            info = self.video_preview.set_video(path)
            info['path'] = path
            self.current_video_info = info

            self.info_bar.update_info(info)

            output_dir = os.path.dirname(path)
            output_name = generate_output_filename(path)
            default_output = os.path.join(output_dir, output_name)
            self.config_panel.path_edit.setText(default_output)
            self.config_panel.output_path_changed.emit(default_output)

            duration_ms = int(info.get('duration', 0) * 1000)
            self.playback.set_duration(duration_ms)
            self.playback.enable_controls(True)

            self.video_preview.play()
            self.playback.set_playing(True)

            print(f"[DEBUG] 视频加载成功: {info.get('width')}x{info.get('height')}, {info.get('fps')}fps")

            QApplication.restoreOverrideCursor()

        except Exception as e:
            QApplication.restoreOverrideCursor()
            logger.error(f"加载视频失败: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "加载失败", f"无法加载视频：{str(e)}")

    def convert_gif(self):
        if not self.current_video_info:
            self.config_panel.show_status("请先导入视频文件", "error")
            return

        if self.is_converting:
            self.config_panel.show_status("正在转换中，请稍候...", "info")
            return

        self.config_panel.clear_status()

        start = self.time_bar.get_start()
        end = self.time_bar.get_end()
        clip_duration = end - start

        if clip_duration <= 0:
            self.config_panel.show_status("请设置有效的时间范围", "error")
            return

        total_duration = self.current_video_info.get('duration', 0)
        if total_duration <= 0:
            self.config_panel.show_status("无法获取视频时长", "error")
            return

        start = max(0, min(start, total_duration - 0.1))
        end = min(end, total_duration)
        if end <= start:
            self.config_panel.show_status("时间范围无效", "error")
            return

        clip_duration = end - start

        fps = self.config_panel.get_fps()
        width = self.config_panel.get_width()
        optimize = self.config_panel.get_optimize()
        loop = self.config_panel.get_loop()
        speed = self.config_panel.get_speed()

        output_dir = os.path.dirname(self.current_video_info['path'])
        output_name = generate_output_filename(self.current_video_info['path'])
        output_path = os.path.join(output_dir, output_name)
        self.config_panel.path_edit.setText(output_path)

        self.is_converting = True
        self.config_panel.set_converting(True)
        self.config_panel.set_progress(0)

        logger.info(f"开始转换: start={start}, duration={clip_duration}, fps={fps}, width={width}, optimize={optimize}, speed={speed}")
        print(f"[MainWindow] 转换参数: optimize={optimize}, fps={fps}, width={width}, speed={speed}")

        self.gif_generator.convert(
            self.current_video_info['path'],
            start, clip_duration,
            fps, width,
            optimize, loop,
            output_path,
            speed
        )

    def cancel_convert(self):
        if self.is_converting:
            self.gif_generator.cancel()
            self.config_panel.set_converting(False)
            self.is_converting = False
            self.config_panel.show_status("已取消转换", "info")

    def on_status_updated(self, status: str):
        pass

    def on_convert_finished(self, success: bool, result: str):
        self.is_converting = False
        self.config_panel.set_converting(False)

        if success:
            self.config_panel.set_progress(100)
            logger.info(f"转换成功: {result}")

            file_size_kb = os.path.getsize(result) / 1024
            self.config_panel.show_status(f"转换完成；文件大小: {file_size_kb:.1f} KB", "success")
        else:
            logger.error(f"转换失败: {result}")
            self.config_panel.show_status(f"转换失败: {result}", "error")