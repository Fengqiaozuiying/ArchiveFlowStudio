# src/gui/styles/__init__.py
"""
样式包
"""

from pathlib import Path

from ...models.settings import ThemeColor
from ...utils.theme_palette import palette_for, resolve_stylesheet

STYLES_DIR = Path(__file__).parent

LIGHT_THEME = STYLES_DIR / "light_theme.qss"
DARK_THEME = STYLES_DIR / "dark_theme.qss"


def load_style(theme: str = "light",
               theme_color: ThemeColor = ThemeColor.NONE) -> str:
    """
    加载样式表
    
    Args:
        theme: 主题模式 ("light" 或 "dark")
        theme_color: 可选强调色
        
    Returns:
        str: 样式表内容
    """
    palette = palette_for(theme, theme_color)
    theme_file = DARK_THEME if palette.is_dark else LIGHT_THEME
    if theme_file.exists():
        with open(theme_file, 'r', encoding='utf-8') as f:
            return resolve_stylesheet(f.read(), palette)
    return ""


__all__ = ["STYLES_DIR", "LIGHT_THEME", "DARK_THEME", "load_style"]
