# src/gui/content/task_settings_tab.py
"""
任务设置Tab - 四段式布局：通用 / 开始 / 处理 / 结束
"""

from pathlib import Path
from collections.abc import Callable

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QLineEdit, QSpinBox, QDoubleSpinBox,
                               QComboBox, QPushButton, QGroupBox, QGridLayout,
                               QListWidget, QListWidgetItem, QFileDialog,
                               QMessageBox, QFrame, QFormLayout, QTabWidget,
                               QSizePolicy, QTableWidget, QTableWidgetItem,
                               QHeaderView)
from PySide6.QtCore import Qt, Signal, QTimer, QPoint, QEvent, QSize
from PySide6.QtGui import QIcon
from ..widgets.spinbox import NoWheelSpinBox, NoWheelComboBox
from ..dialogs.message_dialog import show_question
from ..widgets.array_editor import PathEdit
from ..widgets.checkbox import SVGCheckBox


def _polish_combo(combo: QComboBox):
    combo.view().setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)


def _center_widget(widget: QWidget) -> QWidget:
    box = QWidget()
    box_layout = QHBoxLayout(box)
    box_layout.setContentsMargins(0, 0, 0, 0)
    box_layout.addStretch()
    box_layout.addWidget(widget)
    box_layout.addStretch()
    return box


from ...controllers.task_controller import TaskController
from ...models.task import TaskConfig
from ...utils.validators import validate_task_name, validate_directory
from ...utils.path_utils import (get_configs_dir, get_icons_dir,
                                 get_task_log_dir, is_program_directory)
from ...utils.icon_loader import get_icon_loader
from ...core.core_Modules import (
    ModuleRegistry,
    SettingDefinition,
    ValidationError,
    group_settings_into_rows,
)
from ..widgets import ArrayEditor, StructArrayEditor, create_control, read_control
from ..theme import get_theme_manager
from ...utils.theme_palette import current_colors
from ...models.settings import ThemeMode


