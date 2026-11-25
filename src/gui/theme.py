# src/gui/theme.py
"""
主题管理 - 支持浅色/深色主题切换 (VSCode风格)
"""

import os
import sys
from pathlib import Path
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QPalette, QFont
from PySide6.QtWidgets import QApplication, QWidget, QLabel

from ..models.settings import ThemeColor, ThemeMode
from ..utils.icon_loader import get_icon_loader
from ..utils.theme_palette import palette_for, resolve_stylesheet, set_runtime_accent


def _find_styles_dir() -> Path:
    """
    查找 styles 目录，兼容开发环境和 PyInstaller 打包环境。
    不依赖 Path(__file__)，因为打包后 __file__ 可能指向虚拟路径或 zip 内部。
    """
    if getattr(sys, "frozen", False):
        candidates = []
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "src" / "gui" / "styles")
        exe_parent = Path(sys.executable).parent
        candidates.append(exe_parent / "_internal" / "src" / "gui" / "styles")
        candidates.append(exe_parent / "src" / "gui" / "styles")
        candidates.append(exe_parent / "styles")
        for c in candidates:
            if c.exists():
                return c
        return candidates[0] if candidates else Path("styles")
    else:
        return Path(__file__).resolve().parent / "styles"


class ThemeManager(QObject):
    """主题管理器"""

    theme_changed = Signal(ThemeMode)

    def __init__(self):
        super().__init__()
        self._current_theme = ThemeMode.LIGHT
        self._current_theme_color = ThemeColor.NONE
        self._style_path = _find_styles_dir()
        self._applied = False

    @property
    def current_theme(self) -> ThemeMode:
        return self._current_theme

    @property
    def current_theme_color(self) -> ThemeColor:
        return self._current_theme_color

    def set_theme(self,
                  theme: ThemeMode,
                  theme_color: ThemeColor = ThemeColor.NONE):
        import time as _t
        _t0 = _t.perf_counter()
        if isinstance(theme_color, str):
            theme_color = ThemeColor(theme_color)
        if (theme == self._current_theme
                and theme_color == self._current_theme_color
                and self._applied):
            return

        self._current_theme = theme
        self._current_theme_color = theme_color

        app = QApplication.instance()
        if not app:
            return

        for widget in app.topLevelWidgets():
            widget.setUpdatesEnabled(False)

        try:
            _p0 = _t.perf_counter()
            palette = palette_for(theme, theme_color)
            set_runtime_accent(palette.colors.get("accent"))
            self._apply_palette(app, palette)
            style_file = "dark_theme.qss" if palette.is_dark else "light_theme.qss"
            theme_name = palette.name
            _p1 = _t.perf_counter()

            loader = get_icon_loader()
            loader.set_theme(theme_name, theme_color.value)
            _p2 = _t.perf_counter()

            self.theme_changed.emit(theme)
            _p3 = _t.perf_counter()

            self._update_title_bar_style(app, palette)
            _p4 = _t.perf_counter()

            style_path = self._style_path / style_file
            if style_path.exists():
                with open(style_path, 'r', encoding='utf-8') as f:
                    qss_content = resolve_stylesheet(f.read(), palette)
                check_mark_path = self._style_path / "check_mark.svg"
                qss_content = qss_content.replace(
                    "@check_mark@",
                    check_mark_path.resolve().as_posix())
                from ..utils.path_utils import get_resources_dir
                resources_posix = get_resources_dir().resolve().as_posix()
                qss_content = qss_content.replace("src/resources/",
                                                  resources_posix + "/")
                app.setStyleSheet(qss_content)
            else:
                app.setStyleSheet("")
            _p5 = _t.perf_counter()

            self._refresh_task_icons_recursive(app)
            _p6 = _t.perf_counter()

        finally:
            for widget in app.topLevelWidgets():
                widget.setUpdatesEnabled(True)

            for widget in app.topLevelWidgets():
                widget.update()
                widget.repaint()
                self._refresh_widgets(widget)
            _p7 = _t.perf_counter()

        self._applied = True
        _total = (_t.perf_counter() - _t0) * 1000
        _parts = {
            "palette": (_p1 - _p0) * 1000,
            "icon_loader": (_p2 - _p1) * 1000,
            "emit_signal": (_p3 - _p2) * 1000,
            "title_bar": (_p4 - _p3) * 1000,
            "qss": (_p5 - _p4) * 1000,
            "refresh_icons": (_p6 - _p5) * 1000,
            "finally": (_p7 - _p6) * 1000,
        }
        _slow = [(k, v) for k, v in _parts.items() if v > 1]
        if _slow or _total > 5:
            from ..utils.user_operation_logger import operation_logger
            operation_logger.log_dbg(f"主题切换耗时 {_total:.1f}ms — " +
                                     " | ".join(f"{k}={v:.1f}ms"
                                                for k, v in _slow))

    def toggle_theme(self):
        """切换主题"""
        if self._current_theme == ThemeMode.LIGHT:
            self.set_theme(ThemeMode.DARK, self._current_theme_color)
        else:
            self.set_theme(ThemeMode.LIGHT, self._current_theme_color)

    def _refresh_task_icons_recursive(self, app: QApplication):
        """递归刷新所有 TaskListItem / NavIconButton 等需要重新渲染图标的控件"""
        for widget in app.topLevelWidgets():
            self._refresh_task_icons(widget)

    def _update_icons(self, theme_name: str):
        """更新所有图标颜色"""
        loader = get_icon_loader()
        loader.set_theme(theme_name, self._current_theme_color.value)

        # 查找所有 TaskListItem 并刷新图标
        app = QApplication.instance()
        if not app:
            return

        for widget in app.topLevelWidgets():
            self._refresh_task_icons(widget)

    def _refresh_task_icons(self, widget: QWidget):
        """递归刷新任务列表图标"""
        if hasattr(widget, 'refresh_icon') and callable(widget.refresh_icon):
            widget.refresh_icon()

        for child in widget.children():
            if isinstance(child, QWidget):
                self._refresh_task_icons(child)

    def _refresh_widgets(self, widget: QWidget):
        """递归刷新所有子控件"""
        widget.update()
        widget.repaint()
        for child in widget.children():
            if isinstance(child, QWidget):
                self._refresh_widgets(child)

    def _apply_palette(self, app: QApplication, theme_palette):
        """Apply the shared theme tokens to Qt's native palette."""
        colors = theme_palette.colors
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(colors["window"]))
        palette.setColor(QPalette.WindowText, QColor(colors["text"]))
        palette.setColor(QPalette.Button, QColor(colors["button_surface"]))
        palette.setColor(QPalette.ButtonText, QColor(colors["text"]))
        palette.setColor(QPalette.Highlight,
                         QColor(colors["native_highlight"]))
        palette.setColor(QPalette.HighlightedText,
                         QColor(colors.get("native_selection_text",
                                           colors["selection_text"])))
        palette.setColor(QPalette.Text, QColor(colors["text"]))
        palette.setColor(QPalette.Base, QColor(colors["base"]))
        palette.setColor(QPalette.AlternateBase,
                         QColor(colors["palette_alternate"]))
        palette.setColor(QPalette.ToolTipBase, QColor(colors["base"]
                                                     if not theme_palette.is_dark
                                                     else colors["surface"]))
        palette.setColor(QPalette.ToolTipText, QColor(colors["text"]))
        palette.setColor(QPalette.Link, QColor(colors["accent"]))
        palette.setColor(QPalette.LinkVisited, QColor(colors["accent"]))
        palette.setColor(QPalette.Disabled, QPalette.WindowText,
                         QColor(colors["native_disabled_text"]))
        palette.setColor(QPalette.Disabled, QPalette.Text,
                         QColor(colors["native_disabled_text"]))
        palette.setColor(QPalette.Disabled, QPalette.ButtonText,
                         QColor(colors["native_disabled_text"]))
        app.setPalette(palette)

    def _update_title_bar_style(self, app: QApplication, theme_palette):
        """更新标题栏样式"""
        colors = theme_palette.colors
        hover_bg = ("rgba(255, 255, 255, 0.1)" if theme_palette.is_dark else
                    "rgba(128, 128, 128, 0.2)")
        for widget in app.topLevelWidgets():
            for child in widget.findChildren(QWidget, "title_bar"):
                if child:
                    child.setStyleSheet(f"""
                        QWidget#title_bar {{
                            background-color: {colors["title_surface"]};
                            border-top-left-radius: 7px;
                            border-top-right-radius: 7px;
                            border-bottom: 1px solid {colors["border"]};
                        }}
                        QWidget#title_bar QLabel {{
                            color: {colors["text"]};
                            font-size: 13px;
                            font-weight: bold;
                        }}
                        QWidget#title_bar QPushButton {{
                            background-color: transparent;
                            border: none;
                            border-radius: 0px;
                            font-size: 14px;
                            color: {colors["icon_normal"]};
                        }}
                        QWidget#title_bar QPushButton:hover {{
                            background-color: {hover_bg};
                        }}
                        QWidget#title_bar QPushButton#close_btn:hover {{
                            background-color: {colors["status_error"]};
                            color: {colors["close_text"]};
                        }}
                    """)
                    child.refresh_icons()
                    child.update()
                    child.repaint()


# 全局主题管理器单例
_theme_manager = None


def get_theme_manager() -> ThemeManager:
    """获取主题管理器单例"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager


def get_nested_colors(theme,
                      level: int,
                      theme_color: ThemeColor = ThemeColor.NONE):
    """返回交替层级配色 (background, border)。

    层级规则 (从外到内)：
      section_group (0)   rgb(24,24,24)   border #3c3c3c
        module_group (1)  rgb(30,30,30)   border #3c3c3c
          ArrayEditor / StructArrayEditor (2)  rgb(24,24,24)
            _StructForm (3)  rgb(30,30,30)
              嵌套 ArrayEditor (4)  rgb(24,24,24)
    即：黑白交替。Light 主题同样交替。
    """
    if isinstance(theme, bool):
        theme = ThemeMode.DARK if theme else ThemeMode.LIGHT
    colors = palette_for(theme, theme_color).colors
    bg_token = "nested_even" if level % 2 == 0 else "nested_odd"
    return {
        "bg": colors[bg_token],
        "border": colors["border"],
        "fg": colors["text"],
        "fg_subtle": colors["nested_muted"],
    }
