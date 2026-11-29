# src/gui/sticky/perf_monitor.py
"""
性能监控 - 使用 psutil 获取 CPU/内存/硬盘/网速数据
支持历史数据缓存，供曲线绘制使用
"""

import json
import logging
import re
import sys
import threading
import time
import psutil
from collections import deque
from PySide6.QtCore import QObject, Signal, QTimer

from ...utils.subprocess_utils import hidden_process_kwargs

HISTORY_LEN = 60


def _normalize_mount_label(mount: str) -> str:
    """把挂载点规范为短标签, 例如 'C:\\' -> 'C:'"""
    m = (mount or '').rstrip('\\/')
    if len(m) >= 2 and m[1] == ':':
        return m[:2].upper()
    return m


def _windows_partition_drive_map() -> dict:
    """Windows: 盘符 -> PhysicalDriveN。优先 Get-Partition, 回退 wmic。"""
    mapping = {}

    try:
        import subprocess
        result = subprocess.run([
            'powershell', '-NoProfile', '-NonInteractive', '-Command',
            'Get-Partition | Where-Object DriveLetter | '
            'Select-Object DiskNumber,DriveLetter | ConvertTo-Json -Compress'
        ],
                                capture_output=True,
                                text=True,
                                timeout=8,
                                **hidden_process_kwargs())
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout)
            if isinstance(data, dict):
                data = [data]
            for item in data:
                letter = item.get('DriveLetter')
                disk = item.get('DiskNumber')
                if letter is not None and str(disk).isdigit():
                    mount = f"{str(letter).upper()}:"
                    mapping[mount] = f"PhysicalDrive{disk}"
    except Exception:
        pass

    if mapping:
        return mapping

    try:
        import subprocess
        result = subprocess.run(
            ['wmic', 'diskpartition', 'get', 'deviceid,diskindex'],
            capture_output=True,
            text=True,
            timeout=10,
            **hidden_process_kwargs())
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                line = line.strip()
                if not line or line.lower().startswith('deviceid'):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    deviceid = parts[0].strip().rstrip(':\\/')
                    diskindex = parts[-1].strip()
                    if len(deviceid) == 1 and diskindex.isdigit():
                        mapping[f"{deviceid.upper()}:"] = \
                            f"PhysicalDrive{diskindex}"
    except Exception:
        pass

    return mapping


_PARTITION_TO_DRIVE_CACHE: dict | None = None


def _build_partition_to_drive_map():
    """建立 挂载点 -> 物理磁盘标识 的映射（仅首次调用，结果永久缓存）"""
    global _PARTITION_TO_DRIVE_CACHE
    if _PARTITION_TO_DRIVE_CACHE is not None:
        return _PARTITION_TO_DRIVE_CACHE

    mapping = {}

    try:
        perdisk = psutil.disk_io_counters(perdisk=True) or {}
    except Exception:
        perdisk = {}
    all_perdisk_keys = list(perdisk.keys())

    try:
        for part in psutil.disk_partitions():
            mount = _normalize_mount_label(part.mountpoint)
            if not mount:
                continue
            device = part.device or ''
            drive_id = None
            m = re.search(r'Harddisk(\d+)', device, re.IGNORECASE)
            if m:
                drive_id = f"PhysicalDrive{m.group(1)}"
            else:
                m2 = re.search(r'(PhysicalDrive\d+)', device, re.IGNORECASE)
                if m2:
                    drive_id = m2.group(1)
            if drive_id is None:
                m3 = re.search(r'/dev/(sd[a-z]\d+|nvme\d+n\d+p\d+)', device,
                               re.IGNORECASE)
                if m3:
                    drive_id = m3.group(1)
            if drive_id and mount not in mapping:
                mapping[mount] = drive_id
    except Exception:
        pass

    if sys.platform.startswith('win'):
        for mount, drive_id in _windows_partition_drive_map().items():
            mapping.setdefault(mount, drive_id)

    if not mapping and len(all_perdisk_keys) == 1:
        only_drive = all_perdisk_keys[0]
        try:
            for part in psutil.disk_partitions():
                mount = _normalize_mount_label(part.mountpoint)
                if mount and mount not in mapping:
                    mapping[mount] = only_drive
        except Exception:
            pass

    _PARTITION_TO_DRIVE_CACHE = mapping
    return mapping


def _label_for_drive(drive_id: str, mount_map: dict) -> str:
    """根据物理磁盘标识返回显示标签 (C: / C:+D: 或 PD0)"""
    related = sorted({
        _normalize_mount_label(m)
        for m, d in mount_map.items() if d == drive_id
    })
    if related:
        return "+".join(related)
    m = re.search(r'(\d+)$', drive_id)
    return f"PD{m.group(1)}" if m else drive_id


