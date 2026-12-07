"""LAN sharing peer telemetry view."""

import html
import math
import time

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from ...models.enums import TaskStatus
from ...network.lan_sharing import LanSharingService
from ...utils.constants import (STATUS_BLINK_DIM_OPACITY,
                                STATUS_BLINK_INTERVAL_MS)
from ...utils.theme_palette import (DISK_CAPACITY_COLORS,
                                    current_status_color)

PEER_NAME_WIDTH = 65
CHART_PREFIX_WIDTH = 15
CAPACITY_AXIS_LEFT = 8
CAPACITY_AXIS_RIGHT = 10


class SharingView(QWidget):
    """Displays recently received LAN telemetry."""

    def __init__(self, sharing_service: LanSharingService, parent=None):
        super().__init__(parent)
        self._service = sharing_service
        self._peers = {}
        self._rows = {}
        self._is_dark = True
        self._setup_ui()
        self._service.peers_changed.connect(self._set_peers)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh_rows)
        self._timer.start()

        from ..theme import get_theme_manager
        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setContentsMargins(3, 0, 3, 0)
        header.setSpacing(5)
        self._usage_legend = self._build_usage_legend()
        self._usage_legend.setFixedWidth(PEER_NAME_WIDTH)
        header.addWidget(self._usage_legend)
        self._disk_axis = DiskCapacityAxis()
        header_chart = QWidget()
        header_chart_layout = QHBoxLayout(header_chart)
        header_chart_layout.setContentsMargins(0, 0, 0, 0)
        header_chart_layout.setSpacing(0)
        axis_prefix = QWidget()
        axis_prefix.setFixedWidth(CHART_PREFIX_WIDTH)
        header_chart_layout.addWidget(axis_prefix)
        header_chart_layout.addWidget(self._disk_axis, 1)
        header.addWidget(header_chart, 1)
        layout.addLayout(header)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("sticky_scroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("background: transparent;")
        self._rows_container = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_container)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(5)
        self._empty_label = QLabel(self.tr("无共享数据"))
        self._empty_label.setAlignment(Qt.AlignCenter)
        self._empty_label.setStyleSheet("color: #888; padding: 18px;")
        self._rows_layout.addWidget(self._empty_label)
        self._rows_layout.addStretch()
        self._scroll.setWidget(self._rows_container)
        layout.addWidget(self._scroll, 1)
        self._apply_theme()

    def _build_usage_legend(self):
        legend = QWidget()
        row = QHBoxLayout(legend)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        for color, text in (("#ff922b", self.tr("CPU")), ("#9b5cfa",
                                                          self.tr("内存"))):
            dot = QLabel("●")
            dot.setStyleSheet(f"font-size: 9px; color: {color};")
            row.addWidget(dot)
            label = QLabel(text)
            label.setStyleSheet("font-size: 9px; color: #888;")
            if text == self.tr("CPU"):
                self._cpu_legend_label = label
            else:
                self._memory_legend_label = label
            row.addWidget(label)
            row.addSpacing(4)
        row.addStretch(1)
        return legend

    def _retranslate(self):
        self._empty_label.setText(self.tr("无共享数据"))
        self._cpu_legend_label.setText(self.tr("CPU"))
        self._memory_legend_label.setText(self.tr("内存"))
        self._refresh_rows()

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _set_peers(self, peers):
        self._peers = peers if isinstance(peers, dict) else {}
        self._refresh_rows()

    def _refresh_rows(self):
        now = time.time()
        self._peers = {
            node_id: peer
            for node_id, peer in self._peers.items()
            if now - peer.get("received_at", now) <= 300
        }
        node_ids = sorted(
            self._peers,
            key=lambda node_id: str(self._peers[node_id].get("name", "")).
            casefold(),
        )
        largest_disk_capacity = max(
            (drive.get("total", 0) for peer in self._peers.values()
             for drive in peer.get("drives", [])),
            default=0,
        )
        max_disk_capacity = self._disk_axis.set_max_capacity(
            largest_disk_capacity)
        self._empty_label.setVisible(not node_ids)

        for node_id in tuple(self._rows):
            if node_id not in self._peers:
                row = self._rows.pop(node_id)
                self._rows_layout.removeWidget(row)
                row.deleteLater()

        for index, node_id in enumerate(node_ids):
            peer = self._peers[node_id]
            row = self._rows.get(node_id)
            if row is None:
                row = PeerRow(self._rows_container)
                self._rows[node_id] = row
            row.update_peer(peer, self._is_dark, max_disk_capacity)
            self._rows_layout.removeWidget(row)
            self._rows_layout.insertWidget(index, row)

    def _on_theme_changed(self, theme):
        from ..theme import ThemeMode
        self._is_dark = theme.is_dark
        self._apply_theme()
        self._refresh_rows()

    def _apply_theme(self):
        self._rows_container.setStyleSheet("background: transparent;")
        self._disk_axis.set_dark(self._is_dark)

    def refresh_data(self):
        self._peers = self._service.snapshot()
        self._refresh_rows()


