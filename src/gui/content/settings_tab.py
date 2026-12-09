# src/gui/content/settings_tab.py
"""
全局设置页
"""

import json
from typing import Callable, Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QGroupBox, QGridLayout, QPushButton,
                               QMessageBox, QSizePolicy, QLineEdit,
                               QFileDialog)
from PySide6.QtCore import Qt, Signal, QEvent, QSize, QPoint
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor

from ..widgets.spinbox import NoWheelSpinBox, NoWheelComboBox
from ..dialogs.message_dialog import show_question, show_success
from ..widgets.checkbox import SVGCheckBox
from ...models.settings import (GlobalSettings, ThemeColor, ThemeMode,
                                Language, StartupPage, OverviewSortMode)
from ...gui.theme import get_theme_manager, resolve_theme_mode
from ...utils.theme_palette import current_colors, palette_for
from ...utils.path_utils import get_config_path, get_icons_dir
from ...utils.icon_loader import get_icon_loader
from ...utils.startup_manager import get_registry_password_token
import re
import secrets

_TOKEN_PREFIX = "pwd_"
_TOKEN_PATTERN = re.compile(r'^pwd_[a-f0-9]{32}$')


def _theme_color_swatch(theme: ThemeMode, color: ThemeColor) -> str:
    palette = palette_for(theme, color)
    token = "window" if color == ThemeColor.NONE else "accent"
    return palette.colors[token]


def _generate_password_token() -> str:
    return _TOKEN_PREFIX + secrets.token_hex(16)


def _is_valid_password_token(token) -> bool:
    if not isinstance(token, str) or not token:
        return False
    return bool(_TOKEN_PATTERN.match(token))


