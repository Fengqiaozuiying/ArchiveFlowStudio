# src/gui/sticky/performance_view.py
"""
性能面板 - 上1大下2x2小
大图表显示完整信息（图例+实时值）
小图表显示简化信息（实时值只取第一条）
硬盘/网卡多选时，每条独立曲线都会绘制
"""

import re

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
from PySide6.QtCore import Qt, Signal, QRectF, QPointF
from PySide6.QtGui import (QPainter, QPen, QColor, QPainterPath, QFontMetrics,
                           QLinearGradient)

from .perf_monitor import PerfMonitor, HISTORY_LEN
from ...utils.theme_palette import runtime_accent

METRIC_CPU = "cpu"
METRIC_MEM = "memory"
METRIC_DISK = "disk"
METRIC_DISK_BUSY = "disk_busy"
METRIC_NET = "net"

METRIC_ORDER = [METRIC_CPU, METRIC_MEM, METRIC_DISK, METRIC_NET]

DISK_MODE_CAPACITY = "capacity"
DISK_MODE_SPEED = "speed"
DISK_MODE_BUSY = "busy"

METRIC_TITLE = {
    METRIC_CPU: "CPU 使用率",
    METRIC_MEM: "内存 使用率",
    METRIC_DISK: "硬盘",
    METRIC_DISK_BUSY: "硬盘 忙碌",
    METRIC_NET: "网速 实时",
}

DISK_COLORS = [
    QColor("#f39c12"),
    QColor("#27ae60"),
    QColor("#3498db"),
    QColor("#e74c3c"),
    QColor("#9b59b6"),
]

NET_COLORS = [
    QColor("#3498db"),
    QColor("#27ae60"),
    QColor("#e67e22"),
    QColor("#9b59b6"),
    QColor("#e74c3c"),
]


