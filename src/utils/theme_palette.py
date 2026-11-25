"""Shared color and typography tokens for GUI themes."""

from dataclasses import dataclass
from typing import Dict, Optional

from ..models.settings import ThemeColor, ThemeMode

DEFAULT_ACCENT = "#007acc"
_DEFAULT_ACCENT_RGB = (0, 122, 204)

# GUI 当前主题的强调色快照, 供不依赖 Qt 的代码(如动画进度条 HTML)取色。
_runtime_accent: str = DEFAULT_ACCENT

DISK_CAPACITY_COLORS = (
    (30, "#588c7f"),
    (55, "#acbd89"),
    (75, "#f2b576"),
    (90, "#dc6b5b"),
    (100, "#934948"),
)

FONT_FAMILY = '"Microsoft YaHei", "PingFang SC", sans-serif'
FONT_SIZE = "12px"
METRICS = {
    "spacing_xs": "4px",
    "spacing_sm": "6px",
    "spacing_md": "8px",
    "spacing_lg": "12px",
    "control_radius": "4px",
    "control_padding": "4px 8px",
}

_LIGHT_QSS_ROLES = {
    "#f3f3f3": "window",
    "#ffffff": "base",
    "#1e1e1e": "text",
    "#e8e8e8": "surface",
    "#d0d0d0": "border",
    "#007acc": "accent",
    "#005a9e": "accent_hover",
    "#004080": "accent_pressed",
    "#d8d8d8": "hover",
    "#c8c8c8": "pressed",
    "#888888": "muted",
    "#f0f0f0": "disabled_surface",
    "#f5f5f5": "alternate",
    "#aaaaaa": "disabled_text",
    "#e0e0e0": "soft_border",
    "#a0c4d8": "disabled_accent",
    "#555555": "muted",
    "#666666": "disabled_text",
    "#999999": "muted",
    "#a0a0a0": "scrollbar_hover",
    "#a8a8a8": "scrollbar_hover",
    "#b0b8c0": "scrollbar_hover",
    "#c0c0c0": "scrollbar",
    "#d0d7dd": "selection",
    "#dceeff": "selection_soft",
    "#e8edf3": "alternate_hover",
    "#f8f8f8": "alternate_soft",
    "#f8f9fa": "alternate_soft",
}

_DARK_QSS_ROLES = {
    "#1e1e1e": "window",
    "#cccccc": "text",
    "#2d2d2d": "surface",
    "#3c3c3c": "border",
    "#4c4c4c": "hover",
    "#5c5c5c": "pressed",
    "#666666": "disabled_text",
    "#252526": "alternate",
    "#888888": "muted",
    "#007acc": "accent",
    "#094771": "selection",
    "#ffffff": "selection_text",
    "#2d5a7a": "disabled_accent",
    "#181818": "sidebar",
    "#1a1a1a": "deep_surface",
    "#2a2a2a": "elevated_surface",
    "#0098ff": "accent_hover",
    "#005a9e": "accent_pressed",
}


@dataclass(frozen=True)
class ThemePalette:
    name: str
    is_dark: bool
    colors: Dict[str, str]
    qss_replacements: Dict[str, str]

    def color(self, token: str) -> str:
        return self.colors[token]


