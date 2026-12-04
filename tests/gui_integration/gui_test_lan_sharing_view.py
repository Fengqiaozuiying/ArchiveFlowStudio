"""GUI integration tests for the LAN sharing panel."""

import os
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage
from PySide6.QtCore import (QCoreApplication, QEvent, QPoint, Qt, QObject,
                            Signal)
from PySide6.QtWidgets import QApplication, QLabel

from src.gui.sticky.sharing_view import (DiskCapacityBar, DiskCapacityAxis,
                                         SharingView, UsageBar,
                                         UsageMetricRow)
from src.gui.sticky.sticky_nav import StickyNav
from src.gui.sticky.sticky_settings_view import StickySettingsView
from src.gui.sticky.sticky_window import StickyWindow
from src.gui.sticky.tasks_view import TasksView
from src.gui.sidebar.sidebar_widget import SidebarWidget
from src.gui.widgets.spinbox import NoWheelComboBox
from src.models.enums import TaskStatus
from src.models.settings import GlobalSettings
from src.network.lan_sharing import LanSharingService, SharingNetwork


class _TaskControllerStub(QObject):
    task_added = Signal(str)
    task_removed = Signal(str)
    task_settings_updated = Signal(str)
    task_status_changed = Signal(str, TaskStatus)
    task_progress_updated = Signal(str, int, str)
    task_module_progress = Signal(str, str, int)
    countdown_tick = Signal(str, int)
    groups_changed = Signal()
    group_renamed = Signal(str)
    group_collapsed_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.tasks = {}
        self.groups = {}

    def get_all_tasks(self):
        return self.tasks

    def get_all_groups(self):
        return self.groups

    def get_task_order_in_group(self, _group_id):
        return []

    def get_queued_task_ids(self):
        return []


class LanSharingViewTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_peers_are_sorted_by_name_and_empty_state_is_cleared(self):
        service = LanSharingService()
        view = SharingView(service)
        peers = {
            "z-node": {
                "name": "Zulu",
                "cpu_percent": 20,
                "memory_percent": 40,
                "drives": [],
                "received_at": time.time(),
                "task_status": None,
            },
            "a-node": {
                "name": "Alpha",
                "cpu_percent": 10,
                "memory_percent": 30,
                "drives": [],
                "received_at": time.time(),
                "task_status": TaskStatus.RUNNING.value,
            },
        }

        view._set_peers(peers)

        self.assertEqual(list(view._rows), ["a-node", "z-node"])
        self.assertTrue(view._empty_label.isHidden())
        self.assertEqual(view._rows["a-node"]._name.text(), "Alpha")
        view._set_peers({})
        self.assertFalse(view._empty_label.isHidden())
        view.close()
        service.deleteLater()

    def test_sharing_navigation_selects_the_fourth_content_page(self):
        nav = StickyNav()
        selected = []
        nav.sharing_clicked.connect(lambda: selected.append(True))

        nav._on_sharing()

        self.assertEqual(nav.current_page(), nav.PAGE_SHARING)
        self.assertEqual(selected, [True])
        self.app.processEvents()
        nav.close()

    def test_nav_button_restyles_when_theme_color_changes(self):
        """主题颜色切换后，选中态不变的导航按钮也要立即重算背景/图标。"""
        from src.gui.theme import get_theme_manager
        from src.models.settings import ThemeColor, ThemeMode
        from src.utils.theme_palette import current_colors

        mgr = get_theme_manager()
        mgr.set_theme(ThemeMode.DARK, ThemeColor.NONE)
        nav = StickyNav()
        btn = nav.tasks_btn  # 默认选中
        self.assertTrue(btn._selected)

        try:
            mgr.set_theme(ThemeMode.DARK, ThemeColor.YING)
            self.assertIn(current_colors()["selection"], btn.styleSheet())

            mgr.set_theme(ThemeMode.DARK, ThemeColor.CORAL)
            self.assertIn(current_colors()["selection"], btn.styleSheet())
        finally:
            mgr.set_theme(ThemeMode.DARK, ThemeColor.NONE)
            self.app.processEvents()
            nav.close()

    def test_sticky_minichrome_refreshes_content_background_on_theme_change(self):
        """迷你模式下切换主题颜色，内容区背景也要立即跟随，不能等悬停。"""
        from src.gui.theme import get_theme_manager
        from src.models.settings import ThemeColor, ThemeMode
        from src.utils.theme_palette import current_colors

        mgr = get_theme_manager()
        mgr.set_theme(ThemeMode.DARK, ThemeColor.NONE)
        win = StickyWindow(_TaskControllerStub(), GlobalSettings())
        try:
            win._on_toggle_mini_mode()
            mgr.set_theme(ThemeMode.DARK, ThemeColor.YING)
            self.app.processEvents()

            expect = current_colors()["sidebar"]
            self.assertIn(expect, win._content_frame.styleSheet())
            # 迷你模式容器保持透明背景
            self.assertIn("transparent", win._container.styleSheet())
        finally:
            mgr.set_theme(ThemeMode.DARK, ThemeColor.NONE)
            win._perf_monitor.stop()
            self.app.processEvents()
            win.close()

    def test_sticky_window_fits_five_rows_of_four_tasks(self):
        with patch(
                "src.gui.sticky.perf_monitor.PerfMonitor._rebuild_drive_mapping"
        ), patch("src.gui.sticky.sticky_window.PerfMonitor.start"):
            win = StickyWindow(_TaskControllerStub(), GlobalSettings())
        try:
            win._task_controller.tasks = {
                f"task-{index}": SimpleNamespace(
                    config=SimpleNamespace(task_name=f"Task {index}",
                                           group_id="group"),
                    status=TaskStatus.COUNTDOWN,
                    current_run_total_modules=0,
                    current_run_modules_done=0,
                    total_folders=0,
                    processed_folders=0,
                    start_time=None,
                    end_time=None,
                    countdown_remaining=0,
                )
                for index in range(21)
            }
            win.show()
            win._tasks_view._refresh()
            self.app.processEvents()

            self.assertEqual(win.size().width(), StickyWindow.WINDOW_W)
            self.assertEqual(win.size().height(), StickyWindow.WINDOW_H)
            self.assertEqual(win._tasks_view._scroll_area.width(),
                             TasksView.MIN_WIDTH)
            self.assertEqual(
                win._tasks_view._scroll_area.viewport().width(),
                TasksView.MIN_WIDTH)
            self.assertEqual(
                win._tasks_view._scrollbar.parentWidget(),
                win._tasks_view._scroll_area.viewport())
            self.assertEqual(
                win._tasks_view._scrollbar.geometry().right(),
                win._tasks_view._scroll_area.viewport().width() - 1)
            self.assertEqual(
                win._tasks_view._scroll_area.verticalScrollBar().maximum(),
                TasksView.SCROLL_STEP)
        finally:
            win._perf_monitor.stop()
            win.close()
            win.deleteLater()
            self.app.processEvents()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_global_settings_sidebar_does_not_show_data_sharing(self):
        sidebar = SidebarWidget(_TaskControllerStub())

        item_ids = [
            item.property("item_id") for item in sidebar.settings_items
        ]

        self.assertNotIn("sharing", item_ids)
        self.assertEqual(
            item_ids,
            ["theme", "startup", "language", "schedule", "taskmanager",
             "advanced"],
        )
        sidebar.close()

    def test_new_task_excludes_empty_folders_by_default(self):
        task_controller = _TaskControllerStub()
        task_controller._save_groups = lambda: None
        created_configs = []
        task_controller.add_task = lambda config, group_id=None: (
            created_configs.append(config) or "new-task")
        sidebar = SidebarWidget(task_controller)
        sidebar._next_default_task_name = lambda: "New Task"
        sidebar._select_task_item = lambda _task_id: None
        sidebar._update_all_group_dots = lambda: None

        try:
            with patch(
                    "src.gui.sidebar.sidebar_widget.ModuleRegistry"
            ) as registry_class:
                registry_class.return_value.modules.return_value = []
                sidebar._on_add_clicked()

            self.assertEqual(len(created_configs), 1)
            self.assertTrue(created_configs[0].exclude_empty_folders)
        finally:
            sidebar.close()

    def test_sticky_settings_save_lan_sharing_configuration(self):
        task_controller = _TaskControllerStub()
        task_controller.tasks["task-1"] = SimpleNamespace(
            config=SimpleNamespace(task_name="Daily backup"))
        settings = GlobalSettings(
            web_data_sharing_enabled=True,
            web_data_sharing_port=8765,
            web_data_sharing_name="test-node",
            web_data_sharing_task_id="task-1",
            web_data_sharing_drive="sticky",
            web_data_sharing_secret="shared-secret-123",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "settings.json"
            with patch(
                    "src.gui.sticky.sticky_settings_view.get_config_path",
                    return_value=config_path):
                view = StickySettingsView(
                    settings, task_controller=task_controller)
                self.assertEqual(view.sharing_task_combo.count(), 2)
                self.assertIsInstance(view.sharing_task_combo, NoWheelComboBox)
                self.assertEqual(view.sharing_task_combo.itemText(0), "不共享")
                self.assertEqual(
                    view.sharing_task_combo.itemText(1), "Daily backup")
                self.assertEqual(
                    view.sharing_task_combo.currentData(), "task-1")
                self.assertIsInstance(view.sharing_drive_combo,
                                      NoWheelComboBox)
                self.assertEqual(
                    view.sharing_drive_combo.itemText(0), "同𐓏硬盘容量")
                expected_network_ip = (
                    view.sharing_network_combo.currentData())
                view._save_settings()

            with config_path.open(encoding="utf-8") as config_file:
                saved = json.load(config_file)
            self.assertTrue(saved["web_data_sharing_enabled"])
            self.assertEqual(saved["web_data_sharing_port"], 8765)
            self.assertEqual(saved["web_data_sharing_name"], "test-node")
            self.assertEqual(saved["web_data_sharing_task_id"], "task-1")
            self.assertNotIn("web_data_sharing_limagito", saved)
            self.assertEqual(saved["web_data_sharing_drive"], "sticky")
            self.assertEqual(saved["web_data_sharing_network_ip"],
                             expected_network_ip)
            self.assertEqual(saved["web_data_sharing_secret"],
                             "shared-secret-123")
            view.close()

    def test_network_selection_falls_back_and_disabled_labels_are_greyed(self):
        network = SharingNetwork(
            "Ethernet", "192.168.25.10", "192.168.25.255")
        settings = GlobalSettings(
            web_data_sharing_network_ip="10.0.0.99",
            web_data_sharing_secret="shared-secret-123",
        )
        with patch(
                "src.gui.sticky.sticky_settings_view."
                "available_sharing_networks",
                return_value=[network]):
            view = StickySettingsView(settings)

        self.assertEqual(view.sharing_network_combo.count(), 1)
        self.assertEqual(view.sharing_network_combo.currentData(),
                         network.address)
        self.assertEqual(settings.web_data_sharing_network_ip,
                         network.address)
        self.assertFalse(view.sharing_network_label.isEnabled())
        self.assertFalse(view.sharing_name_label.isEnabled())
        self.assertFalse(view.sharing_name_edit.isEnabled())
        self.assertTrue(view.sharing_port_label.isEnabled())
        self.assertTrue(view.sharing_port_spin.isEnabled())
        self.assertTrue(view.sharing_secret_label.isEnabled())
        self.assertTrue(view.sharing_secret_edit.isEnabled())

        view._set_sharing_controls_enabled(True)
        self.assertTrue(view.sharing_network_label.isEnabled())
        self.assertTrue(view.sharing_name_label.isEnabled())
        self.assertTrue(view.sharing_name_edit.isEnabled())
        view.close()

    def test_shared_task_options_follow_task_renames(self):
        task_controller = _TaskControllerStub()
        task_controller.tasks["task-1"] = SimpleNamespace(
            config=SimpleNamespace(task_name="Before"))
        settings = GlobalSettings(web_data_sharing_task_id="task-1")
        view = StickySettingsView(
            settings, task_controller=task_controller)

        task_controller.tasks["task-1"].config.task_name = "After"
        task_controller.task_settings_updated.emit("task-1")

        self.assertEqual(view.sharing_task_combo.currentData(), "task-1")
        self.assertEqual(view.sharing_task_combo.currentText(), "After")
        view.close()

    def test_invalid_password_is_cleared_without_blocking_settings(self):
        settings = GlobalSettings(
            web_data_sharing_enabled=True,
            web_data_sharing_secret="shared-secret-123",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "settings.json"
            with patch(
                    "src.gui.sticky.sticky_settings_view.get_config_path",
                    return_value=config_path):
                view = StickySettingsView(settings)
                view.sharing_secret_edit.setText("short")
                view.sharing_secret_edit.editingFinished.emit()
                view.sharing_port_spin.setValue(8766)

            self.assertFalse(settings.web_data_sharing_enabled)
            self.assertEqual(view.sharing_secret_edit.text(), "")
            self.assertEqual(settings.web_data_sharing_secret, "")
            self.assertEqual(settings.web_data_sharing_port, 8766)
            self.assertIn("共享口令需要大于等于12字符",
                          view.sharing_info_label.text())
            self.assertFalse(hasattr(view, "sharing_secret_hint_label"))
            self.assertFalse(view.sharing_enabled_check.isEnabled())
            self.assertIn("#d4ac0d", view.sharing_info_label.styleSheet())
            for step in range(6):
                view._sharing_info_flash_timer.stop()
                view._flash_sharing_info_label()
                expected_color = "#e74c3c" if step % 2 == 0 else "#d4ac0d"
                self.assertIn(expected_color,
                              view.sharing_info_label.styleSheet())
            self.assertEqual(view._sharing_info_flash_step, 6)
            view.close()

    def test_empty_password_is_cleared_and_disables_sharing(self):
        settings = GlobalSettings(
            web_data_sharing_enabled=True,
            web_data_sharing_secret="",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "settings.json"
            with patch(
                    "src.gui.sticky.sticky_settings_view.get_config_path",
                    return_value=config_path):
                view = StickySettingsView(settings)
                view.sharing_secret_edit.setText("short")
                view.sharing_secret_edit.editingFinished.emit()

            self.assertFalse(settings.web_data_sharing_enabled)
            self.assertEqual(view.sharing_secret_edit.text(), "")
            self.assertEqual(settings.web_data_sharing_secret, "")
            self.assertIn("共享口令需要大于等于12字符",
                          view.sharing_info_label.text())
            self.assertFalse(view.sharing_enabled_check.isEnabled())
            view.close()

    def test_sharing_cannot_be_enabled_until_password_has_12_characters(
            self):
        settings = GlobalSettings(web_data_sharing_secret="")
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "settings.json"
            with patch(
                    "src.gui.sticky.sticky_settings_view.get_config_path",
                    return_value=config_path):
                view = StickySettingsView(settings)
                self.assertFalse(view.sharing_enabled_check.isEnabled())
                self.assertFalse(view.sharing_enabled_check.isChecked())

                view.sharing_secret_edit.setText("123456789012")
                view.sharing_secret_edit.editingFinished.emit()
                self.assertTrue(view.sharing_enabled_check.isEnabled())
                view.sharing_enabled_check.setChecked(True)

            self.assertTrue(settings.web_data_sharing_enabled)
            self.assertTrue(view.sharing_name_edit.isEnabled())
            view.close()

    def test_sharing_labels_use_updated_names(self):
        view = StickySettingsView(GlobalSettings())

        self.assertEqual(view.sharing_enabled_check.text(), "启用本机数据分享")
        self.assertEqual(view.sharing_network_label.text(), "分享网段:")
        self.assertEqual(view.sharing_name_label.text(), "分享名称:")
        self.assertEqual(view.sharing_task_label.text(), "任务状态:")
        self.assertEqual(view.sharing_drive_label.text(), "硬盘容量:")
        view.close()

    def test_sticky_sharing_inputs_render_borders(self):
        settings = GlobalSettings(
            web_data_sharing_enabled=True,
            web_data_sharing_secret="shared-secret-123")
        network = SharingNetwork(
            "Ethernet", "192.168.25.10", "192.168.25.255")
        with patch(
                "src.gui.sticky.sticky_settings_view."
                "available_sharing_networks",
                return_value=[network]):
            view = StickySettingsView(settings)
        try:
            view.show()
            self.app.processEvents()
            inputs = (
                view.sharing_secret_edit,
                view.sharing_network_combo,
                view.sharing_port_spin,
                view.sharing_name_edit,
                view.sharing_task_combo,
                view.sharing_drive_combo,
            )
            for control in inputs:
                image = control.grab().toImage()
                x = image.width() // 2
                self.assertNotEqual(
                    image.pixelColor(x, 0), image.pixelColor(x, 2))
        finally:
            view.close()
            view.deleteLater()
            QCoreApplication.sendPostedEvents(view, QEvent.DeferredDelete)
            self.app.processEvents()

    def test_disk_bars_share_the_largest_capacity_scale(self):
        service = LanSharingService()
        view = SharingView(service)
        tebibyte = 1024 ** 4
        view._set_peers({
            "small-disk": {
                "name": "Small",
                "cpu_percent": 20,
                "memory_percent": 40,
                "drives": [
                    {"device": "C:", "total": tebibyte,
                     "used": tebibyte // 2},
                    {"device": "E:", "total": 3 * tebibyte // 2,
                     "used": tebibyte},
                ],
                "received_at": time.time(),
                "task_status": TaskStatus.RUNNING.value,
            },
            "large-disk": {
                "name": "Large",
                "cpu_percent": 30,
                "memory_percent": 50,
                "drives": [{"device": "D:", "total": 2 * tebibyte,
                            "used": tebibyte}],
                "received_at": time.time(),
                "task_status": TaskStatus.IDLE.value,
            },
        })

        row = view._rows["small-disk"]
        expected_axis_max = 3000 * 1024 ** 3
        self.assertEqual(view._disk_axis._max_capacity, expected_axis_max)
        self.assertEqual(len(row._disk_rows), 2)
        self.assertEqual(row._disk_rows[0]._drive_label.text(), "C:")
        self.assertEqual(row._disk_rows[1]._drive_label.text(), "E:")
        self.assertEqual(row._disk_rows[0]._bar._total, tebibyte)
        self.assertEqual(row._disk_rows[0]._bar._used, tebibyte // 2)
        self.assertEqual(row._disk_rows[0]._bar._max_capacity,
                         expected_axis_max)
        self.assertFalse(row._usage_row._task_status_dot.isHidden())
        self.assertEqual(row._usage_row._task_status_dot.width(), 12)
        self.assertFalse(hasattr(row._disk_rows[0], "_task_status_dot"))
        self.assertEqual(view.layout().count(), 2)
        self.assertIs(row.layout().itemAt(0).widget(), row._name)
        self.assertIs(row.layout().itemAt(1).layout(), row._metrics_layout)

        view.resize(340, 520)
        view.show()
        self.app.processEvents()
        usage_left = row._usage_row._bar.mapTo(row, QPoint(0, 0)).x()
        disk_left = row._disk_rows[0]._bar.mapTo(row, QPoint(0, 0)).x()
        self.assertEqual(usage_left, disk_left + 8)
        self.assertEqual(
            row._usage_row._bar.width(),
            row._disk_rows[0]._bar.width() - 18,
        )

        view.close()
        service.deleteLater()

    def test_remote_task_status_dot_matches_main_status_style_and_blink(self):
        row = UsageMetricRow()
        row.set_task_status(TaskStatus.QUEUED.value)
        self.assertEqual(row._task_status_dot.text(), "◉")
        self.assertIn(TaskStatus.QUEUED.dot_color(),
                      row._task_status_dot.styleSheet())
        self.assertEqual(row._status_blink_timer.interval(), 400)

        row.set_task_status(TaskStatus.RUNNING.value)
        self.assertEqual(row._task_status_dot.text(), "●")
        self.assertIn(TaskStatus.RUNNING.dot_color(),
                      row._task_status_dot.styleSheet())
        self.assertEqual(row._status_blink_timer.interval(), 800)

        row.set_task_status(None)
        self.assertTrue(row._task_status_dot.isHidden())

    def test_disk_usage_colors_follow_requested_percent_ranges(self):
        self.assertEqual(DiskCapacityBar._usage_color(29.9), "#588c7f")
        self.assertEqual(DiskCapacityBar._usage_color(30), "#acbd89")
        self.assertEqual(DiskCapacityBar._usage_color(55), "#acbd89")
        self.assertEqual(DiskCapacityBar._usage_color(75), "#f2b576")
        self.assertEqual(DiskCapacityBar._usage_color(90), "#dc6b5b")
        self.assertEqual(DiskCapacityBar._usage_color(90.1), "#934948")

    def test_lower_usage_is_drawn_in_front_on_shared_bar(self):
        bar = UsageBar()
        bar.resize(100, 7)
        bar.set_values(20, 40)
        image = QImage(bar.size(), QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        bar.render(image)

        self.assertEqual(image.pixelColor(10, 3), QColor("#ff922b"))
        self.assertEqual(image.pixelColor(30, 3), QColor("#9b5cfa"))
        self.assertEqual(image.pixelColor(60, 3), QColor("#8e8e8e"))

    def test_disk_axis_formats_midpoint_in_maximum_drive_unit(self):
        self.assertEqual(DiskCapacityAxis._format_gb_short(0), "0M")
        self.assertEqual(DiskCapacityAxis._format_gb_short(500), "500G")
        self.assertEqual(DiskCapacityAxis._format_gb_short(1000), "1.0T")
        self.assertEqual(DiskCapacityAxis._format_gb_short(1500), "1.5T")
        self.assertEqual(DiskCapacityAxis._format_gb_short(2000), "2.0T")

    def test_title_bar_tracks_the_selected_content_page(self):
        class TitleTarget:
            def __init__(self):
                self._title_label = QLabel()

            @staticmethod
            def tr(text):
                return text

        target = TitleTarget()
        expected = (
            "任务状态总览",
            "系统实时性能",
            "硬盘容量监测",
            "局域数据共享",
            "悬浮窗设置",
        )
        for index, title in enumerate(expected):
            StickyWindow._update_title_for_page(target, index)
            self.assertEqual(target._title_label.text(), title)


if __name__ == "__main__":
    unittest.main()
