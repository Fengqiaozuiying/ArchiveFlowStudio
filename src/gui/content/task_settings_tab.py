# src/gui/content/task_settings_tab.py
"""
任务设置Tab - 四段式布局：通用 / 开始 / 处理 / 结束
"""

from pathlib import Path

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QLineEdit, QSpinBox, QCheckBox,
                               QComboBox, QPushButton, QGroupBox, QGridLayout,
                               QListWidget, QListWidgetItem, QFileDialog,
                               QMessageBox, QFrame, QFormLayout, QTabWidget)
from PySide6.QtCore import Qt, Signal, QTimer, QPoint

from ...controllers.task_controller import TaskController
from ...models.task import TaskConfig, TaskMode
from ...utils.validators import validate_task_name, validate_directory
from ...utils.path_utils import get_config_path
from ...core.core_Modules import ModuleRegistry, SettingDefinition
from ..widgets import ArrayEditor, StructArrayEditor, create_control
from ..theme import get_theme_manager, get_nested_colors
from ...models.settings import ThemeMode


class TaskSettingsTab(QWidget):
    """任务设置Tab - 四段式布局：通用 / 开始 / 处理 / 结束"""

    settings_changed = Signal()
    settings_saved = Signal(str)

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self.module_groups = []
        self.module_controls = {}
        self.module_enabled = {}
        self._validating = False

        self._setup_ui()
        self._load_settings()

    # ------------------------------------------------------------------ #
    # UI 构建
    # ------------------------------------------------------------------ #
    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(10, 10, 10, 10)

        toolbar.addWidget(QLabel("机器模板:"))
        self.machine_combo = QComboBox()
        self.machine_combo.addItems(self.controller.get_machine_names())
        for template_name in self.controller.get_machine_templates():
            if self.machine_combo.findText(template_name) < 0:
                self.machine_combo.addItem(template_name)
        toolbar.addWidget(self.machine_combo)

        load_btn = QPushButton("📥 载入")
        load_btn.clicked.connect(self._load_machine_template)
        toolbar.addWidget(load_btn)

        save_template_btn = QPushButton("保存模板")
        save_template_btn.clicked.connect(self._save_machine_template)
        toolbar.addWidget(save_template_btn)

        toolbar.addStretch()

        save_btn = QPushButton("💾 保存")
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #007acc;
                color: white;
                font-weight: bold;
                padding: 6px 20px;
                border-radius: 4px;
                border: none;
            }
            QPushButton:hover { background-color: #005a9e; }
        """)
        save_btn.clicked.connect(self._save_settings)
        toolbar.addWidget(save_btn)

        main_layout.addLayout(toolbar)

        scroll_container = QWidget()
        scroll_layout = QVBoxLayout(scroll_container)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(0)

        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        scroll_layout.addLayout(content_layout)

        # 左侧导航
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(10, 10, 10, 10)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("settings_nav")
        self.nav_list.setFixedWidth(150)
        self.nav_list.addItems(["📋 通用", "🎯 开始", "🍵 处理"])
        self.nav_list.currentRowChanged.connect(self._navigate_to)
        left_layout.addWidget(self.nav_list)

        left_widget.setFixedWidth(180)
        content_layout.addWidget(left_widget)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFrameShape(QFrame.VLine)
        divider.setFrameShadow(QFrame.Sunken)
        self.divider = divider
        content_layout.addWidget(divider)

        # 右侧滚动区
        right_container = QWidget()
        right_container_layout = QVBoxLayout(right_container)
        right_container_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        self.settings_scroll = scroll
        scroll.setObjectName("settings_scroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("settings_scroll_content")
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setSpacing(15)
        self.scroll_layout.setContentsMargins(15, 15, 15, 15)

        # ---- 1. 通用 ----
        self.general_group = self._create_general_group()
        self.scroll_layout.addWidget(self.general_group)

        # ---- 2. 开始 ----
        self.start_group = self._create_start_group()
        self.scroll_layout.addWidget(self.start_group)

        # ---- 3. 处理（模块卡片） ----
        self.process_group = self._create_process_group()
        self.scroll_layout.addWidget(self.process_group)
        self._create_module_groups()

        self.nav_list.addItem("🏁 结束")

        # ---- 4. 结束 ----
        self.end_group = self._create_end_group()
        self.scroll_layout.addWidget(self.end_group)

        self.scroll_layout.addStretch()

        scroll.setWidget(self.scroll_content)
        right_container_layout.addWidget(scroll)
        content_layout.addWidget(right_container, stretch=1)

        # 底部提示栏
        self.hint_frame = QFrame()
        self.hint_frame.setObjectName("hint_frame")
        self.hint_frame.setFixedHeight(50)

        hint_layout = QHBoxLayout(self.hint_frame)
        hint_layout.setContentsMargins(15, 8, 15, 8)

        self.hint_label = QLabel("💡 提示: 点击左侧列表快速定位设置项")
        self.hint_label.setObjectName("hint_label")
        hint_layout.addWidget(self.hint_label)

        hint_layout.addStretch()

        self.hint_status = QLabel("●")
        self.hint_status.setObjectName("hint_status")
        hint_layout.addWidget(self.hint_status)

        main_layout.addWidget(scroll_container, stretch=1)
        main_layout.addWidget(self.hint_frame)

    # ------------------------------------------------------------------ #
    # 主题
    # ------------------------------------------------------------------ #
    def _style_group(self, group: QGroupBox, level: int):
        is_dark = get_theme_manager().current_theme == ThemeMode.DARK
        colors = get_nested_colors(is_dark, level)
        fg = colors['fg']
        bg = colors['bg']
        border = colors['border']
        group.setStyleSheet(f"""
            QGroupBox {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
                margin-top: 12px;
                padding: 12px 12px 8px 12px;
                color: {fg};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 2px 10px;
                color: {fg};
                font-weight: bold;
            }}
            QGroupBox QLabel {{
                color: {fg};
                background-color: transparent;
            }}
            QGroupBox QCheckBox {{
                color: {fg};
                background-color: transparent;
            }}
            QGroupBox QLineEdit,
            QGroupBox QComboBox,
            QGroupBox QSpinBox {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px 8px;
                color: {fg};
            }}
            QGroupBox QPushButton {{
                background-color: transparent;
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px 10px;
                color: {fg};
            }}
            QGroupBox QPushButton:hover {{
                border-color: #007acc;
                color: #007acc;
            }}
        """)

    def apply_theme(self, is_dark: bool):
        for child in self.findChildren(QWidget):
            if hasattr(child, "apply_theme"):
                child.apply_theme()

        for group in [
                self.general_group, self.start_group, self.process_group,
                self.end_group
        ]:
            self._style_group(group, 0)
        for group in self.module_groups:
            self._style_group(group, 1)

        self.update()
        self.repaint()

    # ------------------------------------------------------------------ #
    # 1. 通用
    # ------------------------------------------------------------------ #
    def _create_general_group(self) -> QGroupBox:
        group = QGroupBox("📋 通用 / General")
        group.setObjectName("section_group")
        layout = QGridLayout(group)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        layout.addWidget(QLabel("名称 / Name:"), 0, 0)
        self.machine_name_edit = QLineEdit()
        self.machine_name_edit.setPlaceholderText("当前机器名称 (将显示在 info 界面)")
        layout.addWidget(self.machine_name_edit, 0, 1, 1, 3)

        layout.addWidget(QLabel("模式 / Mode:"), 1, 0)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["单次 (Once)", "循环 (Scheduled)"])
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        layout.addWidget(self.mode_combo, 1, 1)

        layout.addWidget(QLabel("循环时间 / Schedule:"), 2, 0)
        self.schedule_spin = QSpinBox()
        self.schedule_spin.setRange(60, 86400)
        self.schedule_spin.setEnabled(False)
        layout.addWidget(self.schedule_spin, 2, 1)

        self.schedule_check = QCheckBox("使用全局设置")
        self.schedule_check.toggled.connect(
            lambda checked: self.schedule_spin.setEnabled(not checked))
        layout.addWidget(self.schedule_check, 2, 2)

        layout.addWidget(QLabel("(秒)"), 2, 3)

        layout.addWidget(QLabel("高级设置:"), 3, 0)
        adv_layout = QHBoxLayout()
        self.debug_check = QCheckBox("调试模式")
        self.debug_check.setToolTip("启用详细的调试日志")
        adv_layout.addWidget(self.debug_check)

        adv_layout.addWidget(QLabel("单处理文件夹最大数量:"))
        self.max_folders_spin = QSpinBox()
        self.max_folders_spin.setRange(0, 100000)
        self.max_folders_spin.setSpecialValueText("不限制")
        self.max_folders_spin.setValue(0)
        adv_layout.addWidget(self.max_folders_spin)
        adv_layout.addStretch()
        layout.addLayout(adv_layout, 3, 1, 1, 3)

        self._style_group(group, 0)
        return group

    # ------------------------------------------------------------------ #
    # 2. 开始
    # ------------------------------------------------------------------ #
    def _create_start_group(self) -> QGroupBox:
        group = QGroupBox("🎯 开始 / Start")
        group.setObjectName("section_group")
        layout = QGridLayout(group)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        layout.addWidget(QLabel("源文件夹路径 *:"), 0, 0)
        self.source_dir_edit = QLineEdit()
        self.source_dir_edit.setPlaceholderText("选择需要处理的源文件夹")
        layout.addWidget(self.source_dir_edit, 0, 1, 1, 2)
        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(
            lambda: self._browse_directory(self.source_dir_edit))
        layout.addWidget(browse_btn, 0, 3)

        layout.addWidget(QLabel("文件索引深度:"), 1, 0)
        self.list_depth_spin = QSpinBox()
        self.list_depth_spin.setRange(1, 10)
        self.list_depth_spin.setValue(3)
        layout.addWidget(self.list_depth_spin, 1, 1)
        layout.addWidget(QLabel("(递归扫描子目录的最大层数)"), 1, 2, 1, 2)

        self._style_group(group, 0)
        return group

    # ------------------------------------------------------------------ #
    # 3. 处理
    # ------------------------------------------------------------------ #
    def _create_process_group(self) -> QGroupBox:
        group = QGroupBox("⚙️ 处理 / Process")
        group.setObjectName("section_group")
        hint = QLabel("以下为当前已注册的处理模块，每个模块可独立启用并配置。")
        hint.setProperty("class", "hint_text")
        hint.setWordWrap(True)
        layout = QVBoxLayout(group)
        layout.addWidget(hint)
        self._style_group(group, 0)
        return group

    def _create_module_groups(self):
        registry = ModuleRegistry()
        modules = registry.discover()
        for module in modules:
            group = QGroupBox(f"📦 {module.display_name} / {module.name}")
            group.setObjectName("module_group")
            layout = QGridLayout(group)
            enabled = QCheckBox("启用模块")
            enabled.setChecked(True)
            layout.addWidget(enabled, 0, 0, 1, 2)
            controls = {}
            for row, setting in enumerate(module.settings, start=1):
                layout.addWidget(QLabel(setting.label), row, 0)
                control = create_control(setting, level=2)
                layout.addWidget(control, row, 1)
                controls[setting.key] = control
            self.module_controls[module.name] = controls
            self.module_enabled[module.name] = enabled
            self.module_groups.append(group)
            self.nav_list.addItem(f"　➤ {module.display_name}")
            self._style_group(group, 1)

        process_layout = self.process_group.layout()
        for g in self.module_groups:
            process_layout.addWidget(g)

    # ---- 递归加载 / 收集 ----
    def _set_control_value(self, control, value):
        if isinstance(control, StructArrayEditor):
            control.set_value(value if isinstance(value, list) else [])
            return
        if isinstance(control, ArrayEditor):
            control.set_value(value if isinstance(value, list) else [])
            return
        if isinstance(control, QCheckBox):
            control.setChecked(bool(value))
        elif isinstance(control, QSpinBox):
            control.setValue(int(value or 0))
        elif isinstance(control, QComboBox):
            if value is not None:
                control.setCurrentText(str(value))
        elif isinstance(control, QLineEdit):
            if isinstance(value, list):
                control.setText(", ".join(str(x) for x in value))
            elif value is not None:
                control.setText(str(value))
            else:
                control.setText("")

    def _get_control_value(self, control):
        if isinstance(control, StructArrayEditor):
            return control.value()
        if isinstance(control, ArrayEditor):
            return control.value()
        if isinstance(control, QCheckBox):
            return control.isChecked()
        if isinstance(control, QSpinBox):
            return control.value()
        if isinstance(control, QComboBox):
            return control.currentText()
        text = control.text().strip()
        if not text:
            return ""
        if "," in text:
            return [s.strip() for s in text.split(",") if s.strip()]
        return text

    def _load_module_settings(self, config):
        values = config.modules or {}
        for module_name, controls in self.module_controls.items():
            module_values = values.get(module_name, {})
            self.module_enabled[module_name].setChecked(
                module_values.get("enabled", True))
            for key, control in controls.items():
                if key not in module_values:
                    continue
                self._set_control_value(control, module_values[key])

    def _collect_module_settings(self, config):
        result = {}
        for module_name, controls in self.module_controls.items():
            values = {"enabled": self.module_enabled[module_name].isChecked()}
            for key, control in controls.items():
                values[key] = self._get_control_value(control)
            result[module_name] = values
        config.modules = result
        config.module_order = list(self.module_controls)

    # ------------------------------------------------------------------ #
    # 4. 结束
    # ------------------------------------------------------------------ #
    def _create_end_group(self) -> QGroupBox:
        group = QGroupBox("🏁 结束 / End")
        group.setObjectName("section_group")
        layout = QVBoxLayout(group)

        # a. 清理空文件夹
        self.cleanup_check = QCheckBox("清理空文件夹")
        self.cleanup_check.setToolTip("完成所有任务后清理空的文件夹")
        self.cleanup_check.toggled.connect(self._update_cleanup_state)
        layout.addWidget(self.cleanup_check)

        cleanup_box = QGroupBox("清理空文件夹设置")
        cleanup_box.setObjectName("sub_card")
        cleanup_layout = QGridLayout(cleanup_box)
        cleanup_layout.setHorizontalSpacing(15)
        cleanup_layout.setVerticalSpacing(8)

        cleanup_layout.addWidget(QLabel("清理深度:"), 0, 0)
        self.cleanup_depth_spin = QSpinBox()
        self.cleanup_depth_spin.setRange(1, 10)
        self.cleanup_depth_spin.setValue(2)
        cleanup_layout.addWidget(self.cleanup_depth_spin, 0, 1)

        cleanup_layout.addWidget(QLabel("文件夹黑名单 (跳过):"), 1, 0)
        self.cleanup_blacklist_edit = QLineEdit()
        self.cleanup_blacklist_edit.setPlaceholderText(
            "多个名称用逗号分隔, 如 .git, cache, temp")
        cleanup_layout.addWidget(self.cleanup_blacklist_edit, 1, 1)

        layout.addWidget(cleanup_box)
        self.cleanup_box = cleanup_box

        # b. 日志保存
        self.log_save_check = QCheckBox("保存日志到文件")
        self.log_save_check.setToolTip("勾选后任务日志将保存到指定路径")
        self.log_save_check.toggled.connect(self._update_log_save_state)
        layout.addWidget(self.log_save_check)

        log_box = QGroupBox("日志保存设置")
        log_box.setObjectName("sub_card")
        log_layout = QGridLayout(log_box)
        log_layout.setHorizontalSpacing(15)
        log_layout.setVerticalSpacing(8)

        log_layout.addWidget(QLabel("保存路径:"), 0, 0)
        self.log_save_path_edit = QLineEdit()
        self.log_save_path_edit.setPlaceholderText("留空使用默认路径 (全局log路径\\任务名\\)")
        self.log_save_path_edit.setEnabled(False)
        log_layout.addWidget(self.log_save_path_edit, 0, 1)

        log_browse_btn = QPushButton("浏览...")
        log_browse_btn.clicked.connect(
            lambda: self._browse_directory(self.log_save_path_edit))
        log_browse_btn.setEnabled(False)
        self.log_browse_btn = log_browse_btn
        log_layout.addWidget(log_browse_btn, 0, 2)

        layout.addWidget(log_box)
        self.log_box = log_box

        self._update_cleanup_state(False)
        self._update_log_save_state(False)

        self._style_group(group, 0)
        return group

    def _update_cleanup_state(self, enabled: bool):
        self.cleanup_box.setEnabled(enabled)

    def _update_log_save_state(self, enabled: bool):
        self.log_box.setEnabled(enabled)
        self.log_save_path_edit.setEnabled(enabled)
        self.log_browse_btn.setEnabled(enabled)
        if enabled:
            path = self.log_save_path_edit.text().strip()
            if not path:
                task = self.controller.get_task(self.task_id)
                if task:
                    default_log_dir = Path(str(
                        get_config_path())) / "logs" / task.config.task_name
                    self.log_save_path_edit.setText(str(default_log_dir))

    # ------------------------------------------------------------------ #
    # 设置加载 / 保存
    # ------------------------------------------------------------------ #
    def _load_settings(self):
        task = self.controller.get_task(self.task_id)
        if not task:
            return
        config = task.config

        # 通用
        self.machine_combo.setCurrentIndex(config.machine_index)
        self.mode_combo.setCurrentIndex(1 if config.task_mode ==
                                        TaskMode.SCHEDULED else 0)
        self.schedule_spin.setValue(config.schedule_time or 3600)
        self.machine_name_edit.setText(task.machine_name)
        self.debug_check.setChecked(config.debug)
        self.max_folders_spin.setValue(
            getattr(config, 'max_folders_per_run', 0))

        # 开始
        self.source_dir_edit.setText(config.directory)
        self.list_depth_spin.setValue(config.list_depth)

        # 处理（模块）
        self._load_module_settings(config)

        # 结束
        self.cleanup_check.setChecked(getattr(config, 'cleanup_enabled',
                                              False))
        self.cleanup_depth_spin.setValue(getattr(config, 'cleanup_depth', 2))
        blacklist = getattr(config, 'cleanup_blacklist', [])
        self.cleanup_blacklist_edit.setText(
            ", ".join(blacklist) if isinstance(blacklist, list) else "")

        self.log_save_check.setChecked(
            getattr(config, 'log_save_enabled', False))
        self.log_save_path_edit.setText(getattr(config, 'log_save_path', ''))

        self._update_cleanup_state(self.cleanup_check.isChecked())
        self._update_log_save_state(self.log_save_check.isChecked())

    def _save_settings(self):
        if self._validating:
            return

        errors = self._validate_settings()
        if errors:
            self._show_errors(errors)
            return
        self._clear_error_styles()

        task = self.controller.get_task(self.task_id)
        if not task:
            return
        config = task.config

        # 通用
        config.task_mode = TaskMode.SCHEDULED if self.mode_combo.currentIndex(
        ) == 1 else TaskMode.ONCE
        config.machine_index = self.machine_combo.currentIndex()
        machine_names = self.controller.get_machine_names()
        if 0 <= config.machine_index < len(machine_names):
            task.machine_name = machine_names[config.machine_index]
        config.schedule_time = self.schedule_spin.value(
        ) if self.mode_combo.currentIndex() == 1 else None
        config.debug = self.debug_check.isChecked()
        config.max_folders_per_run = self.max_folders_spin.value()

        # 开始
        config.directory = self.source_dir_edit.text().strip()
        config.list_depth = self.list_depth_spin.value()

        # 处理
        self._collect_module_settings(config)

        # 结束
        config.cleanup_enabled = self.cleanup_check.isChecked()
        config.cleanup_depth = self.cleanup_depth_spin.value()
        blacklist_text = self.cleanup_blacklist_edit.text().strip()
        config.cleanup_blacklist = [
            item.strip() for item in blacklist_text.split(",") if item.strip()
        ] if blacklist_text else []

        config.log_save_enabled = self.log_save_check.isChecked()
        config.log_save_path = self.log_save_path_edit.text().strip()

        self.controller.update_task_settings(self.task_id, config)
        self.controller.save_task(self.task_id)
        self.settings_changed.emit()
        self.hint_label.setText("✅ 设置已保存")
        self.hint_label.setStyleSheet("""
            QLabel {
                color: #27ae60;
                font-size: 12px;
                padding: 8px;
                background-color: #1a3a1a;
                border-radius: 4px;
            }
        """)
        self.settings_saved.emit(self.task_id)

    # ------------------------------------------------------------------ #
    # 校验
    # ------------------------------------------------------------------ #
    def _validate_settings(self) -> list:
        errors = []
        task = self.controller.get_task(self.task_id)
        if task:
            valid, msg = validate_task_name(task.config.task_name)
            if not valid:
                errors.append(msg)

        source_dir = self.source_dir_edit.text().strip()
        if not source_dir:
            errors.append("源文件夹路径不能为空")
        elif not validate_directory(source_dir, create=False)[0]:
            errors.append(f"源文件夹路径无效: {source_dir}")

        if self.cleanup_check.isChecked():
            if self.cleanup_depth_spin.value() > self.list_depth_spin.value():
                errors.append("清理深度必须小于或等于文件索引深度")

        if self.log_save_check.isChecked():
            log_path = self.log_save_path_edit.text().strip()
            if log_path and not validate_directory(log_path, create=True)[0]:
                errors.append(f"日志保存路径无效: {log_path}")

        return errors

    def _show_errors(self, errors: list):
        error_text = "发现以下问题:\n\n" + "\n".join(f"• {e}" for e in errors)
        QMessageBox.warning(self, "验证失败", error_text)
        self._highlight_errors(errors)

    def _highlight_errors(self, errors: list):
        self._clear_error_styles()
        for error in errors:
            if "源文件夹" in error:
                self.source_dir_edit.setStyleSheet(
                    "border: 1px solid #e74c3c;")
            elif "清理深度" in error:
                self.cleanup_depth_spin.setStyleSheet(
                    "border: 1px solid #e74c3c;")
            elif "日志保存路径" in error:
                self.log_save_path_edit.setStyleSheet(
                    "border: 1px solid #e74c3c;")

    def _clear_error_styles(self):
        self.source_dir_edit.setStyleSheet("")
        self.cleanup_depth_spin.setStyleSheet("")
        self.log_save_path_edit.setStyleSheet("")

    # ------------------------------------------------------------------ #
    # 公共方法
    # ------------------------------------------------------------------ #
    def _on_mode_changed(self, index: int):
        is_scheduled = index == 1
        self.schedule_spin.setEnabled(is_scheduled
                                      and not self.schedule_check.isChecked())
        self.schedule_check.setEnabled(is_scheduled)

    def _browse_directory(self, line_edit: QLineEdit):
        directory = QFileDialog.getExistingDirectory(self, "选择目录")
        if directory:
            line_edit.setText(directory)

    def _load_machine_template(self):
        name = self.machine_combo.currentText().strip()
        template = self.controller.get_machine_template(name)
        if not template:
            QMessageBox.warning(self, "模板不存在", f"未找到机器模板：{name}")
            return
        reply = QMessageBox.question(self, "确认载入",
                                     f'载入模板「{name}」将覆盖当前设置，是否继续？',
                                     QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return

        task = self.controller.get_task(self.task_id)
        if not task:
            return
        config = task.config

        start = template.get("start", {})
        processing = template.get("processing", {})
        end = template.get("end", {})

        self.source_dir_edit.setText(start.get("directory", ""))
        self.list_depth_spin.setValue(start.get("list_depth", 3))
        self.machine_name_edit.setText(start.get("machine", name))
        config.directory = start.get("directory", "")
        config.list_depth = start.get("list_depth", 3)

        if processing:
            modules = config.modules or {}

            cc_enabled = processing.get("cc_enabled", True)
            cc_time = processing.get("cc_time", 10)
            cc_tasks = processing.get("cc_tasks", [])
            archive_enabled = processing.get("archive_enabled", True)
            zip_time = processing.get("zip_time", 100)
            zip_qty = processing.get("zip_qty", 50)
            zip_args = processing.get("zip_args", "")
            save_depth = processing.get("save_depth", 1)
            archive_dir = processing.get("archive_dir", "")

            file_cdc_mod = modules.setdefault("file_CDC", {})
            file_cdc_mod["enabled"] = cc_enabled
            file_cdc_mod["time_threshold"] = cc_time
            file_cdc_mod["cc_tasks"] = {
                "Tasks":
                cc_tasks if isinstance(cc_tasks, list) else cc_tasks.get(
                    "Tasks", []),
                "markDepth":
                processing.get("mark_depth", 0),
            }

            archive_mod = modules.setdefault("archive", {})
            archive_mod["enabled"] = archive_enabled
            archive_mod["time_threshold"] = zip_time
            archive_mod["quantity"] = zip_qty
            archive_mod["arguments"] = zip_args
            archive_mod["save_depth"] = save_depth
            archive_mod["target_directory"] = archive_dir

            config.disable_cc = not cc_enabled
            config.disable_archive = not archive_enabled
            config.modules = modules

            explicit_modules = processing.get("modules") or processing.get(
                "module_settings")
            if explicit_modules:
                for mod_name, mod_values in explicit_modules.items():
                    modules[mod_name] = mod_values
                config.modules = modules
            self._load_module_settings(config)

        config.cleanup_enabled = end.get("cleanup_enabled", False)
        config.cleanup_depth = end.get("cleanup_depth",
                                       end.get("clean_depth", 2))
        cleanup_blacklist = end.get("cleanup_blacklist", [])
        config.cleanup_blacklist = cleanup_blacklist
        config.log_save_enabled = end.get("log_save_enabled", False)
        config.log_save_path = end.get("log_save_path", "")

        self.cleanup_check.setChecked(config.cleanup_enabled)
        self.cleanup_depth_spin.setValue(config.cleanup_depth)
        self.cleanup_blacklist_edit.setText(", ".join(
            cleanup_blacklist) if isinstance(cleanup_blacklist, list) else "")
        self.log_save_check.setChecked(config.log_save_enabled)
        self.log_save_path_edit.setText(config.log_save_path)

        self._update_cleanup_state(self.cleanup_check.isChecked())
        self._update_log_save_state(self.log_save_check.isChecked())
        self._set_hint("✅ 已载入机器模板")

    def _save_machine_template(self):
        name = self.machine_name_edit.text().strip()
        if not name:
            self.machine_name_edit.setStyleSheet("border: 1px solid #e74c3c;")
            self._set_hint("请填写机器名称后再保存模板", error=True)
            QMessageBox.warning(self, "无法保存", "机器名称不能为空")
            return

        task = self.controller.get_task(self.task_id)
        if not task:
            return
        self._collect_settings(task.config)
        result = self.controller.save_machine_template(name, task.config)
        if result == "exists":
            reply = QMessageBox.question(self, "模板已存在", f'模板「{name}」已存在，是否覆盖？',
                                         QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                result = self.controller.save_machine_template(name,
                                                               task.config,
                                                               overwrite=True)
        if result == "ok":
            self._set_hint("✅ 机器模板已保存")
        else:
            self._set_hint("保存机器模板失败", error=True)

    def _collect_settings(self, config):
        config.directory = self.source_dir_edit.text().strip()
        config.list_depth = self.list_depth_spin.value()
        config.debug = self.debug_check.isChecked()
        config.max_folders_per_run = self.max_folders_spin.value()
        config.cleanup_enabled = self.cleanup_check.isChecked()
        config.cleanup_depth = self.cleanup_depth_spin.value()
        blacklist_text = self.cleanup_blacklist_edit.text().strip()
        config.cleanup_blacklist = [
            item.strip() for item in blacklist_text.split(",") if item.strip()
        ] if blacklist_text else []
        config.log_save_enabled = self.log_save_check.isChecked()
        config.log_save_path = self.log_save_path_edit.text().strip()

    def _set_hint(self, text: str, error: bool = False):
        color = "#e74c3c" if error else "#27ae60"
        self.hint_label.setText(text)
        self.hint_label.setStyleSheet("""
            QLabel {
                color: %s;
                font-size: 12px;
                padding: 8px;
                background-color: #1a3a1a;
                border-radius: 4px;
            }
        """ % color)

    def _navigate_to(self, index: int):
        groups = [
            self.general_group, self.start_group, self.process_group,
            *self.module_groups, self.end_group
        ]
        if 0 <= index < len(groups):
            group = groups[index]
            abs_y = group.mapTo(self.scroll_content, QPoint(0, 0)).y()
            scrollbar = self.settings_scroll.verticalScrollBar()
            scrollbar.setValue(abs_y)

            self._flash_group(group)

            hint_texts = [
                "通用: 配置名称、模式、循环时间及高级设置",
                "开始: 配置源文件夹及索引深度",
                "处理: 配置各个处理模块的详细参数",
            ]
            for module in self.module_groups:
                hint_texts.append(f"{module.title()}: 配置模块参数")
            hint_texts.append("结束: 配置清理空文件夹及日志保存")

            if index < len(hint_texts):
                self.hint_label.setText(f"💡 {hint_texts[index]}")
                self.hint_label.setStyleSheet("")

    def _flash_group(self, group: QGroupBox):
        self._flash_group_ref = group
        self._flash_count = 0
        self._flash_target = 6
        self._flash_timer = QTimer(self)
        self._flash_timer.setInterval(120)
        self._flash_timer.timeout.connect(self._do_flash_step)
        self._flash_timer.start()

    def _build_flash_style(self) -> str:
        is_dark = get_theme_manager().current_theme.value == "dark"
        if is_dark:
            return """
                QGroupBox {
                    border: 1px solid #007acc;
                    background-color: #1a3a5c;
                }
                QGroupBox::title {
                    color: #007acc;
                }
            """
        else:
            return """
                QGroupBox {
                    border: 1px solid #007acc;
                    background-color: #d0e4f5;
                }
                QGroupBox::title {
                    color: #007acc;
                }
            """

    def _do_flash_step(self):
        if not hasattr(self,
                       '_flash_group_ref') or self._flash_group_ref is None:
            self._flash_timer.stop()
            return
        if self._flash_count >= self._flash_target:
            self._flash_group_ref.setStyleSheet("")
            self._flash_group_ref = None
            self._flash_timer.stop()
            return
        if self._flash_count % 2 == 0:
            self._flash_group_ref.setStyleSheet(self._build_flash_style())
        else:
            self._flash_group_ref.setStyleSheet("")
        self._flash_count += 1

    def refresh(self):
        self._load_settings()