class PeerRow(QFrame):
    """Telemetry chart for one peer."""

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 2, 3, 2)
        layout.setSpacing(5)

        self._name = QLabel()
        self._name.setTextFormat(Qt.PlainText)
        self._name.setFixedWidth(PEER_NAME_WIDTH)
        self._name.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._name.setStyleSheet("font-size: 10px;")
        layout.addWidget(self._name)

        self._metrics_layout = QVBoxLayout()
        self._metrics_layout.setContentsMargins(0, 0, 0, 0)
        self._metrics_layout.setSpacing(3)
        self._usage_row = UsageMetricRow()
        self._metrics_layout.addWidget(self._usage_row)
        self._disk_rows = []
        layout.addLayout(self._metrics_layout, 1)

    def update_peer(self, peer, is_dark, max_disk_capacity):
        self._usage_row.set_values(peer.get("cpu_percent", 0),
                                   peer.get("memory_percent", 0))
        self._usage_row.set_task_status(peer.get("task_status"))
        drives = peer.get("drives", [])
        while len(self._disk_rows) < len(drives):
            disk_row = DiskMetricRow(self)
            self._disk_rows.append(disk_row)
            self._metrics_layout.addWidget(disk_row)
        while len(self._disk_rows) > len(drives):
            disk_row = self._disk_rows.pop()
            self._metrics_layout.removeWidget(disk_row)
            disk_row.deleteLater()
        for disk_row, drive in zip(self._disk_rows, drives):
            disk_row.update_drive(drive, max_disk_capacity, is_dark)

        name = str(peer.get("name", ""))
        metrics = QFontMetrics(self._name.font())
        self._name.setText(
            metrics.elidedText(name, Qt.ElideRight, self._name.width()))
        self._name.setToolTip(html.escape(name))
        age = max(0.0, time.time() - peer.get("received_at", time.time()))
        self._name.setStyleSheet(
            f"font-size: 10px; color: {self._freshness_color(age)};")

        bg = "#282828" if is_dark else "#ededed"
        self.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border-radius: 4px; }}")

    @staticmethod
    def _freshness_color(age):
        fraction = min(1.0, max(0.0, (age - 1.0) / 59.0))
        red = round(46 + (231 - 46) * fraction)
        green = round(204 + (76 - 204) * fraction)
        blue = round(113 + (60 - 113) * fraction)
        return QColor(red, green, blue).name()

    @staticmethod
    def _format_bytes(value):
        value = float(value)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                return f"{value:.0f} {unit}"
            value /= 1024