class PerformanceView(QWidget):
    """性能面板主视图 - 上1大下2x2小"""

    def __init__(self, perf_monitor: PerfMonitor, parent=None):
        super().__init__(parent)
        self._monitor = perf_monitor
        self._is_dark = True
        self._big_metric = METRIC_CPU
        self._disk_mode = DISK_MODE_CAPACITY

        self._setup_ui()
        self._monitor.data_updated.connect(self._on_data_updated)

        from ..theme import get_theme_manager
        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        self.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(6)

        self.big_chart = MetricChart(self._big_metric, True)
        layout.addWidget(self.big_chart, 3)

        grid = QGridLayout()
        grid.setSpacing(6)
        self.small_charts = {}
        for i, m in enumerate(METRIC_ORDER):
            chart = MetricChart(m, False)
            chart.clicked.connect(self._on_small_clicked)
            self.small_charts[m] = chart
            grid.addWidget(chart, i // 2, i % 2)
        layout.addLayout(grid, 2)

    def _on_data_updated(self, data: dict):
        datasets, primary_value = self._build_datasets(data, self._big_metric)
        self.big_chart.set_data(datasets, primary_value)

        for m in METRIC_ORDER:
            ds, pv = self._build_datasets(data, m)
            self.small_charts[m].set_data(ds, pv)

    def _build_datasets(self, data: dict, metric: str):
        if metric == METRIC_CPU:
            h = data.get('cpu_history', [])
            datasets = [{
                'label': 'CPU',
                'color': QColor(runtime_accent()),
                'history': h
            }]
            primary = data.get('cpu', 0.0)
            return datasets, primary

        if metric == METRIC_MEM:
            h = data.get('mem_history', [])
            datasets = [{
                'label': '内存',
                'color': QColor("#27ae60"),
                'history': h
            }]
            primary = data.get('memory', 0.0)
            return datasets, primary

        actual_metric = metric
        if metric == METRIC_DISK:
            mode = getattr(self, '_disk_mode', DISK_MODE_CAPACITY)
            label_map = data.get('drive_label_map', {})

            if mode == DISK_MODE_BUSY:
                drive_busy_current = data.get('drive_busy_current', {})
                drive_busy_data = data.get('drive_busy_data', {})
                if drive_busy_current:
                    datasets = []
                    ordered = sorted(
                        drive_busy_current.items(),
                        key=lambda kv: self._sort_key(
                            label_map.get(kv[0], kv[0])))
                    for idx, (drive_id, busy_pct) in enumerate(ordered):
                        label = label_map.get(drive_id, drive_id)
                        datasets.append({
                            'label':
                            label,
                            'value':
                            f"{busy_pct:.0f}%",
                            'color':
                            DISK_COLORS[idx % len(DISK_COLORS)],
                            'history':
                            drive_busy_data.get(drive_id, []),
                            'show_curve':
                            True,
                        })
                    primary = sum(
                        drive_busy_current.values()) / len(drive_busy_current)
                else:
                    busy_hist = data.get('disk_busy_history', [])
                    primary = data.get('disk_busy_pct', 0.0)
                    datasets = [{
                        'label': '磁盘忙碌',
                        'color': DISK_COLORS[0],
                        'history': busy_hist,
                        'show_curve': True,
                    }]
                return datasets, primary

            if mode == DISK_MODE_SPEED:
                drive_speeds_current = data.get('drive_speeds_current', {})
                drive_speeds_data = data.get('drive_speeds_data', {})
                if drive_speeds_current:
                    datasets = []
                    ordered = sorted(
                        drive_speeds_current.items(),
                        key=lambda kv: self._sort_key(
                            label_map.get(kv[0], kv[0])))
                    for idx, (drive_id,
                              mbps) in enumerate(ordered):
                        label = label_map.get(drive_id, drive_id)
                        datasets.append({
                            'label':
                            label,
                            'value':
                            f"{mbps:.1f}",
                            'color':
                            DISK_COLORS[idx % len(DISK_COLORS)],
                            'history':
                            drive_speeds_data.get(drive_id, []),
                            'show_curve':
                            True,
                        })
                    primary = sum(drive_speeds_current.values())
                else:
                    primary = data.get('disk_mbps', 0.0)
                    mbps_hist = data.get('disk_mbps_history', [])
                    datasets = [{
                        'label': '读写 MB/s',
                        'color': DISK_COLORS[0],
                        'history': mbps_hist,
                        'show_curve': True,
                    }]
                return datasets, primary

            # DISK_MODE_CAPACITY (default)
            disk_paths_current = data.get('disk_paths_current', {})
            disk_paths_data = data.get('disk_paths_data', {})

            if disk_paths_current:
                datasets = []
                ordered = sorted(
                    disk_paths_current.items(),
                    key=lambda kv: self._sort_key(
                        self._shorten_path(kv[0])))
                for idx, (path,
                          usage_pct) in enumerate(ordered):
                    short_label = self._shorten_path(path)
                    datasets.append({
                        'label':
                        short_label,
                        'value':
                        f"{usage_pct:.0f}%",
                        'color':
                        DISK_COLORS[idx % len(DISK_COLORS)],
                        'history':
                        disk_paths_data.get(path, []),
                        'show_curve':
                        True,
                    })
                primary = sum(
                    disk_paths_current.values()) / len(disk_paths_current)
            else:
                h = data.get('disk_history', [])
                datasets = [{
                    'label': 'C:',
                    'color': DISK_COLORS[0],
                    'history': h,
                    'show_curve': True,
                }]
                primary = data.get('disk_usage', 0.0)
            return datasets, primary

        if metric == METRIC_NET:
            net_ifaces_data = data.get('net_ifaces_data', {})
            net_ifaces_current = data.get('net_ifaces_current', {})
            if net_ifaces_data:
                datasets = []
                up_val = 0.0
                down_val = 0.0
                ordered = sorted(net_ifaces_data.items(),
                                 key=lambda kv: self._sort_key(kv[0]))
                for idx, (name,
                          hist_dict) in enumerate(ordered):
                    short_name = self._shorten_iface(name)
                    color = NET_COLORS[idx % len(NET_COLORS)]
                    cur = net_ifaces_current.get(name, {})
                    cur_up = cur.get('up', 0.0)
                    cur_down = cur.get('down', 0.0)
                    up_val += cur_up
                    down_val += cur_down
                    datasets.append({
                        'label': short_name,
                        'value': f"↓{cur_down:.1f} ↑{cur_up:.1f}",
                        'color': color,
                        'history': hist_dict.get('down', []),
                        'dash': False,
                    })
                    datasets.append({
                        'label': f'{short_name}↑',
                        'color': color,
                        'history': hist_dict.get('up', []),
                        'dash': True,
                        'show_legend': False,
                    })
                primary = up_val + down_val
            else:
                h_up = data.get('net_up_history', [])
                h_down = data.get('net_down_history', [])
                datasets = [
                    {
                        'label': '↑↓',
                        'color': NET_COLORS[0],
                        'history': h_down,
                        'dash': False,
                    },
                    {
                        'label': '↑',
                        'color': NET_COLORS[0],
                        'history': h_up,
                        'dash': True,
                        'show_legend': False,
                    },
                ]
                primary = data.get('net_total', 0.0)
            return datasets, primary

        return [], 0.0

    @staticmethod
    def _shorten_path(path: str) -> str:
        p = path.rstrip('\\/')
        if len(p) <= 3:
            return p
        return p[:3]

    @staticmethod
    def _shorten_iface(name: str) -> str:
        if len(name) <= 10:
            return name
        return name[:9] + '…'

    @staticmethod
    def _sort_key(text: str):
        """数字感知排序键: C:, D:, PD0, PD2, PD10 ..."""
        text = text or ''
        parts = re.split(r'(\d+)', text.lower())
        key = []
        for part in parts:
            if part.isdigit():
                key.append((1, int(part)))
            else:
                key.append((0, part))
        return key

    def _on_small_clicked(self, metric: str):
        if metric == self._big_metric:
            return
        self._big_metric = metric
        self.big_chart.set_metric(metric)

    def _on_theme_changed(self, theme):
        from ..theme import ThemeMode
        self._is_dark = theme.is_dark
        self.big_chart.set_theme(self._is_dark)
        for c in self.small_charts.values():
            c.set_theme(self._is_dark)

    def set_disk_mode(self, mode: str):
        self._disk_mode = mode if mode in (
            DISK_MODE_CAPACITY, DISK_MODE_SPEED,
            DISK_MODE_BUSY) else DISK_MODE_CAPACITY
        for c in self.small_charts.values():
            if isinstance(c, MetricChart):
                c.set_disk_mode(self._disk_mode)
        self.big_chart.set_disk_mode(self._disk_mode)

    def get_disk_metric(self) -> str:
        if self._disk_mode == DISK_MODE_BUSY:
            return METRIC_DISK_BUSY
        return METRIC_DISK


class MetricChart(QWidget):
    """单个指标曲线图 - 支持多条数据集"""

    clicked = Signal(str)

    def __init__(self, metric: str, is_big: bool, parent=None):
        super().__init__(parent)
        self._metric = metric
        self._is_big = is_big
        self._is_dark = True
        self._datasets = []
        self._primary_value = 0.0
        self._disk_mode = DISK_MODE_CAPACITY

        self.setObjectName("metric_chart")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(60)

    def set_metric(self, metric: str):
        self._metric = metric
        self.update()

    def set_data(self, datasets: list, primary_value: float):
        self._datasets = datasets or []
        self._primary_value = primary_value
        self.update()

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.update()

    def set_disk_mode(self, mode: str):
        self._disk_mode = mode if mode in (
            DISK_MODE_CAPACITY, DISK_MODE_SPEED,
            DISK_MODE_BUSY) else DISK_MODE_CAPACITY
        self.update()

    def _is_percent_metric(self) -> bool:
        if self._metric in (METRIC_CPU, METRIC_MEM, METRIC_DISK_BUSY):
            return True
        if self._metric == METRIC_DISK:
            return self._disk_mode in (DISK_MODE_CAPACITY, DISK_MODE_BUSY)
        return False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._metric)
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        h = self.height()

        if self._is_dark:
            text_color = QColor("#cccccc")
            dim_color = QColor("#666666")
            grid_color = QColor("#2a2a2a")
        else:
            text_color = QColor("#1e1e1e")
            dim_color = QColor("#888888")
            grid_color = QColor("#eeeeee")

        margin = 8 if self._is_big else 6
        title_h = 22 if self._is_big else 22
        y_label_w = 34 if self._is_big else 26
        x_axis_h = 18 if self._is_big else 0

        chart_top = margin + title_h
        chart_bottom = h - margin - x_axis_h
        chart_left = margin + y_label_w
        chart_right = w - margin

        self._draw_title(painter, text_color, dim_color, margin, title_h)

        if self._is_big and len(self._datasets) > 0:
            self._draw_legend(painter, chart_left, chart_top, chart_right,
                              dim_color)

        if chart_bottom > chart_top and chart_right > chart_left:
            self._draw_grid(painter, grid_color, chart_left, chart_top,
                            chart_right, chart_bottom)
            self._draw_curves(painter, chart_left, chart_top, chart_right,
                              chart_bottom)
            self._draw_y_labels(painter, dim_color, chart_left, chart_top,
                                chart_bottom)
            if self._is_big:
                self._draw_x_axis(painter, dim_color, chart_left, chart_right,
                                  chart_bottom)

    def _draw_title(self, painter, text_color, dim_color, margin, title_h):
        title = METRIC_TITLE.get(self._metric, self._metric)
        if self._metric == METRIC_DISK:
            if self._disk_mode == DISK_MODE_CAPACITY:
                title = "硬盘 容量"
            elif self._disk_mode == DISK_MODE_SPEED:
                title = "硬盘 读写速度"
            elif self._disk_mode == DISK_MODE_BUSY:
                title = "硬盘 忙碌"
        value_text = self._format_value(self._metric, self._primary_value)

        if self._is_big:
            title_font = painter.font()
            title_font.setPointSize(11)
            title_font.setBold(True)
            painter.setFont(title_font)
            painter.setPen(text_color)
            painter.drawText(margin + 2, margin + 16, title)

            val_font = painter.font()
            val_font.setPointSize(11)
            painter.setFont(val_font)
            fm = QFontMetrics(val_font)
            val_w = fm.horizontalAdvance(value_text)
            painter.setPen(text_color)
            painter.drawText(self.width() - val_w - margin - 2, margin + 16,
                             value_text)
        else:
            small_font = painter.font()
            small_font.setPointSize(8)
            painter.setFont(small_font)
            painter.setPen(dim_color)
            painter.drawText(margin + 2, margin + 11, title)

            val_font = painter.font()
            val_font.setPointSize(9)
            painter.setFont(val_font)
            fm = QFontMetrics(val_font)
            val_text = value_text.split("\n")[0]
            val_w = fm.horizontalAdvance(val_text)
            painter.setPen(text_color)
            painter.drawText(self.width() - val_w - margin - 2, margin + 11,
                             val_text)

    def _legend_value_baseline(self) -> str:
        """数值列预留宽度的基准串, 保证刷新位数变化时布局不跳动"""
        if self._metric == METRIC_NET:
            return "↓999.9 ↑999.9"
        if self._metric in (METRIC_CPU, METRIC_MEM, METRIC_DISK_BUSY):
            return "100%"
        if self._metric == METRIC_DISK and self._disk_mode in (
                DISK_MODE_CAPACITY, DISK_MODE_BUSY):
            return "100%"
        return "999.9"

    def _draw_legend(self, painter, left, top, right, dim_color):
        font = painter.font()
        font.setPointSize(8)
        painter.setFont(font)
        fm = QFontMetrics(font)

        entries = []
        for ds in self._datasets:
            if not ds.get('show_legend', True):
                continue
            entries.append((ds['label'], ds.get('value', '') or '',
                             ds['color']))
        if not entries:
            return

        dot_size = 8
        dot_gap = 3
        col_gap = 6
        row_h = fm.height() + 2

        label_w = max(fm.horizontalAdvance(lbl) for lbl, _, _ in entries)
        value_w = max(
            (fm.horizontalAdvance(val) for _, val, _ in entries if val),
            default=0)
        if value_w > 0:
            value_w = max(
                value_w, fm.horizontalAdvance(self._legend_value_baseline()))

        block_w = dot_size + dot_gap + label_w
        if value_w > 0:
            block_w += col_gap + value_w
        block_left = right - block_w
        label_x = block_left + dot_size + dot_gap
        value_x = label_x + label_w + col_gap

        cur_y = top + 2
        for label, value, color in entries:
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(int(block_left), cur_y + 2, dot_size,
                                dot_size)

            painter.setPen(dim_color)
            painter.drawText(int(label_x), cur_y + fm.ascent(), label)
            if value:
                painter.drawText(int(value_x), cur_y + fm.ascent(), value)
            cur_y += row_h

    def _draw_grid(self, painter, grid_color, left, top, right, bottom):
        pen = QPen(grid_color, 1, Qt.DotLine)
        painter.setPen(pen)
        for i in range(5):
            y = top + (bottom - top) * i / 4
            painter.drawLine(left, int(y), right, int(y))
        for i in range(1, 4):
            x = left + (right - left) * i / 4
            painter.drawLine(int(x), top, int(x), bottom)

    def _draw_y_labels(self, painter, dim_color, left, top, bottom):
        unit_max = self._resolve_unit_max()

        font = painter.font()
        font.setPointSize(8 if self._is_big else 7)
        painter.setFont(font)
        fm = QFontMetrics(font)

        painter.setPen(dim_color)
        for i in range(5):
            val = unit_max * (4 - i) / 4
            is_pct = self._metric in (METRIC_CPU, METRIC_MEM, METRIC_DISK_BUSY)
            if not is_pct and self._metric == METRIC_DISK:
                is_pct = self._disk_mode in (DISK_MODE_CAPACITY,
                                             DISK_MODE_BUSY)
            if is_pct:
                label = f"{val:.0f}"
            else:
                if val >= 1000:
                    label = f"{val:.0f}"
                elif val >= 10:
                    label = f"{val:.0f}"
                else:
                    label = f"{val:.1f}"
            y = top + (bottom - top) * i / 4
            lbl_w = fm.horizontalAdvance(label)
            painter.drawText(left - lbl_w - 3, int(y) + 4, label)

    def _draw_x_axis(self, painter, dim_color, left, right, bottom):
        font = painter.font()
        font.setPointSize(8 if self._is_big else 7)
        painter.setFont(font)
        fm = QFontMetrics(font)

        painter.setPen(dim_color)
        labels = ["60S", "45S", "30S", "15S", "0S"]
        for i, lbl in enumerate(labels):
            x = left + (right - left) * i / 4
            lbl_w = fm.horizontalAdvance(lbl)
            painter.drawText(int(x) - lbl_w // 2, bottom + fm.height(), lbl)

    def _resolve_unit_max(self) -> float:
        if self._metric in (METRIC_CPU, METRIC_MEM, METRIC_DISK_BUSY):
            return 100
        if self._metric == METRIC_DISK and self._disk_mode in (
                DISK_MODE_CAPACITY, DISK_MODE_BUSY):
            return 100

        all_vals = []
        for ds in self._datasets:
            h = ds.get('history', [])
            if h:
                all_vals.extend(h)

        if not all_vals:
            return 10
        vmax = max(all_vals)
        if vmax <= 10:
            return 10
        if vmax <= 50:
            return 50
        if vmax <= 100:
            return 100
        if vmax <= 200:
            return 200
        return int((vmax / 100 + 1) * 100)

    def _draw_curves(self, painter, left, top, right, bottom):
        unit_max = self._resolve_unit_max()
        n_ds = len(self._datasets)
        if n_ds == 0:
            return

        for ds_idx, ds in enumerate(self._datasets):
            if not ds.get('show_curve', True):
                continue
            data = ds.get('history', [])
            if not data or len(data) < 2:
                continue

            data = list(data)
            while len(data) < 2:
                data.append(data[-1] if data else 0)

            color = ds['color']
            dash = ds.get('dash', False)
            self._draw_single_curve(painter,
                                    data,
                                    color,
                                    unit_max,
                                    left,
                                    top,
                                    right,
                                    bottom,
                                    draw_fill=(ds_idx == 0),
                                    dash=dash)

    def _draw_single_curve(self,
                           painter,
                           data,
                           color,
                           unit_max,
                           left,
                           top,
                           right,
                           bottom,
                           draw_fill=True,
                           dash=False):
        n = len(data)
        max_points = HISTORY_LEN

        available_width = right - left
        used_ratio = n / max_points
        curve_start_x = right - available_width * used_ratio

        points = []
        for i, v in enumerate(data):
            if n > 1:
                x = curve_start_x + (right - curve_start_x) * i / (n - 1)
            else:
                x = right
            is_pct_metric = self._metric in (METRIC_CPU, METRIC_MEM,
                                             METRIC_DISK_BUSY)
            if not is_pct_metric and self._metric == METRIC_DISK:
                is_pct_metric = self._disk_mode in (DISK_MODE_CAPACITY,
                                                    DISK_MODE_BUSY)
            if is_pct_metric:
                val = min(max(v, 0), unit_max)
            else:
                val = v
            y = bottom - (val / unit_max) * (bottom - top)
            points.append(QPointF(x, y))

        if not points:
            return
        clear_count = int(max_points * 0.9)
        fade_count = n - clear_count if n > clear_count else 0

        if draw_fill:
            fill_points = points
            fill_path = QPainterPath()
            fill_path.moveTo(fill_points[0].x(), bottom)
            fill_path.lineTo(fill_points[0])
            for p in fill_points[1:]:
                fill_path.lineTo(p)
            fill_path.lineTo(fill_points[-1].x(), bottom)
            fill_path.closeSubpath()

            gradient = QLinearGradient(0, top, 0, bottom)
            gradient.setColorAt(
                0, QColor(color.red(), color.green(), color.blue(), 80))
            gradient.setColorAt(
                1, QColor(color.red(), color.green(), color.blue(), 5))

            painter.setPen(Qt.NoPen)
            painter.setBrush(gradient)
            painter.drawPath(fill_path)

        pen = QPen(color, 2 if self._is_big else 1.5)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        pen.setStyle(Qt.DashLine if dash else Qt.SolidLine)
        painter.setBrush(Qt.NoBrush)

        if n <= fade_count + 1:
            painter.setPen(pen)
            path = QPainterPath()
            path.moveTo(points[0])
            for p in points[1:]:
                path.lineTo(p)
            painter.drawPath(path)
            return

        main_points = points[fade_count:]
        fade_points = points[:fade_count + 1]

        main_path = QPainterPath()
        main_path.moveTo(main_points[0])
        for p in main_points[1:]:
            main_path.lineTo(p)
        painter.setPen(pen)
        painter.drawPath(main_path)

        if fade_points and len(fade_points) >= 2:
            segments = 4
            seg_len = (len(fade_points) - 1) / segments
            for s in range(segments):
                s_start = int(s * seg_len)
                s_end = int((s + 1) * seg_len) + 1
                s_end = min(s_end, len(fade_points))
                if s_end - s_start < 2:
                    continue
                alpha_ratio = (s + 1) / segments
                alpha = max(30, int(255 * alpha_ratio * alpha_ratio))
                seg_color = QColor(color.red(), color.green(), color.blue(),
                                   alpha)
                fade_pen = QPen(seg_color, 2 if self._is_big else 1.5)
                fade_pen.setCapStyle(Qt.RoundCap)
                fade_pen.setJoinStyle(Qt.RoundJoin)
                fade_pen.setStyle(Qt.DashLine if dash else Qt.SolidLine)
                painter.setPen(fade_pen)
                seg_path = QPainterPath()
                seg_path.moveTo(fade_points[s_start])
                for p in fade_points[s_start + 1:s_end]:
                    seg_path.lineTo(p)
                painter.drawPath(seg_path)

    def _format_value(self, metric: str, value: float) -> str:
        if metric in (METRIC_CPU, METRIC_MEM):
            return f"{value:.0f}%"
        if metric == METRIC_DISK:
            if self._disk_mode in (DISK_MODE_CAPACITY, DISK_MODE_BUSY):
                return f"{value:.0f}%"
            return f"{value:.1f} MB/s"
        if metric == METRIC_DISK_BUSY:
            return f"{value:.0f}%"
        if metric == METRIC_NET:
            return f"{value:.1f} MB/s"
        return f"{value:.1f}"