_LIGHT_COLORS = {
    "window": "#ffffff",
    "base": "#ffffff",
    "surface": "#ffffff",
    "title_surface": "#ffffff",
    "button_surface": "#ffffff",
    "elevated_surface": "#ffffff",
    "sidebar": "#ffffff",
    "deep_surface": "#ffffff",
    "alternate": "#ffffff",
    "text": "#1e1e1e",
    "muted": "#888888",
    "disabled_text": "#aaaaaa",
    "border": "#d0d0d0",
    "soft_border": "#e0e0e0",
    "accent": "#007acc",
    "accent_hover": "#005a9e",
    "accent_pressed": "#004080",
    "native_highlight": "#007acc",
    "selection": "#d0d7dd",
    "selection_text": "#ffffff",
    "selection_soft": "#dceeff",
    "alternate_hover": "#e8edf3",
    "alternate_soft": "#f8f9fa",
    "hover": "#d8d8d8",
    "pressed": "#c8c8c8",
    "disabled_surface": "#f0f0f0",
    "disabled_accent": "#a0c4d8",
    "scrollbar": "#c0c0c0",
    "scrollbar_hover": "#a0a0a0",
    "primary_button": "#007acc",
    "primary_button_hover": "#005a9e",
    "primary_button_pressed": "#004080",
    "primary_button_text": "#ffffff",
    "icon_normal": "#3b3b3b",
    "icon_selected": "#1e1e1e",
    "icon_hover": "#2d2d2d",
    "status_success": "#27ae60",
    "status_warning": "#f39c12",
    "status_error": "#e74c3c",
    "native_disabled_text": "#a0a0a0",
    "palette_alternate": "#f5f5f5",
    "close_text": "#ffffff",
    "status_idle": "#95a5a6",
    "status_countdown": "#3498db",
    "status_queued": "#5eaa83",
    "status_running": "#27ae60",
    "status_pausing": "#f39c12",
    "status_wait_resume": "#f1c40f",
    "status_stopping": "#e67e22",
    "status_completed": "#27ae60",
    "status_failed": "#e74c3c",
    "status_interrupted": "#e74c3c",
    "settings_button": "#007acc",
    "settings_button_hover": "#005a9e",
    "settings_button_pressed": "#004080",
    "settings_button_text": "#ffffff",
    "nested_even": "#ffffff",
    "nested_odd": "#f5f5f5",
    "nested_muted": "#666666",
    # 任务文件列表：只给"模块状态单元格"上色，行本身不染色。
    # 状态色固定，不参与 accent 混合 —— 否则"进行中"会跟着绛红/珊瑚主题
    # 变成粉红，与"中止"的橙黄撞在一起，语义就反了。
    "cell_pass_bg": "#d7f0dc",
    "cell_pass_fg": "#1b6b35",
    "cell_run_bg": "#dce9fa",
    "cell_run_fg": "#12539c",
    "cell_fail_bg": "#fbdbd8",
    "cell_fail_fg": "#a3201a",
    "cell_abort_bg": "#e9e2f7",
    "cell_abort_fg": "#573a9c",
    "cell_warn_bg": "#fdeac4",
    "cell_warn_fg": "#7d5200",
    "cell_skip_fg": "#4f6b78",
    "cell_disabled_fg": "#5f6b76",
}

_DARK_COLORS = {
    "window": "#1e1e1e",
    "base": "#1e1e1e",
    "surface": "#2d2d2d",
    "title_surface": "#2c2c2c",
    "button_surface": "#2d2d2d",
    "elevated_surface": "#2a2a2a",
    "sidebar": "#181818",
    "deep_surface": "#1a1a1a",
    "alternate": "#252526",
    "text": "#cccccc",
    "muted": "#888888",
    "disabled_text": "#666666",
    "border": "#3c3c3c",
    "soft_border": "#3c3c3c",
    "accent": "#007acc",
    "accent_hover": "#0098ff",
    "accent_pressed": "#005a9e",
    "native_highlight": "#007acc",
    "selection": "#094771",
    "selection_text": "#ffffff",
    "selection_soft": "#094771",
    "alternate_hover": "#2d2d2d",
    "alternate_soft": "#252526",
    "hover": "#4c4c4c",
    "pressed": "#5c5c5c",
    "disabled_surface": "#252526",
    "disabled_accent": "#2d5a7a",
    "scrollbar": "#3c3c3c",
    "scrollbar_hover": "#4c4c4c",
    "primary_button": "#0098ff",
    "primary_button_hover": "#007acc",
    "primary_button_pressed": "#005a9e",
    "primary_button_text": "#ffffff",
    "icon_normal": "#cccccc",
    "icon_selected": "#ffffff",
    "icon_hover": "#e0e0e0",
    "status_success": "#27ae60",
    "status_warning": "#f39c12",
    "status_error": "#e74c3c",
    "native_disabled_text": "#505050",
    "palette_alternate": "#282828",
    "close_text": "#ffffff",
    "status_idle": "#95a5a6",
    "status_countdown": "#3498db",
    "status_queued": "#5eaa83",
    "status_running": "#27ae60",
    "status_pausing": "#f39c12",
    "status_wait_resume": "#f1c40f",
    "status_stopping": "#e67e22",
    "status_completed": "#27ae60",
    "status_failed": "#e74c3c",
    "status_interrupted": "#e74c3c",
    "settings_button": "#0098ff",
    "settings_button_hover": "#007acc",
    "settings_button_pressed": "#005a9e",
    "settings_button_text": "#ffffff",
    "nested_even": "#181818",
    "nested_odd": "#1e1e1e",
    "nested_muted": "#888888",
    # 任务文件列表：只给"模块状态单元格"上色，行本身不染色。
    # 深色下五个状态各用不同色相（绿/蓝/红/紫/琥珀），靠亮色文字拉开区分度。
    "cell_pass_bg": "#123a1f",
    "cell_pass_fg": "#58d68d",
    "cell_run_bg": "#0e3357",
    "cell_run_fg": "#64b5f6",
    "cell_fail_bg": "#43191b",
    "cell_fail_fg": "#ff8a80",
    "cell_abort_bg": "#2c2145",
    "cell_abort_fg": "#b39ddb",
    "cell_warn_bg": "#3c2e11",
    "cell_warn_fg": "#ffca7a",
    "cell_skip_fg": "#9fb0bd",
    "cell_disabled_fg": "#8b97a3",
}


