# src/gui/sticky/sticky_settings_view.py
"""
悬浮窗设置面板 - 硬盘选择(多选) / 网络接口(多选) / 完成保留时间
"""

import os
import json
import ipaddress
import socket

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QFrame, QScrollArea,
                               QSlider, QApplication, QRadioButton,
                               QButtonGroup, QLineEdit)
from PySide6.QtCore import Qt, Signal, QEvent, QTimer
from PySide6.QtGui import QFontMetrics

from ..widgets.checkbox import SVGCheckBox
from ..widgets.spinbox import NoWheelComboBox, NoWheelSpinBox
from ...network.lan_sharing import available_sharing_networks
from ...utils.path_utils import get_config_path

DISK_BTN_W = 60
NET_BTN_W = 100
DRIVE_BTN_W = 60
BTN_H = 26


def scan_disks():
    import psutil
    disks = []
    seen = set()
    for part in psutil.disk_partitions():
        mount = part.mountpoint.rstrip("\\/")
        if mount and mount not in seen:
            seen.add(mount)
            try:
                usage = psutil.disk_usage(mount)
                display = f"{mount} {usage.percent:.0f}%"
            except Exception:
                display = mount
            disks.append({'mount': mount, 'display': display})
    if not disks:
        disks.append({'mount': "", 'display': "系统盘"})
    return disks


def scan_net_interfaces():
    import psutil
    ifaces = []
    addresses = psutil.net_if_addrs()
    interface_stats = psutil.net_if_stats()
    for name, addrs in addresses.items():
        stats = interface_stats.get(name)
        if stats is None or not stats.isup:
            continue

        usable_addresses = []
        for address in addrs:
            if address.family not in (socket.AF_INET, socket.AF_INET6):
                continue
            ip = ipaddress.ip_address(address.address.split("%", 1)[0])
            if not (ip.is_loopback or ip.is_link_local or ip.is_unspecified
                    or ip.is_multicast):
                usable_addresses.append(address)
        if not usable_addresses:
            continue

        ipv4 = next((a.address for a in usable_addresses
                     if a.family == socket.AF_INET), "")
        ifaces.append({
            'name': name,
            'display': name,
            'ipv4': ipv4,
        })
    return ifaces


def scan_drives():
    import psutil
    drives = []
    seen = set()
    for part in psutil.disk_partitions(all=False):
        mount = part.mountpoint.rstrip("\\/")
        if not mount or mount in seen:
            continue
        seen.add(mount)
        try:
            usage = psutil.disk_usage(mount)
            gb = usage.total / (1024**3)
            if gb >= 1024:
                size_str = f"{gb / 1024:.1f}T"
            else:
                size_str = f"{gb:.0f}G"
            display = f"{mount} {size_str}"
        except Exception:
            display = mount
        drives.append({'mount': mount, 'display': display})
    return drives


