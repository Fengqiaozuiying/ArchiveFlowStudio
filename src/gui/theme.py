# src/gui/theme.py
"""主题管理器 —— 应用调色板、全局样式与图标主题。

真正的颜色定义在 ``src/utils/theme_palette.py``，样式模板在
``src/gui/styles/theme.qss``。本模块只负责"什么时候应用"：
1. 记录当前主题 / 强调色；
2. 同步 Qt 原生调色板、图标加载器、全局 QSS；
3. 广播 ``theme_changed``，并对实现了 ``refresh_icon()`` 的控件递归刷新图标。
"""

import sys
import time

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from ..models.settings import ThemeColor, ThemeMode
from ..utils.icon_loader import get_icon_loader
from ..utils.theme_palette import (palette_for, set_current_palette,
                                   set_runtime_accent)
from .styles import load_style


def resolve_theme_mode(theme: ThemeMode) -> ThemeMode:
    """Resolve the system theme preference to a concrete light or dark mode."""
    if theme != ThemeMode.SYSTEM:
        return theme
    if sys.platform != "win32":
        return ThemeMode.LIGHT

    try:
        import winreg

        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
    except OSError:
        return ThemeMode.LIGHT

    return ThemeMode.LIGHT if value == 1 else ThemeMode.DARK


class ThemeManager(QObject):
    """主题管理器（全局单例，通过 :func:`get_theme_manager` 获取）。"""

    theme_changed = Signal(ThemeMode)

    def __init__(self):
        super().__init__()
        self._current_theme = ThemeMode.LIGHT
        self._current_theme_color = ThemeColor.NONE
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
        if isinstance(theme, str):
            theme = ThemeMode(theme)
        if isinstance(theme_color, str):
            theme_color = ThemeColor(theme_color)
        if (theme == self._current_theme
                and theme_color == self._current_theme_color
                and self._applied):
            return

        self._current_theme = theme
        self._current_theme_color = theme_color

        app = QApplication.instance()
        if not app or not isinstance(app, QApplication):
            return

        started = time.perf_counter()
        for widget in app.topLevelWidgets():
            widget.setUpdatesEnabled(False)

        try:
            palette = palette_for(theme, theme_color)
            set_current_palette(palette)
            set_runtime_accent(palette.color("accent"))
            self._apply_palette(app, palette)
            get_icon_loader().set_theme(palette.name, theme_color.value)

            # 先落全局 QSS，再广播：控件收到 theme_changed 后重新解析局部
            # 样式时拿到的已经是新调色板。
            app.setStyleSheet(load_style(theme, theme_color))
            self._applied = True
            self.theme_changed.emit(theme)
            self._refresh_icons(app)
        finally:
            for widget in app.topLevelWidgets():
                widget.setUpdatesEnabled(True)
                widget.update()

        elapsed_ms = (time.perf_counter() - started) * 1000
        if elapsed_ms > 8:
            from ..utils.user_operation_logger import operation_logger
            operation_logger.log_dbg(f"主题切换耗时 {elapsed_ms:.1f}ms")

    def toggle_theme(self):
        """在浅色 / 深色之间切换。"""
        target = (ThemeMode.DARK if self._current_theme == ThemeMode.LIGHT else
                  ThemeMode.LIGHT)
        self.set_theme(target, self._current_theme_color)

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------

    def _apply_palette(self, app: QApplication, palette):
        """把令牌同步到 Qt 原生调色板（未被 QSS 覆盖的原生控件也跟随主题）。"""
        colors = palette.colors
        qpalette = QPalette()
        qpalette.setColor(QPalette.Window, QColor(colors["window"]))
        qpalette.setColor(QPalette.WindowText, QColor(colors["text"]))
        qpalette.setColor(QPalette.Button, QColor(colors["button_surface"]))
        qpalette.setColor(QPalette.ButtonText, QColor(colors["text"]))
        qpalette.setColor(QPalette.Highlight,
                          QColor(colors["native_highlight"]))
        qpalette.setColor(
            QPalette.HighlightedText,
            QColor(
                colors.get("native_selection_text", colors["selection_text"])))
        qpalette.setColor(QPalette.Text, QColor(colors["text"]))
        qpalette.setColor(QPalette.Base, QColor(colors["base"]))
        qpalette.setColor(QPalette.AlternateBase,
                          QColor(colors["palette_alternate"]))
        qpalette.setColor(
            QPalette.ToolTipBase,
            QColor(colors["surface" if palette.is_dark else "base"]))
        qpalette.setColor(QPalette.ToolTipText, QColor(colors["text"]))
        qpalette.setColor(QPalette.Link, QColor(colors["accent"]))
        qpalette.setColor(QPalette.LinkVisited, QColor(colors["accent"]))
        for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
            qpalette.setColor(QPalette.Disabled, role,
                              QColor(colors["native_disabled_text"]))
        app.setPalette(qpalette)

    def _refresh_icons(self, app: QApplication):
        """递归刷新实现了 ``refresh_icon()`` 的控件（任务项、标题栏、导航…）。"""
        for widget in app.topLevelWidgets():
            self._refresh_icon_widgets(widget)

    def _refresh_icon_widgets(self, widget: QWidget):
        refresh = getattr(widget, "refresh_icon", None)
        if callable(refresh):
            refresh()
        for child in widget.children():
            if isinstance(child, QWidget):
                self._refresh_icon_widgets(child)


# 全局主题管理器单例
_theme_manager = None


def get_theme_manager() -> ThemeManager:
    """获取主题管理器单例。"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager


def get_nested_colors(theme,
                      level: int,
                      theme_color: ThemeColor = ThemeColor.NONE):
    """返回交替层级配色 (bg, border, fg, fg_subtle)。

    层级规则 (从外到内)：section_group(0) → module_group(1) →
    ArrayEditor(2) → _StructForm(3) → 嵌套 ArrayEditor(4)，即黑白交替。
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