class UsageMetricRow(QWidget):
    """CPU/memory bar and the peer status indicator."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._prefix = QWidget()
        self._prefix.setFixedWidth(CHART_PREFIX_WIDTH)
        prefix_layout = QHBoxLayout(self._prefix)
        prefix_layout.setContentsMargins(0, 0, 0, 0)
        prefix_layout.setSpacing(0)
        self._task_status_dot = QLabel()
        self._task_status_dot.setFixedWidth(12)
        self._task_status_dot.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._task_status_dot.setStyleSheet("font-size: 12px;")
        self._task_status_dot.hide()
        prefix_layout.addWidget(self._task_status_dot, alignment=Qt.AlignLeft)
        prefix_layout.addStretch(1)
        layout.addWidget(self._prefix)
        left_inset = QWidget()
        left_inset.setFixedWidth(CAPACITY_AXIS_LEFT)
        layout.addWidget(left_inset)
        self._bar = UsageBar()
        layout.addWidget(self._bar, 1)
        right_inset = QWidget()
        right_inset.setFixedWidth(CAPACITY_AXIS_RIGHT)
        layout.addWidget(right_inset)
        self._task_status = None
        self._status_blink_on = True
        self._status_blink_timer = QTimer(self)
        self._status_blink_timer.timeout.connect(
            self._toggle_task_status_blink)

    def set_values(self, cpu, memory):
        self._bar.set_values(cpu, memory)

    def set_task_status(self, status):
        try:
            status = TaskStatus(status) if status is not None else None
        except (TypeError, ValueError):
            status = None
        if status == self._task_status:
            return

        self._status_blink_timer.stop()
        self._task_status = status
        self._status_blink_on = True
        self._task_status_dot.setVisible(status is not None)
        if status is None:
            self._task_status_dot.clear()
            return

        self._task_status_dot.setText(status.dot_symbol())
        self._task_status_dot.setStyleSheet(
            f"color: {current_status_color(status.value, status.dot_color())};"
            " font-size: 12px;")
        blink_mode = status.dot_blink()
        if blink_mode == "fast":
            self._status_blink_timer.start(STATUS_BLINK_INTERVAL_MS)
        elif blink_mode == "slow":
            self._status_blink_timer.start(STATUS_BLINK_INTERVAL_MS * 2)

    def _toggle_task_status_blink(self):
        if self._task_status is None:
            return
        self._status_blink_on = not self._status_blink_on
        color = current_status_color(self._task_status.value,
                                     self._task_status.dot_color())
        if not self._status_blink_on:
            color = self._hex_to_rgba(color, STATUS_BLINK_DIM_OPACITY)
        self._task_status_dot.setText(self._task_status.dot_symbol())
        self._task_status_dot.setStyleSheet(
            f"color: {color}; font-size: 12px;")

    @staticmethod
    def _hex_to_rgba(hex_color, alpha):
        red, green, blue = (int(hex_color[index:index + 2], 16)
                            for index in (1, 3, 5))
        return f"rgba({red},{green},{blue},{alpha})"


class DiskMetricRow(QWidget):
    """One drive's label and capacity bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self._prefix = QWidget()
        self._prefix.setFixedWidth(CHART_PREFIX_WIDTH)
        prefix_layout = QVBoxLayout(self._prefix)
        prefix_layout.setContentsMargins(0, 0, 0, 0)
        prefix_layout.setSpacing(0)
        self._drive_label = QLabel()
        self._drive_label.setFixedWidth(CHART_PREFIX_WIDTH)
        self._drive_label.setFixedHeight(9)
        self._drive_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._drive_label.setStyleSheet("font-size: 7px;")
        prefix_layout.addWidget(self._drive_label)
        layout.addWidget(self._prefix)
        self._bar = DiskCapacityBar()
        layout.addWidget(self._bar, 1)

    def update_drive(self, drive, max_disk_capacity, is_dark):
        name = str(drive.get("device", ""))
        metrics = QFontMetrics(self._drive_label.font())
        self._drive_label.setText(
            metrics.elidedText(name, Qt.ElideRight, self._drive_label.width()))
        self._drive_label.setToolTip(name)
        total = drive.get("total", 0)
        used = drive.get("used", 0)
        tooltip = self.tr("%1 已用 / %2 总容量")
        self._bar.setToolTip(
            tooltip.replace("%1", PeerRow._format_bytes(used)).replace(
                "%2", PeerRow._format_bytes(total)))
        self._bar.set_capacity(total, used, max_disk_capacity)
        self._bar.set_dark(is_dark)