class TaskSettingsTab(QWidget):
    """任务设置Tab - 四段式布局：通用 / 开始 / 处理 / 结束"""

    settings_changed = Signal()
    settings_saved = Signal(str)
    status_message = Signal(str, str)

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self.module_groups = []
        self.module_controls = {}
        self.module_enabled = {}
        self.module_dep_success = {}
        self.module_dep_completion = {}
        self.module_dep_freshness = {}
        self.module_on_failure = {}
        self._module_disable_widgets = {}
        self._module_table_rows = {}
        self._module_tables = {}
        self._validating = False
        self._modules_built = False
        self._hint_map = {}

        self._setup_ui()
        self._load_settings()

        get_theme_manager().theme_changed.connect(self._on_app_theme_changed)
        self._update_save_btn_style()
        self._update_template_btns_icons()

    def _register_hint(self, widget, text: str | Callable[[], str]):
        self._hint_map[widget] = text
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Enter:
            hint = self._hint_map.get(obj)
            if hint:
                self.hint_label.setText(hint() if callable(hint) else hint)
            return False
        if event.type() == QEvent.Leave:
            self.hint_label.setText(self.tr("将鼠标悬停在设置项或按钮上方以获取提示"))
            return False
        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------ #
    # UI 构建
    # ------------------------------------------------------------------ #
    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- 顶部 toolbar (仅机器模板相关按钮, 保存按钮移到底部) ----
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(10, 10, 10, 10)

        self.machine_label = QLabel(self.tr("机器模板:"))
        self._register_hint(self.machine_label,
                            self.tr("选择要载入的机器模板。模板包含源路径、索引深度、模块配置等预设值，一键套用。"))

        self.machine_combo = NoWheelComboBox()
        self.machine_combo.addItems(self.controller.get_machine_names())
        for template_name in self.controller.get_machine_templates():
            if self.machine_combo.findText(template_name) < 0:
                self.machine_combo.addItem(template_name)
        _polish_combo(self.machine_combo)
        self.machine_combo.currentTextChanged.connect(
            self._update_delete_template_btn)
        self._register_hint(self.machine_combo,
                            self.tr("选择要载入的机器模板。模板包含源路径、索引深度、模块配置等预设值，一键套用。"))

        self.load_btn = QPushButton("  " + self.tr("载入"))
        self.load_btn.setIconSize(QSize(18, 18))
        self.load_btn.clicked.connect(self._load_machine_template)
        self._register_hint(self.load_btn,
                            self.tr("从机器模板中载入所有设置（源路径、索引深度、模块配置等）到当前任务。"))

        self.save_template_btn = QPushButton("  " + self.tr("保存模板"))
        self.save_template_btn.setIconSize(QSize(18, 18))
        self.save_template_btn.clicked.connect(self._save_machine_template)
        self._register_hint(self.save_template_btn,
                            self.tr("将当前任务的所有设置保存为机器模板，方便下次一键复用。"))
        self.delete_template_btn = QPushButton(self.tr("删除模板"))
        self.delete_template_btn.clicked.connect(
            self._delete_machine_template)
        self._register_hint(
            self.delete_template_btn,
            self.tr("删除当前选中的机器模板。"))
        toolbar.addWidget(self.load_btn)
        toolbar.addSpacing(6)
        toolbar.addWidget(self.save_template_btn)
        toolbar.addSpacing(12)
        toolbar.addWidget(self.machine_label)
        toolbar.addSpacing(8)
        toolbar.addWidget(self.machine_combo)
        toolbar.addSpacing(6)
        toolbar.addWidget(self.delete_template_btn)
        toolbar.addStretch()
        self._update_delete_template_btn()

        outer.addLayout(toolbar)

        # ---- 中间: 可滚动区域 (左侧导航 + 右侧设置) ----
        scroll_container = QWidget()
        scroll_layout = QVBoxLayout(scroll_container)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(0)

        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        scroll_layout.addLayout(content_layout)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(10, 10, 10, 10)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("settings_nav")
        self.nav_list.setFixedWidth(160)
        self.nav_list.setIconSize(QSize(18, 18))
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.nav_list.setHorizontalScrollMode(QListWidget.ScrollPerPixel)
        self.nav_list.addItem(self.tr("通用"))
        self.nav_list.addItem(self.tr("开始"))
        self.nav_list.addItem(self.tr("处理"))
        self.nav_list.currentRowChanged.connect(self._navigate_to)
        self._register_hint(self.nav_list, self.tr("点击列表项可快速跳转到对应的设置分组。"))
        left_layout.addWidget(self.nav_list)

        left_widget.setFixedWidth(180)
        content_layout.addWidget(left_widget)

        right_container = QWidget()
        right_container_layout = QVBoxLayout(right_container)
        right_container_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        self.settings_scroll = scroll
        scroll.setObjectName("settings_scroll")
        # 视口单独命名，配合 qss 里的透明规则，避免它刷矩形底色盖掉卡片圆角
        scroll.viewport().setObjectName("settings_scroll_viewport")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("settings_scroll_content")
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setSpacing(15)
        self.scroll_layout.setContentsMargins(15, 15, 15, 15)

        self.general_group = self._create_general_group()
        self.scroll_layout.addWidget(self.general_group)

        self.start_group = self._create_start_group()
        self.scroll_layout.addWidget(self.start_group)

        self.process_group = self._create_process_group()
        self.scroll_layout.addWidget(self.process_group)

        self.end_group = self._create_end_group()
        self.scroll_layout.addWidget(self.end_group)

        self.scroll_layout.addStretch()

        scroll.setWidget(self.scroll_content)
        right_container_layout.addWidget(scroll)
        content_layout.addWidget(right_container, stretch=1)

        outer.addWidget(scroll_container, 1)

        # ---- 底部: 固定栏 (提示框 + 50px 空白 + 保存按钮) ----
        bottom_bar = QWidget()
        bottom_bar.setFixedHeight(72)
        bottom_bar.setStyleSheet("background-color: transparent;")
        bar_layout = QHBoxLayout(bottom_bar)
        bar_layout.setContentsMargins(10, 4, 25, 4)
        bar_layout.setSpacing(0)

        self.hint_group = QGroupBox(self.tr("提示"))
        self.hint_group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._update_hint_style()
        hint_layout = QVBoxLayout(self.hint_group)
        hint_layout.setContentsMargins(13, 0, 8, 2)
        hint_layout.setSpacing(0)

        self.hint_label = QLabel(self.tr("将鼠标悬停在设置项或按钮上方以获取提示"))
        self.hint_label.setStyleSheet("""
            QLabel {
                color: #7f8c8d;
                font-size: 12px;
                padding: 0px 2px;
            }
        """)
        self.hint_label.setWordWrap(True)
        self.hint_label.setFixedHeight(36)
        self.hint_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        hint_layout.addWidget(self.hint_label)

        bar_layout.addWidget(self.hint_group, 1)
        bar_layout.addSpacing(50)

        self.save_btn = QPushButton("  " + self.tr("保存"))
        self.save_btn.setFixedSize(140, 40)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_settings)
        self.save_btn.setIcon(
            QIcon(str(get_icons_dir() / "content" / "tasks_save.svg")))
        self.save_btn.setIconSize(QSize(20, 20))
        self._register_hint(self.save_btn,
                            self.tr("保存当前任务的所有设置。保存成功后任务将按照新配置运行。"))

        save_wrap = QWidget()
        wrap_layout = QVBoxLayout(save_wrap)
        wrap_layout.setContentsMargins(0, 20, 0, 0)
        wrap_layout.addWidget(self.save_btn)
        bar_layout.addWidget(save_wrap, 0, Qt.AlignTop)

        outer.addWidget(bottom_bar, 0)

    def apply_theme(self, is_dark: bool):
        for child in self.findChildren(QWidget):
            if hasattr(child, "apply_theme"):
                child.apply_theme()

        self._refresh_content_icons()

        self.update()
        self.repaint()

    def _refresh_content_icons(self):
        loader = get_icon_loader()
        color = loader.get_theme_color("normal")

        general_item = self.nav_list.item(0)
        if general_item:
            general_item.setIcon(
                loader.get_colored_icon("content/tasks_general.svg", color,
                                        18))
        start_item = self.nav_list.item(1)
        if start_item:
            start_item.setIcon(
                loader.get_colored_icon("content/tasks_start.svg", color, 18))

        process_item = self.nav_list.item(2)
        if process_item:
            process_item.setIcon(
                loader.get_colored_icon("content/tasks_handling.svg", color,
                                        18))

        sub_icon = loader.get_colored_icon("content/tasks_sub.svg", color, 16)
        for i in range(3, self.nav_list.count() - 1):
            item = self.nav_list.item(i)
            if item:
                item.setIcon(sub_icon)

        last = self.nav_list.item(self.nav_list.count() - 1)
        if last:
            last.setIcon(
                loader.get_colored_icon("content/tasks_end.svg", color, 18))

    def _on_app_theme_changed(self, theme: ThemeMode):
        self._update_hint_style()
        self._update_save_btn_style()
        self._update_template_btns_icons()
        self._refresh_content_icons()

    def _update_hint_style(self):
        theme_manager = get_theme_manager()
        colors = current_colors()
        self.hint_group.setStyleSheet(f"""
            QGroupBox {{
                border: 1px solid {colors["accent"]};
                border-radius: 4px;
                background-color: {colors["selection_soft"]};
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
        base = colors["primary_button"]
        hover = colors["primary_button_hover"]
        pressed = colors["primary_button_pressed"]
        self.save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {base};
                color: {colors["primary_button_text"]};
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
            loader.get_colored_icon("content/tasks_save.svg",
                                    colors["primary_button_text"], 20))

    def _update_template_btns_icons(self):
        theme_manager = get_theme_manager()
        color = current_colors()["primary_button_text"]
        loader = get_icon_loader()
        self.load_btn.setIcon(
            loader.get_colored_icon("content/tasks_download.svg", color, 18))
        self.save_template_btn.setIcon(
            loader.get_colored_icon("content/tasks_upload.svg", color, 18))

    # ------------------------------------------------------------------ #
    # 1. 通用
    # ------------------------------------------------------------------ #
    def _create_general_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("通用"))
        group.setObjectName("section_group")
        layout = QGridLayout(group)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(4, 1)

        self.machine_name_label = QLabel(self.tr("名称:"))
        layout.addWidget(self.machine_name_label, 0, 0)
        self._register_hint(
            self.machine_name_label,
            lambda: self.tr("当前机器的名称。该名称会显示在 info 界面和日志中，便于在多机器部署时区分来源。"))

        self.machine_name_edit = QLineEdit()
        self.machine_name_edit.setMaxLength(12)
        self.machine_name_edit.setPlaceholderText(
            self.tr("当前机器名称 (将显示在 info 界面)"))
        layout.addWidget(self.machine_name_edit, 0, 1, 1, 4)
        self._register_hint(
            self.machine_name_edit,
            lambda: self.tr("当前机器的名称。该名称会显示在 info 界面和日志中，便于在多机器部署时区分来源。"))

        self.max_runtime_label = QLabel(self.tr("运行时限(秒):"))
        layout.addWidget(self.max_runtime_label, 1, 0)
        self._register_hint(
            self.max_runtime_label,
            lambda: self.tr("限制每次运行的最长时间（秒），到达上限后安全退出。0 表示不限制。"))

        self.max_runtime_spin = NoWheelSpinBox()
        self.max_runtime_spin.setRange(0, 86400)
        self.max_runtime_spin.setMinimumWidth(100)
        self.max_runtime_spin.setSpecialValueText(self.tr("不限制"))
        self.max_runtime_spin.setValue(0)
        layout.addWidget(self.max_runtime_spin, 1, 1)
        self._register_hint(
            self.max_runtime_spin,
            lambda: self.tr("限制每次运行的最长时间（秒），到达上限后安全退出。0 表示不限制。"))

        self.schedule_label = QLabel(self.tr("循环时间:"))
        layout.addWidget(self.schedule_label, 2, 0)
        self._register_hint(
            self.schedule_label, lambda: self.tr(
                "两次循环运行之间的间隔时间（单位: 秒）。范围 60 ~ 86400 秒。勾选「使用全局设置」可引用全局设置页的值。"))

        self.schedule_spin = NoWheelSpinBox()
        self.schedule_spin.setRange(60, 86400)
        self.schedule_spin.setMinimumWidth(100)
        self.schedule_spin.valueChanged.connect(self._on_schedule_changed)
        layout.addWidget(self.schedule_spin, 2, 1)
        self.machine_name_edit.setMaximumWidth(
            self.schedule_spin.minimumWidth() * 3 // 2)
        self._register_hint(
            self.schedule_spin, lambda: self.tr(
                "两次循环运行之间的间隔时间（单位: 秒）。范围 60 ~ 86400 秒。勾选「使用全局设置」可引用全局设置页的值。"))

        self.schedule_check = SVGCheckBox(self.tr("使用全局设置"))
        self.schedule_check.toggled.connect(
            self._on_use_global_schedule_toggled)
        layout.addWidget(self.schedule_check, 2, 2)
        self._register_hint(
            self.schedule_check,
            lambda: self.tr("勾选后将使用全局设置页中配置的循环时间，本任务自己的循环时间设置将被忽略。"))

        self.schedule_unit_label = QLabel(self.tr("(秒)"))
        layout.addWidget(self.schedule_unit_label, 2, 3)

        self.adv_label = QLabel(self.tr("高级设置:"))
        layout.addWidget(self.adv_label, 3, 0)
        self._register_hint(self.adv_label,
                            lambda: self.tr("调试模式可输出更详细的运行日志，方便排查问题。"))

        adv_layout = QHBoxLayout()
        self.debug_check = SVGCheckBox(self.tr("调试模式"))
        self.debug_check.setToolTip(self.tr("启用详细的调试日志"))
        self._register_hint(
            self.debug_check,
            lambda: self.tr("启用后会输出更详细的运行日志，包含每个步骤的耗时、判断条件等信息。"))
        adv_layout.addWidget(self.debug_check)
        adv_layout.addStretch()
        layout.addLayout(adv_layout, 3, 1, 1, 4)

        return group

    # ------------------------------------------------------------------ #
    # 2. 开始
    # ------------------------------------------------------------------ #
    def _create_start_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("开始"))
        group.setObjectName("section_group")
        layout = QGridLayout(group)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(2, 1)

        self.source_dir_label = QLabel(self.tr("源文件夹路径 *:"))
        layout.addWidget(self.source_dir_label, 0, 0)
        self._register_hint(
            self.source_dir_label, lambda: self.tr(
                "任务需要处理的根文件夹路径。程序会从该路径开始递归扫描子目录，所有发现的文件和子文件夹将作为模块的输入。"))

        self.source_dir_edit = QLineEdit()
        self.source_dir_edit.setPlaceholderText(self.tr("选择需要处理的源文件夹"))
        layout.addWidget(self.source_dir_edit, 0, 1, 1, 2)
        self._register_hint(
            self.source_dir_edit, lambda: self.tr(
                "任务需要处理的根文件夹路径。程序会从该路径开始递归扫描子目录，所有发现的文件和子文件夹将作为模块的输入。"))

        self.browse_source_btn = QPushButton(self.tr("浏览..."))
        self.browse_source_btn.setFixedWidth(72)
        self.browse_source_btn.clicked.connect(
            lambda: self._browse_directory(self.source_dir_edit))
        layout.addWidget(self.browse_source_btn, 0, 3)
        self._register_hint(self.browse_source_btn,
                            lambda: self.tr("打开文件夹选择对话框，快速定位源文件夹路径。"))

        self.list_depth_label = QLabel(self.tr("文件索引深度:"))
        layout.addWidget(self.list_depth_label, 1, 0)
        self._register_hint(
            self.list_depth_label, lambda: self.tr(
                "递归扫描子目录的最大层数。1 表示只扫描源文件夹本身，2 表示包括一级子文件夹，以此类推。范围 1 ~ 10。"))

        self.list_depth_spin = NoWheelSpinBox()
        self.list_depth_spin.setRange(1, 10)
        self.list_depth_spin.setMinimumWidth(100)
        self.list_depth_spin.setValue(3)
        layout.addWidget(self.list_depth_spin, 1, 1)
        self._register_hint(
            self.list_depth_spin, lambda: self.tr(
                "递归扫描子目录的最大层数。1 表示只扫描源文件夹本身，2 表示包括一级子文件夹，以此类推。范围 1 ~ 10。"))

        self.list_depth_hint_label = QLabel(self.tr("(递归扫描子目录的最大层数)"))
        layout.addWidget(self.list_depth_hint_label, 1, 2, 1, 2)

        self.max_scan_folders_label = QLabel(self.tr("扫描数量上限:"))
        layout.addWidget(self.max_scan_folders_label, 2, 0)
        self.max_scan_folders_spin = NoWheelSpinBox()
        self.max_scan_folders_spin.setRange(10, 99)
        self.max_scan_folders_spin.setMinimumWidth(100)
        self.max_scan_folders_spin.setValue(50)
        layout.addWidget(self.max_scan_folders_spin, 2, 1)
        self.max_scan_folders_hint_label = QLabel(self.tr("(超过上限时提前结束扫描)"))
        layout.addWidget(self.max_scan_folders_hint_label, 2, 2, 1, 2)

        self.exclude_empty_folders_check = SVGCheckBox(self.tr("扫描时排除空文件夹"))
        layout.addWidget(self.exclude_empty_folders_check, 3, 0, 1, 4)
        self._register_hint(self.exclude_empty_folders_check,
                            lambda: self.tr("启用后，扫描时跳过不包含任何文件或子文件夹的目录。"))

        self.scan_blacklist_label = QLabel(self.tr("扫描黑名单:"))
        layout.addWidget(self.scan_blacklist_label, 4, 0)
        self._register_hint(
            self.scan_blacklist_label, lambda: self.tr(
                "名称与黑名单完全匹配的文件夹将跳过扫描，其下级目录也不会扫描。多个名称用英文逗号分隔，如 .git, cache, temp。"))

        self.scan_blacklist_edit = QLineEdit()
        self.scan_blacklist_edit.setPlaceholderText(
            self.tr("多个名称用逗号分隔, 如 .git, cache, temp"))
        layout.addWidget(self.scan_blacklist_edit, 4, 1, 1, 3)
        self._register_hint(
            self.scan_blacklist_edit, lambda: self.tr(
                "名称与黑名单完全匹配的文件夹将跳过扫描，其下级目录也不会扫描。多个名称用英文逗号分隔，如 .git, cache, temp。"))

        return group

    # ------------------------------------------------------------------ #
    # 3. 处理
    # ------------------------------------------------------------------ #
    def _create_process_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("处理"))
        group.setObjectName("section_group")
        self.process_hint_label = QLabel(
            self.tr("以下为当前已注册的处理模块，每个模块可独立启用并配置。"))
        self.process_hint_label.setProperty("class", "hint_text")
        self.process_hint_label.setWordWrap(True)
        layout = QVBoxLayout(group)
        layout.setSpacing(17)
        layout.addWidget(self.process_hint_label)
        return group

    def _register_nested_hints(self, setting_def, control_widget):
        if not setting_def.schema:
            return
        for sub_def in setting_def.schema:
            hint = sub_def.description or sub_def.label
            if setting_def.value_type == "object":
                layout = control_widget.layout()
                if layout is not None:
                    for i in range(layout.rowCount()):
                        lbl = layout.itemAt(i, QFormLayout.LabelRole)
                        fld = layout.itemAt(i, QFormLayout.FieldRole)
                        if lbl and fld:
                            label_w = lbl.widget()
                            field_w = fld.widget()
                            key = field_w.property(
                                "_field_key") if field_w else None
                            if key == sub_def.key:
                                if label_w:
                                    self._register_hint(label_w, hint)
                                if field_w:
                                    self._register_hint(field_w, hint)
                                self._register_nested_hints(sub_def, field_w)
                                break
            elif setting_def.value_type == "list":
                if hasattr(control_widget, "_tabs") and hasattr(
                        control_widget, "schema"):
                    for i in range(control_widget._tabs.count()):
                        tab = control_widget._tabs.widget(i)
                        if tab and hasattr(tab, 'layout'):
                            form = self._find_struct_form(tab)
                            if form and hasattr(form, 'controls'):
                                for ctrl_key, ctrl in form.controls.items():
                                    if ctrl_key == sub_def.key:
                                        if isinstance(ctrl, QWidget):
                                            self._register_hint(ctrl, hint)
                                        self._register_nested_hints(
                                            sub_def, ctrl)
                                        break

    @staticmethod
    def _find_struct_form(widget):
        from ..widgets.array_editor import _StructForm
        if isinstance(widget, _StructForm):
            return widget
        if hasattr(widget, 'layout') and widget.layout() is not None:
            layout = widget.layout()
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item and item.widget():
                    result = TaskSettingsTab._find_struct_form(item.widget())
                    if result:
                        return result
        return None

    def _create_module_groups(self):
        registry = ModuleRegistry()
        modules = registry.discover()
        ordered_names = [m.name for m in modules]
        for idx, module in enumerate(modules):
            group = QGroupBox(module.display_name)
            group.setObjectName("module_group")
            layout = QVBoxLayout(group)
            layout.setSpacing(6)
            disable_widgets = []

            header_row = QWidget()
            header_inner = QHBoxLayout(header_row)
            header_inner.setContentsMargins(0, 0, 0, 0)
            header_inner.setSpacing(15)

            enabled = SVGCheckBox(self.tr("启用模块"))
            enabled.setChecked(True)
            self._register_hint(enabled,
                                self.tr("勾选后该模块将在任务运行时执行。取消勾选则跳过此模块。"))
            header_inner.addWidget(enabled)

            header_inner.addStretch()

            fail_lbl = QLabel(self.tr("如果失败则："))
            fail_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            disable_widgets.append(fail_lbl)
            fail_combo = NoWheelComboBox()
            fail_combo.addItems([
                self.tr("继续下一个模块"),
                self.tr("跳过该文件剩余模块"),
            ])
            self._register_hint(fail_combo, self.tr("当前模块执行失败时的处理策略。"))
            header_inner.addWidget(fail_lbl)
            header_inner.addWidget(fail_combo)
            layout.addWidget(header_row)
            disable_widgets.append(fail_combo)
            self.module_on_failure[module.name] = fail_combo

            prev_modules = modules[:idx]
            dep_success_map = {}
            dep_completion_map = {}
            dep_freshness_map = {}
            table_row_cbs = []

            if prev_modules:
                table = QTableWidget(len(prev_modules), 4)
                table.setObjectName("precondition_table")
                table.setHorizontalHeaderLabels(
                    self._precondition_header_labels())
                table.verticalHeader().setVisible(False)
                table.setEditTriggers(QTableWidget.NoEditTriggers)
                table.setSelectionBehavior(QTableWidget.SelectRows)
                table.setSelectionMode(QTableWidget.NoSelection)
                table.setFocusPolicy(Qt.NoFocus)
                table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                table.setAlternatingRowColors(False)
                table.setWordWrap(False)
                table.setTextElideMode(Qt.ElideRight)
                table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                table.verticalHeader().setDefaultSectionSize(28)

                header = table.horizontalHeader()
                header.setSectionResizeMode(0, QHeaderView.Stretch)
                for col in (1, 2, 3):
                    header.setSectionResizeMode(col,
                                                QHeaderView.ResizeToContents)

                table_row_cbs = []
                for i, pm in enumerate(prev_modules):
                    name_item = QTableWidgetItem(self.tr(pm.display_name))
                    name_item.setTextAlignment(Qt.AlignCenter)
                    table.setItem(i, 0, name_item)

                    cb_succ = SVGCheckBox()
                    cb_succ.setProperty("class", "dep_cb")
                    self._register_hint(
                        cb_succ,
                        self.tr("若 %1 执行报错或中止则跳过本模块；因文件未达到时间阈值而正常跳过不视为失败",
                                pm.display_name))
                    table.setCellWidget(i, 2, _center_widget(cb_succ))
                    dep_success_map[pm.name] = cb_succ

                    cb_comp = SVGCheckBox()
                    cb_comp.setProperty("class", "dep_cb")
                    self._register_hint(
                        cb_comp,
                        self.tr("要求 %1 中所有符合匹配条件且达到时间阈值的文件均已尝试处理；处理结果不影响此条件",
                                pm.display_name))
                    table.setCellWidget(i, 1, _center_widget(cb_comp))
                    dep_completion_map[pm.name] = cb_comp

                    cb_fresh = SVGCheckBox()
                    cb_fresh.setProperty("class", "dep_cb")
                    self._register_hint(
                        cb_fresh,
                        self.tr("若 %1 执行结束后文件夹有新增或变更则跳过本模块", pm.display_name))
                    table.setCellWidget(i, 3, _center_widget(cb_fresh))
                    dep_freshness_map[pm.name] = cb_fresh

                    table_row_cbs.append(
                        (pm.name, name_item, [cb_comp, cb_succ, cb_fresh]))

                for row in range(table.rowCount()):
                    table.setRowHeight(row, 28)
                table.setFixedHeight(table.horizontalHeader().height() +
                                     table.rowCount() * 28 +
                                     2 * table.frameWidth())
                table.setProperty("_module_enabled", "true")
                self._module_tables[module.name] = table
                layout.addWidget(table)
                disable_widgets.append(table)

            precondition_sep = QFrame()
            precondition_sep.setFrameShape(QFrame.HLine)
            precondition_sep.setFrameShadow(QFrame.Sunken)
            precondition_sep.setObjectName("module_separator")
            layout.addWidget(precondition_sep)
            disable_widgets.append(precondition_sep)

            controls = {}
            grouped_rows = group_settings_into_rows(module.settings)
            max_cols = 1
            for row_settings in grouped_rows:
                if len(row_settings) > 1:
                    max_cols = max(max_cols,
                                   max(tc for _, tc, _, _ in row_settings))
            BASE_LABEL = 95
            LABEL_W = max(55, BASE_LABEL - (max_cols - 1) * 12)
            INNER_SPACING = max(6, 10 - (max_cols - 1))
            CONTROL_MIN_BASE = 80
            for row_settings in grouped_rows:
                if len(row_settings) == 1:
                    setting, _, _, _ = row_settings[0]
                    if setting.value_type == "separator":
                        sep_lbl = QLabel(f"𐓏 {setting.label}")
                        sep_lbl.setStyleSheet(
                            "font-weight: bold; font-size: 13px; "
                            "padding: 6px 0 2px 0;")
                        layout.addWidget(sep_lbl)
                        disable_widgets.append(sep_lbl)
                        continue
                    hint_text = setting.description or setting.label
                    control = create_control(setting, level=2)
                    if isinstance(control, SVGCheckBox):
                        control.setText(setting.label)
                        self._register_hint(control, hint_text)
                        disable_widgets.append(control)
                        controls[setting.key] = control
                        self._register_nested_hints(setting, control)
                        row_widget = QWidget()
                        inner = QHBoxLayout(row_widget)
                        inner.setContentsMargins(0, 0, 0, 0)
                        inner.setSpacing(INNER_SPACING)
                        inner.addWidget(control)
                        inner.addStretch()
                        layout.addWidget(row_widget)
                        disable_widgets.append(row_widget)
                    else:
                        row_widget = QWidget()
                        inner = QHBoxLayout(row_widget)
                        inner.setContentsMargins(0, 0, 0, 0)
                        inner.setSpacing(INNER_SPACING)
                        lbl = QLabel(setting.label + " :")
                        lbl.setFixedWidth(LABEL_W)
                        lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                        self._register_hint(lbl, hint_text)
                        disable_widgets.append(lbl)
                        if isinstance(control,
                                      (QSpinBox, QDoubleSpinBox, QComboBox)):
                            control.setFocusPolicy(Qt.StrongFocus)
                        self._register_hint(control, hint_text)
                        disable_widgets.append(control)
                        controls[setting.key] = control
                        self._register_nested_hints(setting, control)
                        inner.addWidget(lbl)
                        inner.addWidget(control, 1)
                        layout.addWidget(row_widget)
                        disable_widgets.append(row_widget)
                else:
                    row_widget = QWidget()
                    row_layout = QGridLayout(row_widget)
                    row_layout.setContentsMargins(0, 0, 0, 0)
                    row_layout.setHorizontalSpacing(15)
                    row_layout.setVerticalSpacing(0)
                    total_cols = max(tc for _, tc, _, _ in row_settings)
                    col_map = {}
                    for setting, tc, ci, sp in row_settings:
                        col_map[ci - 1] = (setting, tc, ci, sp)
                    control_min = max(30, CONTROL_MIN_BASE - total_cols * 10)
                    col_min_width = LABEL_W + INNER_SPACING + control_min
                    for c in range(total_cols):
                        entry = col_map.get(c)
                        if isinstance(entry, tuple):
                            setting, tc, ci, sp = entry
                            hint_text = setting.description or setting.label
                            control = create_control(setting, level=2)
                            if isinstance(control, SVGCheckBox):
                                control.setText(setting.label)
                                self._register_hint(control, hint_text)
                                disable_widgets.append(control)
                                controls[setting.key] = control
                                self._register_nested_hints(setting, control)
                                col_widget = QWidget()
                                inner = QHBoxLayout(col_widget)
                                inner.setContentsMargins(0, 0, 0, 0)
                                inner.setSpacing(INNER_SPACING)
                                inner.addWidget(control)
                                inner.addStretch()
                                row_layout.addWidget(col_widget, 0, c, 1, sp)
                                disable_widgets.append(col_widget)
                            else:
                                col_widget = QWidget()
                                inner = QHBoxLayout(col_widget)
                                inner.setContentsMargins(0, 0, 0, 0)
                                inner.setSpacing(INNER_SPACING)
                                lbl = QLabel(setting.label + " :")
                                lbl.setFixedWidth(LABEL_W)
                                lbl.setAlignment(Qt.AlignRight
                                                 | Qt.AlignVCenter)
                                self._register_hint(lbl, hint_text)
                                disable_widgets.append(lbl)
                                if isinstance(
                                        control,
                                    (QSpinBox, QDoubleSpinBox, QComboBox)):
                                    control.setFocusPolicy(Qt.StrongFocus)
                                    control.setMinimumWidth(control_min)
                                    control.setSizePolicy(
                                        QSizePolicy.Ignored,
                                        control.sizePolicy().verticalPolicy())
                                self._register_hint(control, hint_text)
                                disable_widgets.append(control)
                                controls[setting.key] = control
                                self._register_nested_hints(setting, control)
                                inner.addWidget(lbl)
                                inner.addWidget(control, 1)
                                row_layout.addWidget(col_widget, 0, c, 1, sp)
                                disable_widgets.append(col_widget)
                            for gap in range(1, sp):
                                col_map[ci - 1 + gap] = "FILLED"
                        elif c not in col_map:
                            ph = QWidget()
                            ph.setSizePolicy(QSizePolicy.Expanding,
                                             QSizePolicy.Preferred)
                            row_layout.addWidget(ph, 0, c)
                    for c in range(total_cols):
                        row_layout.setColumnMinimumWidth(c, col_min_width)
                        row_layout.setColumnStretch(c, 1)
                    layout.addWidget(row_widget)

            self.module_controls[module.name] = controls
            self.module_enabled[module.name] = enabled
            self.module_dep_success[module.name] = dep_success_map
            self.module_dep_completion[module.name] = dep_completion_map
            self.module_dep_freshness[module.name] = dep_freshness_map
            self._module_disable_widgets[module.name] = disable_widgets
            self._module_table_rows[module.name] = table_row_cbs
            self.module_groups.append(group)
            self.nav_list.addItem(self.tr(module.display_name))

            enabled.toggled.connect(
                lambda checked, mname=module.name, wlist=disable_widgets: self.
                _apply_module_enabled(mname, checked, wlist))

            for pm_name, name_item, cbs in (table_row_cbs
                                            if prev_modules else []):
                pm_cb = self.module_enabled.get(pm_name)
                if pm_cb is not None:
                    pm_cb.toggled.connect(
                        lambda checked, ni=name_item, row_cbs=cbs, mname=
                        module.name: self._apply_row_enabled(
                            checked, ni, row_cbs, mname))

        process_layout = self.process_group.layout()
        for g in self.module_groups:
            process_layout.addWidget(g)

        self._refresh_module_dep_states()

    def _precondition_header_labels(self) -> list[str]:
        return [
            self.tr("模块执行前置条件是以下模块 ->"),
            self.tr("全部匹配文件已处理"),
            self.tr("前置模块无错误"),
            self.tr("处理后无文件变动"),
        ]

    def _apply_module_enabled(self, module_name: str, enabled: bool,
                              widgets: list):
        table = self._module_tables.get(module_name)
        for w in widgets:
            if w is table:
                continue
            w.setEnabled(enabled)
        if table is not None:
            table.setProperty("_module_enabled",
                              "true" if enabled else "false")
            table.style().unpolish(table)
            table.style().polish(table)
            header = table.horizontalHeader()
            header.style().unpolish(header)
            header.style().polish(header)
            table.update()
            header.update()
        self._refresh_rows_for_module(module_name)

    def _apply_row_enabled(self, pm_enabled: bool, name_item: QTableWidgetItem,
                           cbs: list, module_name: str):
        module_enabled = self.module_enabled[module_name].isChecked()
        effective = pm_enabled and module_enabled
        for cb in cbs:
            cb.setEnabled(effective)
        font = name_item.font()
        font.setStrikeOut(not pm_enabled)
        name_item.setFont(font)

    def _refresh_rows_for_module(self, module_name: str):
        rows = self._module_table_rows.get(module_name, [])
        for pm_name, name_item, cbs in rows:
            pm_enabled = self.module_enabled[pm_name].isChecked()
            self._apply_row_enabled(pm_enabled, name_item, cbs, module_name)

    def _refresh_module_dep_states(self):
        for module_name in self._module_table_rows:
            self._refresh_rows_for_module(module_name)

    def _teardown_module_groups(self):
        """移除旧模块分组及其导航项，清空模块相关状态。"""
        layout = self.process_group.layout()
        for group in self.module_groups:
            layout.removeWidget(group)
            group.deleteLater()
        # 导航顺序: 通用 / 开始 / 处理 / [模块...] / 结束；
        # 模块行与末尾"结束"项一并清除，重建后再补回"结束"。
        while self.nav_list.count() > 3:
            self.nav_list.takeItem(3)
        self.module_groups.clear()
        self.module_controls.clear()
        self.module_enabled.clear()
        self.module_dep_success.clear()
        self.module_dep_completion.clear()
        self.module_dep_freshness.clear()
        self._module_disable_widgets.clear()
        self._module_table_rows.clear()
        self._module_tables.clear()

    def _sync_module_groups(self):
        """注册表模块集合变化（安装/卸载）时重建模块分组并回灌已存配置。"""
        if not self._modules_built:
            return
        ModuleRegistry.invalidate_cache()
        registry = ModuleRegistry()
        registry.discover()
        registry_names = [m.name for m in registry.modules()]
        if set(registry_names) == set(self.module_controls.keys()):
            return
        self._teardown_module_groups()
        self._create_module_groups()
        self.nav_list.addItem(self.tr("结束"))
        task = self.controller.get_task(self.task_id)
        if task:
            self._load_module_settings(task.config)

    # ---- 递归加载 / 收集 ----
    def _set_control_value(self, control, value):
        if isinstance(control, StructArrayEditor):
            control.set_value(value if isinstance(value, list) else [])
            return
        if isinstance(control, ArrayEditor):
            control.set_value(value if isinstance(value, list) else [])
            return
        if (isinstance(control, QWidget)
                and control.property("_field_key") is None
                and isinstance(control.layout(), QFormLayout)):
            data = value if isinstance(value, dict) else {}
            layout = control.layout()
            for i in range(layout.rowCount()):
                field_item = layout.itemAt(i, QFormLayout.FieldRole)
                if not field_item:
                    continue
                field = field_item.widget()
                key = field.property("_field_key") if field else None
                if field and key is not None:
                    self._set_control_value(field, data.get(key))
            return
        if isinstance(control, PathEdit):
            control.setText(str(value) if value is not None else "")
        elif isinstance(control, SVGCheckBox):
            control.setChecked(bool(value))
        elif isinstance(control, QSpinBox):
            control.setValue(int(value or 0))
        elif isinstance(control, QDoubleSpinBox):
            try:
                control.setValue(float(value))
            except (TypeError, ValueError):
                control.setValue(0.0)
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

            req_succ = module_values.get("require_success_from") or []
            for pm_name, cb in self.module_dep_success.get(module_name,
                                                           {}).items():
                cb.setChecked(pm_name in req_succ)

            req_comp = module_values.get("require_completion_from") or []
            for pm_name, cb in self.module_dep_completion.get(module_name,
                                                              {}).items():
                cb.setChecked(pm_name in req_comp)

            req_fresh = module_values.get("require_freshness_from") or []
            for pm_name, cb in self.module_dep_freshness.get(module_name,
                                                             {}).items():
                cb.setChecked(pm_name in req_fresh)

            fail_combo = self.module_on_failure.get(module_name)
            if fail_combo is not None:
                on_fail = module_values.get("on_failure", "continue")
                fail_combo.setCurrentIndex(0 if on_fail == "continue" else 1)

    def _collect_module_settings(self, config):
        result = {}
        for module_name, controls in self.module_controls.items():
            values = {"enabled": self.module_enabled[module_name].isChecked()}
            for key, control in controls.items():
                values[key] = read_control(control)

            req_succ = [
                pm_name for pm_name, cb in self.module_dep_success.get(
                    module_name, {}).items() if cb.isChecked()
            ]
            if req_succ:
                values["require_success_from"] = req_succ

            req_comp = [
                pm_name for pm_name, cb in self.module_dep_completion.get(
                    module_name, {}).items() if cb.isChecked()
            ]
            if req_comp:
                values["require_completion_from"] = req_comp

            req_fresh = [
                pm_name for pm_name, cb in self.module_dep_freshness.get(
                    module_name, {}).items() if cb.isChecked()
            ]
            if req_fresh:
                values["require_freshness_from"] = req_fresh

            fail_combo = self.module_on_failure.get(module_name)
            if fail_combo is not None:
                values["on_failure"] = ("skip_file"
                                        if fail_combo.currentIndex() == 1 else
                                        "continue")

            result[module_name] = values
        config.modules = result
        config.module_order = list(self.module_controls)

    # ------------------------------------------------------------------ #
    # 4. 结束
    # ------------------------------------------------------------------ #
    def _create_end_group(self) -> QGroupBox:
        group = QGroupBox(self.tr("结束"))
        group.setObjectName("section_group")
        layout = QVBoxLayout(group)

        self.cleanup_check = SVGCheckBox(self.tr("清理空文件夹"))
        self.cleanup_check.setToolTip(self.tr("完成所有任务后清理空的文件夹"))
        self.cleanup_check.toggled.connect(self._update_cleanup_state)
        self._register_hint(
            self.cleanup_check,
            lambda: self.tr("所有模块执行完毕后，自动清理扫描过程中产生的空文件夹。常用于文件归档后清理遗留空目录。"))
        layout.addWidget(self.cleanup_check)

        self.cleanup_box = QGroupBox(self.tr("清理空文件夹设置"))
        self.cleanup_box.setObjectName("sub_card")
        cleanup_layout = QGridLayout(self.cleanup_box)
        cleanup_layout.setHorizontalSpacing(15)
        cleanup_layout.setVerticalSpacing(8)

        self.cleanup_depth_label = QLabel(self.tr("清理深度:"))
        cleanup_layout.addWidget(self.cleanup_depth_label, 0, 0)
        self._register_hint(
            self.cleanup_depth_label,
            lambda: self.tr("清理空文件夹时向上递归的最大层数。必须小于或等于文件索引深度。范围 1 ~ 10。"))

        self.cleanup_depth_spin = NoWheelSpinBox()
        self.cleanup_depth_spin.setRange(1, 10)
        self.cleanup_depth_spin.setValue(2)
        cleanup_layout.addWidget(self.cleanup_depth_spin, 0, 1)
        self._register_hint(
            self.cleanup_depth_spin,
            lambda: self.tr("清理空文件夹时向上递归的最大层数。必须小于或等于文件索引深度。范围 1 ~ 10。"))

        self.cleanup_blacklist_label = QLabel(self.tr("清理黑名单"))
        cleanup_layout.addWidget(self.cleanup_blacklist_label, 1, 0)
        self._register_hint(
            self.cleanup_blacklist_label, lambda: self.tr(
                "包含在黑名单中的文件夹将跳过清理。多个名称用英文逗号分隔，如 .git, cache, temp。"))

        self.cleanup_blacklist_edit = QLineEdit()
        self.cleanup_blacklist_edit.setPlaceholderText(
            self.tr("多个名称用逗号分隔, 如 .git, cache, temp"))
        cleanup_layout.addWidget(self.cleanup_blacklist_edit, 1, 1)
        self._register_hint(
            self.cleanup_blacklist_edit, lambda: self.tr(
                "包含在黑名单中的文件夹将跳过清理。多个名称用英文逗号分隔，如 .git, cache, temp。"))

        layout.addWidget(self.cleanup_box)

        self.log_save_check = SVGCheckBox(self.tr("保存日志到文件"))
        self.log_save_check.setToolTip(self.tr("勾选后任务日志将保存到指定路径"))
        self.log_save_check.toggled.connect(self._update_log_save_state)
        self._register_hint(
            self.log_save_check,
            lambda: self.tr("勾选后每次运行的完整日志将保存到文件，方便事后排查问题。日志文件名会自动带时间戳。"))
        layout.addWidget(self.log_save_check)

        self.log_box = QGroupBox(self.tr("日志保存设置"))
        self.log_box.setObjectName("sub_card")
        log_layout = QGridLayout(self.log_box)
        log_layout.setHorizontalSpacing(15)
        log_layout.setVerticalSpacing(8)

        self.log_save_path_label = QLabel(self.tr("保存路径:"))
        log_layout.addWidget(self.log_save_path_label, 0, 0)
        self._register_hint(
            self.log_save_path_label,
            lambda: self.tr("日志文件的保存目录。留空则自动使用全局日志路径下的「任务名」子目录。"))

        self.log_save_path_edit = QLineEdit()
        self.log_save_path_edit.setPlaceholderText(
            self.tr("留空使用默认路径 (全局log路径\\任务名\\)"))
        self.log_save_path_edit.setEnabled(False)
        log_layout.addWidget(self.log_save_path_edit, 0, 1)
        self._register_hint(
            self.log_save_path_edit,
            lambda: self.tr("日志文件的保存目录。留空则自动使用全局日志路径下的「任务名」子目录。"))

        self.log_browse_btn = QPushButton(self.tr("浏览..."))
        self.log_browse_btn.setFixedWidth(72)
        self.log_browse_btn.clicked.connect(
            lambda: self._browse_directory(self.log_save_path_edit))
        self.log_browse_btn.setEnabled(False)
        log_layout.addWidget(self.log_browse_btn, 0, 2)
        self._register_hint(self.log_browse_btn,
                            lambda: self.tr("打开文件夹选择对话框，自定义日志保存位置。"))

        layout.addWidget(self.log_box)

        self._update_cleanup_state(False)
        self._update_log_save_state(False)

        return group

    def _update_cleanup_state(self, enabled: bool):
        self.cleanup_box.setEnabled(enabled)

    def _update_log_save_state(self, enabled: bool):
        self.log_box.setEnabled(enabled)
        self.log_save_path_edit.setEnabled(enabled)
        self.log_browse_btn.setEnabled(enabled)
        if enabled:
            path = self.log_save_path_edit.text().strip()
            task = self.controller.get_task(self.task_id)
            if task:
                task_name = task.config.task_name
                legacy_default = get_configs_dir() / "logs" / task_name
                if not path or Path(path) == legacy_default:
                    self.log_save_path_edit.setText(
                        str(get_task_log_dir(task_name)))

    # ------------------------------------------------------------------ #
    # 设置加载 / 保存
    # ------------------------------------------------------------------ #
    def _load_settings(self):
        task = self.controller.get_task(self.task_id)
        if not task:
            return
        config = task.config

        # 通用
        self.machine_combo.setCurrentIndex(0)
        self.schedule_spin.setValue(config.schedule_time or 3600)
        self.schedule_check.setChecked(config.use_global_schedule)
        self.schedule_spin.setEnabled(not config.use_global_schedule)
        self.machine_name_edit.setText(task.machine_name)
        self.debug_check.setChecked(config.debug)
        self.max_runtime_spin.setValue(
            getattr(config, 'max_runtime_seconds', 0))

        # 开始
        self.source_dir_edit.setText(config.directory)
        self.list_depth_spin.setValue(config.list_depth)
        self.max_scan_folders_spin.setValue(config.max_scan_folders)
        self.exclude_empty_folders_check.setChecked(
            config.exclude_empty_folders)
        self.scan_blacklist_edit.setText(
            ", ".join(config.scan_blacklist
                      ) if isinstance(config.scan_blacklist, list) else "")

        # 处理（模块）：先按最新注册表同步分组（安装/卸载后即时刷新）
        self._sync_module_groups()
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

        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("保存任务设置需要身份验证。")):
                return
        except Exception:
            pass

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
        machine_name = self.machine_name_edit.text().strip()
        task.machine_name = machine_name
        config.machine_name = machine_name
        config.schedule_time = self.schedule_spin.value()
        config.use_global_schedule = self.schedule_check.isChecked()
        config.debug = self.debug_check.isChecked()
        config.max_runtime_seconds = self.max_runtime_spin.value()

        # 开始
        config.directory = self.source_dir_edit.text().strip()
        config.list_depth = self.list_depth_spin.value()
        config.max_scan_folders = self.max_scan_folders_spin.value()
        config.exclude_empty_folders = (
            self.exclude_empty_folders_check.isChecked())
        scan_blacklist_text = self.scan_blacklist_edit.text().strip()
        config.scan_blacklist = [
            item.strip() for item in scan_blacklist_text.split(",")
            if item.strip()
        ] if scan_blacklist_text else []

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
        self._set_hint(self.tr("✅ 任务 '%1' 设置已保存", config.task_name))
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
            errors.append(self.tr("源文件夹路径不能为空"))
        elif not validate_directory(source_dir, create=False)[0]:
            errors.append(self.tr("源文件夹路径无效: %1", source_dir))
        elif is_program_directory(source_dir):
            errors.append(self.tr("源文件夹不能是程序所在目录"))

        if self.cleanup_check.isChecked():
            if self.cleanup_depth_spin.value() > self.list_depth_spin.value():
                errors.append(self.tr("清理深度必须小于或等于文件索引深度"))

        if self.log_save_check.isChecked():
            log_path = self.log_save_path_edit.text().strip()
            if log_path and not validate_directory(log_path, create=True)[0]:
                errors.append(self.tr("日志保存路径无效: %1", log_path))

        registry = ModuleRegistry()
        for module_def in registry.discover():
            enabled_cb = self.module_enabled.get(module_def.name)
            if enabled_cb and not enabled_cb.isChecked():
                continue
            controls = self.module_controls.get(module_def.name, {})
            values = self._read_module_values(controls)
            if module_def.name == "File_Handler":
                values["_current_path"] = source_dir
            for err in module_def.validate(values):
                errors.append(err)

        return errors

    def _read_module_values(self, controls: dict) -> dict:
        result = {}
        for key, control in controls.items():
            result[key] = read_control(control)
        return result

    def _parse_key_path(self, key_path: str) -> list:
        if not key_path:
            return []
        tokens = []
        buf = ""
        i = 0
        while i < len(key_path):
            c = key_path[i]
            if c == '.':
                if buf:
                    tokens.append(buf)
                    buf = ""
                i += 1
            elif c == '[':
                if buf:
                    tokens.append(buf)
                    buf = ""
                j = key_path.find(']', i)
                if j > i:
                    num_str = key_path[i + 1:j]
                    try:
                        tokens.append(int(num_str))
                    except ValueError:
                        tokens.append(num_str)
                    i = j + 1
                else:
                    i += 1
            else:
                buf += c
                i += 1
        if buf:
            tokens.append(buf)
        return tokens

    def _resolve_control(self, module_name: str, key_path: str):
        controls = self.module_controls.get(module_name)
        if controls is None:
            return None
        tokens = self._parse_key_path(key_path)
        if not tokens:
            return None
        return self._resolve_into(controls, tokens)

    def _resolve_into(self, container, tokens: list):
        if not tokens:
            return container
        head = tokens[0]
        rest = tokens[1:]

        if isinstance(container, dict):
            if isinstance(head, str) and head in container:
                return self._resolve_into(container[head], rest)
            return None

        if isinstance(container, StructArrayEditor):
            if isinstance(head, int):
                sub = container.get_form_controls(head)
                if sub is not None:
                    if not rest:
                        return container
                    return self._resolve_into(sub, rest)
            return None

        if isinstance(container, ArrayEditor):
            if isinstance(head, int):
                edit = container.get_row_edit(head)
                if edit is not None:
                    if not rest:
                        return edit
                    return self._resolve_into(edit, rest)
            return None

        if (isinstance(container, QWidget)
                and container.property("_field_key") is None
                and isinstance(container.layout(), QFormLayout)):
            layout = container.layout()
            if isinstance(head, str):
                for i in range(layout.rowCount()):
                    field_item = layout.itemAt(i, QFormLayout.FieldRole)
                    if not field_item:
                        continue
                    field = field_item.widget()
                    if field and field.property("_field_key") == head:
                        if not rest:
                            return field
                        return self._resolve_into(field, rest)
            return None

        return None

    def _highlight_module_control(self, module_name: str, key_path: str):
        ctrl = self._resolve_control(module_name, key_path)
        if ctrl is None:
            return
        ctrl.setStyleSheet("border: 2px solid #e74c3c;")
        parent = ctrl.parent()
        while parent is not None:
            if isinstance(parent, StructArrayEditor):
                tokens = self._parse_key_path(key_path)
                for tok in tokens:
                    if isinstance(tok, int):
                        parent.select_tab(tok)
                        break
                break
            parent = parent.parent()

    def _clear_module_error_styles(self):
        for controls in self.module_controls.values():
            self._clear_controls_recursive(controls)

    def _clear_controls_recursive(self, container):
        if isinstance(container, dict):
            for ctrl in container.values():
                self._clear_controls_recursive(ctrl)
            return
        if isinstance(container, StructArrayEditor):
            for i in range(container.tab_count()):
                sub = container.get_form_controls(i)
                if sub is not None:
                    self._clear_controls_recursive(sub)
            return
        if isinstance(container, ArrayEditor):
            for i in range(container.row_count()):
                edit = container.get_row_edit(i)
                if edit is not None:
                    edit.setStyleSheet("")
            return
        if (isinstance(container, QWidget)
                and container.property("_field_key") is None
                and isinstance(container.layout(), QFormLayout)):
            layout = container.layout()
            for i in range(layout.rowCount()):
                field_item = layout.itemAt(i, QFormLayout.FieldRole)
                if field_item:
                    field = field_item.widget()
                    if field:
                        self._clear_controls_recursive(field)
            return
        if isinstance(container, QWidget):
            container.setStyleSheet("")

    def _format_error_text(self, errors: list) -> str:
        lines = []
        for e in errors:
            if isinstance(e, ValidationError):
                mod_display = ""
                if e.module:
                    try:
                        for m in ModuleRegistry().discover():
                            if m.name == e.module:
                                mod_display = m.display_name
                                break
                    except Exception:
                        pass
                    if not mod_display:
                        mod_display = e.module
                header = f"[{mod_display}] " if mod_display else ""
                lines.append(f"• {header}{e.message}")
            else:
                lines.append(f"• {e}")
        return "\n".join(lines)

    def _show_errors(self, errors: list):
        QMessageBox.warning(
            self,
            self.tr("验证失败"),
            self.tr("发现以下问题:\n\n") + self._format_error_text(errors),
        )
        self._highlight_errors(errors)

    def _highlight_errors(self, errors: list):
        self._clear_error_styles()
        for error in errors:
            if isinstance(error, ValidationError):
                self._highlight_module_control(error.module, error.key)
                continue
            if self.tr("源文件夹") in error:
                self.source_dir_edit.setStyleSheet(
                    "border: 1px solid #e74c3c;")
            elif self.tr("清理深度") in error:
                self.cleanup_depth_spin.setStyleSheet(
                    "border: 1px solid #e74c3c;")
            elif self.tr("日志保存路径") in error:
                self.log_save_path_edit.setStyleSheet(
                    "border: 1px solid #e74c3c;")

    def _clear_error_styles(self):
        self.source_dir_edit.setStyleSheet("")
        self.cleanup_depth_spin.setStyleSheet("")
        self.log_save_path_edit.setStyleSheet("")
        self._clear_module_error_styles()

    # ------------------------------------------------------------------ #
    # 公共方法
    # ------------------------------------------------------------------ #
    def _on_schedule_changed(self, value: int):
        if self._validating:
            return
        task = self.controller.get_task(self.task_id)
        if task:
            task.config.schedule_time = int(value)
            self.settings_changed.emit()

    def _on_use_global_schedule_toggled(self, checked: bool):
        self.schedule_spin.setEnabled(not checked)
        if self._validating:
            return
        task = self.controller.get_task(self.task_id)
        if task:
            task.config.use_global_schedule = checked
            self.settings_changed.emit()

    def _browse_directory(self, line_edit: QLineEdit):
        directory = QFileDialog.getExistingDirectory(self, self.tr("选择目录"))
        if directory:
            line_edit.setText(directory)

    def _load_machine_template(self):
        name = self.machine_combo.currentText().strip()
        template = self.controller.get_machine_template(name)
        if not template:
            QMessageBox.warning(self, self.tr("模板不存在"),
                                self.tr("未找到机器模板：%1", name))
            return
        should_load = show_question(self.tr("确认载入"),
                                    self.tr("载入模板「%1」将覆盖当前设置，是否继续？", name),
                                    parent=self,
                                    yes_text=self.tr("载入"),
                                    no_text=self.tr("取消"))
        if not should_load:
            return

        task = self.controller.get_task(self.task_id)
        if not task:
            return
        config = task.config

        registry = ModuleRegistry()
        registry.discover()
        current = {m.name: m for m in registry.modules()}
        template_modules = template.get("modules", {}) or {}

        merged = {}
        skipped = []

        for mod_name, mod_def in current.items():
            defaults = mod_def.defaults
            merged[mod_name] = dict(defaults)

            tpl_entry = template_modules.get(mod_name)
            if not isinstance(tpl_entry, dict):
                continue

            tpl_version = tpl_entry.get("_version")
            if tpl_version is not None and tpl_version != mod_def.version:
                skipped.append(
                    self.tr("%1 / %2: 版本不匹配（模板 v%3，当前 v%4）",
                            mod_def.display_name, mod_name, tpl_version,
                            mod_def.version))
                continue

            type_map = {s.key: s.value_type for s in mod_def.settings}
            valid_values = {"enabled": tpl_entry.get("enabled", True)}
            all_ok = True
            for key, val in tpl_entry.items():
                if key == "_version":
                    continue
                if key == "enabled":
                    if not isinstance(val, bool):
                        all_ok = False
                        skipped.append(
                            self.tr("%1 / %2: enabled 应为 bool，实际 %3",
                                    mod_def.display_name, mod_name,
                                    type(val).__name__))
                        break
                    continue
                expected = type_map.get(key)
                if expected and not self._check_value_type(val, expected):
                    all_ok = False
                    skipped.append(
                        self.tr("%1 / %2.%3: 应为 %4，实际 %5",
                                mod_def.display_name, mod_name, key, expected,
                                type(val).__name__))
                    break
                valid_values[key] = val

            if all_ok:
                merged[mod_name].update(valid_values)

        for mod_name in template_modules:
            if mod_name not in current:
                skipped.append(self.tr("%1: 模板中存在但当前系统未注册该模块，已跳过", mod_name))

        start = template.get("start", {})
        end = template.get("end", {})

        self.source_dir_edit.setText(start.get("directory", ""))
        self.list_depth_spin.setValue(start.get("list_depth", 3))
        self.max_scan_folders_spin.setValue(start.get("max_scan_folders", 50))
        config.exclude_empty_folders = start.get("exclude_empty_folders",
                                                 False)
        self.exclude_empty_folders_check.setChecked(
            config.exclude_empty_folders)
        self.machine_name_edit.setText(start.get("machine", name))
        config.directory = start.get("directory", "")
        config.list_depth = start.get("list_depth", 3)
        config.max_scan_folders = start.get("max_scan_folders", 50)
        config.scan_blacklist = start.get("scan_blacklist", [])
        self.scan_blacklist_edit.setText(
            ", ".join(config.scan_blacklist
                      ) if isinstance(config.scan_blacklist, list) else "")

        config.modules = merged
        config.module_order = list(current.keys())
        self._load_module_settings(config)

        config.cleanup_enabled = end.get("cleanup_enabled", False)
        config.cleanup_depth = end.get("cleanup_depth", 2)
        config.cleanup_blacklist = end.get("cleanup_blacklist", [])
        config.log_save_enabled = end.get("log_save_enabled", False)
        config.log_save_path = end.get("log_save_path", "")

        self.cleanup_check.setChecked(config.cleanup_enabled)
        self.cleanup_depth_spin.setValue(config.cleanup_depth)
        self.cleanup_blacklist_edit.setText(
            ", ".join(config.cleanup_blacklist
                      ) if isinstance(config.cleanup_blacklist, list) else "")
        self.log_save_check.setChecked(config.log_save_enabled)
        self.log_save_path_edit.setText(config.log_save_path)

        self._update_cleanup_state(self.cleanup_check.isChecked())
        self._update_log_save_state(self.log_save_check.isChecked())

        if skipped:
            msg = (self.tr("模板载入完成，以下模块已被跳过：\n\n") +
                   "\n".join(f"• {s}" for s in skipped) +
                   self.tr("\n\n建议配置完成后覆盖保存该模板，使其与当前模块版本同步。"))
            QMessageBox.information(self, self.tr("模板部分跳过"), msg)

        self._set_hint(
            self.tr("✅ 任务 '%1' 已载入机器模板%2", config.task_name,
                    self.tr("（部分跳过）") if skipped else ""))

        task.machine_name = self.machine_name_edit.text().strip()
        config.machine_name = task.machine_name
        self.settings_changed.emit()

    @staticmethod
    def _check_value_type(value, value_type: str) -> bool:
        if value is None:
            return True
        if value_type in ("integer", "int"):
            return isinstance(value, int) and not isinstance(value, bool)
        if value_type in ("float", "number"):
            return isinstance(value,
                              (int, float)) and not isinstance(value, bool)
        if value_type in ("string", "path", "choice", "file", "folder"):
            return isinstance(value, str)
        if value_type in ("boolean", "bool"):
            return isinstance(value, bool)
        if value_type == "list":
            return isinstance(value, list)
        if value_type == "object":
            return isinstance(value, dict)
        return True

    def _save_machine_template(self):
        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("保存机器模板需要身份验证。")):
                return
        except Exception:
            pass

        task = self.controller.get_task(self.task_id)

        name = self.machine_name_edit.text().strip()
        if not name:
            self.machine_name_edit.setStyleSheet("border: 1px solid #e74c3c;")
            self._set_hint(self.tr("请填写机器名称后再保存模板"), error=True)
            QMessageBox.warning(self, self.tr("无法保存"), self.tr("机器名称不能为空"))
            return

        if not task:
            return
        self._collect_settings(task.config)
        result = self.controller.save_machine_template(name, task.config)
        if result == "exists":
            should_overwrite = show_question(self.tr("模板已存在"),
                                             self.tr("模板「%1」已存在，是否覆盖？", name),
                                             parent=self,
                                             yes_text=self.tr("覆盖"),
                                             no_text=self.tr("取消"))
            if should_overwrite:
                result = self.controller.save_machine_template(name,
                                                               task.config,
                                                               overwrite=True)
            else:
                result = "cancelled"
        if result == "ok":
            self._set_hint(self.tr("✅ 机器模板「%1」已保存", name))
        elif result == "cancelled":
            self._set_hint(self.tr("机器模板保存已取消"))
        else:
            self._set_hint(self.tr("机器模板保存失败"), error=True)

    def _update_delete_template_btn(self):
        self.delete_template_btn.setEnabled(
            bool(self.machine_combo.currentText().strip()))

    def _delete_machine_template(self):
        name = self.machine_combo.currentText().strip()
        if not name:
            return

        if self.controller.get_machine_template(name) is None:
            QMessageBox.warning(
                self, self.tr("模板不存在"),
                self.tr("未找到机器模板：%1", name))
            return

        if not show_question(
                self.tr("确认删除模板"),
                self.tr("确定删除机器模板「%1」吗？此操作无法撤销。", name),
                parent=self,
                yes_text=self.tr("删除"),
                no_text=self.tr("取消")):
            return

        result = self.controller.delete_machine_template(name)
        if result != "ok":
            QMessageBox.warning(
                self, self.tr("删除失败"),
                self.tr("机器模板「%1」删除失败。", name))
            return

        index = self.machine_combo.findText(name)
        if index >= 0:
            self.machine_combo.removeItem(index)
        self._update_delete_template_btn()
        self._set_hint(self.tr("✅ 机器模板「%1」已删除", name))

    def _collect_settings(self, config):
        config.directory = self.source_dir_edit.text().strip()
        config.list_depth = self.list_depth_spin.value()
        config.max_scan_folders = self.max_scan_folders_spin.value()
        config.exclude_empty_folders = (
            self.exclude_empty_folders_check.isChecked())
        scan_blacklist_text = self.scan_blacklist_edit.text().strip()
        config.scan_blacklist = [
            item.strip() for item in scan_blacklist_text.split(",")
            if item.strip()
        ] if scan_blacklist_text else []
        config.debug = self.debug_check.isChecked()
        config.max_runtime_seconds = self.max_runtime_spin.value()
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
        self.status_message.emit(text, color)

    def _navigate_to(self, index: int):
        groups = [
            self.general_group, self.start_group, self.process_group,
            *self.module_groups, self.end_group
        ]
        if 0 <= index < len(groups):
            group = groups[index]
            abs_y = group.mapTo(self.scroll_content, QPoint(0, 0)).y()
            scrollbar = self.settings_scroll.verticalScrollBar()
            scrollbar.setValue(max(0, abs_y - 10))

            hint_texts = [
                self.tr("通用: 配置名称、模式、循环时间及高级设置"),
                self.tr("开始: 配置源文件夹及索引深度"),
                self.tr("处理: 配置各个处理模块的详细参数"),
            ]
            for module in self.module_groups:
                hint_texts.append(self.tr("%1: 配置模块参数", module.title()))
            hint_texts.append(self.tr("结束: 配置清理空文件夹及日志保存"))

            if index < len(hint_texts):
                self.hint_label.setText(self.tr("💡 %1", hint_texts[index]))

    def refresh(self):
        self._load_settings()

    def _retranslate(self):
        self.machine_label.setText(self.tr("机器模板:"))
        self.load_btn.setText("  " + self.tr("载入"))
        self.save_template_btn.setText("  " + self.tr("保存模板"))
        self.delete_template_btn.setText(self.tr("删除模板"))
        self.save_btn.setText("  " + self.tr("保存"))

        self.nav_list.item(0).setText(self.tr("通用"))
        self.nav_list.item(1).setText(self.tr("开始"))
        self.nav_list.item(2).setText(self.tr("处理"))
        self.nav_list.item(self.nav_list.count() - 1).setText(self.tr("结束"))

        self.hint_group.setTitle(self.tr("提示"))
        self.hint_label.setText(self.tr("将鼠标悬停在设置项或按钮上方以获取提示"))

        self.general_group.setTitle(self.tr("通用"))
        self.machine_name_label.setText(self.tr("名称:"))
        self.machine_name_edit.setPlaceholderText(
            self.tr("当前机器名称 (将显示在 info 界面)"))
        self.schedule_label.setText(self.tr("循环时间:"))
        self.schedule_check.setText(self.tr("使用全局设置"))
        self.schedule_unit_label.setText(self.tr("(秒)"))
        self.adv_label.setText(self.tr("高级设置:"))
        self.debug_check.setText(self.tr("调试模式"))
        self.debug_check.setToolTip(self.tr("启用详细的调试日志"))
        self.max_runtime_label.setText(self.tr("运行时限(秒):"))
        self.max_runtime_spin.setSpecialValueText(self.tr("不限制"))

        self.start_group.setTitle(self.tr("开始"))
        self.source_dir_label.setText(self.tr("源文件夹路径 *:"))
        self.source_dir_edit.setPlaceholderText(self.tr("选择需要处理的源文件夹"))
        self.browse_source_btn.setText(self.tr("浏览..."))
        self.list_depth_label.setText(self.tr("文件索引深度:"))
        self.list_depth_hint_label.setText(self.tr("(递归扫描子目录的最大层数)"))
        self.max_scan_folders_label.setText(self.tr("扫描数量上限:"))
        self.max_scan_folders_hint_label.setText(self.tr("(超过上限时提前结束扫描)"))
        self.exclude_empty_folders_check.setText(self.tr("扫描时排除空文件夹"))
        self.scan_blacklist_label.setText(
            self.tr("扫描黑名单:"))
        self.scan_blacklist_edit.setPlaceholderText(
            self.tr("多个名称用逗号分隔, 如 .git, cache, temp"))

        self.process_group.setTitle(self.tr("处理"))
        self.process_hint_label.setText(self.tr("以下为当前已注册的处理模块，每个模块可独立启用并配置。"))

        modules = ModuleRegistry().discover()
        modules_by_name = {module.name: module for module in modules}
        for i, module in enumerate(modules):
            if i < len(self.module_groups):
                self.module_groups[i].setTitle(self.tr(module.display_name))
            if i < self.nav_list.count() - 1:
                offset = 3
                item = self.nav_list.item(offset + i)
                if item:
                    item.setText(self.tr(module.display_name))
            cb = self.module_enabled.get(module.name)
            if cb:
                cb.setText(self.tr("启用模块"))

        for module_name, table in self._module_tables.items():
            table.setHorizontalHeaderLabels(self._precondition_header_labels())
            for prerequisite_name, name_item, _ in self._module_table_rows.get(
                    module_name, []):
                prerequisite = modules_by_name.get(prerequisite_name)
                if prerequisite:
                    name_item.setText(self.tr(prerequisite.display_name))

        self.end_group.setTitle(self.tr("结束"))
        self.cleanup_check.setText(self.tr("清理空文件夹"))
        self.cleanup_check.setToolTip(self.tr("完成所有任务后清理空的文件夹"))
        self.cleanup_box.setTitle(self.tr("清理空文件夹设置"))
        self.cleanup_depth_label.setText(self.tr("清理深度:"))
        self.cleanup_blacklist_label.setText(self.tr("清理黑名单"))
        self.cleanup_blacklist_edit.setPlaceholderText(
            self.tr("多个名称用逗号分隔, 如 .git, cache, temp"))
        self.log_save_check.setText(self.tr("保存日志到文件"))
        self.log_save_check.setToolTip(self.tr("勾选后任务日志将保存到指定路径"))
        self.log_box.setTitle(self.tr("日志保存设置"))
        self.log_save_path_label.setText(self.tr("保存路径:"))
        self.log_save_path_edit.setPlaceholderText(
            self.tr("留空使用默认路径 (全局log路径\\任务名\\)"))
        self.log_browse_btn.setText(self.tr("浏览..."))

    def showEvent(self, event):
        if not self._modules_built:
            QTimer.singleShot(0, self._async_build_modules)
        super().showEvent(event)

    def _async_build_modules(self):
        if self._modules_built:
            return
        self._modules_built = True
        self.setUpdatesEnabled(False)
        self._create_module_groups()
        self.nav_list.addItem(self.tr("结束"))
        task = self.controller.get_task(self.task_id)
        if task:
            self._load_module_settings(task.config)
        is_dark = get_theme_manager().current_theme.is_dark
        self.setUpdatesEnabled(True)
        self.apply_theme(is_dark)

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
