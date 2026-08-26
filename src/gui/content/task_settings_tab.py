# src/gui/content/task_settings_tab.py
"""
任务设置Tab - 编辑任务配置
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QLineEdit, QSpinBox, QCheckBox,
                               QComboBox, QPushButton, QGroupBox, QGridLayout,
                               QTabWidget, QListWidget, QListWidgetItem,
                               QFileDialog, QMessageBox, QStackedWidget,
                               QFrame)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from ...controllers.task_controller import TaskController
from ...models.task import TaskConfig, TaskMode, CCTaskConfig
from ...utils.validators import (validate_task_name, validate_directory,
                                 validate_zip_args, validate_zip_qty)
from ...utils.path_utils import get_config_path
from ...core.core_Modules import ModuleRegistry


class TaskSettingsTab(QWidget):
    """任务设置Tab - 提示栏固定在底部"""

    settings_changed = Signal()
    settings_saved = Signal(str)

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self.cc_task_items = []
        self.module_groups = []
        self.module_controls = {}
        self.module_enabled = {}
        self._validating = False

        self._setup_ui()
        self._load_settings()

    def _setup_ui(self):
        """设置UI - 提示栏固定在底部"""
        # 主布局 - 垂直
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ========== 顶部工具栏 ==========
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(10, 10, 10, 10)

        toolbar.addWidget(QLabel("模板:"))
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
            QPushButton:hover {
                background-color: #005a9e;
            }
        """)
        save_btn.clicked.connect(self._save_settings)
        toolbar.addWidget(save_btn)

        main_layout.addLayout(toolbar)

        # ========== 分割器 (设置内容 + 提示栏) ==========
        # 使用布局分开滚动区域和提示栏

        # 内容区域 - 可滚动
        scroll_container = QWidget()
        scroll_layout = QVBoxLayout(scroll_container)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(0)

        # 固定布局：左侧导航 + 普通分隔线 + 右侧设置
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        scroll_layout.addLayout(content_layout)

        # 左侧：快速定位
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(10, 10, 10, 10)

        self.nav_list = QListWidget()
        self.nav_list.addItems(["📋 通用", "🧹 CC任务", "📦 压缩"])
        self.nav_list.setFixedWidth(150)
        self.nav_list.setStyleSheet("""
            QListWidget {
                background-color: #252526;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                color: #cccccc;
            }
            QListWidget::item {
                padding: 8px 12px;
            }
            QListWidget::item:selected {
                background-color: #2d2d2d;
                color: #ffffff;
            }
            QListWidget::item:hover {
                background-color: #2d2d2d;
            }
        """)
        self.nav_list.currentRowChanged.connect(self._navigate_to)
        left_layout.addWidget(self.nav_list)

        left_widget.setFixedWidth(180)
        content_layout.addWidget(left_widget)

        divider = QFrame()
        divider.setFrameShape(QFrame.VLine)
        divider.setFrameShadow(QFrame.Sunken)
        self.divider = divider
        content_layout.addWidget(divider)

        # 右侧：设置内容 (带滚动)
        right_container = QWidget()
        right_container_layout = QVBoxLayout(right_container)
        right_container_layout.setContentsMargins(0, 0, 0, 0)

        # 滚动区域
        scroll = QScrollArea()
        self.settings_scroll = scroll
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("""
            QScrollArea {
                background-color: #1e1e1e;
                border: 1px solid #3c3c3c;
                border-radius: 4px;
            }
            QScrollBar:vertical {
                background-color: #1e1e1e;
                width: 8px;
            }
            QScrollBar::handle:vertical {
                background-color: #3c3c3c;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #4c4c4c;
            }
        """)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("settings_scroll_content")
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setSpacing(15)
        self.scroll_layout.setContentsMargins(15, 15, 15, 15)

        # 通用设置
        self.general_group = self._create_general_group()
        self.scroll_layout.addWidget(self.general_group)

        # CC任务设置
        self.cc_group = self._create_cc_group()
        self.scroll_layout.addWidget(self.cc_group)

        # 压缩设置
        self.zip_group = self._create_zip_group()
        self.scroll_layout.addWidget(self.zip_group)

        self._create_module_groups()

        # 高级设置
        self.advance_group = self._create_advance_group()
        self.scroll_layout.addWidget(self.advance_group)
        self.nav_list.addItem("⚙️ 高级")

        # 底部弹性空间
        self.scroll_layout.addStretch()

        scroll.setWidget(self.scroll_content)
        right_container_layout.addWidget(scroll)

        content_layout.addWidget(right_container, stretch=1)

        # ========== 提示栏 (固定在底部) ==========
        self.hint_frame = QFrame()
        hint_frame = self.hint_frame
        hint_frame.setFixedHeight(50)
        hint_frame.setStyleSheet("""
            QFrame {
                background-color: #2d2d2d;
                border-top: 1px solid #3c3c3c;
            }
        """)

        hint_layout = QHBoxLayout(hint_frame)
        hint_layout.setContentsMargins(15, 8, 15, 8)

        self.hint_label = QLabel("💡 提示: 点击左侧列表快速定位设置项")
        self.hint_label.setStyleSheet("""
            QLabel {
                color: #888888;
                font-size: 12px;
            }
        """)
        hint_layout.addWidget(self.hint_label)

        hint_layout.addStretch()

        # 状态指示器
        self.hint_status = QLabel("●")
        self.hint_status.setStyleSheet("color: #555555; font-size: 12px;")
        hint_layout.addWidget(self.hint_status)

        # 添加到主布局 (滚动容器 + 提示栏)
        main_layout.addWidget(scroll_container, stretch=1)  # 可滚动区域占满剩余空间
        main_layout.addWidget(hint_frame)  # 提示栏固定在底部

    def apply_theme(self, is_dark: bool):
        """更新任务设置页主题颜色"""
        background = "#1e1e1e" if is_dark else "#ffffff"
        panel = "#252526" if is_dark else "#f7f7f7"
        text = "#cccccc" if is_dark else "#1e1e1e"
        border = "#3c3c3c" if is_dark else "#d0d0d0"
        selected = "#2d2d2d" if is_dark else "#dceeff"
        self.nav_list.setStyleSheet(f"""
            QListWidget {{ background-color: {panel}; border: 1px solid {border};
                border-radius: 4px; color: {text}; }}
            QListWidget::item {{ padding: 8px 12px; }}
            QListWidget::item:selected {{ background-color: {selected}; color: {text}; }}
            QListWidget::item:hover {{ background-color: {selected}; }}
        """)
        self.settings_scroll.setStyleSheet(f"""
            QScrollArea {{ background-color: {background}; border: 1px solid {border};
                border-radius: 4px; }}
            QWidget#settings_scroll_content {{ background-color: {background}; }}
            QScrollBar:vertical {{ background-color: {background}; width: 8px; }}
            QScrollBar::handle:vertical {{ background-color: {border}; border-radius: 4px; }}
        """)
        self.divider.setStyleSheet(f"QFrame {{ color: {border}; }}")
        self.hint_frame.setStyleSheet(f"""
            QFrame {{ background-color: {panel}; border-top: 1px solid {border}; }}
        """)
        secondary = "#888888" if is_dark else "#666666"
        self.hint_label.setStyleSheet(
            f"QLabel {{ color: {secondary}; font-size: 12px; }}")
        self.hint_status.setStyleSheet(
            f"color: {'#555555' if is_dark else '#aaaaaa'}; font-size: 12px;")

    # ... 其余方法保持不变 ...

    def _create_general_group(self) -> QGroupBox:
        """创建通用设置组"""
        group = QGroupBox("📋 通用 / General")
        group.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                margin-top: 12px;
                padding-top: 12px;
            }
            QGroupBox::title {
                color: #cccccc;
                padding: 0 8px;
            }
        """)
        layout = QGridLayout(group)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        # 模式
        layout.addWidget(QLabel("模式 / Mode:"), 0, 0)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["单次 (Once)", "定时 (Scheduled)"])
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        layout.addWidget(self.mode_combo, 0, 1)

        # 定时时间
        layout.addWidget(QLabel("定时时间 / Schedule Time:"), 1, 0)
        self.schedule_spin = QSpinBox()
        self.schedule_spin.setRange(60, 86400)
        self.schedule_spin.setEnabled(False)
        layout.addWidget(self.schedule_spin, 1, 1)

        layout.addWidget(QLabel("(秒) 或使用全局设置"), 1, 2)
        self.schedule_check = QCheckBox("使用全局设置")
        self.schedule_check.toggled.connect(
            lambda checked: self.schedule_spin.setEnabled(not checked))
        layout.addWidget(self.schedule_check, 1, 3)

        # 源文件夹
        layout.addWidget(QLabel("源文件夹路径 *:"), 2, 0)
        self.source_dir_edit = QLineEdit()
        self.source_dir_edit.setPlaceholderText("选择需要处理的文件夹")
        layout.addWidget(self.source_dir_edit, 2, 1, 1, 2)
        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(
            lambda: self._browse_directory(self.source_dir_edit))
        layout.addWidget(browse_btn, 2, 3)

        # 目标文件夹
        layout.addWidget(QLabel("目标文件夹路径:"), 3, 0)
        self.target_dir_edit = QLineEdit()
        self.target_dir_edit.setPlaceholderText("为空则默认使用源文件夹路径")
        layout.addWidget(self.target_dir_edit, 3, 1, 1, 2)
        browse_target_btn = QPushButton("浏览...")
        browse_target_btn.clicked.connect(
            lambda: self._browse_directory(self.target_dir_edit))
        layout.addWidget(browse_target_btn, 3, 3)

        # 机器名称
        layout.addWidget(QLabel("机器名称:"), 4, 0)
        self.machine_name_edit = QLineEdit()
        layout.addWidget(self.machine_name_edit, 4, 1, 1, 3)

        # 文件夹索引深度
        layout.addWidget(QLabel("文件夹索引深度:"), 5, 0)
        depth_layout = QHBoxLayout()
        self.list_depth_spin = QSpinBox()
        self.list_depth_spin.setRange(1, 10)
        depth_layout.addWidget(self.list_depth_spin)
        depth_layout.addWidget(QLabel(" ≥ "))
        self.clean_depth_spin = QSpinBox()
        self.clean_depth_spin.setRange(1, 10)
        depth_layout.addWidget(self.clean_depth_spin)
        depth_layout.addWidget(QLabel(" ≥ "))
        self.save_depth_spin = QSpinBox()
        self.save_depth_spin.setRange(1, 10)
        depth_layout.addWidget(self.save_depth_spin)
        depth_layout.addStretch()
        layout.addLayout(depth_layout, 5, 1, 1, 3)

        # 设置深度约束
        self.list_depth_spin.valueChanged.connect(
            lambda v: self.clean_depth_spin.setMinimum(v))
        self.clean_depth_spin.valueChanged.connect(
            lambda v: self.save_depth_spin.setMinimum(v))

        return group

    def _create_module_groups(self):
        """根据模块协议生成任务级参数区块。"""
        registry = ModuleRegistry()
        for module in registry.discover():
            group = QGroupBox(f"{module.display_name} / {module.name}")
            layout = QGridLayout(group)
            enabled = QCheckBox("启用模块")
            enabled.setChecked(True)
            layout.addWidget(enabled, 0, 0, 1, 2)
            controls = {}
            for row, setting in enumerate(module.settings, start=1):
                layout.addWidget(QLabel(setting.label), row, 0)
                control = self._create_module_control(setting)
                layout.addWidget(control, row, 1)
                controls[setting.key] = control
            self.scroll_layout.addWidget(group)
            self.module_groups.append(group)
            self.module_controls[module.name] = controls
            self.module_enabled[module.name] = enabled
            self.nav_list.addItem(module.display_name)

    @staticmethod
    def _create_module_control(setting):
        """创建模块参数控件。"""
        if setting.value_type == "boolean":
            control = QCheckBox()
            control.setChecked(bool(setting.default))
            return control
        if setting.value_type == "integer":
            control = QSpinBox()
            control.setRange(0, 1000000)
            control.setValue(int(setting.default or 0))
            return control
        if setting.value_type == "choice":
            control = QComboBox()
            control.addItems(setting.choices)
            if setting.default in setting.choices:
                control.setCurrentText(setting.default)
            return control
        control = QLineEdit()
        value = setting.default
        control.setText(
            ", ".join(value) if isinstance(value, list) else str(value or ""))
        return control

    def _load_module_settings(self, config):
        """将配置值加载到动态模块控件。"""
        values = config.module_settings or {}
        for module_name, controls in self.module_controls.items():
            module_values = values.get(module_name, {})
            self.module_enabled[module_name].setChecked(
                module_values.get("enabled", True))
            for key, control in controls.items():
                if key not in module_values:
                    continue
                value = module_values[key]
                if isinstance(control, QCheckBox):
                    control.setChecked(bool(value))
                elif isinstance(control, QSpinBox):
                    control.setValue(int(value))
                elif isinstance(control, QComboBox):
                    control.setCurrentText(str(value))
                else:
                    control.setText(", ".join(value) if isinstance(
                        value, list) else str(value))

    def _collect_module_settings(self, config):
        """收集动态模块控件值。"""
        result = {}
        for module_name, controls in self.module_controls.items():
            values = {"enabled": self.module_enabled[module_name].isChecked()}
            for key, control in controls.items():
                if isinstance(control, QCheckBox):
                    values[key] = control.isChecked()
                elif isinstance(control, QSpinBox):
                    values[key] = control.value()
                elif isinstance(control, QComboBox):
                    values[key] = control.currentText()
                else:
                    text = control.text().strip()
                    values[key] = [
                        item.strip() for item in text.split(",")
                        if item.strip()
                    ]
            result[module_name] = values
        config.module_settings = result
        config.module_order = list(self.module_controls)

    def _create_cc_group(self) -> QGroupBox:
        """创建CC任务设置组"""
        group = QGroupBox("🧹 CC任务设置 / CC Task Setup")
        group.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                margin-top: 12px;
                padding-top: 12px;
            }
            QGroupBox::title {
                color: #cccccc;
                padding: 0 8px;
            }
        """)
        layout = QVBoxLayout(group)

        # 启用CC
        cc_enable_layout = QHBoxLayout()
        self.cc_enable_check = QCheckBox("启用CC任务")
        self.cc_enable_check.setChecked(True)
        cc_enable_layout.addWidget(self.cc_enable_check)
        cc_enable_layout.addStretch()
        layout.addLayout(cc_enable_layout)

        # 文件存在时长阈值
        threshold_layout = QHBoxLayout()
        threshold_layout.addWidget(QLabel("文件存在时长阈值 (秒):"))
        self.cc_threshold_spin = QSpinBox()
        self.cc_threshold_spin.setRange(0, 3600)
        threshold_layout.addWidget(self.cc_threshold_spin)
        threshold_layout.addStretch()
        layout.addLayout(threshold_layout)

        # CC任务列表
        layout.addWidget(QLabel("CC任务列表:"))

        self.cc_tasks_tab = QTabWidget()
        self.cc_tasks_tab.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                background-color: #1e1e1e;
            }
            QTabBar::tab {
                padding: 4px 12px;
                background-color: transparent;
                color: #cccccc;
            }
            QTabBar::tab:selected {
                background-color: #2d2d2d;
            }
        """)
        layout.addWidget(self.cc_tasks_tab)

        # 添加任务按钮
        add_cc_btn = QPushButton("＋ 添加CC任务")
        add_cc_btn.clicked.connect(self._add_cc_task)
        layout.addWidget(add_cc_btn)

        # 完成标志深度
        mark_layout = QHBoxLayout()
        mark_layout.addWidget(QLabel("完成标志深度 / markDepth:"))
        self.mark_depth_spin = QSpinBox()
        self.mark_depth_spin.setRange(0, 10)
        mark_layout.addWidget(self.mark_depth_spin)
        mark_layout.addStretch()
        layout.addLayout(mark_layout)

        return group

    def _create_zip_group(self) -> QGroupBox:
        """创建压缩设置组"""
        group = QGroupBox("📦 压缩设置 / Archive Setup")
        group.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                margin-top: 12px;
                padding-top: 12px;
            }
            QGroupBox::title {
                color: #cccccc;
                padding: 0 8px;
            }
        """)
        layout = QGridLayout(group)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)

        # 启用压缩
        self.zip_enable_check = QCheckBox("启用压缩任务")
        self.zip_enable_check.setChecked(True)
        layout.addWidget(self.zip_enable_check, 0, 0, 1, 4)

        # 文件存在时长阈值
        layout.addWidget(QLabel("文件存在时长阈值 (秒):"), 1, 0)
        self.zip_threshold_spin = QSpinBox()
        self.zip_threshold_spin.setRange(0, 3600)
        layout.addWidget(self.zip_threshold_spin, 1, 1)

        # 单次压缩数量
        layout.addWidget(QLabel("单次压缩数量 *:"), 2, 0)
        self.zip_qty_spin = QSpinBox()
        self.zip_qty_spin.setRange(1, 10000)
        layout.addWidget(self.zip_qty_spin, 2, 1)

        # 7-Zip参数
        layout.addWidget(QLabel("7-Zip参数 *:"), 3, 0)
        self.zip_args_edit = QLineEdit()
        self.zip_args_edit.setPlaceholderText("t7z-mx5-mmt2")
        layout.addWidget(self.zip_args_edit, 3, 1, 1, 3)

        return group

    def _create_advance_group(self) -> QGroupBox:
        """创建高级设置组"""
        group = QGroupBox("⚙️ 高级设置 / Advance Setup")
        group.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3c3c3c;
                border-radius: 4px;
                margin-top: 12px;
                padding-top: 12px;
            }
            QGroupBox::title {
                color: #cccccc;
                padding: 0 8px;
            }
        """)
        layout = QVBoxLayout(group)

        self.disable_cc_check = QCheckBox("禁用 CCTask")
        self.disable_cc_check.setToolTip("禁用所有CC清理任务")
        layout.addWidget(self.disable_cc_check)

        self.disable_archive_check = QCheckBox("禁用压缩")
        self.disable_archive_check.setToolTip("禁用所有压缩任务")
        layout.addWidget(self.disable_archive_check)

        self.debug_check = QCheckBox("调试模式")
        self.debug_check.setToolTip("启用详细的调试日志")
        layout.addWidget(self.debug_check)

        return group

    def _load_settings(self):
        """加载设置"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return

        config = task.config

        # 通用设置
        self.machine_combo.setCurrentIndex(config.machine_index)
        self.mode_combo.setCurrentIndex(1 if config.task_mode ==
                                        TaskMode.SCHEDULED else 0)
        self.schedule_spin.setValue(config.schedule_time or 3600)
        self.source_dir_edit.setText(config.directory)
        self.target_dir_edit.setText(config.archive_dir)
        self.machine_name_edit.setText(task.machine_name)

        # 深度设置
        self.list_depth_spin.setValue(getattr(config, 'list_depth', 3))
        self.clean_depth_spin.setValue(getattr(config, 'clean_depth', 2))
        self.save_depth_spin.setValue(getattr(config, 'save_depth', 1))

        # CC设置
        self.cc_enable_check.setChecked(not config.ccdisable)
        self.cc_threshold_spin.setValue(config.cc_time)
        self.mark_depth_spin.setValue(getattr(config, 'mark_depth', 0))

        # 加载CC任务
        cc_tasks = getattr(config, 'cc_tasks', [])
        for task_data in cc_tasks:
            self._add_cc_task_from_data(task_data)

        # 压缩设置
        self.zip_enable_check.setChecked(not config.ardisable)
        self.zip_threshold_spin.setValue(config.zip_time)
        self.zip_qty_spin.setValue(config.zip_qty)
        self.zip_args_edit.setText(config.zip_args)
        self._load_module_settings(config)

        # 高级设置
        self.disable_cc_check.setChecked(config.ccdisable)
        self.disable_archive_check.setChecked(config.ardisable)
        self.debug_check.setChecked(config.debug)

        # 同步CC禁用状态
        self.disable_cc_check.toggled.connect(
            lambda checked: self.cc_enable_check.setEnabled(not checked))
        self.disable_archive_check.toggled.connect(
            lambda checked: self.zip_enable_check.setEnabled(not checked))

    def _save_settings(self):
        """保存设置"""
        if self._validating:
            return

        # 验证
        errors = self._validate_settings()
        if errors:
            self._show_errors(errors)
            return

        self._clear_error_styles()

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        # 更新配置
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
        config.directory = self.source_dir_edit.text().strip()
        config.archive_dir = self.target_dir_edit.text().strip()
        config.list_depth = self.list_depth_spin.value()
        config.clean_depth = self.clean_depth_spin.value()
        config.save_depth = self.save_depth_spin.value()

        # CC
        config.ccdisable = not self.cc_enable_check.isChecked(
        ) or self.disable_cc_check.isChecked()
        config.cc_time = self.cc_threshold_spin.value()
        config.mark_depth = self.mark_depth_spin.value()

        # 收集CC任务
        cc_tasks = []
        for i in range(self.cc_tasks_tab.count()):
            widget = self.cc_tasks_tab.widget(i)
            if hasattr(widget, 'get_task_data'):
                data = widget.get_task_data()
                if data:
                    cc_tasks.append(data)
        config.cc_tasks = cc_tasks

        # 压缩
        config.ardisable = not self.zip_enable_check.isChecked(
        ) or self.disable_archive_check.isChecked()
        config.zip_time = self.zip_threshold_spin.value()
        config.zip_qty = self.zip_qty_spin.value()
        config.zip_args = self.zip_args_edit.text().strip()
        self._collect_module_settings(config)

        # 高级
        config.debug = self.debug_check.isChecked()

        # 通知控制器更新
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

    def _validate_settings(self) -> list:
        """验证设置"""
        errors = []

        # 验证任务名称
        task = self.controller.get_task(self.task_id)
        if task:
            valid, msg = validate_task_name(task.config.task_name)
            if not valid:
                errors.append(msg)

        # 验证源目录
        source_dir = self.source_dir_edit.text().strip()
        if not source_dir:
            errors.append("源文件夹路径不能为空")
        elif not validate_directory(source_dir, create=False)[0]:
            errors.append(f"源文件夹路径无效: {source_dir}")

        # 验证目标目录
        target_dir = self.target_dir_edit.text().strip()
        if target_dir and not validate_directory(target_dir, create=False)[0]:
            errors.append(f"目标文件夹路径无效: {target_dir}")

        # 验证压缩参数
        zip_args = self.zip_args_edit.text().strip()
        if not zip_args:
            errors.append("7-Zip参数不能为空")
        else:
            valid, msg = validate_zip_args(zip_args)
            if not valid:
                errors.append(f"7-Zip参数无效: {msg}")

        # 验证压缩数量
        valid, msg = validate_zip_qty(self.zip_qty_spin.value())
        if not valid:
            errors.append(f"压缩数量无效: {msg}")

        return errors

    def _show_errors(self, errors: list):
        """显示错误"""
        error_text = "发现以下问题:\n\n" + "\n".join(f"• {e}" for e in errors)
        QMessageBox.warning(self, "验证失败", error_text)

        # 高亮错误字段
        self._highlight_errors(errors)

    def _highlight_errors(self, errors: list):
        """高亮错误字段"""
        self._clear_error_styles()

        for error in errors:
            if "源文件夹" in error:
                self.source_dir_edit.setStyleSheet(
                    "border: 1px solid #e74c3c;")
            elif "目标文件夹" in error:
                self.target_dir_edit.setStyleSheet(
                    "border: 1px solid #e74c3c;")
            elif "7-Zip" in error:
                self.zip_args_edit.setStyleSheet("border: 1px solid #e74c3c;")
            elif "压缩数量" in error:
                self.zip_qty_spin.setStyleSheet("border: 1px solid #e74c3c;")

    def _clear_error_styles(self):
        """恢复校验字段的默认样式"""
        self.source_dir_edit.setStyleSheet("")
        self.target_dir_edit.setStyleSheet("")
        self.zip_args_edit.setStyleSheet("")
        self.zip_qty_spin.setStyleSheet("")

    def _on_mode_changed(self, index: int):
        """模式变化"""
        is_scheduled = index == 1
        self.schedule_spin.setEnabled(is_scheduled)
        self.schedule_check.setEnabled(is_scheduled)

    def _browse_directory(self, line_edit: QLineEdit):
        """浏览目录"""
        directory = QFileDialog.getExistingDirectory(self, "选择目录")
        if directory:
            line_edit.setText(directory)

    def _load_machine_template(self):
        """加载机器模板"""
        name = self.machine_combo.currentText().strip()
        template = self.controller.get_machine_template(name)
        if not template:
            QMessageBox.warning(self, "模板不存在", f"未找到机器模板：{name}")
            return
        reply = QMessageBox.question(self, "确认载入",
                                     f"载入模板“{name}”将覆盖当前设置，是否继续？",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return

        start = template.get("start", {})
        processing = template.get("processing", {})
        end = template.get("end", {})
        self.source_dir_edit.setText(start.get("directory", ""))
        self.list_depth_spin.setValue(start.get("list_depth", 3))
        self.clean_depth_spin.setValue(end.get("clean_depth", 2))
        self.save_depth_spin.setValue(processing.get("save_depth", 1))
        self.cc_enable_check.setChecked(processing.get("cc_enabled", True))
        self.cc_threshold_spin.setValue(processing.get("cc_time", 10))
        self.zip_enable_check.setChecked(
            processing.get("archive_enabled", True))
        self.zip_threshold_spin.setValue(processing.get("zip_time", 100))
        self.zip_qty_spin.setValue(processing.get("zip_qty", 50))
        self.zip_args_edit.setText(processing.get("zip_args", "t7z-mx5-mmt2"))
        self._set_hint("✅ 已载入机器模板")

    def _save_machine_template(self):
        """保存当前设置为机器模板。"""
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
            reply = QMessageBox.question(self, "模板已存在", f"模板“{name}”已存在，是否覆盖？",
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
        """将当前表单值收集到配置对象。"""
        config.directory = self.source_dir_edit.text().strip()
        config.list_depth = self.list_depth_spin.value()
        config.clean_depth = self.clean_depth_spin.value()
        config.save_depth = self.save_depth_spin.value()
        config.ccdisable = not self.cc_enable_check.isChecked()
        config.cc_time = self.cc_threshold_spin.value()
        config.ardisable = not self.zip_enable_check.isChecked()
        config.zip_time = self.zip_threshold_spin.value()
        config.zip_qty = self.zip_qty_spin.value()
        config.zip_args = self.zip_args_edit.text().strip()

    def _set_hint(self, text: str, error: bool = False):
        """更新底部提示栏。"""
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

    def _add_cc_task(self):
        """添加CC任务"""
        task_widget = CCTaskWidget()
        self.cc_tasks_tab.addTab(task_widget,
                                 f"任务 {self.cc_tasks_tab.count() + 1}")

    def _add_cc_task_from_data(self, data: dict):
        """从数据添加CC任务"""
        task_widget = CCTaskWidget()
        task_widget.set_task_data(data)
        self.cc_tasks_tab.addTab(
            task_widget, data.get('name',
                                  f"任务 {self.cc_tasks_tab.count() + 1}"))

    def _navigate_to(self, index: int):
        """导航到指定设置组"""
        groups = [
            self.general_group, self.cc_group, self.zip_group,
            *self.module_groups, self.advance_group
        ]

        if 0 <= index < len(groups):
            # 滚动到对应组
            group = groups[index]
            scrollbar = self.scroll_content.parent().parent(
            ).verticalScrollBar()
            pos = group.pos().y()
            scrollbar.setValue(pos - 20)

            # 更新提示
            hint_texts = [
                "通用设置: 配置任务模式、路径和索引深度", "CC任务设置: 配置文件清理任务", "压缩设置: 配置压缩参数",
                *[f"{group.title()}：配置模块参数" for group in self.module_groups],
                "高级设置: 调试模式、禁用任务"
            ]
            self.hint_label.setText(f"💡 {hint_texts[index]}")
            self.hint_label.setStyleSheet("""
                QLabel {
                    color: #888888;
                    font-size: 12px;
                    padding: 8px;
                    background-color: #2d2d2d;
                    border-radius: 4px;
                }
            """)

    def refresh(self):
        """刷新设置"""
        self._load_settings()


class CCTaskWidget(QWidget):
    """CC任务配置组件"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._setup_ui()

    def _setup_ui(self):
        layout = QGridLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setVerticalSpacing(6)

        # 任务名称
        layout.addWidget(QLabel("任务名称:"), 0, 0)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("输入任务名称")
        layout.addWidget(self.name_edit, 0, 1, 1, 2)

        # 执行操作
        layout.addWidget(QLabel("执行操作:"), 1, 0)
        self.action_combo = QComboBox()
        self.action_combo.addItems(
            ["co (复制)", "cl (清理)", "cc (复制+清理)", "cv (转换)"])
        layout.addWidget(self.action_combo, 1, 1, 1, 2)

        # 文件存在时长阈值
        layout.addWidget(QLabel("文件存在时长阈值:"), 2, 0)
        self.threshold_spin = QSpinBox()
        self.threshold_spin.setRange(0, 3600)
        self.threshold_spin.setSpecialValueText("使用默认")
        layout.addWidget(self.threshold_spin, 2, 1)

        # 正则匹配数组
        layout.addWidget(QLabel("正则匹配数组:"), 3, 0)
        self.match_edit = QLineEdit()
        self.match_edit.setPlaceholderText(r"例如: .*\.log, .*\.txt")
        layout.addWidget(self.match_edit, 3, 1, 1, 2)

        # 额外设置
        layout.addWidget(QLabel("额外设置:"), 4, 0)
        self.argv_edit = QLineEdit()
        self.argv_edit.setPlaceholderText("额外参数 (可选)")
        layout.addWidget(self.argv_edit, 4, 1, 1, 2)

        # 删除按钮
        delete_btn = QPushButton("✕ 删除")
        delete_btn.setStyleSheet("""
            QPushButton {
                color: #e74c3c;
                background-color: transparent;
                border: 1px solid #e74c3c;
                border-radius: 4px;
                padding: 4px 12px;
            }
            QPushButton:hover {
                background-color: #e74c3c;
                color: white;
            }
        """)
        delete_btn.clicked.connect(self.deleteLater)
        layout.addWidget(delete_btn, 5, 2, Qt.AlignRight)

    def get_task_data(self) -> dict:
        """获取任务数据"""
        name = self.name_edit.text().strip()
        if not name:
            return None

        action_map = {
            "co (复制)": "co",
            "cl (清理)": "cl",
            "cc (复制+清理)": "cc",
            "cv (转换)": "cv"
        }

        match_text = self.match_edit.text().strip()
        matchs = [m.strip() for m in match_text.split(',') if m.strip()]

        return {
            'name': name,
            'action': action_map.get(self.action_combo.currentText(), "co"),
            'remaining': self.threshold_spin.value() or None,
            'matchs': matchs,
            'argv': self.argv_edit.text().strip()
        }

    def set_task_data(self, data: dict):
        """设置任务数据"""
        self.name_edit.setText(data.get('name', ''))

        action_map = {
            "co": "co (复制)",
            "cl": "cl (清理)",
            "cc": "cc (复制+清理)",
            "cv": "cv (转换)"
        }
        action_text = action_map.get(data.get('action', 'co'), "co (复制)")
        index = self.action_combo.findText(action_text)
        if index >= 0:
            self.action_combo.setCurrentIndex(index)

        remaining = data.get('remaining')
        if remaining:
            self.threshold_spin.setValue(remaining)

        matchs = data.get('matchs', [])
        if matchs:
            self.match_edit.setText(', '.join(matchs))

        self.argv_edit.setText(data.get('argv', ''))