def _qss_replacements(colors: Dict[str, str],
                      roles: Dict[str, str]) -> Dict[str, str]:
    return {source: colors[token] for source, token in roles.items()}


def _mix(color: str, target: str, amount: float) -> str:
    source_rgb = tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))
    target_rgb = tuple(int(target[index:index + 2], 16) for index in (1, 3, 5))
    result = tuple(
        round(source + (end - source) * amount)
        for source, end in zip(source_rgb, target_rgb))
    return "#" + "".join(f"{channel:02x}" for channel in result)


def _luminance(color: str) -> float:
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else
        ((channel + 0.055) / 1.055)**2.4 for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(first: str, second: str) -> float:
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _contrast_text(background: str) -> str:
    dark_text = "#1e1e1e"
    return (dark_text if _contrast_ratio(background, dark_text)
            > _contrast_ratio(background, "#ffffff") else "#ffffff")


def _button_text_color(theme_color: ThemeColor) -> str:
    """按钮文字/图标前景色：绛红、珊瑚、青岚为白色，苔青、琥珀为黑色。"""
    return {
        ThemeColor.GARNET: "#ffffff",
        ThemeColor.CORAL: "#ffffff",
        ThemeColor.AMBER: "#1e1e1e",
        ThemeColor.MOSS: "#1e1e1e",
        ThemeColor.YING: "#ffffff",
    }[theme_color]


_THEME_ACCENTS = {
    ThemeColor.GARNET: "#934948",
    ThemeColor.CORAL: "#dc6b5b",
    ThemeColor.AMBER: "#f2b576",
    ThemeColor.MOSS: "#acbd89",
    ThemeColor.YING: "#588c7f",
}


def _accent_palette(theme: ThemeMode, theme_color: ThemeColor,
                    is_dark: bool) -> ThemePalette:
    base = _DARK_COLORS if is_dark else _LIGHT_COLORS
    colors = dict(base)
    accent = _THEME_ACCENTS[theme_color]
    tint_amount = 0.06 if is_dark else 0.045

    background_tints = {
        "window": 0.035,
        "base": 0.025,
        "surface": tint_amount,
        "title_surface": tint_amount + 0.02,
        "button_surface": tint_amount + 0.02,
        "elevated_surface": tint_amount + 0.015,
        "sidebar": tint_amount * 0.8,
        "deep_surface": tint_amount * 0.65,
        "alternate": tint_amount,
        "alternate_hover": tint_amount + 0.035,
        "alternate_soft": tint_amount * 0.8,
        "hover": tint_amount + 0.04,
        "pressed": tint_amount + 0.07,
        "disabled_surface": tint_amount * 0.5,
        "palette_alternate": tint_amount,
        "nested_even": tint_amount * 0.6,
        "nested_odd": tint_amount,
    }
    for token, amount in background_tints.items():
        colors[token] = _mix(colors[token], accent, amount)

    for token, amount in (("border", 0.18), ("soft_border", 0.14),
                          ("scrollbar_hover", 0.16)):
        colors[token] = _mix(colors[token], accent, amount)

    colors["accent"] = accent
    colors["accent_hover"] = (_mix(accent, "#ffffff", 0.1)
                              if is_dark else _mix(accent, "#000000", 0.1))
    colors["accent_pressed"] = (_mix(accent, "#000000", 0.14))
    colors["native_highlight"] = accent
    colors["selection"] = (_mix(colors["surface"], accent, 0.46)
                           if is_dark else _mix("#ffffff", accent, 0.2))
    colors["selection_soft"] = (_mix(colors["surface"], accent, 0.25)
                                if is_dark else _mix("#ffffff", accent, 0.1))
    colors["disabled_accent"] = _mix(accent, colors["surface"], 0.62)
    colors["selection_text"] = _contrast_text(colors["selection"])
    colors["native_selection_text"] = _contrast_text(accent)

    colors["icon_normal"] = _mix(accent, "#ffffff" if is_dark else "#000000",
                                 0.38)
    colors["icon_selected"] = colors["icon_normal"]
    colors["icon_hover"] = colors["icon_normal"]

    colors["primary_button"] = accent
    colors["primary_button_hover"] = colors["accent_hover"]
    colors["primary_button_pressed"] = colors["accent_pressed"]
    colors["settings_button"] = accent
    colors["settings_button_hover"] = colors["accent_hover"]
    colors["settings_button_pressed"] = colors["accent_pressed"]
    button_text = _button_text_color(theme_color)
    colors["primary_button_text"] = button_text
    colors["settings_button_text"] = button_text
    for token in ("status_success", "status_countdown", "status_queued",
                  "status_running", "status_completed"):
        colors[token] = accent

    # 任务文件列表的单元格状态色全部固定在此前的 tokens 里，不参与 accent
    # 派生：状态语义（通过/进行中/失败/中止/警告）必须跨主题一致，否则
    # 红色系主题下"进行中"会变成粉红，和"中止"混淆。

    roles = _DARK_QSS_ROLES if is_dark else _LIGHT_QSS_ROLES
    replacements = _qss_replacements(colors, roles)
    return ThemePalette(theme.value, is_dark, colors, replacements)