class UsageBar(QWidget):
    """Overlaid CPU and memory usage bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cpu = 0.0
        self._memory = 0.0
        self.setFixedHeight(7)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_values(self, cpu, memory):
        self._cpu = self._bounded_percent(cpu)
        self._memory = self._bounded_percent(memory)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if bounds.width() <= 0 or bounds.height() <= 0:
            return
        radius = bounds.height() / 2
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#8e8e8e"))
        painter.drawRoundedRect(bounds, radius, radius)

        bars = sorted(
            ((self._cpu, QColor("#ff922b")),
             (self._memory, QColor("#9b5cfa"))),
            key=lambda bar: bar[0],
            reverse=True,
        )
        for value, color in bars:
            width = bounds.width() * value / 100
            if width > 0:
                painter.setBrush(color)
                painter.drawRoundedRect(
                    QRectF(bounds.x(), bounds.y(), width, bounds.height()),
                    radius, radius)

    @staticmethod
    def _bounded_percent(value):
        try:
            return min(100.0, max(0.0, float(value)))
        except (TypeError, ValueError):
            return 0.0


class DiskCapacityBar(QWidget):
    """Shows total and used capacity relative to a shared maximum."""

    COLORS = DISK_CAPACITY_COLORS

    def __init__(self, parent=None):
        super().__init__(parent)
        self._total = 0.0
        self._used = 0.0
        self._max_capacity = 0.0
        self._is_dark = True
        self.setFixedHeight(7)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_capacity(self, total, used, max_capacity):
        self._total = self._nonnegative(total)
        self._used = min(self._nonnegative(used), self._total)
        self._max_capacity = self._nonnegative(max_capacity)
        self.update()

    def set_dark(self, is_dark):
        self._is_dark = is_dark
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        bounds = QRectF(self.rect()).adjusted(CAPACITY_AXIS_LEFT + 0.5, 0.5,
                                              -CAPACITY_AXIS_RIGHT - 0.5, -0.5)
        if bounds.width() <= 0 or bounds.height() <= 0:
            return
        radius = bounds.height() / 2
        painter.setPen(Qt.NoPen)
        track_color = "#444444" if self._is_dark else "#dddddd"
        painter.setBrush(QColor(track_color))
        painter.drawRoundedRect(bounds, radius, radius)
        if self._max_capacity <= 0 or self._total <= 0:
            return

        total_width = bounds.width() * min(1.0,
                                           self._total / self._max_capacity)
        painter.setBrush(QColor("#8e8e8e"))
        painter.drawRoundedRect(
            QRectF(bounds.x(), bounds.y(), total_width, bounds.height()),
            radius, radius)

        used_width = bounds.width() * min(1.0, self._used / self._max_capacity)
        if used_width > 0:
            percent_used = self._used * 100 / self._total
            painter.setBrush(QColor(self._usage_color(percent_used)))
            painter.drawRoundedRect(
                QRectF(bounds.x(), bounds.y(), used_width, bounds.height()),
                radius, radius)

    @classmethod
    def _usage_color(cls, percent):
        if percent < 30:
            return cls.COLORS[0][1]
        for threshold, color in cls.COLORS[1:]:
            if percent <= threshold:
                return color
        return cls.COLORS[-1][1]

    @staticmethod
    def _nonnegative(value):
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            return 0.0


class DiskCapacityAxis(QWidget):
    """Capacity labels for the shared disk-size scale."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._max_capacity = 0.0
        self._max_gb = 0.0
        self._is_dark = True
        self.setFixedHeight(18)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_max_capacity(self, capacity):
        capacity = DiskCapacityBar._nonnegative(capacity)
        if capacity <= 0:
            self._max_gb = 0.0
            self._max_capacity = 0.0
        else:
            max_gb = capacity / 1024**3
            magnitude = 10**math.floor(math.log10(max_gb))
            self._max_gb = max(math.ceil(max_gb / magnitude) * magnitude, 1.0)
            self._max_capacity = self._max_gb * 1024**3
        self.update()
        return self._max_capacity

    def set_dark(self, is_dark):
        self._is_dark = is_dark
        self.update()

    def paintEvent(self, event):
        if self._max_gb <= 0:
            return
        painter = QPainter(self)
        font = painter.font()
        font.setPointSize(7)
        painter.setFont(font)
        label_font = QFontMetrics(font)
        left = CAPACITY_AXIS_LEFT
        right = self.width() - CAPACITY_AXIS_RIGHT
        axis_y = self.height() - 4
        axis_color = QColor("#666666" if self._is_dark else "#888888")
        painter.setPen(QPen(axis_color, 1))
        painter.drawLine(left, axis_y, right, axis_y)
        painter.setPen(axis_color)
        for index in range(5):
            x = left + (right - left) * index / 4
            value_gb = self._max_gb * index / 4
            label = self._format_gb_short(value_gb)
            painter.drawLine(int(x), axis_y - 3, int(x), axis_y + 3)
            text_width = label_font.horizontalAdvance(label)
            painter.drawText(int(x - text_width / 2), axis_y - 6, label)

    @staticmethod
    def _format_gb_short(gb):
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
    def _nonnegative(value):
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            return 0.0
