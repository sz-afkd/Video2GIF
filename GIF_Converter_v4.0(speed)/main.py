#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GIF 转换工具 - 视频转动态图片
程序入口
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow
from utils.logger import setup_logger


def main():
    """程序入口"""
    setup_logger()

    app = QApplication(sys.argv)
    app.setApplicationName("GIF 转换工具")
    app.setOrganizationName("GIFConverter")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()