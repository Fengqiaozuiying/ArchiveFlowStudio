# src/gui/sticky/perf_monitor.py
"""
性能监控 - 使用 psutil 获取 CPU/内存/硬盘/网速数据
支持历史数据缓存，供曲线绘制使用
"""

import time
import psutil
from collections import deque
from PySide6.QtCore import QObject, Signal, QTimer

HISTORY_LEN = 60


class PerfMonitor(QObject):
    """周期性采集系统性能数据并发送信号"""

    data_updated = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._cpu_history = deque(maxlen=HISTORY_LEN)
        self._mem_history = deque(maxlen=HISTORY_LEN)
        self._disk_history = deque(maxlen=HISTORY_LEN)
        self._disk_mbps_history = deque(maxlen=HISTORY_LEN)
        self._disk_busy_history = deque(maxlen=HISTORY_LEN)
        self._net_upload_history = deque(maxlen=HISTORY_LEN)
        self._net_download_history = deque(maxlen=HISTORY_LEN)

        self._disk_path_histories: dict[str, deque] = {}
        self._net_iface_histories: dict[str, dict] = {}

        self._prev_net_io = psutil.net_io_counters()
        self._prev_disk_io = psutil.disk_io_counters()
        self._prev_disk_read_time = 0
        self._prev_disk_write_time = 0
        self._prev_pernic = None
        self._prev_time = time.time()

        self._disk_paths: list = []
        self._net_interfaces: list = []

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    def set_disk_paths(self, paths: list):
        self._disk_paths = list(paths) if paths else []
        self._disk_path_histories = {
            p: deque(maxlen=HISTORY_LEN)
            for p in self._disk_paths
        }

    def set_net_interfaces(self, ifaces: list):
        self._net_interfaces = list(ifaces) if ifaces else []
        self._net_iface_histories = {
            n: {
                'up': deque(maxlen=HISTORY_LEN),
                'down': deque(maxlen=HISTORY_LEN)
            }
            for n in self._net_interfaces
        }

    def start(self):
        self._prev_net_io = psutil.net_io_counters()
        self._prev_disk_io = psutil.disk_io_counters()
        self._prev_disk_read_time = self._prev_disk_io.read_time if self._prev_disk_io else 0
        self._prev_disk_write_time = self._prev_disk_io.write_time if self._prev_disk_io else 0
        self._prev_time = time.time()
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def _get_system_disk_path(self) -> str:
        import os
        return os.environ.get("SystemDrive", "C:") + "\\"

    def _tick(self):
        now = time.time()
        interval = max(now - self._prev_time, 0.1)

        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent

        target_paths = self._disk_paths or [self._get_system_disk_path()]
        disk_usage = -1
        disk_paths_data = {}
        disk_paths_current = {}
        try:
            for p in target_paths:
                try:
                    usage = psutil.disk_usage(p).percent
                    disk_paths_current[p] = usage
                    hist = self._disk_path_histories.setdefault(
                        p, deque(maxlen=HISTORY_LEN))
                    hist.append(usage)
                    disk_paths_data[p] = list(hist)
                except (FileNotFoundError, PermissionError):
                    disk_paths_current[p] = 0
                    disk_paths_data[p] = []
            if disk_paths_current:
                disk_usage = sum(
                    disk_paths_current.values()) / len(disk_paths_current)
        except Exception:
            disk_usage = -1

        try:
            cur_disk = psutil.disk_io_counters()
            if cur_disk and self._prev_disk_io:
                disk_read = cur_disk.read_bytes - self._prev_disk_io.read_bytes
                disk_write = cur_disk.write_bytes - self._prev_disk_io.write_bytes
                disk_mbps = (
                    (disk_read + disk_write) / interval) / (1024 * 1024)
            else:
                disk_mbps = 0.0
        except Exception:
            disk_mbps = 0.0

        net_upload = 0.0
        net_download = 0.0
        net_ifaces_data = {}
        net_ifaces_current = {}
        try:
            ifaces = self._net_interfaces
            if ifaces:
                pernic = psutil.net_io_counters(pernic=True)
                for name in ifaces:
                    cur = pernic.get(name)
                    prev = self._prev_pernic.get(
                        name) if self._prev_pernic else None
                    if cur is None:
                        continue
                    cur_up = 0.0
                    cur_down = 0.0
                    if prev is not None:
                        cur_up = ((cur.bytes_sent - prev.bytes_sent) /
                                  interval) / (1024 * 1024)
                        cur_down = ((cur.bytes_recv - prev.bytes_recv) /
                                    interval) / (1024 * 1024)
                    net_upload += cur_up
                    net_download += cur_down

                    slot = self._net_iface_histories.setdefault(
                        name, {
                            'up': deque(maxlen=HISTORY_LEN),
                            'down': deque(maxlen=HISTORY_LEN),
                        })
                    slot['up'].append(cur_up)
                    slot['down'].append(cur_down)
                    net_ifaces_current[name] = {
                        'up': cur_up,
                        'down': cur_down,
                    }
                    net_ifaces_data[name] = {
                        'up': list(slot['up']),
                        'down': list(slot['down']),
                    }
                self._prev_pernic = pernic
                cur_net = psutil.net_io_counters()
            else:
                cur_net = psutil.net_io_counters()
                net_upload = (
                    (cur_net.bytes_sent - self._prev_net_io.bytes_sent) /
                    interval) / (1024 * 1024)
                net_download = (
                    (cur_net.bytes_recv - self._prev_net_io.bytes_recv) /
                    interval) / (1024 * 1024)
        except Exception:
            net_upload = 0.0
            net_download = 0.0
            cur_net = self._prev_net_io

        cur_disk_io = psutil.disk_io_counters()
        disk_busy_pct = 0.0
        try:
            if cur_disk_io and self._prev_disk_io:
                read_delta = cur_disk_io.read_time - self._prev_disk_read_time
                write_delta = cur_disk_io.write_time - self._prev_disk_write_time
                busy_ms = read_delta + write_delta
                disk_busy_pct = min(busy_ms / (interval * 1000) * 100, 100.0)
            self._prev_disk_read_time = cur_disk_io.read_time if cur_disk_io else 0
            self._prev_disk_write_time = cur_disk_io.write_time if cur_disk_io else 0
        except Exception:
            disk_busy_pct = 0.0

        self._prev_net_io = cur_net
        self._prev_disk_io = cur_disk_io
        self._prev_time = now

        self._cpu_history.append(cpu)
        self._mem_history.append(mem)
        self._disk_history.append(disk_usage if disk_usage >= 0 else 0)
        self._disk_mbps_history.append(disk_mbps)
        self._disk_busy_history.append(disk_busy_pct)
        self._net_upload_history.append(net_upload)
        self._net_download_history.append(net_download)

        self.data_updated.emit({
            'cpu':
            cpu,
            'memory':
            mem,
            'disk_usage':
            disk_usage,
            'disk_path_valid':
            disk_usage >= 0,
            'disk_mbps':
            disk_mbps,
            'net_upload':
            net_upload,
            'net_download':
            net_download,
            'net_total':
            net_upload + net_download,
            'cpu_history':
            list(self._cpu_history),
            'mem_history':
            list(self._mem_history),
            'disk_history':
            list(self._disk_history),
            'disk_mbps_history':
            list(self._disk_mbps_history),
            'net_up_history':
            list(self._net_upload_history),
            'net_down_history':
            list(self._net_download_history),
            'disk_busy_pct':
            disk_busy_pct,
            'disk_busy_history':
            list(self._disk_busy_history),
            'disk_paths_data':
            disk_paths_data,
            'disk_paths_current':
            disk_paths_current,
            'net_ifaces_data':
            net_ifaces_data,
            'net_ifaces_current':
            net_ifaces_current,
        })
