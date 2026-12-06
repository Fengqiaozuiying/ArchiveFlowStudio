# src/utils/constants.py
"""
常量定义 - 应用程序常量
"""

import os
from pathlib import Path

from ..version import APP_VERSION

# ============ 应用信息 ============
APP_NAME = "ArchiveFlow Studio"
VERSION = APP_VERSION
AUTHOR = "Yingest"
COPYRIGHT = f"Copyright (c) 2026 {AUTHOR}"

# ============ 配置文件 ============
CONFIG_DIR_NAME = ".autoarchive"
CONFIG_FILE_NAME = "saved_configs.json"
MACHINES_FILE_NAME = "machines.yaml"
TASKS_FILE_NAME = "tasks.yaml"
SETTINGS_FILE_NAME = "settings.json"

# ============ 默认值 ============
DEFAULT_HOST = "localhost"
DEFAULT_PORT = 9876
DEFAULT_LANGUAGE = "zh_cn"
DEFAULT_ZIP_QTY = 50
DEFAULT_ZIP_ARGS = "t7z-mx5-mmt2"
DEFAULT_CC_TIME = 10
DEFAULT_ZIP_TIME = 100
DEFAULT_WAIT_TIME = 5

# ============ 文件大小 ============
KB = 1024
MB = 1024 * KB
GB = 1024 * MB

# ============ 时间格式 ============
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"
LOG_TIME_FORMAT = "%H:%M:%S"
FILE_TIME_FORMAT = "%y%m%d%H%M%S"

# ============ 状态闪烁 ============
STATUS_BLINK_INTERVAL_MS = 400
STATUS_BLINK_DIM_OPACITY = 0.15

# ============ 日志 ============
LOG_DIR_NAME = "Logs"
LOG_MAX_BYTES = 10 * MB
LOG_BACKUP_COUNT = 30

LOG_FILE_APP = "app"
LOG_DIR_APP = "app"
LOG_DIR_CRASH = "crash"
LOG_DIR_SYSTEM_STATE = "system_state"
LOG_DIR_TASKS = "Tasks"

LOG_CATEGORY_SYSTEM = "System"
LOG_CATEGORY_OPERATOR = "Operator"
LOG_CATEGORY_TASKS = "Tasks"
LOG_CATEGORY_MANAGER = "Manager"
LOG_CATEGORY_HANDLING = "Handling"
LOG_CATEGORY_FILE = "File Handling"

# ============ 任务状态图标 ============
STATUS_ICONS = {
    "pending": "⏳",
    "running": "▶️",
    "completed": "✅",
    "failed": "❌",
    "interrupted": "⏸️",
    "paused": "⏸️"
}

# ============ 文件夹状态图标 ============
FOLDER_ICONS = {
    "等待中": "⏳",
    "处理中": "🔄",
    "已完成": "✅",
    "错误": "❌",
    "跳过": "⏭️",
    "压缩中": "📦",
}

# ============ 有效字符 ============
VALID_FILENAME_CHARS = r'[^<>:"/\\|?*\x00-\x1F]'
INVALID_FILENAME_CHARS = r'[<>:"/\\|?*\x00-\x1F]'

# ============ 支持的压缩格式 ============
SUPPORTED_ARCHIVE_TYPES = ["7z", "zip", "tar", "gz", "bz2", "xz"]

# ============ 支持的图像格式 ============
SUPPORTED_IMAGE_FORMATS = [".bmp", ".jpg", ".jpeg", ".png", ".tiff", ".webp"]

# ============ 支持的图像尺寸（原始.bin文件） ============
SUPPORTED_IMAGE_SIZES = [
    (1920, 1536),
    (3840, 2160),
]

# ============ 正则表达式 ============
RE_PATTERNS = {
    "timestamp": r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]',
    "folder_index": r'-> \[(\d+)/(\d+)\] \[([\d\-: ]+)\] (.+)',
    "cc_start": r'\[CC\]  \[>>>>\] (.+)',
    "cc_handled": r'Handled (\d+) files at \'(.+)\'',
    "cc_done": r'\[CC\]  \[Done\] (\d+)/(\d+) \.\.\.(.+)',
    "ar_start": r'\[AR\]  \[>>>>\] (.+)',
    "ar_created": r'\[AR\]  \[Created\] (.+)',
    "ar_deleted": r'\[AR\]  \[Deleted\] (.+)',
    "ar_done": r'\[AR\]  \[Done\] (.+)',
    "ar_skip": r'\[AR\]  \[Skip\]\s+\[(.*?)\]\s+(.+)',
    "ar_error": r'\[AR\]  \[Error\] (.+)',
    "zip_start": r'-> ZipStart: (\d+)/(\d+) \| (\d+)/(\d+)',
    "progress": r'(\d+)%',
}

# ============ GUI 默认尺寸 ============
DEFAULT_WINDOW_WIDTH = 1400
DEFAULT_WINDOW_HEIGHT = 900
MIN_WINDOW_WIDTH = 1000
MIN_WINDOW_HEIGHT = 700

# ============ 侧边栏默认尺寸 ============
SIDEBAR_EXPANDED_WIDTH = 220
SIDEBAR_COLLAPSED_WIDTH = 50
SIDEBAR_MAX_WIDTH = 320

# ============ 主题相关 ============
THEME_LIGHT = "light"
THEME_DARK = "dark"

# VSCode 颜色
VSCODE_LIGHT = {
    "background": "#ffffff",
    "foreground": "#1e1e1e",
    "sidebar": "#ffffff",
    "border": "#d0d0d0",
    "highlight": "#007acc",
    "success": "#27ae60",
    "warning": "#f39c12",
    "error": "#e74c3c",
}

VSCODE_DARK = {
    "background": "#1e1e1e",
    "foreground": "#cccccc",
    "sidebar": "#252526",
    "border": "#3c3c3c",
    "highlight": "#007acc",
    "success": "#27ae60",
    "warning": "#f39c12",
    "error": "#e74c3c",
}
