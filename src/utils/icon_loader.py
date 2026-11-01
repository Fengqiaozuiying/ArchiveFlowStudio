# src/utils/icon_loader.py
"""
图标加载器 - 使用 QIcon 支持主题颜色切换
"""

import re
from pathlib import Path
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import Qt

from .path_utils import get_icons_dir


class IconLoader:
    """图标加载器 - 支持主题颜色切换"""

    # 主题颜色
    THEME_COLORS = {
        "dark": {
            "normal": "#cccccc",  # RGB 204,204,204
            "selected": "#ffffff",
            "hover": "#e0e0e0",
        },
        "light": {
            "normal": "#3b3b3b",  # RGB 59,59,59
            "selected": "#1e1e1e",
            "hover": "#2d2d2d",
        }
    }

    # 状态颜色
    STATUS_COLORS = {
        "idle": "#95a5a6",
        "countdown": "#3498db",
        "pending": "#5eaa83",
        "running": "#27ae60",
        "pausing": "#8cb937",
        "wait_resume": "#f1c40f",
        "stopping": "#e67e22",
        "completed": "#27ae60",
        "failed": "#e74c3c",
        "interrupted": "#e74c3c",
    }

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self):
        """初始化"""
        self.icons_dir = get_icons_dir()
        self._cache = {}
        self._current_theme = "dark"

    def set_theme(self, theme: str):
        """设置当前主题"""
        if self._current_theme != theme:
            self._current_theme = theme
            self._cache.clear()

    def get_theme_color(self, state: str = "normal") -> str:
        """获取当前主题的颜色"""
        return self.THEME_COLORS.get(self._current_theme,
                                     {}).get(state, "#cccccc")

    def get_status_color(self, status: str) -> str:
        """获取状态颜色"""
        return self.STATUS_COLORS.get(status, "#7f8c8d")

    def _get_colored_pixmap(self,
                            svg_path: Path,
                            color: str,
                            size: int = 20) -> QPixmap:
        """获取带颜色的 SVG 渲染为 QPixmap"""
        if not svg_path.exists():
            return self._get_fallback_pixmap(color, size)

        with open(svg_path, 'r', encoding='utf-8') as f:
            svg_content = f.read()

        svg_content = svg_content.replace('currentColor', color)

        renderer = QSvgRenderer(svg_content.encode('utf-8'))
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()

        return pixmap

    def _get_fallback_pixmap(self, color: str, size: int = 20) -> QPixmap:
        """获取备用图标"""
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setPen(QColor(color))
        painter.setBrush(QColor(color))
        painter.drawEllipse(2, 2, size - 4, size - 4)
        painter.end()
        return pixmap

    # ========== 导航图标 ==========

    def get_navigation_icon(self, name: str, size: int = 28) -> QIcon:
        """
        获取导航图标 (QIcon)
        
        Args:
            name: 图标名称 (home, settings, tasks)
            size: 图标大小
        """
        cache_key = f"nav_{name}_{self._current_theme}_{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        svg_path = self.icons_dir / f"navigation/{name}.svg"

        icon = QIcon()

        # 正常状态 - 使用主题颜色
        normal_color = self.get_theme_color("normal")
        normal_pixmap = self._get_colored_pixmap(svg_path, normal_color, size)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.Off)

        selected_color = self.get_theme_color("selected")
        selected_pixmap = self._get_colored_pixmap(svg_path, selected_color,
                                                   size)
        icon.addPixmap(selected_pixmap, QIcon.Selected, QIcon.On)
        icon.addPixmap(selected_pixmap, QIcon.Selected, QIcon.Off)

        hover_color = self.get_theme_color("hover")
        hover_pixmap = self._get_colored_pixmap(svg_path, hover_color, size)
        icon.addPixmap(hover_pixmap, QIcon.Active, QIcon.On)
        icon.addPixmap(hover_pixmap, QIcon.Active, QIcon.Off)

        self._cache[cache_key] = icon
        return icon

    # ========== 任务状态图标 ==========

    def get_task_icon(self, status: str, size: int = 20) -> QIcon:
        """获取任务状态图标 - 始终使用状态色"""
        cache_key = f"task_{status}_{self._current_theme}_{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        icon_map = {
            "idle": "sidebar/tasks/status/idle.svg",
            "countdown": "sidebar/tasks/status/countdown.svg",
            "pending": "sidebar/tasks/status/pending.svg",
            "running": "sidebar/tasks/status/running.svg",
            "pausing": "sidebar/tasks/status/pausing.svg",
            "wait_resume": "sidebar/tasks/status/wait_resume.svg",
            "stopping": "sidebar/tasks/status/stopping.svg",
            "completed": "sidebar/tasks/status/completed.svg",
            "failed": "sidebar/tasks/status/failed.svg",
            "interrupted": "sidebar/tasks/status/interrupted.svg",
        }
        svg_path = self.icons_dir / icon_map.get(
            status, "sidebar/tasks/status/idle.svg")

        status_color = self.STATUS_COLORS.get(status,
                                              self.get_theme_color("normal"))

        icon = QIcon()

        normal_pixmap = self._get_colored_pixmap(svg_path, status_color, size)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.Off)

        icon.addPixmap(normal_pixmap, QIcon.Selected, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Selected, QIcon.Off)

        icon.addPixmap(normal_pixmap, QIcon.Active, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Active, QIcon.Off)

        self._cache[cache_key] = icon
        return icon

    # ========== 侧边栏图标 ==========

    def get_sidebar_icon(self, name: str, size: int = 20) -> QIcon:
        """获取侧边栏图标"""
        cache_key = f"sidebar_{name}_{self._current_theme}_{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        svg_path = self.icons_dir / f"sidebar/{name}.svg"

        icon = QIcon()

        normal_color = self.get_theme_color("normal")
        normal_pixmap = self._get_colored_pixmap(svg_path, normal_color, size)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.Off)

        selected_color = self.get_theme_color("selected")
        selected_pixmap = self._get_colored_pixmap(svg_path, selected_color,
                                                   size)
        icon.addPixmap(selected_pixmap, QIcon.Selected, QIcon.On)
        icon.addPixmap(selected_pixmap, QIcon.Selected, QIcon.Off)

        hover_color = self.get_theme_color("hover")
        hover_pixmap = self._get_colored_pixmap(svg_path, hover_color, size)
        icon.addPixmap(hover_pixmap, QIcon.Active, QIcon.On)
        icon.addPixmap(hover_pixmap, QIcon.Active, QIcon.Off)

        self._cache[cache_key] = icon
        return icon

    # ========== 侧边栏子目录图标 ==========

    def get_sidebar_sub_icon(self,
                             subdir: str,
                             name: str,
                             size: int = 20) -> QIcon:
        """获取侧边栏子目录图标 (subdir: home/info/...)"""
        cache_key = f"sidebar_{subdir}_{name}_{self._current_theme}_{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        svg_path = self.icons_dir / f"sidebar/{subdir}/{name}.svg"

        icon = QIcon()

        normal_color = self.get_theme_color("normal")
        normal_pixmap = self._get_colored_pixmap(svg_path, normal_color, size)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.Off)

        selected_color = self.get_theme_color("selected")
        selected_pixmap = self._get_colored_pixmap(svg_path, selected_color,
                                                   size)
        icon.addPixmap(selected_pixmap, QIcon.Selected, QIcon.On)
        icon.addPixmap(selected_pixmap, QIcon.Selected, QIcon.Off)

        hover_color = self.get_theme_color("hover")
        hover_pixmap = self._get_colored_pixmap(svg_path, hover_color, size)
        icon.addPixmap(hover_pixmap, QIcon.Active, QIcon.On)
        icon.addPixmap(hover_pixmap, QIcon.Active, QIcon.Off)

        self._cache[cache_key] = icon
        return icon

    def get_sidebar_home_icon(self, name: str, size: int = 20) -> QIcon:
        """获取侧边栏 home 子目录图标"""
        return self.get_sidebar_sub_icon("home", name, size)

    def get_sidebar_info_icon(self, name: str, size: int = 20) -> QIcon:
        """获取侧边栏 info 子目录图标"""
        return self.get_sidebar_sub_icon("info", name, size)

    def get_sidebar_modules_icon(self, name: str, size: int = 20) -> QIcon:
        """获取侧边栏 modules 子目录图标"""
        return self.get_sidebar_sub_icon("modules", name, size)

    def get_sidebar_settings_icon(self, name: str, size: int = 20) -> QIcon:
        """获取侧边栏 settings 子目录图标"""
        return self.get_sidebar_sub_icon("settings", name, size)

    # ========== 通用图标 (自定义颜色) ==========

    def get_colored_icon(self,
                         svg_path: str,
                         color: str,
                         size: int = 20) -> QIcon:
        """
        获取自定义颜色的 SVG 图标
        
        Args:
            svg_path: SVG 相对路径 (相对于 icons_dir, 如 "content/download.svg")
            color: 图标颜色 (如 "#ffffff")
            size: 图标尺寸
        """
        full_path = self.icons_dir / svg_path
        pixmap = self._get_colored_pixmap(full_path, color, size)
        icon = QIcon()
        icon.addPixmap(pixmap, QIcon.Normal)
        icon.addPixmap(pixmap, QIcon.Selected)
        icon.addPixmap(pixmap, QIcon.Active)
        return icon

    # ========== 通用方法 ==========

    def get_icon_path(self, path: str) -> Path:
        """获取图标完整路径"""
        return self.icons_dir / path

    def get_task_icon_path(self, status: str) -> Path:
        icon_map = {
            "idle": "sidebar/tasks/status/idle.svg",
            "countdown": "sidebar/tasks/status/countdown.svg",
            "pending": "sidebar/tasks/status/pending.svg",
            "running": "sidebar/tasks/status/running.svg",
            "pausing": "sidebar/tasks/status/pausing.svg",
            "wait_resume": "sidebar/tasks/status/wait_resume.svg",
            "stopping": "sidebar/tasks/status/stopping.svg",
            "completed": "sidebar/tasks/status/completed.svg",
            "failed": "sidebar/tasks/status/failed.svg",
            "interrupted": "sidebar/tasks/status/interrupted.svg",
        }
        return self.get_icon_path(
            icon_map.get(status, "sidebar/tasks/status/idle.svg"))

    def get_sidebar_icon_path(self, name: str) -> Path:
        """获取侧边栏图标路径"""
        return self.get_icon_path(f"sidebar/{name}.svg")


# 全局实例
_icon_loader = None


def get_icon_loader() -> IconLoader:
    """获取图标加载器单例"""
    global _icon_loader
    if _icon_loader is None:
        _icon_loader = IconLoader()
    return _icon_loader