class StickySettingsView(QWidget):
    """悬浮窗设置视图"""

    settings_changed = Signal()

    def __init__(self, global_settings, parent=None, task_controller=None):
        super().__init__(parent)
        self._gs = global_settings
        self._task_controller = task_controller
        self._sharing_controls_ready = False
        self._is_dark = True
        self._disk_btns = []
        self._net_btns = []
        self._drive_btns = []
        self._section_separators = []

        self._sanitize_config()
        self._setup_ui()

        from ..theme import get_theme_manager
        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _sanitize_config(self):
        real_disks = {d['mount'] for d in scan_disks() if d['mount']}
        real_nets = {n['name'] for n in scan_net_interfaces() if n['name']}
        real_drives = {d['mount'] for d in scan_drives() if d['mount']}

        old_disks = list(self._gs.sticky_disk_paths or [])
        old_nets = list(self._gs.sticky_net_interfaces or [])
        old_drives = list(self._gs.sticky_drives_enabled or [])

        new_disks = [p for p in old_disks if p in real_disks]
        new_nets = [n for n in old_nets if n in real_nets]
        new_drives = [d for d in old_drives if d in real_drives]

        changed = False
        if new_disks != old_disks:
            self._gs.sticky_disk_paths = new_disks
            changed = True
        if new_nets != old_nets:
            self._gs.sticky_net_interfaces = new_nets
            changed = True
        if new_drives != old_drives:
            self._gs.sticky_drives_enabled = new_drives
            changed = True

        if changed:
            self._save_settings()

    def _setup_ui(self):
        self.setStyleSheet("background-color: transparent;")
        self._scroll = QScrollArea()
        self._scroll.setObjectName("sticky_scroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.viewport().installEventFilter(self)

        container = QWidget()
        container.setMaximumWidth(300)
        self._scroll.setWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        layout.addWidget(self._build_section_title(self.tr("任务面板")))

        linger_row = QHBoxLayout()
        linger_label = QLabel(self.tr("完成/终止任务保留时间"))
        self.linger_spin = QSpinBox()
        self.linger_spin.setRange(5, 600)
        self.linger_spin.setSuffix(self.tr(" 秒"))
        self.linger_spin.setValue(self._gs.sticky_completed_linger or 60)
        self.linger_spin.valueChanged.connect(self._on_linger_changed)
        linger_row.addWidget(linger_label, 1)
        linger_row.addWidget(self.linger_spin)
        layout.addLayout(linger_row)

        layout.addWidget(self._build_separator())
        layout.addWidget(self._build_section_title(self.tr("性能监控")))

        disk_label = QLabel(self.tr("硬盘(多选)"))
        disk_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(disk_label)

        disks = scan_disks()
        self._add_button_grid(layout, disks, 4, self._disk_btns, "disk_opt",
                              DISK_BTN_W, self._select_disk)

        self._disk_status = QLabel()
        self._disk_status.setStyleSheet("font-size: 10px;")
        layout.addWidget(self._disk_status)

        mode_desc = QLabel(self.tr("选择性能面板中硬盘指标的显示方式"))
        mode_desc.setStyleSheet("font-size: 10px;")
        layout.addWidget(mode_desc)

        self._disk_mode_btns = {}
        self._disk_mode_group = QButtonGroup(self)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        mode_row.setContentsMargins(0, 0, 0, 0)

        self._disk_mode_btns['capacity'] = QRadioButton(self.tr("容量"))
        self._disk_mode_btns['speed'] = QRadioButton(self.tr("读写速度"))
        self._disk_mode_btns['busy'] = QRadioButton(self.tr("运行占用"))

        for key in ('capacity', 'speed', 'busy'):
            btn = self._disk_mode_btns[key]
            btn.setObjectName("disk_mode_opt")
            self._disk_mode_group.addButton(btn)
            mode_row.addWidget(btn)
            btn.toggled.connect(lambda checked, k=key: self.
                                _on_disk_mode_changed(k) if checked else None)

        mode_row.addStretch()
        layout.addLayout(mode_row)

        mode_hint = QLabel(self.tr("容量=存储空间占用率, 速度=读写MB/s, 占用=磁盘忙碌时间%"))
        mode_hint.setStyleSheet("font-size: 9px; padding-left: 2px;")
        mode_hint.setWordWrap(True)
        layout.addWidget(mode_hint)

        current_mode = self._gs.sticky_disk_mode or "capacity"
        if current_mode in self._disk_mode_btns:
            self._disk_mode_btns[current_mode].setChecked(True)

        net_label = QLabel(self.tr("网卡(多选)"))
        net_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(net_label)

        nets = scan_net_interfaces()
        self._add_button_grid(layout,
                              nets,
                              2,
                              self._net_btns,
                              "net_opt",
                              NET_BTN_W,
                              self._select_net,
                              show_sub=True)

        layout.addWidget(self._build_separator())
        layout.addWidget(self._build_section_title(self.tr("硬盘容量")))

        drive_label = QLabel(self.tr("显示哪些硬盘"))
        drive_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(drive_label)

        drives = scan_drives()
        self._add_button_grid(layout, drives, 3, self._drive_btns, "drive_opt",
                              DRIVE_BTN_W, self._select_drive)

        layout.addWidget(self._build_separator())
        self.sharing_title_label = self._build_section_title(
            self.tr("数据共享"))
        layout.addWidget(self.sharing_title_label)
        self._build_sharing_settings(layout)

        layout.addWidget(self._build_separator())
        layout.addWidget(self._build_section_title(self.tr("迷你模式")))

        opacity_row = QHBoxLayout()
        opacity_label = QLabel(self.tr("模式透明度"))
        opacity_row.addWidget(opacity_label)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(20, 100)
        self.opacity_slider.setValue(
            int((self._gs.sticky_mini_opacity or 1.0) * 100))
        self.opacity_slider.setMaximumWidth(140)
        self.opacity_slider.setToolTip(self.tr("20% = 最低可见, 100% = 完全可见 (默认)"))
        self.opacity_value = QLabel(f"{self.opacity_slider.value()}%")
        self.opacity_value.setMinimumWidth(40)
        self.opacity_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.opacity_slider.valueChanged.connect(self._on_mini_opacity_changed)
        opacity_row.addWidget(self.opacity_slider, 1)
        opacity_row.addWidget(self.opacity_value)
        layout.addLayout(opacity_row)

        layout.addStretch()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._scroll)

        self._sync_selection_state()
        self._update_disk_status()
        self._apply_btn_styles()

    def _build_sharing_settings(self, layout):
        self.sharing_info_label = QLabel(
            self.tr(
                "共享口令需要大于等于12字符。启用数据共享必须填写共享口令；"
                "端口与口令必须与其他电脑一致，用于数据加密传输："
                "口令明文存储在本机设置中，设置保存后立即生效，"
                "关闭分享后仍然保持接收。"))
        self.sharing_info_label.setStyleSheet(
            "color: #d4ac0d; font-size: 10px; padding: 2px 0;")
        self.sharing_info_label.setWordWrap(True)
        layout.addWidget(self.sharing_info_label)

        secret_row = QHBoxLayout()
        self.sharing_secret_label = QLabel(self.tr("共享口令:"))
        secret_row.addWidget(self.sharing_secret_label)
        self.sharing_secret_edit = QLineEdit(
            self._gs.web_data_sharing_secret or "")
        self.sharing_secret_edit.setEchoMode(QLineEdit.Password)
        self.sharing_secret_edit.setMaxLength(1024)
        self.sharing_secret_edit.setPlaceholderText(
            self.tr("共享口令需要大于等于12字符"))
        self.sharing_secret_edit.editingFinished.connect(
            self._on_sharing_secret_editing_finished)
        secret_row.addWidget(self.sharing_secret_edit, 1)
        layout.addLayout(secret_row)

        self._sharing_info_flash_timer = QTimer(self)
        self._sharing_info_flash_timer.setSingleShot(True)
        self._sharing_info_flash_timer.timeout.connect(
            self._flash_sharing_info_label)
        self._sharing_info_flash_step = 0

        port_row = QHBoxLayout()
        self.sharing_port_label = QLabel(self.tr("共享端口:"))
        port_row.addWidget(self.sharing_port_label)
        self.sharing_port_spin = NoWheelSpinBox()
        self.sharing_port_spin.setRange(1024, 65535)
        self.sharing_port_spin.setValue(
            self._gs.web_data_sharing_port or 8765)
        self.sharing_port_spin.setFixedWidth(100)
        self.sharing_port_spin.valueChanged.connect(
            self._on_sharing_settings_changed)
        port_row.addWidget(self.sharing_port_spin)
        port_row.addStretch(1)
        layout.addLayout(port_row)

        self.sharing_status_label = QLabel()
        self.sharing_status_label.setWordWrap(True)
        layout.addWidget(self.sharing_status_label)

        secret = self._gs.web_data_sharing_secret or ""
        secret_is_valid = len(secret) >= 12
        self.sharing_enabled_check = SVGCheckBox(
            self.tr("启用本机数据分享"))
        self.sharing_enabled_check.setChecked(
            self._gs.web_data_sharing_enabled and secret_is_valid)
        self.sharing_enabled_check.setEnabled(secret_is_valid)
        if not secret_is_valid:
            self._gs.web_data_sharing_enabled = False
        self.sharing_enabled_check.toggled.connect(
            self._on_sharing_enabled_toggled)
        layout.addWidget(self.sharing_enabled_check)

        network_row = QHBoxLayout()
        self.sharing_network_label = QLabel(self.tr("分享网段:"))
        network_row.addWidget(self.sharing_network_label)
        self.sharing_network_combo = NoWheelComboBox()
        networks = available_sharing_networks()
        self._sharing_network_options_available = bool(networks)
        for network in networks:
            self.sharing_network_combo.addItem(
                f"{network.name} ({network.address})", network.address)
        if not networks:
            self.sharing_network_combo.addItem(
                self.tr("无可用 IPv4 地址"), "")
        saved_network_ip = self._gs.web_data_sharing_network_ip or ""
        network_index = self.sharing_network_combo.findData(saved_network_ip)
        if network_index < 0:
            network_index = 0
            self._gs.web_data_sharing_network_ip = (
                self.sharing_network_combo.itemData(network_index) or "")
        self.sharing_network_combo.setCurrentIndex(network_index)
        self.sharing_network_combo.currentIndexChanged.connect(
            self._on_sharing_settings_changed)
        network_row.addWidget(self.sharing_network_combo, 1)
        layout.addLayout(network_row)

        name_row = QHBoxLayout()
        self.sharing_name_label = QLabel(self.tr("分享名称:"))
        name_row.addWidget(self.sharing_name_label)
        self.sharing_name_edit = QLineEdit(
            self._gs.web_data_sharing_name or "")
        self.sharing_name_edit.setPlaceholderText(
            self.tr("留空使用电脑名称"))
        self.sharing_name_edit.editingFinished.connect(
            self._on_sharing_settings_changed)
        name_row.addWidget(self.sharing_name_edit, 1)
        layout.addLayout(name_row)

        task_status_row = QHBoxLayout()
        self.sharing_task_label = QLabel(self.tr("任务状态:"))
        task_status_row.addWidget(self.sharing_task_label)
        self.sharing_task_combo = NoWheelComboBox()
        self._refresh_sharing_task_options()
        self.sharing_task_combo.currentIndexChanged.connect(
            self._on_sharing_settings_changed)
        task_status_row.addWidget(self.sharing_task_combo, 1)
        layout.addLayout(task_status_row)

        drive_row = QHBoxLayout()
        self.sharing_drive_label = QLabel(self.tr("硬盘容量:"))
        drive_row.addWidget(self.sharing_drive_label)
        self.sharing_drive_combo = NoWheelComboBox()
        self.sharing_drive_combo.addItem(
            self.tr("同𐓏硬盘容量"), "sticky")
        for drive in scan_drives():
            self.sharing_drive_combo.addItem(
                drive["mount"], drive["mount"])
        drive_index = self.sharing_drive_combo.findData(
            self._gs.web_data_sharing_drive)
        if drive_index < 0:
            drive_index = 1 if self.sharing_drive_combo.count() > 1 else 0
            self._gs.web_data_sharing_drive = (
                self.sharing_drive_combo.itemData(drive_index) or "sticky")
        self.sharing_drive_combo.setCurrentIndex(drive_index)
        self.sharing_drive_combo.currentIndexChanged.connect(
            self._on_sharing_settings_changed)
        drive_row.addWidget(self.sharing_drive_combo, 1)
        layout.addLayout(drive_row)

        self._set_sharing_controls_enabled(
            self.sharing_enabled_check.isChecked())
        self._sharing_controls_ready = True
        if self._task_controller is not None:
            self._task_controller.task_added.connect(
                self._refresh_sharing_task_options)
            self._task_controller.task_removed.connect(
                self._refresh_sharing_task_options)
            self._task_controller.task_settings_updated.connect(
                self._refresh_sharing_task_options)

    def _refresh_sharing_task_options(self, *_):
        selected_task_id = self._gs.web_data_sharing_task_id or ""
        self.sharing_task_combo.blockSignals(True)
        self.sharing_task_combo.clear()
        self.sharing_task_combo.addItem(self.tr("不共享"), "")
        tasks = (self._task_controller.get_all_tasks()
                 if self._task_controller is not None else {})
        for task_id, task in tasks.items():
            self.sharing_task_combo.addItem(task.config.task_name, task_id)
        selected_index = self.sharing_task_combo.findData(selected_task_id)
        if selected_index < 0:
            self.sharing_task_combo.setCurrentIndex(0)
            self._gs.web_data_sharing_task_id = ""
        else:
            self.sharing_task_combo.setCurrentIndex(selected_index)
        self.sharing_task_combo.blockSignals(False)
        if (self._sharing_controls_ready
                and selected_task_id
                and selected_index < 0):
            self._on_sharing_settings_changed()

    def _on_sharing_enabled_toggled(self, checked):
        secret = self.sharing_secret_edit.text()
        if checked and len(secret) < 12:
            self.sharing_secret_edit.clear()
            self.sharing_enabled_check.blockSignals(True)
            self.sharing_enabled_check.setChecked(False)
            self.sharing_enabled_check.setEnabled(False)
            self.sharing_enabled_check.blockSignals(False)
            self._set_sharing_controls_enabled(False)
            self._start_sharing_info_flash()
            self._on_sharing_settings_changed()
            return
        self._set_sharing_controls_enabled(checked)
        self._on_sharing_settings_changed()

    def _on_sharing_secret_editing_finished(self):
        secret = self.sharing_secret_edit.text()
        saved_secret = self._gs.web_data_sharing_secret or ""
        if len(secret) < 12:
            if secret or saved_secret or self.sharing_enabled_check.isChecked():
                self.sharing_secret_edit.clear()
                self.sharing_enabled_check.blockSignals(True)
                self.sharing_enabled_check.setChecked(False)
                self.sharing_enabled_check.setEnabled(False)
                self.sharing_enabled_check.blockSignals(False)
                self._set_sharing_controls_enabled(False)
                self._start_sharing_info_flash()
                self._on_sharing_settings_changed()
            return
        self.sharing_enabled_check.setEnabled(True)
        self._reset_sharing_info_style()
        self._on_sharing_settings_changed()

    def _start_sharing_info_flash(self):
        self._sharing_info_flash_timer.stop()
        self._sharing_info_flash_step = 0
        self._reset_sharing_info_style()
        self._sharing_info_flash_timer.start(250)

    def _flash_sharing_info_label(self):
        if self._sharing_info_flash_step >= 6:
            return
        color = ("#e74c3c"
                 if self._sharing_info_flash_step % 2 == 0
                 else "#d4ac0d")
        self._set_sharing_info_color(color)
        self._sharing_info_flash_step += 1
        if self._sharing_info_flash_step < 6:
            self._sharing_info_flash_timer.start(250)

    def _set_sharing_info_color(self, color):
        self.sharing_info_label.setStyleSheet(
            f"color: {color}; font-size: 10px; padding: 2px 0;")

    def _reset_sharing_info_style(self):
        self._sharing_info_flash_timer.stop()
        self._set_sharing_info_color("#d4ac0d")

    def _set_sharing_controls_enabled(self, enabled):
        for control in (self.sharing_name_edit, self.sharing_task_combo,
                        self.sharing_drive_combo):
            control.setEnabled(enabled)
        self.sharing_network_combo.setEnabled(
            enabled and self._sharing_network_options_available)
        for label in (self.sharing_network_label, self.sharing_name_label,
                      self.sharing_task_label,
                      self.sharing_drive_label):
            label.setEnabled(enabled)

    def _on_sharing_settings_changed(self, *_):
        self._gs.web_data_sharing_enabled = (
            self.sharing_enabled_check.isChecked())
        self._gs.web_data_sharing_port = self.sharing_port_spin.value()
        self._gs.web_data_sharing_name = self.sharing_name_edit.text().strip()
        self._gs.web_data_sharing_task_id = (
            self.sharing_task_combo.currentData() or "")
        self._gs.web_data_sharing_drive = (
            self.sharing_drive_combo.currentData() or "sticky")
        self._gs.web_data_sharing_network_ip = (
            self.sharing_network_combo.currentData() or "")
        self._gs.web_data_sharing_secret = (
            self.sharing_secret_edit.text())
        self._save_settings()
        self.settings_changed.emit()

    def set_sharing_status(self, message, color="#e67e22"):
        self.sharing_status_label.setText(message)
        self.sharing_status_label.setStyleSheet(
            f"font-size: 10px; color: {color};")

    def _truncate_text(self, btn: QPushButton, full_text: str):
        fm = QFontMetrics(btn.font())
        avail = btn.width() - 14
        if avail <= 0:
            btn.setText(full_text)
            return
        elided = fm.elidedText(full_text, Qt.ElideRight, avail)
        btn.setText(elided)
        btn.setToolTip(full_text)

    def _add_button_grid(self,
                         parent_layout,
                         items,
                         per_row,
                         storage,
                         obj_name,
                         btn_w,
                         callback,
                         show_sub=False):
        count = len(items)
        for row_start in range(0, count, per_row):
            row = QHBoxLayout()
            row.setSpacing(6)
            row.setContentsMargins(0, 0, 0, 0)
            row_items = items[row_start:row_start + per_row]
            for item in row_items:
                full_text = item.get('display', '')
                btn = QPushButton(full_text)
                btn.setCheckable(True)
                btn.setObjectName(obj_name)
                btn.setFixedSize(btn_w, BTN_H)
                btn.setCursor(Qt.PointingHandCursor)
                key = item.get('mount') or item.get('name') or ""
                ipv4 = item.get('ipv4', '')
                btn.clicked.connect(lambda _=False, k=key: callback(k))
                btn.showEvent = lambda e, b=btn, t=full_text: self._truncate_text(
                    b, t)
                storage.append((btn, key, full_text, ipv4))

                if show_sub:
                    cell = QVBoxLayout()
                    cell.setSpacing(1)
                    cell.setContentsMargins(0, 0, 0, 0)
                    cell.addWidget(btn)
                    sub = QLabel(ipv4 or self.tr("无 IP"))
                    sub.setFixedWidth(btn_w)
                    sub.setAlignment(Qt.AlignCenter)
                    sub.setStyleSheet("font-size: 9px; color: #888;")
                    sub.setObjectName("net_ip")
                    cell.addWidget(sub)
                    wrapper = QWidget()
                    wrapper.setLayout(cell)
                    row.addWidget(wrapper)
                else:
                    row.addWidget(btn)
            row.addStretch()
            parent_layout.addLayout(row)

    def _build_section_title(self, text: str) -> QLabel:
        label = QLabel(f"𐓏 {text}")
        font = label.font()
        font.setBold(True)
        font.setPointSizeF(max(font.pointSizeF(), 11))
        label.setFont(font)
        label.setContentsMargins(0, 6, 0, 2)
        return label

    def _build_separator(self) -> QFrame:
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFixedHeight(1)
        separator.setObjectName("sticky_settings_separator")
        self._section_separators.append(separator)
        return separator

    def _select_disk(self, mount: str):
        paths = list(self._gs.sticky_disk_paths)
        if mount in paths:
            paths.remove(mount)
        else:
            paths.append(mount)
        self._gs.sticky_disk_paths = paths
        self._sync_selection_state()
        self._update_disk_status()
        self._save_settings()
        self.settings_changed.emit()

    def _select_net(self, name: str):
        if not name:
            return
        ifaces = list(self._gs.sticky_net_interfaces)
        if name in ifaces:
            ifaces.remove(name)
        else:
            ifaces.append(name)
        self._gs.sticky_net_interfaces = ifaces
        self._sync_selection_state()
        self._save_settings()
        self.settings_changed.emit()

    def _select_drive(self, mount: str):
        enabled = list(self._gs.sticky_drives_enabled)
        if mount in enabled:
            enabled.remove(mount)
        else:
            enabled.append(mount)
        self._gs.sticky_drives_enabled = enabled
        self._sync_selection_state()
        self._save_settings()
        self.settings_changed.emit()

    def _sync_selection_state(self):
        disk_set = set(self._gs.sticky_disk_paths)
        net_set = set(self._gs.sticky_net_interfaces)
        drive_set = set(self._gs.sticky_drives_enabled)
        drives_all_enabled = not self._gs.sticky_drives_enabled
        for btn, key, *_ in self._disk_btns:
            btn.setChecked(key in disk_set)
        for btn, key, *_ in self._net_btns:
            btn.setChecked(key in net_set)
        for btn, key, *_ in self._drive_btns:
            btn.setChecked(drives_all_enabled or key in drive_set)

    def _on_linger_changed(self, value: int):
        self._gs.sticky_completed_linger = value
        self._save_settings()
        self.settings_changed.emit()

    def _on_disk_mode_changed(self, mode: str):
        self._gs.sticky_disk_mode = mode
        self._save_settings()
        self.settings_changed.emit()

    def _on_mini_opacity_changed(self, value: int):
        self.opacity_value.setText(f"{value}%")
        self._gs.sticky_mini_opacity = value / 100.0
        self._save_settings()
        self.settings_changed.emit()

    def _update_disk_status(self):
        paths = [p for p in self._gs.sticky_disk_paths if p]
        if not paths:
            self._disk_status.setText(self.tr("默认：系统盘"))
            self._disk_status.setStyleSheet("font-size: 10px; color: #888;")
            return
        valid_count = sum(1 for p in paths if os.path.exists(p))
        total = len(paths)
        if valid_count == total:
            self._disk_status.setText(self.tr("✓ %d 个路径有效") % total)
            self._disk_status.setStyleSheet("font-size: 10px; color: #27ae60;")
        elif valid_count == 0:
            self._disk_status.setText(self.tr("✗ 所有路径不存在"))
            self._disk_status.setStyleSheet("font-size: 10px; color: #e74c3c;")
        else:
            self._disk_status.setText(
                self.tr("⚠ %d/%d 路径有效") % (valid_count, total))
            self._disk_status.setStyleSheet("font-size: 10px; color: #f39c12;")

    def _apply_btn_styles(self):
        from ..theme import get_theme_manager
        from ...utils.theme_palette import current_colors
        theme_manager = get_theme_manager()
        colors = current_colors()
        if self._is_dark:
            normal_bg = "#2c2c2c"
            normal_fg = "#cccccc"
            hover_bg = "#3c3c3c"
            checked_bg = colors["accent"]
            checked_fg = colors["primary_button_text"]
            border = "#3c3c3c"
            sub_fg = "#888888"
            separator = "#454545"
        else:
            normal_bg = "#f0f0f0"
            normal_fg = "#333333"
            hover_bg = "#e0e0e0"
            checked_bg = colors["accent"]
            checked_fg = colors["primary_button_text"]
            border = "#d0d0d0"
            sub_fg = "#999999"
            separator = "#d6d6d6"

        style = f"""
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
                background-color: {colors["base"]};
                color: {normal_fg};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 3px 6px;
            }}
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
            QDoubleSpinBox:focus {{
                border-color: {colors["accent"]};
            }}
            QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled,
            QDoubleSpinBox:disabled {{
                color: {colors["disabled_text"]};
                background-color: {colors["disabled_surface"]};
                border-color: {colors["soft_border"]};
            }}
            QFrame#sticky_settings_separator {{
                border: none;
                background-color: {separator};
                max-height: 1px;
            }}
            QPushButton#disk_opt, QPushButton#net_opt, QPushButton#drive_opt {{
                background-color: {normal_bg};
                color: {normal_fg};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 10px;
            }}
            QPushButton#disk_opt:hover, QPushButton#net_opt:hover, QPushButton#drive_opt:hover {{
                background-color: {hover_bg};
            }}
            QPushButton#disk_opt:checked, QPushButton#net_opt:checked, QPushButton#drive_opt:checked {{
                background-color: {checked_bg};
                color: {checked_fg};
                border: 1px solid {checked_bg};
            }}
            QRadioButton#disk_mode_opt {{
                color: {normal_fg};
                font-size: 11px;
                spacing: 4px;
            }}
            QRadioButton#disk_mode_opt::indicator {{
                width: 12px;
                height: 12px;
                border-radius: 6px;
                border: 1px solid {border};
                background-color: {normal_bg};
            }}
            QRadioButton#disk_mode_opt::indicator:checked {{
                border: 1px solid {checked_bg};
                background-color: {checked_bg};
            }}
            QLabel#net_ip {{
                color: {sub_fg};
            }}
        """
        self.setStyleSheet(style)

    def _save_settings(self):
        try:
            settings_path = get_config_path("settings.json")
            try:
                with open(settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {}

            data['sticky_disk_paths'] = self._gs.sticky_disk_paths
            data['sticky_net_interfaces'] = self._gs.sticky_net_interfaces
            data['sticky_drives_enabled'] = self._gs.sticky_drives_enabled
            data['sticky_completed_linger'] = self._gs.sticky_completed_linger
            data.pop('sticky_title', None)
            data['sticky_mini_opacity'] = self._gs.sticky_mini_opacity
            data['sticky_disk_mode'] = self._gs.sticky_disk_mode
            data['web_data_sharing_enabled'] = (
                self._gs.web_data_sharing_enabled)
            data['web_data_sharing_port'] = self._gs.web_data_sharing_port
            data['web_data_sharing_name'] = self._gs.web_data_sharing_name
            data['web_data_sharing_task_id'] = (
                self._gs.web_data_sharing_task_id)
            data.pop('web_data_sharing_limagito', None)
            data['web_data_sharing_drive'] = self._gs.web_data_sharing_drive
            data['web_data_sharing_network_ip'] = (
                self._gs.web_data_sharing_network_ip)
            data['web_data_sharing_secret'] = (
                self._gs.web_data_sharing_secret)

            os.makedirs(os.path.dirname(str(settings_path)), exist_ok=True)
            with open(settings_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[StickySettings] 保存失败: {e}")

    def _on_theme_changed(self, theme):
        from ..theme import ThemeMode
        self._is_dark = theme.is_dark
        self._apply_btn_styles()

    def eventFilter(self, watched, event):
        if watched is self._scroll.viewport() and event.type() == QEvent.Wheel:
            pos = event.position().toPoint()
            child = self._scroll.viewport().childAt(pos)
            target = None
            while child:
                if isinstance(child, (QSpinBox, QSlider)):
                    target = child
                    break
                child = child.parentWidget()
            if target is not None:
                QApplication.sendEvent(target, event)
                return True
        return super().eventFilter(watched, event)

    def closeEvent(self, event):
        self._sharing_info_flash_timer.stop()
        super().closeEvent(event)

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self.sharing_title_label.setText(self.tr("数据共享"))
            self.sharing_enabled_check.setText(
                self.tr("启用本机数据分享"))
            self.sharing_network_label.setText(self.tr("分享网段:"))
            self.sharing_port_label.setText(self.tr("共享端口:"))
            self.sharing_name_label.setText(self.tr("分享名称:"))
            self.sharing_name_edit.setPlaceholderText(
                self.tr("留空使用电脑名称"))
            self.sharing_task_label.setText(self.tr("任务状态:"))
            self.sharing_task_combo.setItemText(0, self.tr("不共享"))
            self.sharing_drive_label.setText(self.tr("硬盘容量:"))
            self.sharing_drive_combo.setItemText(
                0, self.tr("同𐓏硬盘容量"))
            self.sharing_secret_label.setText(self.tr("共享口令:"))
            self.sharing_secret_edit.setPlaceholderText(
                self.tr("共享口令需要大于等于12字符"))
            self.sharing_info_label.setText(
                self.tr(
                    "共享口令需要大于等于12字符。启用数据共享必须填写共享口令；"
                    "端口与口令必须与其他电脑一致，用于数据加密传输："
                    "口令明文存储在本机设置中，设置保存后立即生效，"
                    "关闭分享后仍然保持接收。"
                ))
        super().changeEvent(event)
