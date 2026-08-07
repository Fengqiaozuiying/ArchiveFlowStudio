# src/gui/__init__.py
"""
GUI包 - PySide6图形界面

提供：
- MainWindow: 主窗口
- TitleBar: 标题栏
- StatusBar: 状态栏
- SidebarWidget: 侧边栏
- ContentWidget: 内容区域
- TaskView: 任务详情视图
"""

from .main_window import MainWindow
from .title_bar import TitleBar
from .status_bar import StatusBar
from .sidebar.sidebar_widget import SidebarWidget
from .content.content_widget import ContentWidget
from .theme import ThemeManager, get_theme_manager

__all__ = [
    "MainWindow", "TitleBar", "StatusBar", "SidebarWidget", "ContentWidget",
    "ThemeManager", "get_theme_manager"
]
