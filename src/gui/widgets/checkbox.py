import re
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QCheckBox

from src.utils.path_utils import get_resources_dir


def _icon_path(name: str) -> Path:
    return get_resources_dir() / "icons" / "spinbox" / name


_SVG_SRC_CACHE: dict[str, str] = {}


def _svg_source(name: str) -> str:
    key = str(_icon_path(name))
    if key not in _SVG_SRC_CACHE:
        _SVG_SRC_CACHE[key] = _icon_path(name).read_text(encoding="utf-8")
    return _SVG_SRC_CACHE[key]


_COLORED_ICON_CACHE: dict[tuple[str, str], QIcon] = {}


def _load_colored_icon(name: str, color: QColor) -> QIcon:
    hex_color = color.name()
    cache_key = (name, hex_color)
    if cache_key in _COLORED_ICON_CACHE:
        return _COLORED_ICON_CACHE[cache_key]

    svg_text = _svg_source(name).replace("currentColor", hex_color)
    ba = QByteArray(svg_text.encode("utf-8"))

    renderer = QSvgRenderer(ba)
    size = renderer.defaultSize()
    if size.isNull():
        size = QSize(24, 24)

    pixmap = QPixmap(size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()

    icon = QIcon(pixmap)
    _COLORED_ICON_CACHE[cache_key] = icon
    return icon


_DISABLED_ICON_CACHE: dict[str, QIcon] = {}


def _load_disabled_icon() -> QIcon:
    name = "unchecked_disable.svg"
    if name in _DISABLED_ICON_CACHE:
        return _DISABLED_ICON_CACHE[name]
    icon = QIcon(str(_icon_path(name)))
    _DISABLED_ICON_CACHE[name] = icon
    return icon


_QSS_COLOR_CACHE: dict[str, QColor] = {}


def _parse_qcheckbox_color(qss_text: str) -> QColor | None:
    """从全局 QSS 中解析 SVGCheckBox / QCheckBox 的 color 值。

    只匹配最顶层的、不带限定符的选择器：
      QCheckBox { color: #cccccc; }          ✓
      SVGCheckBox { color: #cccccc; }        ✓
      QGroupBox QCheckBox { color: red }     ✗ 带父级限定，不匹配
    """
    if not qss_text:
        return None

    for selector in ("SVGCheckBox", "QCheckBox"):
        pattern = rf'(?<![.\w\-]){selector}\s*\{{'
        for m in re.finditer(pattern, qss_text):
            block_start = m.end()
            brace_depth = 1
            pos = block_start
            while pos < len(qss_text) and brace_depth > 0:
                if qss_text[pos] == '{':
                    brace_depth += 1
                elif qss_text[pos] == '}':
                    brace_depth -= 1
                pos += 1
            block_content = qss_text[block_start:pos - 1]

            color_match = re.search(r'color\s*:\s*([^;]+)', block_content,
                                    re.IGNORECASE)
            if color_match:
                color_str = color_match.group(1).strip()
                qcolor = QColor(color_str)
                if qcolor.isValid():
                    return qcolor

    return None


class SVGCheckBox(QCheckBox):
    """用 SVG 图标替换系统原生复选框，避免部分电脑上 QCheckBox indicator 不显示的问题。

    原理：通过 QSS 把原生 indicator 设为透明无边框，再用 setIcon() 在文字左侧渲染
    checked.svg / unchecked.svg。SVG 中的 currentColor 会在加载时被替换为当前
    应用主题颜色：未选中态使用 QCheckBox 文本色，选中态使用主题强调色（accent），
    从而跟随主题深浅与主题颜色切换自动变化。
    """

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._size = 20
        self._apply_qss()
        self._apply_icon()
        self.toggled.connect(self._on_toggle)

    def changeEvent(self, event):
        if event.type() in (event.Type.PaletteChange, event.Type.StyleChange,
                            event.Type.EnabledChange):
            self._apply_icon()
        super().changeEvent(event)

    def set_icon_size(self, px: int):
        self._size = px
        self._apply_qss()
        self._apply_icon()

    def _text_color(self) -> QColor:
        from PySide6.QtWidgets import QApplication
        qss_text = QApplication.instance().styleSheet(
        ) if QApplication.instance() else ""
        cache_key = qss_text[:200] + str(len(qss_text))

        if cache_key in _QSS_COLOR_CACHE:
            qss_color = _QSS_COLOR_CACHE[cache_key]
        else:
            qss_color = _parse_qcheckbox_color(qss_text)
            if qss_color is not None:
                _QSS_COLOR_CACHE[cache_key] = qss_color

        if qss_color is not None:
            return qss_color

        return self.palette().color(self.palette().ColorRole.WindowText)

    def _accent_color(self) -> QColor:
        """获取当前主题强调色（主题颜色），用于勾选状态的填充色。"""
        try:
            from ..theme import get_theme_manager
            from ...utils.theme_palette import palette_for
            theme_manager = get_theme_manager()
            accent = palette_for(
                theme_manager.current_theme,
                theme_manager.current_theme_color).colors["accent"]
            return QColor(accent)
        except Exception:
            return self._text_color()

    def _apply_icon(self):
        self.setIconSize(QSize(self._size, self._size))
        if not self.isEnabled():
            self.setIcon(_load_disabled_icon())
            return
        if self.isChecked():
            color = self._accent_color()
        else:
            color = self._text_color()
        icon_name = "checked.svg" if self.isChecked() else "unchecked.svg"
        self.setIcon(_load_colored_icon(icon_name, color))

    def _apply_qss(self):
        self.setStyleSheet(f"""
            SVGCheckBox {{
                spacing: 6px;
                background: transparent;
                padding: 0px;
                margin: 0px;
            }}
            SVGCheckBox::indicator {{
                width: {self._size}px;
                height: {self._size}px;
                border: none;
                background: transparent;
                image: none;
            }}
            SVGCheckBox::indicator:checked {{
                border: none;
                background: transparent;
                image: none;
            }}
            SVGCheckBox::indicator:unchecked {{
                border: none;
                background: transparent;
                image: none;
            }}
            SVGCheckBox::indicator:checked:disabled {{
                border: none;
                background: transparent;
                image: none;
            }}
            SVGCheckBox::indicator:unchecked:disabled {{
                border: none;
                background: transparent;
                image: none;
            }}
            """)

    def _on_toggle(self, checked: bool):
        if not self.isEnabled():
            return
        if checked:
            color = self._accent_color()
        else:
            color = self._text_color()
        icon_name = "checked.svg" if checked else "unchecked.svg"
        self.setIcon(_load_colored_icon(icon_name, color))

    def setChecked(self, checked: bool):
        if self.isChecked() == checked:
            return
        super().setChecked(checked)
