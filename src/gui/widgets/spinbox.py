from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QPalette, QWheelEvent
from PySide6.QtWidgets import (QSpinBox, QDoubleSpinBox, QComboBox,
                               QAbstractScrollArea, QStyle,
                               QStyleOptionViewItem, QStyledItemDelegate)
from .rounded_menu import apply_rounded_mask
from ...utils.theme_palette import current_colors


class _ComboBoxHoverDelegate(QStyledItemDelegate):

    def paint(self, painter, option, index):
        if option.state & QStyle.State_MouseOver:
            option = QStyleOptionViewItem(option)
            option.state |= QStyle.State_Selected
            option.palette.setColor(
                QPalette.Text, option.palette.color(QPalette.HighlightedText))
        super().paint(painter, option, index)


def _find_scroll_area(widget):
    w = widget.parentWidget()
    while w:
        if isinstance(w, QAbstractScrollArea):
            return w
        w = w.parentWidget()
    return None


class NoWheelSpinBox(QSpinBox):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.ClickFocus)

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()
        scroll = _find_scroll_area(self)
        if scroll:
            scroll.wheelEvent(event)


class NoWheelDoubleSpinBox(QDoubleSpinBox):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.ClickFocus)

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()
        scroll = _find_scroll_area(self)
        if scroll:
            scroll.wheelEvent(event)


class NoWheelComboBox(QComboBox):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setItemDelegate(_ComboBoxHoverDelegate(self))

    def showPopup(self):
        view = self.view()
        if view is not None:
            popup = view.window()
            if popup is not self:
                popup.setObjectName("combo_popup")
                popup.setWindowFlag(Qt.FramelessWindowHint, True)
                popup.setAttribute(Qt.WA_TranslucentBackground, True)
                colors = current_colors()
                popup.setStyleSheet(
                    "background-color: {base}; border: 1px solid {accent}; "
                    "border-radius: 8px; padding: 4px;".format(**colors))
        super().showPopup()
        if view is not None:
            view.setMouseTracking(True)
            apply_rounded_mask(view.window())

    def wheelEvent(self, event: QWheelEvent):
        event.ignore()
        scroll = _find_scroll_area(self)
        if scroll:
            scroll.wheelEvent(event)
