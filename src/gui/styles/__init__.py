# src/gui/styles/__init__.py
"""
样式包
"""

from pathlib import Path

STYLES_DIR = Path(__file__).parent

LIGHT_THEME = STYLES_DIR / "light_theme.qss"
DARK_THEME = STYLES_DIR / "dark_theme.qss"


def load_style(theme: str = "light") -> str:
    """
    加载样式表
    
    Args:
        theme: 主题名称 ("light" 或 "dark")
        
    Returns:
        str: 样式表内容
    """
    theme_file = LIGHT_THEME if theme == "light" else DARK_THEME
    if theme_file.exists():
        with open(theme_file, 'r', encoding='utf-8') as f:
            return f.read()
    return ""


__all__ = ["STYLES_DIR", "LIGHT_THEME", "DARK_THEME", "load_style"]
