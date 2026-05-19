# -*- coding: utf-8 -*-
"""日志工具"""

import logging
import os


def setup_logger(log_level=logging.INFO):
    """设置日志"""
    # 创建日志目录
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)
    
    # 配置日志
    log_file = os.path.join(log_dir, "gif_converter.log")
    
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )


def get_logger(name: str):
    """获取日志记录器"""
    return logging.getLogger(name)