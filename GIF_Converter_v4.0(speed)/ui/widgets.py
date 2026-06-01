# -*- coding: utf-8 -*-
"""自定义 UI 组件"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import (
    QFrame, QLabel, QHBoxLayout, QVBoxLayout, QPushButton,
    QSlider, QLineEdit, QCheckBox, QFileDialog,
    QProgressBar, QMessageBox, QWidget, QComboBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QMouseEvent
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget

from utils.time_utils import time_str_to_seconds, seconds_to_time_str, format_duration
from utils.file_utils import get_output_path, is_supported_video
from core.video_processor import VideoProcessor
from utils.logger import get_logger

logger = get_logger(__name__)


class ClickableSlider(QSlider):
    """可点击跳转的进度条 - 支持精确点击任意值"""
    
    def __init__(self, orientation=Qt.Orientation.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.setObjectName("progress_slider")
    
    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.width() > 0:
                ratio = event.position().x() / self.width()
                value = self.minimum() + (self.maximum() - self.minimum()) * ratio
                int_value = int(round(value))
                int_value = max(self.minimum(), min(self.maximum(), int_value))
                self.setValue(int_value)
                self.sliderMoved.emit(int_value)
                self.valueChanged.emit(int_value)
        super().mousePressEvent(event)


class VideoInfoBar(QFrame):
    """视频信息横条"""
    
    def __init__(self):
        super().__init__()
        self.setObjectName("info_bar")
        self.setup_ui()
    
    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(15)
        
        self.file_label = QLabel("📁 未导入视频")
        self.file_label.setObjectName("path_label")
        
        sep1 = QLabel("│")
        sep1.setObjectName("separator")
        sep2 = QLabel("│")
        sep2.setObjectName("separator")
        sep3 = QLabel("│")
        sep3.setObjectName("separator")
        
        self.format_label = QLabel("📹 --")
        self.format_label.setObjectName("info_text")
        self.resolution_label = QLabel("🖼 --×--")
        self.resolution_label.setObjectName("info_text")
        self.fps_label = QLabel("🎬 -- fps")
        self.fps_label.setObjectName("info_text")
        self.duration_label = QLabel("⏱ --:--:--")
        self.duration_label.setObjectName("info_text")
        
        for w in [self.file_label, sep1, self.format_label, sep2,
                  self.resolution_label, sep3, self.fps_label, sep3, self.duration_label]:
            layout.addWidget(w)
        layout.addStretch()
    
    def update_info(self, info: dict):
        self.file_label.setText(f"📁 {os.path.basename(info.get('path', '未导入'))}")
        self.format_label.setText(f"📹 {info.get('format', '--')}")
        w, h = info.get('width', 0), info.get('height', 0)
        self.resolution_label.setText(f"🖼 {w}×{h}" if w and h else "🖼 --×--")
        fps = info.get('fps', 0)
        self.fps_label.setText(f"🎬 {fps:.2f} fps" if fps else "🎬 -- fps")
        dur = info.get('duration', 0)
        self.duration_label.setText(f"⏱ {format_duration(dur)}" if dur else "⏱ --:--:--")

class VideoPreviewWidget(QFrame):
    """视频预览区域"""
    video_dropped = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.setObjectName("preview_area")
        self.setup_ui()
        self.setAcceptDrops(True)
        self.current_video_path = None
        
        self.media_player = QMediaPlayer()
        self.video_widget = QVideoWidget()
        self.video_widget.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.media_player.setVideoOutput(self.video_widget)
        self.video_widget.hide()
        
        # 让子控件不拦截拖拽事件，全部转发给父控件
        self.placeholder.setAcceptDrops(False)
        self.video_widget.setAcceptDrops(False)
        self.placeholder.installEventFilter(self)
        self.video_widget.installEventFilter(self)
        
        print("[DEBUG] VideoPreviewWidget 初始化完成")
        print(f"[DEBUG] VideoPreviewWidget acceptDrops = {self.acceptDrops()}")
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.placeholder = QLabel("🎬\n\n拖拽视频文件到此处\n\n支持格式: MP4, AVI, MOV, MKV, FLV, WEBM")
        self.placeholder.setObjectName("placeholder")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.placeholder)
    
    def eventFilter(self, obj, event):
        """事件过滤器：将子控件的拖拽事件转发给父控件"""
        if event.type() == event.Type.DragEnter:
            if hasattr(event, 'mimeData') and event.mimeData().hasUrls():
                self.dragEnterEvent(event)
                return True
        elif event.type() == event.Type.Drop:
            self.dropEvent(event)
            return True
        elif event.type() == event.Type.DragLeave:
            self.dragLeaveEvent(event)
            return True
        return super().eventFilter(obj, event)
    
    def set_video(self, video_path: str):
        print(f"[DEBUG] VideoPreviewWidget.set_video 被调用: {video_path}")
        self.media_player.stop()
        self.media_player.setSource(QUrl())
        
        self.current_video_path = video_path
        self.media_player.setSource(QUrl.fromLocalFile(video_path))
        
        layout = self.layout()
        for i in reversed(range(layout.count())):
            widget = layout.itemAt(i).widget()
            if widget == self.placeholder:
                layout.removeWidget(self.placeholder)
            elif widget == self.video_widget:
                layout.removeWidget(self.video_widget)
        
        layout.addWidget(self.video_widget)
        self.video_widget.show()
        self.placeholder.hide()
        
        processor = VideoProcessor()
        info = processor.get_video_info(video_path)
        print(f"[DEBUG] 视频信息获取完成: {info.get('width')}x{info.get('height')}")
        return info
    
    def clear_video(self):
        print("[DEBUG] VideoPreviewWidget.clear_video 被调用")
        self.media_player.stop()
        self.media_player.setSource(QUrl())
        self.video_widget.hide()
        
        layout = self.layout()
        for i in reversed(range(layout.count())):
            widget = layout.itemAt(i).widget()
            if widget == self.video_widget:
                layout.removeWidget(self.video_widget)
        
        layout.addWidget(self.placeholder)
        self.placeholder.show()
        self.current_video_path = None
    
    def play(self):
        self.media_player.play()
    
    def pause(self):
        self.media_player.pause()
    
    def is_playing(self) -> bool:
        return self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
    
    def get_position(self) -> int:
        return self.media_player.position()
    
    def get_duration(self) -> int:
        return self.media_player.duration()
    
    def seek(self, position: int):
        self.media_player.setPosition(position)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        print("[DEBUG] VideoPreviewWidget.dragEnterEvent 被触发")
        if event.mimeData().hasUrls():
            print("[DEBUG] 拖拽包含 URL，接受")
            event.accept()
            self.setProperty("drag_active", True)
            self.style().polish(self)
    
    def dragLeaveEvent(self, event):
        print("[DEBUG] VideoPreviewWidget.dragLeaveEvent 被触发")
        self.setProperty("drag_active", False)
        self.style().polish(self)
    
    def dropEvent(self, event: QDropEvent):
        print("[DEBUG] ========== VideoPreviewWidget.dropEvent 被触发 ==========")
        event.accept()
        urls = event.mimeData().urls()
        print(f"[DEBUG] urls: {urls}")
        if urls:
            file_path = urls[0].toLocalFile()
            print(f"[DEBUG] 文件路径: {file_path}")
            if is_supported_video(file_path):
                print("[DEBUG] 支持的文件格式，发射 video_dropped 信号")
                self.video_dropped.emit(file_path)
            else:
                print("[DEBUG] 不支持的文件格式")
                QMessageBox.warning(self, "不支持格式", "请选择支持的视频格式")



class PlaybackControls(QFrame):
    """播放控制栏（矮扁）"""
    play_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    seek_back_1 = pyqtSignal()
    seek_forward_1 = pyqtSignal()
    prev_frame = pyqtSignal()
    next_frame = pyqtSignal()
    position_changed = pyqtSignal(int)
    
    def __init__(self):
        super().__init__()
        self.setObjectName("playback_bar")
        self.setup_ui()
        self.is_playing = False
        self.is_seeking = False
    
    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(8)
        
        self.btn_back_1 = QPushButton("◄◄")
        self.btn_back_1.setObjectName("playback_btn")
        self.btn_back_1.setToolTip("后退1秒")
        
        self.btn_prev_frame = QPushButton("◄帧")
        self.btn_prev_frame.setObjectName("playback_btn")
        self.btn_prev_frame.setToolTip("上一帧")
        
        self.btn_play = QPushButton(" 播放")
        self.btn_play.setObjectName("playback_btn")
        self.btn_play.setToolTip("播放/暂停 (空格)")
        
        self.btn_next_frame = QPushButton("帧►")
        self.btn_next_frame.setObjectName("playback_btn")
        self.btn_next_frame.setToolTip("下一帧")
        
        self.btn_forward_1 = QPushButton("►►")
        self.btn_forward_1.setObjectName("playback_btn")
        self.btn_forward_1.setToolTip("前进1秒")
        
        self.progress_slider = ClickableSlider(Qt.Orientation.Horizontal)
        self.progress_slider.setEnabled(False)
        
        self.time_label = QLabel("00:00:00 / 00:00:00")
        self.time_label.setObjectName("time_label")
        
        for btn in [self.btn_back_1, self.btn_prev_frame, self.btn_play,
                    self.btn_next_frame, self.btn_forward_1]:
            layout.addWidget(btn)
        layout.addWidget(self.progress_slider, stretch=1)
        layout.addWidget(self.time_label)
        
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_back_1.clicked.connect(self.seek_back_1.emit)
        self.btn_forward_1.clicked.connect(self.seek_forward_1.emit)
        self.btn_prev_frame.clicked.connect(self.prev_frame.emit)
        self.btn_next_frame.clicked.connect(self.next_frame.emit)
        
        self.progress_slider.sliderPressed.connect(self._on_slider_pressed)
        self.progress_slider.sliderReleased.connect(self._on_slider_released)
        self.progress_slider.sliderMoved.connect(self._on_slider_moved)
    
    def _on_slider_pressed(self):
        self.is_seeking = True
    
    def _on_slider_released(self):
        self.is_seeking = False
        self.position_changed.emit(self.progress_slider.value())
    
    def _on_slider_moved(self, position):
        self.position_changed.emit(position)
    
    def toggle_play(self):
        if self.is_playing:
            self.btn_play.setText(" 播放")
            self.pause_clicked.emit()
        else:
            self.btn_play.setText("⏸ 暂停")
            self.play_clicked.emit()
        self.is_playing = not self.is_playing
    
    def set_playing(self, playing: bool):
        self.is_playing = playing
        self.btn_play.setText("⏸ 暂停" if playing else " 播放")
    
    def set_duration(self, duration: int):
        self.progress_slider.setRange(0, duration)
        self.progress_slider.setEnabled(duration > 0)
    
    def update_position(self, position: int):
        if not self.is_seeking:
            self.progress_slider.setValue(position)
    
    def set_time_display(self, position: int, duration: int):
        self.time_label.setText(f"{format_duration(position//1000)} / {format_duration(duration//1000)}")
    
    def enable_controls(self, enabled: bool):
        self.btn_play.setEnabled(enabled)
        self.btn_back_1.setEnabled(enabled)
        self.btn_forward_1.setEnabled(enabled)
        self.btn_prev_frame.setEnabled(enabled)
        self.btn_next_frame.setEnabled(enabled)


class TimeSelectionBar(QFrame):
    """时间选取横条（矮扁一行）"""
    start_time_changed = pyqtSignal(float)
    end_time_changed = pyqtSignal(float)
    
    def __init__(self):
        super().__init__()
        self.setObjectName("time_bar")
        self.setup_ui()
        self.current_position = 0.0
    
    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(15)
        
        layout.addWidget(QLabel("开始时间:"))
        self.start_time = QLineEdit("00:00:00")
        self.start_time.setObjectName("time_edit")
        self.start_time.setMaximumWidth(80)
        layout.addWidget(self.start_time)
        
        self.btn_set_start = QPushButton("←当前")
        self.btn_set_start.setObjectName("small_btn")
        layout.addWidget(self.btn_set_start)
        
        layout.addSpacing(20)
        
        layout.addWidget(QLabel("结束时间:"))
        self.end_time = QLineEdit("00:00:05")
        self.end_time.setObjectName("time_edit")
        self.end_time.setMaximumWidth(80)
        layout.addWidget(self.end_time)
        
        self.btn_set_end = QPushButton("当前→")
        self.btn_set_end.setObjectName("small_btn")
        layout.addWidget(self.btn_set_end)
        
        layout.addSpacing(20)
        
        layout.addWidget(QLabel("片段时长:"))
        self.duration_display = QLineEdit("5 秒")
        self.duration_display.setObjectName("time_edit")
        self.duration_display.setReadOnly(True)
        self.duration_display.setMaximumWidth(70)
        self.duration_display.setStyleSheet("background-color: #1e1e2f;")
        layout.addWidget(self.duration_display)
        
        layout.addStretch()
        
        self.start_time.textChanged.connect(self._on_time_changed)
        self.end_time.textChanged.connect(self._on_time_changed)
    
    def _on_time_changed(self):
        try:
            start = self.get_start()
            end = self.get_end()
            duration = max(0, end - start)
            self.duration_display.setText(f"{duration:.1f} 秒")
            self.start_time_changed.emit(start)
            self.end_time_changed.emit(end)
        except:
            pass
    
    def set_current_position(self, position: float):
        self.current_position = position
    
    def set_start_from_current(self):
        self.start_time.setText(seconds_to_time_str(self.current_position))
    
    def set_end_from_current(self):
        self.end_time.setText(seconds_to_time_str(self.current_position))
    
    def get_start(self) -> float:
        try:
            return time_str_to_seconds(self.start_time.text())
        except ValueError:
            return 0.0
    
    def get_end(self) -> float:
        try:
            return time_str_to_seconds(self.end_time.text())
        except ValueError:
            return 5.0


class RightConfigPanel(QFrame):
    """右侧配置面板（GIF配置 + 输出设置 + 转换按钮）"""
    config_changed = pyqtSignal()
    convert_clicked = pyqtSignal()
    cancel_requested = pyqtSignal()
    output_path_changed = pyqtSignal(str)
    open_folder_requested = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.setObjectName("config_panel")
        self.setup_ui()
        self.current_video_path = None
        self.is_converting = False
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # 帧率
        fps_layout = QHBoxLayout()
        fps_layout.addWidget(QLabel("帧率:"))
        self.fps_slider = ClickableSlider(Qt.Orientation.Horizontal)
        self.fps_slider.setObjectName("fps_slider")
        self.fps_slider.setRange(5, 30)
        self.fps_slider.setValue(15)
        self.fps_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.fps_slider.setTickInterval(5)
        self.fps_spin = QLineEdit("15")
        self.fps_spin.setObjectName("config_edit")
        self.fps_spin.setMaximumWidth(40)
        fps_layout.addWidget(self.fps_slider)
        fps_layout.addWidget(self.fps_spin)
        fps_layout.addWidget(QLabel("fps"))
        layout.addLayout(fps_layout)
        
        # 尺寸预设 - 两行四列
        size_label = QLabel("尺寸预设:")
        size_label.setObjectName("config_text")
        layout.addWidget(size_label)
        
        size_row1 = QHBoxLayout()
        for name in ["120p", "160p", "240p", "360p"]:
            btn = QPushButton(name)
            btn.setObjectName("size_btn")
            btn.clicked.connect(lambda checked, w=name: self._set_preset_width(w))
            size_row1.addWidget(btn)
        layout.addLayout(size_row1)
        
        size_row2 = QHBoxLayout()
        for name in ["480p", "720p", "1080p", "原尺寸"]:
            btn = QPushButton(name)
            btn.setObjectName("size_btn")
            btn.clicked.connect(lambda checked, w=name: self._set_preset_width(w))
            size_row2.addWidget(btn)
        layout.addLayout(size_row2)
        
        # 自定义宽度
        custom_layout = QHBoxLayout()
        custom_layout.addWidget(QLabel("自定义宽度:"))
        self.width_edit = QLineEdit("640")
        self.width_edit.setObjectName("config_edit")
        custom_layout.addWidget(self.width_edit)
        custom_layout.addWidget(QLabel("px"))
        custom_layout.addStretch()
        layout.addLayout(custom_layout)
        
        # 播放速度
        speed_layout = QHBoxLayout()
        speed_layout.addWidget(QLabel("播放速度:"))
        self.speed_combo = QComboBox()
        self.speed_combo.addItems([
            "0.25x (极慢)",
            "0.5x (慢放)",
            "0.75x (稍慢)",
            "1.0x (正常)",
            "1.5x (稍快)",
            "2.0x (快放)",
            "3.0x (极快)"
        ])
        self.speed_combo.setCurrentText("1.0x (正常)")
        speed_layout.addWidget(self.speed_combo)
        speed_layout.addStretch()
        layout.addLayout(speed_layout)
        
        # 选项
        self.optimize_check = QCheckBox("优化调色板 (提高画质，稍慢)")
        self.loop_check = QCheckBox("无限循环")
        self.loop_check.setChecked(True)
        layout.addWidget(self.optimize_check)
        layout.addWidget(self.loop_check)
        
        layout.addSpacing(10)
        
        # 输出设置
        output_group = QFrame()
        output_group.setStyleSheet("border: 1px solid #3f3f55; border-radius: 8px; padding: 8px;")
        output_layout = QVBoxLayout(output_group)
        output_layout.setSpacing(8)
        
        output_layout.addWidget(QLabel("💾 输出设置"))
        
        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("路径:"))
        self.path_edit = QLineEdit()
        self.path_edit.setObjectName("output_path")
        self.path_edit.setReadOnly(True)
        path_layout.addWidget(self.path_edit, stretch=1)
        
        self.btn_browse = QPushButton("浏览")
        self.btn_browse.setObjectName("output_btn")
        path_layout.addWidget(self.btn_browse)
        output_layout.addLayout(path_layout)
        
        btn_row = QHBoxLayout()
        self.btn_open = QPushButton("打开文件夹")
        self.btn_open.setObjectName("output_btn")
        self.btn_open.clicked.connect(self.open_folder_requested.emit)
        btn_row.addWidget(self.btn_open)
        btn_row.addStretch()
        output_layout.addLayout(btn_row)
        
        layout.addWidget(output_group)
        
        layout.addSpacing(10)
        
        # 转换按钮区域
        convert_layout = QVBoxLayout()
        convert_layout.setSpacing(6)
        
        self.btn_convert = QPushButton("🚀 开始转换")
        self.btn_convert.setObjectName("convert_btn")
        self.btn_convert.setMinimumHeight(40)
        
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("cancel_btn")
        self.btn_cancel.setVisible(False)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        
        self.status_label = QLabel("")
        self.status_label.setObjectName("status_label")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setVisible(False)
        
        convert_layout.addWidget(self.btn_convert, alignment=Qt.AlignmentFlag.AlignCenter)
        convert_layout.addWidget(self.btn_cancel, alignment=Qt.AlignmentFlag.AlignCenter)
        convert_layout.addWidget(self.progress_bar)
        convert_layout.addWidget(self.status_label)
        
        layout.addLayout(convert_layout)
        layout.addStretch()
        
        # 信号连接
        self.fps_slider.valueChanged.connect(self._on_fps_slider_changed)
        self.fps_spin.textChanged.connect(self._on_fps_spin_changed)
        self.width_edit.textChanged.connect(self.config_changed.emit)
        self.speed_combo.currentTextChanged.connect(self.config_changed.emit)
        self.optimize_check.toggled.connect(self.config_changed.emit)
        self.loop_check.toggled.connect(self.config_changed.emit)
        
        self.btn_browse.clicked.connect(self._browse_output)
        self.btn_convert.clicked.connect(self.convert_clicked.emit)
        self.btn_cancel.clicked.connect(self.cancel_requested.emit)
    
    def _on_fps_slider_changed(self, value):
        self.fps_spin.setText(str(value))
        self.config_changed.emit()
    
    def _on_fps_spin_changed(self):
        try:
            value = int(self.fps_spin.text())
            if value < 5:
                value = 5
            elif value > 30:
                value = 30
            self.fps_slider.setValue(value)
            self.fps_spin.setText(str(value))
            self.config_changed.emit()
        except ValueError:
            self.fps_spin.setText(str(self.fps_slider.value()))
    
    def _set_preset_width(self, preset):
        width_map = {
            "120p": 160, "160p": 213, "240p": 320, "360p": 480,
            "480p": 640, "720p": 960, "1080p": 1440, "原尺寸": 0
        }
        width = width_map.get(preset, 640)
        if width == 0:
            self.width_edit.setText("原尺寸")
        else:
            self.width_edit.setText(str(width))
    
    def _browse_output(self):
        path, _ = QFileDialog.getSaveFileName(
            None, "保存 GIF",
            self.path_edit.text() or "output.gif",
            "GIF文件 (*.gif)"
        )
        if path:
            if not path.endswith('.gif'):
                path += '.gif'
            self.path_edit.setText(path)
            self.output_path_changed.emit(path)
    
    def set_video_path(self, path: str):
        self.current_video_path = path
        if path:
            output_path = get_output_path(path)
            self.path_edit.setText(output_path)
            self.output_path_changed.emit(output_path)
    
    def set_output_path(self, path: str):
        self.path_edit.setText(path)
    
    def get_output_path(self) -> str:
        return self.path_edit.text()
    
    def get_fps(self) -> int:
        return self.fps_slider.value()
    
    def get_width(self) -> int:
        text = self.width_edit.text()
        if text == "原尺寸" or not text:
            return 0
        try:
            return int(text)
        except ValueError:
            return 0
    
    def get_optimize(self) -> bool:
        return self.optimize_check.isChecked()
    
    def get_loop(self) -> bool:
        return self.loop_check.isChecked()
    
    def get_speed(self) -> float:
        text = self.speed_combo.currentText()
        import re
        match = re.search(r'([\d.]+)x', text)
        if match:
            return float(match.group(1))
        return 1.0
    
    def set_converting(self, converting: bool):
        self.is_converting = converting
        self.btn_convert.setVisible(not converting)
        self.btn_cancel.setVisible(converting)
        self.progress_bar.setVisible(converting)
        if not converting:
            self.progress_bar.setValue(0)
    
    def set_progress(self, value: int):
        self.progress_bar.setValue(value)
        self.progress_bar.setFormat(f"转换中... {value}%")
    
    def show_status(self, message: str, status_type: str = "info"):
        self.status_label.setText(message)
        self.status_label.setProperty("status", status_type)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.status_label.setVisible(True)
        
        if status_type != "info":
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(5000, lambda: self.status_label.setVisible(False))
    
    def clear_status(self):
        self.status_label.setVisible(False)
        self.status_label.setText("")