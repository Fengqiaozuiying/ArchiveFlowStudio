"""回归测试: 悬浮窗性能面板图例标签、排序与数值列拆分。"""

import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import QCoreApplication  # noqa: E402
import src.gui.sticky.perf_monitor as perf_monitor  # noqa: E402
from src.gui.sticky.perf_monitor import (  # noqa: E402
    PerfMonitor,
    _label_for_drive,
    _normalize_mount_label,
)
from src.gui.sticky.performance_view import (  # noqa: E402
    DISK_MODE_BUSY,
    DISK_MODE_CAPACITY,
    DISK_MODE_SPEED,
    METRIC_DISK,
    METRIC_NET,
    PerformanceView,
)


class NormalizeMountLabelTests(unittest.TestCase):

    def test_windows_drive_letter(self):
        self.assertEqual(_normalize_mount_label("C:\\"), "C:")
        self.assertEqual(_normalize_mount_label("D:"), "D:")
        self.assertEqual(_normalize_mount_label("e:\\"), "E:")

    def test_plain_path_kept(self):
        self.assertEqual(_normalize_mount_label("/data"), "/data")


class LabelForDriveTests(unittest.TestCase):

    def test_single_partition_uses_letter(self):
        mount_map = {"C:": "PhysicalDrive0"}
        self.assertEqual(_label_for_drive("PhysicalDrive0", mount_map), "C:")

    def test_multiple_partitions_joined_sorted(self):
        mount_map = {"D:": "PhysicalDrive0", "C:": "PhysicalDrive0"}
        self.assertEqual(_label_for_drive("PhysicalDrive0", mount_map),
                         "C:+D:")

    def test_unknown_drive_falls_back_to_pd_index(self):
        self.assertEqual(_label_for_drive("PhysicalDrive3", {}), "PD3")

    def test_unknown_drive_without_index_keeps_id(self):
        self.assertEqual(_label_for_drive("ramdisk", {}), "ramdisk")


class PerfMonitorMappingTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_partition_mapping_does_not_block_set_disk_paths(self):
        started = threading.Event()
        release = threading.Event()
        monitor = PerfMonitor()

        def delayed_mapping():
            started.set()
            release.wait(2)
            return {"C:": "PhysicalDrive0"}

        with patch.object(perf_monitor, "_build_partition_to_drive_map",
                          side_effect=delayed_mapping):
            start = time.monotonic()
            monitor.set_disk_paths(["C:\\"])
            elapsed = time.monotonic() - start

            self.assertLess(elapsed, 0.2)
            self.assertTrue(started.wait(1))
            release.set()

            deadline = time.monotonic() + 2
            while monitor._mapping_pending and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.005)

        self.assertFalse(monitor._mapping_pending)
        self.assertEqual(monitor._target_drives, {"PhysicalDrive0"})
        self.assertEqual(monitor._drive_label_map, {"PhysicalDrive0": "C:"})


class SortKeyTests(unittest.TestCase):

    def test_letters_then_natural_numbers(self):
        names = ["PD10", "PD2", "C:", "D:", "VMnet1", "VMnet10", "Ethernet"]
        ordered = sorted(names, key=PerformanceView._sort_key)
        self.assertEqual(
            ordered, ["C:", "D:", "Ethernet", "PD2", "PD10", "VMnet1",
                      "VMnet10"])


def _view_with_mode(mode):
    view = PerformanceView.__new__(PerformanceView)
    view._disk_mode = mode
    return view


class DiskSpeedDatasetsTests(unittest.TestCase):

    def test_labels_resolved_sorted_and_value_split(self):
        view = _view_with_mode(DISK_MODE_SPEED)
        data = {
            'drive_label_map': {
                'PhysicalDrive0': 'C:',
                'PhysicalDrive1': 'D:',
                'PhysicalDrive2': 'E:',
            },
            'drive_speeds_current': {
                'PhysicalDrive2': 16.8,
                'PhysicalDrive0': 5.5,
                'PhysicalDrive1': 0.0,
            },
            'drive_speeds_data': {
                'PhysicalDrive0': [5.5],
                'PhysicalDrive1': [0.0],
                'PhysicalDrive2': [16.8],
            },
        }
        datasets, primary = view._build_datasets(data, METRIC_DISK)
        labels = [d['label'] for d in datasets]
        self.assertEqual(labels, ['C:', 'D:', 'E:'])
        self.assertEqual([d['value'] for d in datasets],
                         ['5.5', '0.0', '16.8'])
        self.assertEqual(round(primary, 1), 22.3)

    def test_busy_mode_percent_value(self):
        view = _view_with_mode(DISK_MODE_BUSY)
        data = {
            'drive_label_map': {
                'PhysicalDrive1': 'D:',
                'PhysicalDrive0': 'C:',
            },
            'drive_busy_current': {
                'PhysicalDrive1': 30.0,
                'PhysicalDrive0': 12.0,
            },
            'drive_busy_data': {
                'PhysicalDrive0': [12.0],
                'PhysicalDrive1': [30.0],
            },
        }
        datasets, _ = view._build_datasets(data, METRIC_DISK)
        self.assertEqual([d['label'] for d in datasets], ['C:', 'D:'])
        self.assertEqual([d['value'] for d in datasets], ['12%', '30%'])

    def test_capacity_mode_sorted_and_percent_value(self):
        view = _view_with_mode(DISK_MODE_CAPACITY)
        data = {
            'disk_paths_current': {'D:': 55.0, 'C:': 20.0},
            'disk_paths_data': {'C:': [20.0], 'D:': [55.0]},
        }
        datasets, _ = view._build_datasets(data, METRIC_DISK)
        self.assertEqual([d['label'] for d in datasets], ['C:', 'D:'])
        self.assertEqual([d['value'] for d in datasets], ['20%', '55%'])


class NetDatasetsTests(unittest.TestCase):

    def test_interfaces_sorted_and_current_value_split(self):
        view = _view_with_mode(DISK_MODE_CAPACITY)
        data = {
            'net_ifaces_data': {
                'VMnet1': {'down': [1.0], 'up': [0.5]},
                'Ethernet': {'down': [2.0], 'up': [1.5]},
            },
            'net_ifaces_current': {
                'VMnet1': {'up': 0.5, 'down': 1.0},
                'Ethernet': {'up': 1.5, 'down': 2.0},
            },
        }
        datasets, primary = view._build_datasets(data, METRIC_NET)
        legend = [(d['label'], d.get('value'))
                  for d in datasets if d.get('show_legend', True)]
        self.assertEqual(legend, [
            ('Ethernet', '↓2.0 ↑1.5'),
            ('VMnet1', '↓1.0 ↑0.5'),
        ])
        hidden = [d for d in datasets if not d.get('show_legend', True)]
        self.assertEqual(len(hidden), 2)
        self.assertEqual(round(primary, 1), 5.0)


if __name__ == '__main__':
    unittest.main()