_PALETTES = {
    ThemeMode.LIGHT:
    ThemePalette("light", False, _LIGHT_COLORS,
                 _qss_replacements(_LIGHT_COLORS, _LIGHT_QSS_ROLES)),
    ThemeMode.DARK:
    ThemePalette("dark", True, _DARK_COLORS,
                 _qss_replacements(_DARK_COLORS, _DARK_QSS_ROLES)),
}


def palette_for(theme,
                theme_color: ThemeColor = ThemeColor.NONE) -> ThemePalette:
    if isinstance(theme, str):
        theme = ThemeMode(theme)
    if isinstance(theme_color, str):
        theme_color = ThemeColor(theme_color)
    if theme == ThemeMode.SYSTEM:
        theme = ThemeMode.LIGHT
    if theme_color == ThemeColor.NONE:
        return _PALETTES[theme]
    return _accent_palette(theme, theme_color, theme.is_dark)


def set_runtime_accent(color: Optional[str]) -> None:
    """记录当前主题的强调色, 供命令行/GUI 通用的 HTML 片段取色。"""
    global _runtime_accent
    value = (color or "").strip()
    _runtime_accent = value or DEFAULT_ACCENT


def runtime_accent() -> str:
    """当前主题强调色; 尚未应用主题时回退到默认 #007acc。"""
    return _runtime_accent


def accent_rgba(alpha: float, color: Optional[str] = None) -> str:
    """强调色的半透明形式, 例如 accent_rgba(0.25) -> 'rgba(0, 122, 204, 0.25)'。"""
    value = (color or _runtime_accent).strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) == 6:
        try:
            red, green, blue = (int(value[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            red, green, blue = _DEFAULT_ACCENT_RGB
    else:
        red, green, blue = _DEFAULT_ACCENT_RGB
    return f"rgba({red}, {green}, {blue}, {alpha:g})"


def status_color(theme,
                 status: str,
                 theme_color: ThemeColor = ThemeColor.NONE) -> str:
    token = {
        "idle": "status_idle",
        "countdown": "status_countdown",
        "queued": "status_queued",
        "pending": "status_queued",
        "running": "status_running",
        "pausing": "status_pausing",
        "wait_resume": "status_wait_resume",
        "stopping": "status_stopping",
        "completed": "status_completed",
        "failed": "status_failed",
        "interrupted": "status_interrupted",
    }.get(status)
    if token is None:
        return "#7f8c8d"
    return palette_for(theme, theme_color).colors[token]


def resolve_stylesheet(qss: str, palette: ThemePalette) -> str:
    for source, replacement in palette.qss_replacements.items():
        qss = qss.replace(source, replacement)
    for token, color in palette.colors.items():
        qss = qss.replace(f"@{token}@", color)
    qss = qss.replace("@font_family@", FONT_FAMILY)
    qss = qss.replace("@font_size@", FONT_SIZE)
    qss = qss.replace("@control_radius@", METRICS["control_radius"])
    qss = qss.replace("@control_padding@", METRICS["control_padding"])
    qss = qss.replace("@spacing_sm@", METRICS["spacing_sm"])
    return qss
