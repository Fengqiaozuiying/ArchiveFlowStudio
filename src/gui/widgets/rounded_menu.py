from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainterPath, QRegion
from PySide6.QtWidgets import QMenu


def apply_rounded_mask(widget, radius: int = 8):
    path = QPainterPath()
    path.addRoundedRect(QRectF(widget.rect()), radius, radius)
    widget.setMask(QRegion(path.toFillPolygon().toPolygon()))


class RoundedMenu(QMenu):

    def __init__(self, title: str = "", parent=None):
        super().__init__(title, parent)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.testAttribute(Qt.WA_TranslucentBackground):
            apply_rounded_mask(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.testAttribute(Qt.WA_TranslucentBackground):
            apply_rounded_mask(self)