class SettingsTab(QWidget):
    _THEME_MODES = (
        ThemeMode.SYSTEM,
        ThemeMode.LIGHT,
        ThemeMode.DARK,
    )
    _THEME_COLORS = (
        ThemeColor.NONE,
        ThemeColor.GARNET,
        ThemeColor.CORAL,
        ThemeColor.AMBER,
        ThemeColor.MOSS,
        ThemeColor.YING,
    )
    """全局设置页"""

    settings_changed = Signal()

    def __init__(self,
                 parent=None,
                 global_settings: Optional[GlobalSettings] = None):
        super().__init__(parent)

        self.settings = (global_settings
                         if global_settings is not None else GlobalSettings())
        self._hint_map = {}
        self._setup_ui()
        self._load_settings(global_settings)

        get_theme_manager().theme_changed.connect(self._on_app_theme_changed)
        self._update_save_btn_style()
        self._refresh_log_dir_icons()

    def _register_hint(self, widget, get_text: Callable[[], str]):
        self._hint_map[widget] = get_text
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Enter:
            get_text = self._hint_map.get(obj)
            if get_text:
                self.hint_label.setText(get_text())
            return False
        if event.type() == QEvent.Leave:
            self.hint_label.setText(self.tr("将鼠标悬停在设置项上方以获取提示"))
            return False
        return super().eventFilter(obj, event)

    def _setup_ui(self):
        """设置UI"""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 10)
        outer.setSpacing(0)

        # 上部：滚动区域 (设置项)
        self._scroll_area = QScrollArea()
        self._scroll_area.setObjectName("settings_tab_scroll")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QScrollArea.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll_area.setStyleSheet("""
            QScrollArea {
                background-color: transparent;
                border: none;
            }
        """)

        self._scroll_content = QWidget()
        content_layout = QVBoxLayout(self._scroll_content)
        content_layout.setSpacing(15)

        # 主题设置
        theme_group = self._create_theme_group()
        content_layout.addWidget(theme_group)

        # 启动页面设置
        startup_group = self._create_startup_group()
        content_layout.addWidget(startup_group)

        # 语言设置
        lang_group = self._create_language_group()
        content_layout.addWidget(lang_group)

        # 全局定时
        schedule_group = self._create_schedule_group()
        content_layout.addWidget(schedule_group)

        # 任务管理
        task_group = self._create_task_mgmt_group()
        content_layout.addWidget(task_group)

        # 快捷键设置
        shortcuts_group = self._create_shortcuts_group()
        content_layout.addWidget(shortcuts_group)

        # 高级设置（Debug + 密码管控）
        advanced_group = self._create_advanced_group()
        content_layout.addWidget(advanced_group)

        content_layout.addStretch()

        self._scroll_area.setWidget(self._scroll_content)
        outer.addWidget(self._scroll_area, 1)

        # 下部：固定栏 (提示框 + 保存按钮)
        bottom_bar = QWidget()
        bottom_bar.setFixedHeight(72)
        bottom_bar.setStyleSheet("background-color: transparent;")
        bar_layout = QHBoxLayout(bottom_bar)
        bar_layout.setContentsMargins(8, 4, 25, 4)
        bar_layout.setSpacing(0)

        # 提示框
        self.hint_group = QGroupBox(self.tr("提示"))
        self.hint_group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.hint_group.setFixedHeight(64)
        self._update_hint_style()
        hint_layout = QVBoxLayout(self.hint_group)
        hint_layout.setContentsMargins(8, 0, 8, 8)

        self.hint_label = QLabel(self.tr("将鼠标悬停在设置项上方以获取提示"))
        self.hint_label.setStyleSheet("""
            QLabel {
                color: #7f8c8d;
                font-size: 12px;
                padding: 2px;
            }
        """)
        self.hint_label.setWordWrap(True)
        self.hint_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.hint_label.setContentsMargins(0, -6, 0, 0)
        hint_layout.addWidget(self.hint_label)

        bar_layout.addWidget(self.hint_group, 1, Qt.AlignTop)
        bar_layout.addSpacing(50)

        # 保存按钮 (包一层容器以实现下移 10px)
        self.save_btn = QPushButton("  " + self.tr("保存设置"))
        self.save_btn.setFixedSize(160, 40)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_settings)
        self.save_btn.setIcon(
            QIcon(str(get_icons_dir() / "content" / "settings_save.svg")))
        self.save_btn.setIconSize(QSize(20, 20))
        save_wrap = QWidget()
        wrap_layout = QVBoxLayout(save_wrap)
        wrap_layout.setContentsMargins(0, 20, 0, 0)
        wrap_layout.addWidget(self.save_btn)
        bar_layout.addWidget(save_wrap, 0, Qt.AlignTop)

        outer.addWidget(bottom_bar, 0)

    # ------------------------------------------------------------------
    # 设置项 - 每个控件在创建时绑定提示
    # ------------------------------------------------------------------

    def _create_theme_group(self) -> QGroupBox:
        self.theme_group = QGroupBox(self.tr("主题设置"))
        self.theme_group.setObjectName("settings_group")
        layout = QGridLayout(self.theme_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        self.theme_label = QLabel(self.tr("主题模式:"))
        layout.addWidget(self.theme_label, 0, 0)
        self._register_hint(
            self.theme_label,
            lambda: self.tr("选择界面主题样式。跟随系统会自动读取 Windows 当前的浅色/深色设置。"))

        self.theme_combo = NoWheelComboBox()
        self.theme_combo.addItems(self._theme_labels())
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        layout.addWidget(self.theme_combo, 0, 1)
        self._register_hint(
            self.theme_combo,
            lambda: self.tr("选择界面主题样式。跟随系统会自动读取 Windows 当前的浅色/深色设置。"))

        self.theme_color_label = QLabel(self.tr("主题颜色:"))
        layout.addWidget(self.theme_color_label, 1, 0)
        self._register_hint(self.theme_color_label,
                            lambda: self.tr("选择强调色；选择“无”时使用标准浅色或深色配色。"))

        self.theme_color_combo = NoWheelComboBox()
        self.theme_color_combo.addItems(self._theme_color_labels())
        self.theme_color_combo.currentIndexChanged.connect(
            self._on_theme_changed)
        layout.addWidget(self.theme_color_combo, 1, 1)
        self._register_hint(self.theme_color_combo,
                            lambda: self.tr("选择强调色；选择“无”时使用标准浅色或深色配色。"))
        self._refresh_theme_color_icons()

        self.sidebar_logo_check = SVGCheckBox(self.tr("侧边栏显示 GIF Logo"))
        self.sidebar_logo_check.setChecked(True)
        layout.addWidget(self.sidebar_logo_check, 2, 0, 1, 2)
        self._register_hint(
            self.sidebar_logo_check, lambda: self.tr(
                "勾选后主窗口侧边栏右下角将显示 Yingest 品牌 GIF Logo。悬浮窗口的 Logo 始终显示。"))

        return self.theme_group

    def _theme_labels(self) -> list[str]:
        return [
            self.tr("跟随系统"),
            self.tr("浅色 (Light)"),
            self.tr("深色 (Dark)"),
        ]

    def _theme_color_labels(self) -> list[str]:
        return [
            self.tr("无"),
            self.tr("绛红"),
            self.tr("珊瑚"),
            self.tr("琥珀"),
            self.tr("苔绿"),
            self.tr("青岚"),
        ]

    def _overview_sort_labels(self) -> list[str]:
        return [
            self.tr("按任务名"),
            self.tr("按创建时间"),
            self.tr("按状态"),
            self.tr("按任务组"),
        ]

    def _refresh_theme_color_icons(self):
        selected_mode = self._THEME_MODES[self.theme_combo.currentIndex()]
        if selected_mode == ThemeMode.SYSTEM:
            selected_theme = get_theme_manager().current_theme
        else:
            selected_theme = selected_mode

        for index, color in enumerate(self._THEME_COLORS):
            swatch = _theme_color_swatch(selected_theme, color)
            pixmap = QPixmap(16, 16)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setBrush(QColor(swatch))
            painter.setPen(QColor("#777777"))
            painter.drawRoundedRect(1, 1, 14, 14, 3, 3)
            painter.end()
            self.theme_color_combo.setItemIcon(index, QIcon(pixmap))

    def _create_startup_group(self) -> QGroupBox:
        self.startup_group = QGroupBox(self.tr("启动设置"))
        self.startup_group.setObjectName("settings_group")
        layout = QGridLayout(self.startup_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        self.startup_label = QLabel(self.tr("打开软件时进入:"))
        layout.addWidget(self.startup_label, 0, 0)
        self._register_hint(
            self.startup_label,
            lambda: self.tr("决定软件启动时默认打开哪个页面。选择「上次打开的页面」会自动记住并恢复上一次关闭前停留的页面。"))

        self.startup_combo = NoWheelComboBox()
        self.startup_combo.addItems([
            self.tr("上次打开的页面"),
            self.tr("主页 - 总览"),
            self.tr("主页 - 统计"),
            self.tr("信息 - 关于"),
            self.tr("信息 - 帮助"),
            self.tr("任务界面"),
            self.tr("模组界面"),
            self.tr("设置界面"),
        ])
        layout.addWidget(self.startup_combo, 0, 1)
        self._register_hint(
            self.startup_combo,
            lambda: self.tr("决定软件启动时默认打开哪个页面。选择「上次打开的页面」会自动记住并恢复上一次关闭前停留的页面。"))

        self.minimize_to_tray_check = SVGCheckBox(self.tr("关闭按钮最小化到系统托盘"))
        layout.addWidget(self.minimize_to_tray_check, 1, 0, 1, 2)
        self._register_hint(
            self.minimize_to_tray_check, lambda: self.tr(
                "勾选后点击窗口关闭按钮只会隐藏界面，软件继续在托盘后台运行。托盘右键菜单可随时打开主窗口或完全退出。"))

        self.startup_minimize_to_tray_check = SVGCheckBox(
            self.tr("打开软件后最小化到系统托盘"))
        layout.addWidget(self.startup_minimize_to_tray_check, 2, 0, 1, 2)
        self._register_hint(
            self.startup_minimize_to_tray_check, lambda: self.tr(
                "勾选后启动软件时主窗口不会显示，直接最小化到系统托盘后台运行。托盘右键菜单或双击托盘图标可随时打开主窗口。"))

        self.startup_auto_open_sticky_check = SVGCheckBox(
            self.tr("打开软件后自动打开悬浮窗口"))
        layout.addWidget(self.startup_auto_open_sticky_check, 3, 0, 1, 2)
        self._register_hint(
            self.startup_auto_open_sticky_check,
            lambda: self.tr("勾选后启动软件时自动显示悬浮窗口（系统仪表盘），无需手动点击标题栏的悬浮窗按钮。"))

        self.auto_startup_check = SVGCheckBox(self.tr("开机自动启动软件"))
        self.auto_startup_check.setChecked(False)
        layout.addWidget(self.auto_startup_check, 4, 0, 1, 2)
        self._register_hint(
            self.auto_startup_check, lambda: self.tr(
                "勾选后 Windows 开机时将自动启动本软件（最小化到后台）。保存设置后生效，不需要管理员权限。"))

        return self.startup_group

    def _create_language_group(self) -> QGroupBox:
        self.lang_group = QGroupBox(self.tr("语言设置"))
        self.lang_group.setObjectName("settings_group")
        layout = QGridLayout(self.lang_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        self.lang_label = QLabel(self.tr("界面语言:"))
        layout.addWidget(self.lang_label, 0, 0)
        self._register_hint(self.lang_label,
                            lambda: self.tr("选择界面语言后，点击保存设置以应用。"))

        self.lang_combo = NoWheelComboBox()
        self.lang_combo.addItems([
            self.tr("中文 (zh_cn)"),
            self.tr("English (en_us)"),
        ])
        layout.addWidget(self.lang_combo, 0, 1)
        self._register_hint(self.lang_combo,
                            lambda: self.tr("选择界面语言后，点击保存设置以应用。"))

        return self.lang_group

    def _create_schedule_group(self) -> QGroupBox:
        self.schedule_group = QGroupBox(self.tr("全局定时设置"))
        self.schedule_group.setObjectName("settings_group")
        layout = QGridLayout(self.schedule_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        self.schedule_label = QLabel(self.tr("全局定时时间 (秒):"))
        layout.addWidget(self.schedule_label, 0, 0)
        self._register_hint(
            self.schedule_label, lambda: self.tr(
                "此时间作为全局默认值，每个任务可在自身设置中勾选\"使用全局设置\"来引用此处的时间。范围 60 ~ 86400 秒。"))

        self.schedule_spin = NoWheelSpinBox()
        self.schedule_spin.setRange(60, 86400)
        layout.addWidget(self.schedule_spin, 0, 1)
        self._register_hint(
            self.schedule_spin, lambda: self.tr(
                "此时间作为全局默认值，每个任务可在自身设置中勾选\"使用全局设置\"来引用此处的时间。范围 60 ~ 86400 秒。"))

        return self.schedule_group

    def _create_task_mgmt_group(self) -> QGroupBox:
        self.task_mgmt_group = QGroupBox(self.tr("任务管理"))
        self.task_mgmt_group.setObjectName("settings_group")
        layout = QGridLayout(self.task_mgmt_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        self.max_parallel_label = QLabel(self.tr("同时运行的任务数量:"))
        layout.addWidget(self.max_parallel_label, 0, 0)
        self._register_hint(
            self.max_parallel_label, lambda: self.tr(
                "允许同时并行执行的任务数。超过此数量时新启动的任务将进入队列等待前序任务完成后自动执行。默认 1（单任务串行）。"))

        self.max_parallel_spin = NoWheelSpinBox()
        self.max_parallel_spin.setRange(1, 32)
        layout.addWidget(self.max_parallel_spin, 0, 1)
        self._register_hint(
            self.max_parallel_spin, lambda: self.tr(
                "允许同时并行执行的任务数。超过此数量时新启动的任务将进入队列等待前序任务完成后自动执行。默认 1（单任务串行）。"))

        self.max_completed_records_label = QLabel(self.tr("完成记录保留数量:"))
        layout.addWidget(self.max_completed_records_label, 1, 0)
        self._register_hint(
            self.max_completed_records_label, lambda: self.tr(
                "每个任务的完成记录页面最多保留的行数，范围 0 ~ 200；超过后删除最旧记录。0 表示不保存完成记录。"))

        self.max_completed_records_spin = NoWheelSpinBox()
        self.max_completed_records_spin.setRange(0, 200)
        self.max_completed_records_spin.setValue(100)
        self.max_completed_records_spin.setSpecialValueText(self.tr("0 = 不保存"))
        layout.addWidget(self.max_completed_records_spin, 1, 1)
        self._register_hint(
            self.max_completed_records_spin, lambda: self.tr(
                "每个任务的完成记录页面最多保留的行数，范围 0 ~ 200；超过后删除最旧记录。0 表示不保存完成记录。"))

        self.max_log_lines_label = QLabel(self.tr("运行日志最大行数:"))
        layout.addWidget(self.max_log_lines_label, 2, 0)
        self._register_hint(
            self.max_log_lines_label, lambda: self.tr(
                "运行日志超过最大行数时自动删除最早的内容，防止日志文件无限增长。范围 50 ~ 50000 行。"))

        self.max_log_lines_spin = NoWheelSpinBox()
        self.max_log_lines_spin.setRange(50, 50000)
        self.max_log_lines_spin.setSingleStep(50)
        layout.addWidget(self.max_log_lines_spin, 2, 1)
        self._register_hint(
            self.max_log_lines_spin, lambda: self.tr(
                "运行日志超过最大行数时自动删除最早的内容，防止日志文件无限增长。范围 50 ~ 50000 行。"))

        self.log_dir_label = QLabel(self.tr("日志保存目录:"))
        layout.addWidget(self.log_dir_label, 3, 0)
        self._register_hint(
            self.log_dir_label, lambda: self.
            tr("指定软件所有运行日志的保存位置（包括全局日志和各任务日志）。\n留空则使用软件同目录下的 Logs/ 文件夹。修改后立即生效。"
               ))

        log_dir_row = QHBoxLayout()
        log_dir_row.setContentsMargins(0, 0, 0, 0)
        log_dir_row.setSpacing(10)
        self.log_dir_edit = QLineEdit()
        self.log_dir_edit.setPlaceholderText(self.tr("默认（软件同目录 Logs/）"))
        self.log_dir_edit.setMinimumWidth(240)
        self.log_dir_edit.setFixedHeight(32)
        log_dir_row.addWidget(self.log_dir_edit)
        loader = get_icon_loader()
        normal_color = loader.get_theme_color("normal")
        self.log_dir_browse_btn = QPushButton()
        self.log_dir_browse_btn.setFixedSize(30, 30)
        self.log_dir_browse_btn.setCursor(Qt.PointingHandCursor)
        self.log_dir_browse_btn.setIcon(
            loader.get_colored_icon("content/settings_open.svg", normal_color,
                                    16))
        self.log_dir_browse_btn.setIconSize(QSize(16, 16))
        self.log_dir_browse_btn.clicked.connect(self._browse_log_dir)
        log_dir_row.addWidget(self.log_dir_browse_btn)
        self.log_dir_clear_btn = QPushButton()
        self.log_dir_clear_btn.setFixedSize(30, 30)
        self.log_dir_clear_btn.setCursor(Qt.PointingHandCursor)
        self.log_dir_clear_btn.setIcon(
            loader.get_colored_icon("content/settings_clean.svg", normal_color,
                                    16))
        self.log_dir_clear_btn.setIconSize(QSize(16, 16))
        self.log_dir_clear_btn.clicked.connect(
            lambda: self.log_dir_edit.clear())
        log_dir_row.addWidget(self.log_dir_clear_btn)
        layout.addLayout(log_dir_row, 3, 1)
        self._register_hint(
            self.log_dir_edit, lambda: self.
            tr("指定软件所有运行日志的保存位置（包括全局日志和各任务日志）。\n留空则使用软件同目录下的 Logs/ 文件夹。修改后立即生效。"
               ))

        self.overview_sort_label = QLabel(self.tr("总览任务排序:"))
        layout.addWidget(self.overview_sort_label, 4, 0)
        self._register_hint(self.overview_sort_label,
                            lambda: self.tr("总览界面中任务条目的排序方式。固定排序，并随任务状态自动更新。"))

        self.overview_sort_combo = NoWheelComboBox()
        self.overview_sort_combo.addItems(self._overview_sort_labels())
        layout.addWidget(self.overview_sort_combo, 4, 1)
        self._register_hint(self.overview_sort_combo,
                            lambda: self.tr("总览界面中任务条目的排序方式。固定排序，并随任务状态自动更新。"))

        self.serialize_task_scans_check = SVGCheckBox(self.tr("串行扫描任务文件夹"))
        layout.addWidget(self.serialize_task_scans_check, 5, 0, 1, 2)
        self._register_hint(
            self.serialize_task_scans_check, lambda: self.
            tr("启用后，不同任务的文件夹扫描将依次执行；扫描完成后，任务处理仍按并行任务设置运行。关闭后允许同时扫描，可能增加磁盘和 CPU 负载。保存后对新启动的任务生效。"
               ))

        return self.task_mgmt_group

    def _create_shortcuts_group(self) -> QGroupBox:
        self.shortcuts_group = QGroupBox(self.tr("快捷键设置"))
        self.shortcuts_group.setObjectName("settings_group")
        layout = QGridLayout(self.shortcuts_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        # 切换悬浮监控窗
        self.toggle_sticky_label = QLabel(self.tr("切换悬浮监控窗:"))
        layout.addWidget(self.toggle_sticky_label, 0, 0)
        self.toggle_sticky_edit = QLineEdit()
        self.toggle_sticky_edit.setPlaceholderText("Ctrl+Shift+A")
        layout.addWidget(self.toggle_sticky_edit, 0, 1)
        self._register_hint(self.toggle_sticky_edit, lambda: self.tr("显示或隐藏悬浮监控窗口的全局快捷键。"))

        # 运行当前选中项
        self.run_selected_label = QLabel(self.tr("运行当前选中项:"))
        layout.addWidget(self.run_selected_label, 1, 0)
        self.run_selected_edit = QLineEdit()
        self.run_selected_edit.setPlaceholderText("Ctrl+Shift+R")
        layout.addWidget(self.run_selected_edit, 1, 1)
        self._register_hint(self.run_selected_edit, lambda: self.tr("在任务列表或总览中，立即运行当前选中的任务。"))

        # 一键暂停所有任务
        self.pause_all_label = QLabel(self.tr("一键暂停所有任务:"))
        layout.addWidget(self.pause_all_label, 2, 0)
        self.pause_all_edit = QLineEdit()
        self.pause_all_edit.setPlaceholderText("Ctrl+Shift+Q")
        layout.addWidget(self.pause_all_edit, 2, 1)
        self._register_hint(self.pause_all_edit, lambda: self.tr("立即暂停所有正在运行和等待中的任务。"))

        # 恢复默认按钮
        self.reset_shortcuts_btn = QPushButton(self.tr("恢复默认"))
        self.reset_shortcuts_btn.setCursor(Qt.PointingHandCursor)
        self.reset_shortcuts_btn.clicked.connect(self._reset_shortcuts)
        layout.addWidget(self.reset_shortcuts_btn, 3, 1, Qt.AlignRight)
        self._register_hint(self.reset_shortcuts_btn, lambda: self.tr("将所有快捷键恢复为系统默认设置。"))

        return self.shortcuts_group

    def _reset_shortcuts(self):
        defaults = GlobalSettings().shortcuts
        self.toggle_sticky_edit.setText(defaults.get("toggle_sticky", "Ctrl+Shift+A"))
        self.run_selected_edit.setText(defaults.get("run_selected", "Ctrl+Shift+R"))
        self.pause_all_edit.setText(defaults.get("pause_all", "Ctrl+Shift+Q"))


    def _browse_log_dir(self):
        path = QFileDialog.getExistingDirectory(self, self.tr("选择日志保存目录"),
                                                self.log_dir_edit.text() or "")
        if path:
            self.log_dir_edit.setText(path)

    def _create_advanced_group(self) -> QGroupBox:
        self.advanced_group = QGroupBox(self.tr("高级设置"))
        self.advanced_group.setObjectName("settings_group")
        layout = QGridLayout(self.advanced_group)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        self.debug_mode_check = SVGCheckBox(self.tr("启用 Debug 模式 (记录用户操作到日志)"))
        self.debug_mode_check.setChecked(False)
        layout.addWidget(self.debug_mode_check, 0, 0, 1, 2)
        self._register_hint(
            self.debug_mode_check, lambda: self.
            tr("开启后，程序将自动记录你的关键操作到日志文件，例如：主题/语言切换、任务创建/删除/编辑、手动触发任务、定时自动触发、设置变更等。\n\n用于排查问题时追踪软件行为。保存设置后立即生效，无需重启。"
               ))

        self.password_check = SVGCheckBox(self.tr("启用密码管控 (所有保存操作需输入密码)"))
        self.password_check.setChecked(False)
        layout.addWidget(self.password_check, 1, 0, 1, 2)
        self._register_hint(
            self.password_check, lambda: self.
            tr("启用密码管控后，所有涉及数据写入的操作（全局设置保存、任务保存、模块保存/安装/卸载等）都需要输入管理员密码。\n\n密码请询问管理员。保存设置后立即生效。"
               ))

        self.advanced_hint_label = QLabel(
            self.tr(
                "💡 开启后立即生效，关闭后也立即停止记录。日志保存到程序 Logs 目录下的主日志文件中，标记为 [OP] 前缀。"))
        self.advanced_hint_label.setStyleSheet(
            "color: #9b59b6; font-size: 11px; padding: 4px 0;")
        self.advanced_hint_label.setWordWrap(True)
        layout.addWidget(self.advanced_hint_label, 2, 0, 1, 2)

        return self.advanced_group

    def _navigate_to(self, index: int):
        groups = [
            self.theme_group,
            self.startup_group,
            self.lang_group,
            self.schedule_group,
            self.task_mgmt_group,
            self.shortcuts_group,
            self.advanced_group,
        ]
        if 0 <= index < len(groups):
            group = groups[index]
            abs_y = group.mapTo(self._scroll_content, QPoint(0, 0)).y()
            scrollbar = self._scroll_area.verticalScrollBar()
            scrollbar.setValue(abs_y - 20)

    # ------------------------------------------------------------------
    # 设置的加载 / 保存
    # ------------------------------------------------------------------

    def _load_settings(self, settings: Optional[GlobalSettings] = None):
        """加载设置"""
        if settings is not None:
            self.settings = settings
        else:
            try:
                settings_path = get_config_path("settings.json")
                if settings_path.exists():
                    from ...utils.json_config import load_json_with_backup
                    data = load_json_with_backup(settings_path)
                    self.settings = GlobalSettings.from_dict(data)
            except Exception as e:
                print(f"加载设置失败: {e}")

        theme_index = self._THEME_MODES.index(self.settings.theme) \
            if self.settings.theme in self._THEME_MODES else 0
        self.theme_combo.blockSignals(True)
        self.theme_combo.setCurrentIndex(theme_index)
        self.theme_combo.blockSignals(False)

        theme_color_index = (self._THEME_COLORS.index(
            self.settings.theme_color) if self.settings.theme_color
                             in self._THEME_COLORS else 0)
        self.theme_color_combo.blockSignals(True)
        self.theme_color_combo.setCurrentIndex(theme_color_index)
        self.theme_color_combo.blockSignals(False)
        self._refresh_theme_color_icons()

        self.lang_combo.blockSignals(True)
        self.lang_combo.setCurrentIndex(1 if self.settings.language ==
                                        Language.EN_US else 0)
        self.lang_combo.blockSignals(False)

        startup_map = {
            StartupPage.LAST: 0,
            StartupPage.OVERVIEW: 1,
            StartupPage.STATISTICS: 2,
            StartupPage.ABOUT: 3,
            StartupPage.HELP: 4,
            StartupPage.TASKS: 5,
            StartupPage.MODULES: 6,
            StartupPage.SETTINGS: 7,
        }
        sp = getattr(self.settings, 'startup_page',
                     StartupPage.LAST) or StartupPage.LAST
        self.startup_combo.blockSignals(True)
        self.startup_combo.setCurrentIndex(startup_map.get(sp, 0))
        self.startup_combo.blockSignals(False)

        self.schedule_spin.setValue(self.settings.global_schedule_time or 3600)
        self.max_parallel_spin.setValue(
            getattr(self.settings, 'max_parallel_tasks', 5) or 5)
        self.max_completed_records_spin.setValue(
            getattr(self.settings, 'max_completed_records', 100))
        self.max_log_lines_spin.setValue(
            getattr(self.settings, 'max_log_lines', 200) or 200)

        overview_sort_map = {
            OverviewSortMode.NAME: 0,
            OverviewSortMode.CREATED: 1,
            OverviewSortMode.STATUS: 2,
            OverviewSortMode.GROUP: 3,
        }
        os_mode = getattr(self.settings, 'overview_sort',
                          OverviewSortMode.NAME) or OverviewSortMode.NAME
        self.overview_sort_combo.blockSignals(True)
        self.overview_sort_combo.setCurrentIndex(
            overview_sort_map.get(os_mode, 0))
        self.overview_sort_combo.blockSignals(False)

        self.serialize_task_scans_check.setChecked(
            getattr(self.settings, 'serialize_task_scans', True))

        self.minimize_to_tray_check.setChecked(
            getattr(self.settings, 'minimize_to_tray', False))

        self.startup_minimize_to_tray_check.setChecked(
            getattr(self.settings, 'startup_minimize_to_tray', False))

        self.startup_auto_open_sticky_check.setChecked(
            getattr(self.settings, 'startup_auto_open_sticky', False))

        self.sidebar_logo_check.setChecked(
            getattr(self.settings, 'sidebar_show_logo', True))

        self.debug_mode_check.setChecked(
            getattr(self.settings, 'debug_mode', False))

        self.auto_startup_check.setChecked(
            getattr(self.settings, 'auto_startup', False))

        self.log_dir_edit.setText(
            getattr(self.settings, 'log_save_dir', '') or '')

        self.password_check.setChecked(
            _is_valid_password_token(get_registry_password_token()))

        shortcuts = self.settings.shortcuts
        self.toggle_sticky_edit.setText(shortcuts.get("toggle_sticky", ""))
        self.run_selected_edit.setText(shortcuts.get("run_selected", ""))
        self.pause_all_edit.setText(shortcuts.get("pause_all", ""))

    def _save_settings(self):
        """保存设置"""
        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("保存全局设置需要身份验证。")):
                return
        except Exception:
            pass

        self.settings.theme = self._THEME_MODES[
            self.theme_combo.currentIndex()]
        self.settings.theme_color = self._THEME_COLORS[
            self.theme_color_combo.currentIndex()]
        self.settings.language = Language.EN_US if self.lang_combo.currentIndex(
        ) == 1 else Language.ZH_CN

        startup_map = {
            0: StartupPage.LAST,
            1: StartupPage.OVERVIEW,
            2: StartupPage.STATISTICS,
            3: StartupPage.ABOUT,
            4: StartupPage.HELP,
            5: StartupPage.TASKS,
            6: StartupPage.MODULES,
            7: StartupPage.SETTINGS,
        }
        self.settings.startup_page = startup_map.get(
            self.startup_combo.currentIndex(), StartupPage.LAST)

        self.settings.global_schedule_time = self.schedule_spin.value()
        self.settings.max_parallel_tasks = self.max_parallel_spin.value()
        self.settings.serialize_task_scans = (
            self.serialize_task_scans_check.isChecked())
        self.settings.max_completed_records = (
            self.max_completed_records_spin.value())
        self.settings.max_log_lines = self.max_log_lines_spin.value()

        overview_sort_map = {
            0: OverviewSortMode.NAME,
            1: OverviewSortMode.CREATED,
            2: OverviewSortMode.STATUS,
            3: OverviewSortMode.GROUP,
        }
        self.settings.overview_sort = overview_sort_map.get(
            self.overview_sort_combo.currentIndex(), OverviewSortMode.NAME)
        self.settings.minimize_to_tray = self.minimize_to_tray_check.isChecked(
        )
        self.settings.startup_minimize_to_tray = self.startup_minimize_to_tray_check.isChecked(
        )
        self.settings.startup_auto_open_sticky = self.startup_auto_open_sticky_check.isChecked(
        )
        self.settings.sidebar_show_logo = self.sidebar_logo_check.isChecked()

        self.settings.debug_mode = self.debug_mode_check.isChecked()

        self.settings.auto_startup = self.auto_startup_check.isChecked()
        self.settings.log_save_dir = self.log_dir_edit.text().strip()

        self.settings.shortcuts = {
            "toggle_sticky": self.toggle_sticky_edit.text(),
            "run_selected": self.run_selected_edit.text(),
            "pause_all": self.pause_all_edit.text(),
        }

        from ...utils.startup_manager import set_registry_password_token
        set_registry_password_token(_generate_password_token() if self.\
                                    password_check.isChecked() else "")

        try:
            from ...utils.user_operation_logger import operation_logger
            from ...utils.logger import update_root_logging_level
            operation_logger.set_enabled(self.settings.debug_mode)
            update_root_logging_level(self.settings.debug_mode)

            settings_path = get_config_path("settings.json")
            settings_path.parent.mkdir(parents=True, exist_ok=True)

            settings_data = self.settings.to_dict()
            try:
                from ...utils.json_config import load_json_with_backup
                current_data = load_json_with_backup(settings_path)
            except FileNotFoundError:
                current_data = {}
            if not isinstance(current_data, dict):
                raise ValueError(self.tr("设置文件格式无效。"))
            for key in ("web_data_sharing_enabled", "web_data_sharing_port",
                        "web_data_sharing_name", "web_data_sharing_task_id",
                        "web_data_sharing_drive", "web_data_sharing_secret"):
                if key in current_data:
                    settings_data[key] = current_data[key]

            from ...utils.json_config import write_json_atomic
            write_json_atomic(settings_path, settings_data)

            # ---- 开机自启注册表同步 ----
            try:
                from ...utils.startup_manager import set_auto_startup
                set_auto_startup(self.settings.auto_startup)
            except Exception:
                pass

            operation_logger.log_setting("debug_mode",
                                         new=str(self.settings.debug_mode))

            theme_manager = get_theme_manager()
            theme = resolve_theme_mode(self.settings.theme)
            operation_logger.log_setting("theme", new=str(self.settings.theme))

            theme_color = self.settings.theme_color
            if (theme != theme_manager.current_theme
                    or theme_color != theme_manager.current_theme_color):
                apply_now = show_question(
                    self.tr("应用主题"),
                    self.tr("主题切换可能耗时较长，是否立即生效？\n\n"
                            "• 立即使用 — 应用新主题（可能卡顿几秒）\n"
                            "• 下次开启生效 — 下次启动时自动应用"),
                    parent=self,
                    yes_text=self.tr("立即应用"),
                    no_text=self.tr("下次启动"),
                )
                if apply_now:
                    theme_manager.set_theme(theme, theme_color)
                    apply_later = False
                else:
                    apply_later = True
            else:
                theme_manager.set_theme(theme, theme_color)
                apply_later = False

            from ...utils.translator import set_language
            set_language(self.settings.language.value)
            operation_logger.log_setting("language",
                                         new=str(self.settings.language.value))

            operation_logger.log("保存全局设置")

            self.settings_changed.emit()

            if apply_later:
                show_success(
                    self.tr("成功"),
                    self.tr("设置已保存\n主题将在下次启动时生效"),
                    parent=self,
                )
            else:
                show_success(self.tr("成功"), self.tr("设置已保存"), parent=self)

        except Exception as e:
            QMessageBox.critical(self, self.tr("错误"),
                                 self.tr("保存失败: %1", str(e)))

    def _on_theme_changed(self, _index: int):
        self._refresh_theme_color_icons()
        self._update_save_btn_style()

    def _on_app_theme_changed(self, _theme: ThemeMode):
        self._refresh_theme_color_icons()
        self._update_hint_style()
        self._update_save_btn_style()
        self._refresh_log_dir_icons()

    def _update_hint_style(self):
        theme_manager = get_theme_manager()
        colors = current_colors()
        background = (colors["surface"] if theme_manager.current_theme.is_dark
                      else colors["selection_soft"])
        self.hint_group.setStyleSheet(f"""
            QGroupBox {{
                border: 1px solid {colors["accent"]};
                border-radius: 4px;
                background-color: {background};
            }}
            QGroupBox::title {{
                color: {colors["accent"]};
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }}
        """)

    def _update_save_btn_style(self):
        theme_manager = get_theme_manager()
        colors = current_colors()
        base = colors["settings_button"]
        hover = colors["settings_button_hover"]
        pressed = colors["settings_button_pressed"]
        self.save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {base};
                color: {colors["settings_button_text"]};
                font-weight: bold;
                font-size: 14px;
                border-radius: 4px;
                border: none;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
            QPushButton:pressed {{ background-color: {pressed}; }}
        """)
        loader = get_icon_loader()
        self.save_btn.setIcon(
            loader.get_colored_icon("content/settings_save.svg",
                                    colors["settings_button_text"], 20))

    def _refresh_log_dir_icons(self):
        theme_manager = get_theme_manager()
        colors = current_colors()
        loader = get_icon_loader()
        color = colors["primary_button_text"]
        self.log_dir_browse_btn.setIcon(
            loader.get_colored_icon("content/settings_open.svg", color, 16))
        self.log_dir_clear_btn.setIcon(
            loader.get_colored_icon("content/settings_clean.svg", color, 16))

    # ------------------------------------------------------------------
    # 兼容旧接口
    # ------------------------------------------------------------------

    def show_hint(self, text: str):
        self.hint_label.setText(text)

    # ------------------------------------------------------------------
    # 多语言切换
    # ------------------------------------------------------------------

    def _retranslate(self):
        DEFAULT_HINT = self.tr("将鼠标悬停在设置项上方以获取提示")
        self.save_btn.setText("  " + self.tr("保存设置"))
        self.hint_group.setTitle(self.tr("提示"))

        self.theme_group.setTitle(self.tr("主题设置"))
        self.theme_label.setText(self.tr("主题模式:"))
        self.theme_color_label.setText(self.tr("主题颜色:"))
        for index, label in enumerate(self._theme_labels()):
            self.theme_combo.setItemText(index, label)
        for index, label in enumerate(self._theme_color_labels()):
            self.theme_color_combo.setItemText(index, label)
        self.sidebar_logo_check.setText(self.tr("侧边栏显示 GIF Logo"))

        self.startup_group.setTitle(self.tr("启动设置"))
        self.startup_label.setText(self.tr("打开软件时进入:"))
        self.startup_combo.setItemText(0, self.tr("上次打开的页面"))
        self.startup_combo.setItemText(1, self.tr("主页 - 总览"))
        self.startup_combo.setItemText(2, self.tr("主页 - 统计"))
        self.startup_combo.setItemText(3, self.tr("信息 - 关于"))
        self.startup_combo.setItemText(4, self.tr("信息 - 帮助"))
        self.startup_combo.setItemText(5, self.tr("任务界面"))
        self.startup_combo.setItemText(6, self.tr("模组界面"))
        self.startup_combo.setItemText(7, self.tr("设置界面"))
        self.minimize_to_tray_check.setText(self.tr("关闭按钮最小化到系统托盘"))

        self.lang_group.setTitle(self.tr("语言设置"))
        self.lang_label.setText(self.tr("界面语言:"))
        self.lang_combo.setItemText(0, self.tr("中文 (zh_cn)"))
        self.lang_combo.setItemText(1, self.tr("English (en_us)"))

        self.schedule_group.setTitle(self.tr("全局定时设置"))
        self.schedule_label.setText(self.tr("全局定时时间 (秒):"))
        self.schedule_spin.setSpecialValueText("")

        self.task_mgmt_group.setTitle(self.tr("任务管理"))
        self.serialize_task_scans_check.setText(self.tr("串行扫描任务文件夹"))
        self.max_parallel_label.setText(self.tr("同时运行的任务数量:"))
        self.max_completed_records_label.setText(self.tr("完成记录保留数量:"))
        self.max_completed_records_spin.setSpecialValueText(self.tr("0 = 不保存"))
        self.max_log_lines_label.setText(self.tr("运行日志最大行数:"))

        self.advanced_group.setTitle(self.tr("高级设置"))
        self.debug_mode_check.setText(self.tr("启用 Debug 模式 (记录用户操作到日志)"))
        self.password_check.setText(self.tr("启用密码管控 (所有保存操作需输入密码)"))
        self.advanced_hint_label.setText(
            self.tr(
                "💡 开启后立即生效，关闭后也立即停止记录。日志保存到程序 Logs 目录下的主日志文件中，标记为 [OP] 前缀。"))

        self.startup_group.setTitle(self.tr("启动设置"))
        self.minimize_to_tray_check.setText(self.tr("关闭按钮最小化到系统托盘"))
        self.startup_minimize_to_tray_check.setText(self.tr("打开软件后最小化到系统托盘"))
        self.startup_auto_open_sticky_check.setText(self.tr("打开软件后自动打开悬浮窗口"))
        self.auto_startup_check.setText(self.tr("开机自动启动软件"))

        self.task_mgmt_group.setTitle(self.tr("任务管理"))
        self.log_dir_label.setText(self.tr("日志保存目录:"))
        self.log_dir_edit.setPlaceholderText(self.tr("默认（软件同目录 Logs/）"))
        self.overview_sort_label.setText(self.tr("总览任务排序:"))
        for index, label in enumerate(self._overview_sort_labels()):
            self.overview_sort_combo.setItemText(index, label)

        self.shortcuts_group.setTitle(self.tr("快捷键设置"))
        self.toggle_sticky_label.setText(self.tr("切换悬浮监控窗:"))
        self.run_selected_label.setText(self.tr("运行当前选中项:"))
        self.pause_all_label.setText(self.tr("一键暂停所有任务:"))
        self.reset_shortcuts_btn.setText(self.tr("恢复默认"))

        self.hint_label.setText(DEFAULT_HINT)

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