class PerfMonitor(QObject):
    """周期性采集系统性能数据并发送信号"""

    data_updated = Signal(dict)
    _partition_mapping_ready = Signal(object)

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

        self._drive_speed_histories: dict[str, deque] = {}
        self._drive_busy_histories: dict[str, deque] = {}

        self._prev_net_io = psutil.net_io_counters()
        self._prev_perdisk: dict = {}
        self._prev_disk_busy_time: dict = {}
        self._prev_pernic = None
        self._prev_time = time.time()

        self._disk_paths: list = []
        self._net_interfaces: list = []

        self._partition_to_drive: dict = {}
        self._target_drives: set = set()
        self._drive_label_map: dict = {}
        self._mapping_pending = False
        self._partition_mapping_ready.connect(self._apply_partition_mapping)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    def set_disk_paths(self, paths: list):
        self._disk_paths = list(paths) if paths else []
        self._disk_path_histories = {
            p: deque(maxlen=HISTORY_LEN)
            for p in self._disk_paths
        }
        self._rebuild_drive_mapping()

    def _rebuild_drive_mapping(self):
        """后台解析物理磁盘映射，避免启动时同步等待系统命令。"""
        if self._mapping_pending:
            return
        self._mapping_pending = True
        threading.Thread(
            target=self._load_partition_mapping,
            daemon=True,
        ).start()

    def _load_partition_mapping(self):
        try:
            mapping = _build_partition_to_drive_map()
        except Exception:
            logging.getLogger(__name__).exception(
                "Failed to build disk partition mapping")
            mapping = {}
        self._partition_mapping_ready.emit(mapping)

    def _apply_partition_mapping(self, mapping: dict):
        self._mapping_pending = False
        self._partition_to_drive = mapping
        self._target_drives = set()
        for p in self._disk_paths:
            mount = _normalize_mount_label(p)
            did = self._partition_to_drive.get(mount)
            if did:
                self._target_drives.add(did)
        if not self._target_drives and self._partition_to_drive:
            self._target_drives = set(self._partition_to_drive.values())
        self._drive_speed_histories = {
            d: deque(maxlen=HISTORY_LEN)
            for d in self._target_drives
        }
        self._drive_busy_histories = {
            d: deque(maxlen=HISTORY_LEN)
            for d in self._target_drives
        }
        self._drive_label_map = {
            d: _label_for_drive(d, self._partition_to_drive)
            for d in self._target_drives
        }
        self._prev_perdisk = {}
        self._prev_disk_busy_time = {}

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
        try:
            perdisk = psutil.disk_io_counters(perdisk=True) or {}
            self._prev_perdisk = dict(perdisk)
            self._prev_disk_busy_time = {
                k: (getattr(v, 'read_time', 0) or 0) +
                (getattr(v, 'write_time', 0) or 0)
                for k, v in perdisk.items()
            }
        except Exception:
            self._prev_perdisk = {}
            self._prev_disk_busy_time = {}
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

        # --- 容量 (按挂载点) ---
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

        # --- 速度 + 忙碌 (按物理磁盘, 1次perdisk调用搞定) ---
        drive_speeds_current = {}
        drive_speeds_data = {}
        drive_busy_current = {}
        drive_busy_data = {}
        total_mbps = 0.0
        total_busy_pct = 0.0
        global_read = 0
        global_write = 0
        global_busy_time = 0

        try:
            perdisk = psutil.disk_io_counters(perdisk=True) or {}
            prev_perdisk = self._prev_perdisk
            prev_busy_time = self._prev_disk_busy_time

            for drive_id, cur in perdisk.items():
                global_read += cur.read_bytes
                global_write += cur.write_bytes
                cur_busy = (getattr(cur, 'read_time', 0) or 0) + \
                           (getattr(cur, 'write_time', 0) or 0)
                global_busy_time += cur_busy

                if self._target_drives and drive_id not in self._target_drives:
                    continue

                prev = prev_perdisk.get(drive_id)
                if prev is not None:
                    read_delta = cur.read_bytes - prev.read_bytes
                    write_delta = cur.write_bytes - prev.write_bytes
                    mbps = (read_delta + write_delta) / interval / (1024 *
                                                                    1024)
                else:
                    mbps = 0.0
                drive_speeds_current[drive_id] = mbps
                total_mbps += mbps
                self._drive_speed_histories.setdefault(
                    drive_id, deque(maxlen=HISTORY_LEN)).append(mbps)
                drive_speeds_data[drive_id] = list(
                    self._drive_speed_histories[drive_id])

                prev_bt = prev_busy_time.get(drive_id, cur_busy)
                busy_delta = cur_busy - prev_bt
                busy_pct = min(busy_delta / (interval * 1000) * 100, 100.0)
                drive_busy_current[drive_id] = busy_pct
                total_busy_pct += busy_pct
                self._drive_busy_histories.setdefault(
                    drive_id, deque(maxlen=HISTORY_LEN)).append(busy_pct)
                drive_busy_data[drive_id] = list(
                    self._drive_busy_histories[drive_id])

            n_target = len(drive_busy_current)
            avg_busy = total_busy_pct / n_target if n_target > 0 else 0.0

            self._prev_perdisk = dict(perdisk)
            self._prev_disk_busy_time = {
                k: (getattr(v, 'read_time', 0) or 0) +
                (getattr(v, 'write_time', 0) or 0)
                for k, v in perdisk.items()
            }
        except Exception:
            avg_busy = 0.0

        #  observed 到的物理盘都补一个回退标签, 避免图例直接显示 PhysicalDriveN
        for did in drive_speeds_current:
            self._drive_label_map.setdefault(
                did, _label_for_drive(did, self._partition_to_drive))

        if drive_speeds_current:
            disk_mbps = total_mbps
        else:
            disk_mbps = 0.0
            try:
                if global_read and global_write:
                    disk_mbps = ((global_read + global_write) /
                                 interval) / (1024 * 1024)
            except Exception:
                pass

        disk_busy_pct = avg_busy

        # --- 网速 ---
        net_upload = 0.0
        net_download = 0.0
        net_ifaces_data = {}
        net_ifaces_current = {}
        cur_net = self._prev_net_io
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

        self._prev_net_io = cur_net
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
            'drive_speeds_data':
            drive_speeds_data,
            'drive_speeds_current':
            drive_speeds_current,
            'drive_busy_data':
            drive_busy_data,
            'drive_busy_current':
            drive_busy_current,
            'drive_label_map':
            dict(self._drive_label_map),
        })
