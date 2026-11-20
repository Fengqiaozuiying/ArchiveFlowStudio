# src/gui/sticky/drives_view.py
"""
硬盘容量监控面板
横向柱状图: 左侧盘符, 右侧容量(GB)
底层灰色=总容量, 顶层彩色=已用容量
颜色规则: 0-50%绿, 50-80%黄, 80-100%红
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QScrollArea, QFrame
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import (QPainter, QPen, QColor, QFontMetrics, QPainterPath)

import psutil

BAR_H_MAX = 30
BAR_H_MIN = 18
ROW_GAP = 10
LABEL_COL_W = 54
FREE_START_X = 26
TOP_AXIS_H = 18


def _status_colors(is_dark: bool):
    if is_dark:
        return {
            'ok': QColor("#1e8449"),
            'warn': QColor("#b7950b"),
            'crit': QColor("#c0392b"),
            'bar_bg': QColor(136, 136, 136, 153),
        }
    else:
        return {
            'ok': QColor("#2ecc71"),
            'warn': QColor("#f39c12"),
            'crit': QColor("#e74c3c"),
            'bar_bg': QColor(136, 136, 136, 153),
        }


class DrivesView(QWidget):
    """硬盘容量监控主视图"""

    def __init__(self, global_settings=None, parent=None):
        super().__init__(parent)
        self._gs = global_settings
        self._is_dark = True
        self._drives = []

        self._setup_ui()

        self._timer = QTimer(self)
        self._timer.setInterval(3000)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()

        self._refresh()

        from ..theme import get_theme_manager
        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        self.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self._title = QLabel(self.tr("硬盘容量监测"))
        self._title.setObjectName("drives_title")
        self._title.setStyleSheet(
            "font-size: 12px; font-weight: bold; padding-left: 2px;")
        layout.addWidget(self._title)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("sticky_scroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self._chart = DrivesChart()
        self._scroll.setWidget(self._chart)
        layout.addWidget(self._scroll, 1)

    def _get_enabled_mounts(self):
        if self._gs is None:
            return None
        enabled = self._gs.sticky_drives_enabled
        if not enabled:
            return None
        return set(enabled)

    def _refresh(self):
        drives = []
        try:
            enabled_set = self._get_enabled_mounts()
            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    mount = part.mountpoint.rstrip('\\/')
                    if enabled_set is not None and mount not in enabled_set:
                        continue
                    label = part.device
                    if len(label) > 3:
                        label = label.rstrip('\\/')
                        if len(label) > 3:
                            label = mount if mount else part.mountpoint
                    drives.append({
                        'label': label,
                        'mountpoint': mount,
                        'total': usage.total,
                        'used': usage.used,
                        'free': usage.total - usage.used,
                        'percent': usage.percent,
                    })
                except (PermissionError, OSError):
                    continue
        except Exception:
            pass

        self._drives = drives
        self._chart.set_drives(drives)

    def apply_settings(self):
        self._refresh()

    def _on_theme_changed(self, theme):
        from ..theme import ThemeMode
        self._is_dark = (theme == ThemeMode.DARK)
        text_color = "#ffffff" if self._is_dark else "#1e1e1e"
        self._title.setStyleSheet(
            f"font-size: 12px; font-weight: bold; padding-left: 2px;"
            f" color: {text_color};")
        self._chart.set_theme(self._is_dark)


class DrivesChart(QWidget):
    """横向硬盘容量柱状图 (被 QScrollArea 包裹)"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_dark = True
        self._drives = []
        self.setMinimumWidth(120)

    def set_drives(self, drives: list):
        self._drives = drives or []
        self.updateGeometry()
        self.update()

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.update()

    def _row_height(self):
        n = len(self._drives)
        if n <= 1:
            return BAR_H_MAX
        h = max(BAR_H_MIN, min(BAR_H_MAX, BAR_H_MAX - (n - 1) * 2))
        return h

    def sizeHint(self):
        n = len(self._drives)
        if n == 0:
            return QSize(120, 60)
        rh = self._row_height()
        total_h = n * rh + (n - 1) * ROW_GAP + TOP_AXIS_H + 8
        return QSize(120, total_h)

    def _resolve_x_max_gb(self):
        if not self._drives:
            return 10.0
        max_total_gb = max(d['total'] for d in self._drives) / (1024**3)
        if max_total_gb <= 0:
            return 10.0
        import math
        pow10 = 10**math.floor(math.log10(max_total_gb))
        nice = math.ceil(max_total_gb / pow10) * pow10
        return max(nice, 1.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        h = self.height()

        if self._is_dark:
            text_color = QColor("#cccccc")
            dim_color = QColor("#666666")
        else:
            text_color = QColor("#1e1e1e")
            dim_color = QColor("#888888")

        if not self._drives:
            painter.setPen(dim_color)
            font = painter.font()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(0, 0, w, h, Qt.AlignCenter, self.tr("未检测到硬盘"))
            return

        margin_top = 6
        margin_bottom = 4
        margin_right = 10
        label_col = LABEL_COL_W
        bar_left = label_col + 2
        bar_right = w - margin_right
        bar_area_w = bar_right - bar_left

        if bar_area_w <= 20:
            return

        x_max_gb = self._resolve_x_max_gb()
        colors = _status_colors(self._is_dark)
        rh = self._row_height()

        font = painter.font()
        font.setPointSize(8)
        fm_small = QFontMetrics(font)
        font9 = painter.font()
        font9.setPointSize(9)
        painter.setFont(font9)
        fm = QFontMetrics(font9)

        self._draw_top_axis(painter, bar_left, bar_right, margin_top, x_max_gb,
                            dim_color, font, fm_small)

        rows_top = margin_top + TOP_AXIS_H
        for i, d in enumerate(self._drives):
            y = rows_top + i * (rh + ROW_GAP)
            self._draw_row(painter, d, y, rh, bar_left, bar_right, bar_area_w,
                           x_max_gb, text_color, dim_color, colors, fm)

    def _draw_row(self, painter, drive, y, rh, bar_left, bar_right, bar_area_w,
                  x_max_gb, text_color, dim_color, colors, fm):
        total_gb = drive['total'] / (1024**3)
        used_gb = drive['used'] / (1024**3)
        free_gb = drive['free'] / (1024**3)
        percent = drive['percent']

        if percent < 50:
            used_color = colors['ok']
        elif percent < 80:
            used_color = colors['warn']
        else:
            used_color = colors['crit']

        total_w = int(bar_area_w * min(total_gb / x_max_gb, 1.0))
        used_w = int(bar_area_w * min(used_gb / x_max_gb, 1.0))

        bar_y = y
        bar_h = rh
        bar_r = min(4, rh // 2)

        painter.setPen(Qt.NoPen)
        painter.setBrush(colors['bar_bg'])
        self._rounded_rect(painter, bar_left, bar_y, total_w, bar_h, bar_r)

        painter.setBrush(used_color)
        if used_w > 0:
            self._rounded_rect(painter, bar_left, bar_y, used_w, bar_h, bar_r)

        label = drive['label']
        free_str = self._format_gb_short(free_gb)
        lbl_y = bar_y + (bar_h + fm.ascent() - fm.descent()) // 2
        painter.setPen(text_color)
        painter.drawText(2, lbl_y, label)
        painter.drawText(FREE_START_X, lbl_y, free_str)

        pct_text = f"{percent:.0f}%"
        pct_x = bar_left + used_w + 4
        pct_y = bar_y + (bar_h + fm.ascent() - fm.descent()) // 2
        painter.setPen(used_color)
        painter.drawText(pct_x, pct_y, pct_text)

    def _draw_top_axis(self, painter, bar_left, bar_right, top, x_max_gb,
                       dim_color, font, fm):
        painter.save()
        axis_y = top + TOP_AXIS_H - 4
        pen = QPen(dim_color, 1)
        painter.setPen(pen)
        painter.drawLine(bar_left, axis_y, bar_right, axis_y)

        ticks = 5
        painter.setFont(font)
        painter.setPen(dim_color)

        painter.drawText(2, axis_y - 6, self.tr("剩余"))

        for i in range(ticks):
            x = bar_left + (bar_right - bar_left) * i / (ticks - 1)
            gb = x_max_gb * i / (ticks - 1)
            tick_y1 = axis_y - 3
            tick_y2 = axis_y + 3
            painter.drawLine(int(x), tick_y1, int(x), tick_y2)
            label = self._format_gb_short(gb)
            lbl_w = fm.horizontalAdvance(label)
            painter.drawText(int(x - lbl_w / 2), axis_y - 6, label)
        painter.restore()

    @staticmethod
    def _format_gb_short(gb: float) -> str:
        if gb >= 1000:
            return f"{gb / 1024:.1f}T"
        if gb >= 100:
            return f"{gb:.0f}G"
        if gb >= 10:
            return f"{gb:.1f}G"
        if gb >= 1:
            return f"{gb:.1f}G"
        return f"{gb * 1024:.0f}M"

    @staticmethod
    def _rounded_rect(painter, x, y, w, h, r):
        if w <= 0 or h <= 0:
            return
        path = QPainterPath()
        path.addRoundedRect(x, y, w, h, r, r)
        painter.drawPath(path)
