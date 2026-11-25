"""用 SVG 图标替换系统原生复选框指示器。

原生 QCheckBox indicator 在部分机器上不显示，这里把 indicator 设为透明，
再用 setIcon() 在文字左侧渲染 checked.svg / unchecked.svg。图标着色复用
``IconLoader``（同一套 SVG→QPixmap 渲染与缓存），不再自己维护渲染缓存。
"""

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox

from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_colors
from ..styles import apply_style


class SVGCheckBox(QCheckBox):
    """跟随主题令牌着色的复选框。

    未选中：文字色；选中：强调色；禁用：禁用文字色。
    """

    _STYLE = """
        SVGCheckBox {
            spacing: @spacing_sm@;
            background: transparent;
            padding: 0px;
            margin: 0px;
        }
        SVGCheckBox::indicator {
            width: %(size)dpx;
            height: %(size)dpx;
            border: none;
            background: transparent;
            image: none;
        }
        SVGCheckBox::indicator:checked,
        SVGCheckBox::indicator:unchecked,
        SVGCheckBox::indicator:checked:disabled,
        SVGCheckBox::indicator:unchecked:disabled {
            border: none;
            background: transparent;
            image: none;
        }
    """

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._size = 20
        self._apply_qss()
        self._apply_icon()
        self.toggled.connect(self._apply_icon)

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------

    def set_icon_size(self, px: int):
        self._size = px
        self._apply_qss()
        self._apply_icon()

    def setChecked(self, checked: bool):
        if self.isChecked() == checked:
            return
        super().setChecked(checked)

    def refresh_icon(self):
        """主题切换后重新着色（主题管理器递归调用）。"""
        self._apply_icon()

    def changeEvent(self, event):
        if event.type() in (event.Type.PaletteChange, event.Type.StyleChange,
                            event.Type.EnabledChange):
            self._apply_icon()
        super().changeEvent(event)

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------

    def _color(self) -> QColor:
        if not self.isEnabled():
            return QColor(current_colors()["disabled_text"])
        token = "accent" if self.isChecked() else "text"
        return QColor(current_colors()[token])

    def _apply_icon(self, *_args):
        self.setIconSize(QSize(self._size, self._size))
        icon_name = "checked.svg" if self.isChecked() else "unchecked.svg"
        self.setIcon(
            get_icon_loader().get_colored_icon(f"spinbox/{icon_name}",
                                               self._color().name(),
                                               self._size))

    def _apply_qss(self):
        # 模板里的 %(size)d 需要先补尺寸，再交给 apply_style 解析颜色令牌
        apply_style(self, self._STYLE % {"size": self._size})
