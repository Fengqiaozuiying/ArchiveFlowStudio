# src/utils/icon_loader.py
"""
图标加载器 - 使用 QIcon 支持主题颜色切换
"""

import re
from pathlib import Path
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import Qt

from ..models.enums import TaskStatus
from ..models.settings import ThemeColor
from .path_utils import get_icons_dir
from .theme_palette import palette_for, status_color


class IconLoader:
    """图标加载器 - 支持主题颜色切换"""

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
        self._pixmap_cache = {}
        self._svg_text_cache = {}
        self._current_theme: str = "dark"
        self._current_theme_color: ThemeColor = ThemeColor.NONE

    def set_theme(self, theme: str, theme_color: ThemeColor = ThemeColor.NONE):
        """设置当前主题"""
        if (self._current_theme != theme
                or self._current_theme_color != theme_color):
            self._current_theme = theme
            self._current_theme_color = theme_color
            self._cache.clear()
            self._pixmap_cache.clear()

    def get_theme_color(self, state: str = "normal") -> str:
        """获取当前主题的颜色"""
        token = {
            "normal": "icon_normal",
            "selected": "icon_selected",
            "hover": "icon_hover",
        }.get(state, "icon_normal")
        return palette_for(self._current_theme,
                           self._current_theme_color).colors[token]

    def get_status_color(self, status: str) -> str:
        """获取状态颜色"""
        return status_color(self._current_theme, status,
                            self._current_theme_color)

    def _resolve_svg_path(self, svg_ref: str) -> tuple:
        """
        解析 SVG 引用路径，支持 fragment 标识符
        
        Returns:
            (Path, fragment_id) - 文件路径和可选的片段 ID
        """
        if '#' in svg_ref:
            path_part, fragment = svg_ref.split('#', 1)
            return (self.icons_dir / path_part, fragment)
        return (self.icons_dir / svg_ref, None)

    def _extract_fragment_svg(self, svg_content: str, fragment_id: str) -> str:
        """
        从合并的 SVG 中提取指定 <g> 片段，包装成独立 SVG
        """
        pattern = rf'<g\s+id=["\']{re.escape(fragment_id)}["\']>(.*?)</g>'
        match = re.search(pattern, svg_content, re.DOTALL)
        if match:
            return ('<svg xmlns="http://www.w3.org/2000/svg" '
                    'width="16" height="16" viewBox="0 0 16 16">'
                    f'{match.group(1)}</svg>')
        return svg_content

    def _get_colored_pixmap(self,
                            svg_path_or_ref,
                            color: str,
                            size: int = 20,
                            ring_color: str | None = None) -> QPixmap:
        """
        获取带颜色的 SVG 渲染为 QPixmap（带底层缓存）
        
        Args:
            svg_path_or_ref: Path 对象，或字符串（支持 "path/to/file.svg#fragment" 格式）
        """
        if isinstance(svg_path_or_ref, str):
            svg_path, fragment_id = self._resolve_svg_path(svg_path_or_ref)
            cache_key = (
                f"{svg_path}#{fragment_id}#{color}#{ring_color}#{size}")
        else:
            svg_path = svg_path_or_ref
            fragment_id = None
            cache_key = f"{svg_path}#{color}#{ring_color}#{size}"

        if cache_key in self._pixmap_cache:
            return self._pixmap_cache[cache_key]

        if not svg_path.exists():
            fallback = self._get_fallback_pixmap(color, size)
            self._pixmap_cache[cache_key] = fallback
            return fallback

        path_key = str(svg_path)
        if path_key in self._svg_text_cache:
            svg_content = self._svg_text_cache[path_key]
        else:
            with open(svg_path, 'r', encoding='utf-8-sig') as f:
                svg_content = f.read()
            self._svg_text_cache[path_key] = svg_content

        if fragment_id:
            svg_content = self._extract_fragment_svg(svg_content, fragment_id)

        svg_content = svg_content.replace('currentColor', color)
        if ring_color:
            svg_content = svg_content.replace('currentRing', ring_color)

        renderer = QSvgRenderer(svg_content.encode('utf-8'))
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()

        self._pixmap_cache[cache_key] = pixmap
        return pixmap

    def _render_svg_to_pixmap(self, svg_content: str, size: int) -> QPixmap:
        """将 SVG 字符串渲染为透明背景的 QPixmap。"""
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
        cache_key = (
            f"nav_{name}_{self._current_theme}_{self._current_theme_color}_"
            f"{size}")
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
        cache_key = (
            f"task_{status}_{self._current_theme}_{self._current_theme_color}_"
            f"{size}")
        if cache_key in self._cache:
            return self._cache[cache_key]

        icon_map = {
            "idle": "sidebar/tasks_status_idle.svg",
            "countdown": "sidebar/tasks_status_countdown.svg",
            "queued": "sidebar/tasks_status_queued.svg",
            "pending": "sidebar/tasks_status_pending.svg",
            "running": "sidebar/tasks_status_running.svg",
            "pausing": "sidebar/tasks_status_pausing.svg",
            "wait_resume": "sidebar/tasks_status_wait_resume.svg",
            "stopping": "sidebar/tasks_status_stopping.svg",
            "completed": "sidebar/tasks_status_completed.svg",
            "failed": "sidebar/tasks_status_failed.svg",
            "interrupted": "sidebar/tasks_status_interrupted.svg",
        }
        svg_ref = icon_map.get(status, "sidebar/tasks_status_idle.svg")

        try:
            icon_color = status_color(self._current_theme, status,
                                      self._current_theme_color)
        except ValueError:
            icon_color = status_color(
                self._current_theme, TaskStatus.IDLE.value,
                self._current_theme_color)
        ring_color = self.get_theme_color("normal")

        icon = QIcon()

        normal_pixmap = self._get_colored_pixmap(svg_ref, icon_color, size,
                                                 ring_color)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Normal, QIcon.Off)

        icon.addPixmap(normal_pixmap, QIcon.Selected, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Selected, QIcon.Off)

        icon.addPixmap(normal_pixmap, QIcon.Active, QIcon.On)
        icon.addPixmap(normal_pixmap, QIcon.Active, QIcon.Off)

        self._cache[cache_key] = icon
        return icon

    def get_task_icon_layers(self, status: str, size: int = 20) -> tuple:
        """将任务状态图标拆分为 (外圈灰色圈, 内部图形) 两层 pixmap。

        外圈灰色圈保持固定亮度不变，内部图形可单独做透明度闪烁。
        """
        cache_key = (f"task_layers_{status}_{self._current_theme}_"
                     f"{self._current_theme_color}_{size}")
        if cache_key in self._cache:
            return self._cache[cache_key]

        icon_map = {
            "idle": "sidebar/tasks_status_idle.svg",
            "countdown": "sidebar/tasks_status_countdown.svg",
            "queued": "sidebar/tasks_status_queued.svg",
            "pending": "sidebar/tasks_status_pending.svg",
            "running": "sidebar/tasks_status_running.svg",
            "pausing": "sidebar/tasks_status_pausing.svg",
            "wait_resume": "sidebar/tasks_status_wait_resume.svg",
            "stopping": "sidebar/tasks_status_stopping.svg",
            "completed": "sidebar/tasks_status_completed.svg",
            "failed": "sidebar/tasks_status_failed.svg",
            "interrupted": "sidebar/tasks_status_interrupted.svg",
        }
        svg_ref = icon_map.get(status, "sidebar/tasks_status_idle.svg")
        svg_path, fragment_id = self._resolve_svg_path(svg_ref)

        try:
            icon_color = status_color(self._current_theme, status,
                                      self._current_theme_color)
        except ValueError:
            icon_color = status_color(
                self._current_theme, TaskStatus.IDLE.value,
                self._current_theme_color)
        ring_color = self.get_theme_color("normal")

        if not svg_path.exists():
            fallback = self._get_fallback_pixmap(icon_color, size)
            result = (fallback, None)
            self._cache[cache_key] = result
            return result

        path_key = str(svg_path)
        if path_key in self._svg_text_cache:
            svg_content = self._svg_text_cache[path_key]
        else:
            with open(svg_path, 'r', encoding='utf-8-sig') as f:
                svg_content = f.read()
            self._svg_text_cache[path_key] = svg_content

        if fragment_id:
            svg_content = self._extract_fragment_svg(svg_content, fragment_id)

        # 提取外圈灰色圈（currentRing 的 circle），其余作为内部图形
        ring_pixmap = None
        inner_pixmap = None
        ring_match = re.search(r'<circle[^>]*currentRing[^>]*/?>', svg_content)
        if ring_match:
            ring_tag = ring_match.group(0)
            ring_svg = ('<svg xmlns="http://www.w3.org/2000/svg" '
                        'width="16" height="16" viewBox="0 0 16 16">'
                        f'{ring_tag}</svg>')
            ring_svg = ring_svg.replace('currentRing', ring_color)
            ring_pixmap = self._render_svg_to_pixmap(ring_svg, size)
            inner_svg = svg_content.replace(ring_tag, '', 1)
        else:
            inner_svg = svg_content

        inner_svg = inner_svg.replace('currentColor', icon_color)
        inner_svg = inner_svg.replace('currentRing', ring_color)
        inner_pixmap = self._render_svg_to_pixmap(inner_svg, size)

        result = (ring_pixmap, inner_pixmap)
        self._cache[cache_key] = result
        return result

    # ========== 侧边栏图标 ==========

    def get_sidebar_icon(self, name: str, size: int = 20) -> QIcon:
        """获取侧边栏图标"""
        cache_key = (
            f"sidebar_{name}_{self._current_theme}_{self._current_theme_color}_"
            f"{size}")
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
        cache_key = (f"sidebar_{subdir}_{name}_{self._current_theme}_"
                     f"{self._current_theme_color}_{size}")
        if cache_key in self._cache:
            return self._cache[cache_key]

        svg_path = self.icons_dir / f"sidebar/{subdir}_{name}.svg"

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
        return self.get_icon_path(f"sidebar/tasks_status_{status}.svg")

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
