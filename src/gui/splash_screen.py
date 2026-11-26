# src/gui/splash_screen.py
"""
Adobe 风格启动画面 (Splash Screen)

特点:
- 深色渐变背景 + 柔和光晕, 复刻 Adobe 系列启动画面气质
- 中央大字 Logo (SVG矢量) + 产品名
- 底部进度条 + 实时加载文字
- 右下角版本 / 版权信息
- 无边框、置顶、屏幕居中
"""

from PySide6.QtCore import Qt, QTimer, Signal, QPointF, QRectF
from PySide6.QtGui import (
    QPainter,
    QColor,
    QLinearGradient,
    QRadialGradient,
    QFont,
    QFontDatabase,
    QPainterPath,
    QPen,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

from ..utils.constants import APP_NAME, VERSION

# ---------- 主题色 ----------
BG_DARK_TOP = QColor(0x1C, 0x1C, 0x1E)
BG_DARK_BOTTOM = QColor(0x0E, 0x0E, 0x10)
ACCENT_START = QColor(0x00, 0xBC, 0xD4, 90)
ACCENT_END = QColor(0x00, 0x8C, 0xA0, 0)
TEXT_PRIMARY = QColor(0xF2, 0xF2, 0xF4)
TEXT_SECONDARY = QColor(0x8E, 0x8E, 0x93)
ACCENT_BAR = QColor(0x00, 0xD4, 0xAA)
PROGRESS_BG = QColor(0x38, 0x38, 0x3D, 180)

_LOGO_TARGET_SIZE = 160
_CORNER_RADIUS = 18


class SplashScreen(QWidget):
    """
    Adobe 风格启动画面 (SVG矢量Logo, 永不模糊)

    使用:
        splash = SplashScreen(svg_path="/path/to/logo.svg")
        splash.show()
        splash.show_message("正在加载配置...", 10)
        splash.close()
    """

    def __init__(self, svg_path=None, parent=None):
        super().__init__(parent)

        self.setWindowFlags(Qt.FramelessWindowHint
                            | Qt.WindowStaysOnTopHint
                            | Qt.Tool)
        # 透明背景：圆角之外的区域透出桌面，不留直角方块
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, False)

        self.setFixedSize(640, 400)

        self._current_message = "Initializing..."
        self._progress = 0
        self._logo_renderer = None

        if svg_path:
            r = QSvgRenderer(str(svg_path))
            if r.isValid():
                self._logo_renderer = r

        self._center_on_screen()

    # ---------- 公共接口 ----------
    def show_message(self, message: str, progress: int = None):
        self._current_message = message
        if progress is not None:
            self._progress = max(0, min(100, progress))
        self.repaint()

    def set_progress(self, progress: int):
        self._progress = max(0, min(100, progress))
        self.repaint()

    # ---------- 绘制 ----------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()

        self._draw_background(painter, w, h)
        self._draw_accent_glow(painter, w, h)
        self._draw_border(painter, w, h)
        self._draw_logo_and_title(painter, w, h)
        self._draw_progress_area(painter, w, h)
        self._draw_footer(painter, w, h)

    def _rounded_path(self, w: int, h: int) -> QPainterPath:
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), _CORNER_RADIUS,
                             _CORNER_RADIUS)
        return path

    def _draw_background(self, p: QPainter, w: int, h: int):
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, BG_DARK_TOP)
        grad.setColorAt(1, BG_DARK_BOTTOM)
        p.setPen(Qt.NoPen)
        p.fillPath(self._rounded_path(w, h), grad)

    def _draw_border(self, p: QPainter, w: int, h: int):
        pen = QPen(QColor(0xFF, 0xFF, 0xFF, 28))
        pen.setWidth(1)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(self._rounded_path(w, h))

    def _draw_accent_glow(self, p: QPainter, w: int, h: int):
        cx, cy = int(w * 0.15), int(h * 0.45)
        radius = int(max(w, h) * 0.7)

        grad = QRadialGradient(QPointF(cx, cy), radius)
        grad.setColorAt(0, ACCENT_START)
        grad.setColorAt(0.5, QColor(0x00, 0x80, 0x90, 40))
        grad.setColorAt(1, ACCENT_END)

        p.save()
        p.setClipPath(self._rounded_path(w, h))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawRect(self.rect())
        p.restore()

    def _draw_logo_and_title(self, p: QPainter, w: int, h: int):
        logo_size = _LOGO_TARGET_SIZE
        logo_y = 58

        if self._logo_renderer:
            target = QRectF(
                (w - logo_size) / 2,
                logo_y,
                logo_size,
                logo_size,
            )
            self._logo_renderer.render(p, target)
            title_y = logo_y + logo_size + 20
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(ACCENT_BAR)
            path = QPainterPath()
            path.addRoundedRect(w // 2 - 24, logo_y, 48, 48, 10, 10)
            p.drawPath(path)
            p.setPen(TEXT_PRIMARY)
            p.setFont(QFont("Segoe UI", 22, QFont.Bold))
            p.drawText(path.boundingRect(), Qt.AlignCenter, "A")
            title_y = logo_y + 70

        p.setPen(TEXT_PRIMARY)
        title_font = QFont("Segoe UI", 22, QFont.Bold)
        p.setFont(title_font)
        p.drawText(0, title_y, w, 40, Qt.AlignCenter | Qt.AlignVCenter,
                   APP_NAME)

        p.setPen(TEXT_SECONDARY)
        sub_font = QFont("Segoe UI", 10)
        p.setFont(sub_font)
        p.drawText(0, title_y + 40, w, 24, Qt.AlignCenter | Qt.AlignVCenter,
                   self.tr("Log Compression & Cleanup Utility"))

    def _draw_progress_area(self, p: QPainter, w: int, h: int):
        bar_width = int(w * 0.55)
        bar_height = 4
        bar_x = (w - bar_width) // 2
        bar_y = h - 70

        p.setPen(Qt.NoPen)
        p.setBrush(PROGRESS_BG)
        path_bg = QPainterPath()
        path_bg.addRoundedRect(bar_x, bar_y, bar_width, bar_height, 2, 2)
        p.drawPath(path_bg)

        fill_w = int(bar_width * self._progress / 100)
        if fill_w > 0:
            fill_grad = QLinearGradient(bar_x, bar_y, bar_x + fill_w, bar_y)
            fill_grad.setColorAt(0, ACCENT_BAR)
            fill_grad.setColorAt(1, QColor(0x00, 0xE5, 0xC4))
            p.setBrush(fill_grad)
            path_fg = QPainterPath()
            path_fg.addRoundedRect(bar_x, bar_y, fill_w, bar_height, 2, 2)
            p.drawPath(path_fg)

        p.setPen(TEXT_SECONDARY)
        msg_font = QFont("Segoe UI", 9)
        p.setFont(msg_font)
        text_rect = p.fontMetrics().boundingRect(self._current_message)
        text_w = text_rect.width() + 20
        p.drawText((w - text_w) // 2, bar_y + 18, text_w, 20, Qt.AlignCenter,
                   self._current_message)

    def _draw_footer(self, p: QPainter, w: int, h: int):
        p.setPen(TEXT_SECONDARY)
        font = QFont("Segoe UI", 8)
        p.setFont(font)
        text = f"v{VERSION}  ·  Yingest"
        p.drawText(w - p.fontMetrics().horizontalAdvance(text) - 16, h - 12,
                   text)

    # ---------- 工具 ----------
    def _center_on_screen(self):
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        self.move((geo.width() - self.width()) // 2,
                  (geo.height() - self.height()) // 2)

    # ---------- 多语言 ----------
    def _retranslate(self):
        self.repaint()
