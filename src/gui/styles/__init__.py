# src/gui/styles/__init__.py
"""主题样式的唯一加载/解析入口。

- 全局样式：``theme.qss`` 单模板 + ``@token@`` 占位符，见 ``load_style()``。
- 控件级样式：控件内只写令牌模板，调用 ``apply_style(widget, template)``
  注入；主题切换时会自动重新解析，无需各控件自己写 if is_dark 分支。
"""

import sys
import weakref
from pathlib import Path
from typing import Optional

from ...models.settings import ThemeColor
from ...utils.path_utils import get_icons_dir
from ...utils.theme_palette import (ThemePalette, current_palette, palette_for,
                                   resolve_stylesheet)


def _resolve_styles_dir() -> Path:
    """定位样式目录，兼容开发环境与 PyInstaller 打包环境。

    打包后 ``__file__`` 可能指向虚拟路径，因此优先按 ``sys._MEIPASS`` /
    exe 同级目录查找。
    """
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent

    meipass = getattr(sys, "_MEIPASS", None)
    exe_parent = Path(sys.executable).parent
    candidates = []
    if meipass:
        candidates.append(Path(meipass) / "src" / "gui" / "styles")
    candidates += [
        exe_parent / "_internal" / "src" / "gui" / "styles",
        exe_parent / "src" / "gui" / "styles",
        exe_parent / "styles",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


STYLES_DIR = _resolve_styles_dir()
THEME_TEMPLATE = STYLES_DIR / "theme.qss"
CHECK_MARK = STYLES_DIR / "check_mark.svg"


def _asset_tokens(palette: ThemePalette) -> dict:
    """样式模板里用到的非颜色占位符（图标路径需要按主题选文件）。"""
    suffix = "dark" if palette.is_dark else "light"
    icons = get_icons_dir().resolve().as_posix()
    return {
        "check_mark": CHECK_MARK.resolve().as_posix(),
        "icon_combo_arrow": f"{icons}/spinbox/arrow_combo_{suffix}.svg",
        "icon_arrow_up": f"{icons}/spinbox/arrow_up_{suffix}.svg",
        "icon_arrow_down": f"{icons}/spinbox/arrow_down_{suffix}.svg",
    }


def resolve_style(template: str, palette: Optional[ThemePalette] = None,
                  strict: bool = True) -> str:
    """把样式模板解析成当前主题的具体 QSS。"""
    palette = palette or current_palette()
    return resolve_stylesheet(template,
                              palette,
                              extra=_asset_tokens(palette),
                              strict=strict)


def load_style(theme: str = "light",
               theme_color: ThemeColor = ThemeColor.NONE) -> str:
    """读取全局样式模板并解析成指定主题的 QSS。"""
    palette = palette_for(theme, theme_color)
    if not THEME_TEMPLATE.exists():
        return ""
    return resolve_style(THEME_TEMPLATE.read_text(encoding="utf-8"), palette)


def _apply_resolved(widget, template: str) -> None:
    try:
        widget.setStyleSheet(resolve_style(template))
    except ValueError as exc:  # 令牌拼错：开发期立刻可见，运行期降级不炸界面
        print(f"[WARN] 控件样式模板解析失败: {exc}")
        widget.setStyleSheet(resolve_stylesheet(template,
                                                current_palette(),
                                                extra=_asset_tokens(
                                                    current_palette()),
                                                strict=False))


def apply_style(widget, template: str) -> None:
    """给控件套用令牌模板，并在主题切换时自动重新解析。"""
    widget._theme_qss_template = template
    _apply_resolved(widget, template)

    if getattr(widget, "_theme_qss_connected", False):
        return

    from ..theme import get_theme_manager  # 延迟导入，避免循环依赖

    theme_manager = get_theme_manager()
    ref = weakref.ref(widget)

    def _on_theme_changed(*_args):
        target = ref()
        if target is None:
            return
        template = getattr(target, "_theme_qss_template", None)
        if not template:
            return
        try:
            _apply_resolved(target, template)
        except RuntimeError:
            _disconnect_theme_listener()

    def _disconnect_theme_listener(*_args):
        try:
            theme_manager.theme_changed.disconnect(_on_theme_changed)
        except (RuntimeError, TypeError):
            pass

    theme_manager.theme_changed.connect(_on_theme_changed)
    widget.destroyed.connect(_disconnect_theme_listener)
    widget._theme_qss_connected = True


__all__ = [
    "STYLES_DIR",
    "THEME_TEMPLATE",
    "load_style",
    "resolve_style",
    "apply_style",
]
