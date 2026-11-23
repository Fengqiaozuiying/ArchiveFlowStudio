# src/gui/content/task_files_tab.py
"""
任务文件列表Tab - 动态显示模块状态 + 整行配色
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget,
                               QTreeWidgetItem, QLabel, QHeaderView,
                               QPushButton)
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import QAbstractItemView

from ...controllers.task_controller import TaskController
from ...models.enums import ModuleExecStatus, FolderOverallStatus
from ..widgets.spinbox import NoWheelComboBox


class TaskFilesTab(QWidget):
    """任务文件列表Tab"""

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self._current_module_names: list = []

        self._setup_ui()
        self._connect_signals()
        self.refresh()
        from ..theme import get_theme_manager
        self.apply_theme(get_theme_manager().current_theme.is_dark)

    def apply_theme(self, is_dark: bool):
        from ..theme import get_theme_manager
        from ...utils.theme_palette import palette_for
        theme_manager = get_theme_manager()
        colors = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors
        background = colors["base"]
        text = colors["text"]
        header = colors["title_surface"]
        border = colors["border"]
        selected = colors["selection"]
        self.tree.setStyleSheet(f"""
            QTreeWidget {{ background-color: {background}; border: 1px solid {border};
                border-radius: 4px; color: {text}; }}
            QTreeWidget::item {{ padding: 4px; }}
            QTreeWidget::item:selected {{ background-color: {selected}; }}
            QHeaderView::section {{ background-color: {header}; color: {text};
                padding: 4px 8px; border: none; border-right: 1px solid {border}; }}
        """)
        self.stats_label.setStyleSheet(
            f"color: {'#888888' if is_dark else '#666666'}; font-size: 12px;")

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        toolbar = QHBoxLayout()

        self.filter_combo = NoWheelComboBox()
        self.filter_combo.addItems([
            self.tr("全部"),
            self.tr("等待中"),
            self.tr("进行中"),
            self.tr("已完成"),
            self.tr("错误")
        ])
        self.filter_combo.currentTextChanged.connect(self._apply_filter)
        toolbar.addWidget(QLabel(self.tr("筛选:")))
        toolbar.addWidget(self.filter_combo)

        toolbar.addStretch()

        self.stats_label = QLabel(self.tr("总计: 0 | 已完成: 0 | 失败: 0 | 跳过: 0"))
        self.stats_label.setStyleSheet("color: #888888; font-size: 12px;")
        toolbar.addWidget(self.stats_label)

        layout.addLayout(toolbar)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([
            self.tr("序号"),
            self.tr("文件夹名"),
            self.tr("修改时间"),
        ])
        self.tree.setColumnWidth(0, 50)
        self.tree.setColumnWidth(1, 250)
        self.tree.setColumnWidth(2, 140)
        self.tree.setAlternatingRowColors(True)
        layout.addWidget(self.tree)

    def _connect_signals(self):
        self.controller.folder_added.connect(self._on_folder_added)
        self.controller.folder_updated.connect(self._on_folder_updated)
        self.controller.task_status_changed.connect(self._on_task_changed)
        self.controller.task_settings_updated.connect(
            self._on_settings_changed)

    def _collect_module_names(self) -> list:
        """返回 [(module_name, display_name, effective_state), ...]"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return []
        from ...core.core_Modules import ModuleRegistry
        registry = ModuleRegistry()
        registry.discover()

        result = []
        for m in registry.modules():
            cur_enabled = task.config.is_module_enabled(m.name)
            run_enabled = (task.running_config is not None
                           and task.running_config.is_module_enabled(m.name))

            if cur_enabled or run_enabled:
                state = task.get_module_effective_state(m.name)
                result.append((m.name, m.display_name, state))

        return result

    def _ensure_module_columns(self, module_names: list):
        """确保表头有正确的模块列，pending 状态加标记"""
        existing = self._current_module_names
        new_keys = [(n, s) for n, _, s in module_names]

        if existing == new_keys:
            return

        base_headers = [self.tr("序号"), self.tr("文件夹名"), self.tr("修改时间")]
        mod_headers = []
        for name, display, state in module_names:
            if state == "pending_add":
                mod_headers.append(display + self.tr(" (+)"))
            elif state == "pending_remove":
                mod_headers.append(display + self.tr(" (-)"))
            else:
                mod_headers.append(display)

        total_cols = 3 + len(module_names)
        self.tree.setColumnCount(total_cols)
        self.tree.setHeaderLabels(base_headers + mod_headers)

        self.tree.setColumnWidth(0, 50)
        self.tree.setColumnWidth(1, 220)
        self.tree.setColumnWidth(2, 130)
        for i in range(3, total_cols):
            self.tree.setColumnWidth(i, 150)

        self._current_module_names = new_keys

    def refresh(self):
        self.tree.clear()
        self._current_module_names = []

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        for folder in task.folders:
            self._add_folder_item(folder, module_names)

        self._update_stats()

    def _default_module_text(self, folder, mod_name: str, state: str) -> str:
        task = self.controller.get_task(self.task_id)
        run_enabled = (task and task.running_config
                       and task.running_config.is_module_enabled(mod_name))
        if run_enabled:
            return self.tr("等待中")
        return self.tr("本次不执行")

    def _add_folder_item(self, folder, module_names: list = None):
        if module_names is None:
            module_names = self._collect_module_names()

        values = [
            str(folder.index),
            folder.name,
            folder.modified_time,
        ]
        for mod_name, _, state in module_names:
            mod_info = folder.module_statuses.get(mod_name)
            if mod_info:
                values.append(mod_info.display_text())
            else:
                values.append(
                    self._default_module_text(folder, mod_name, state))

        item = QTreeWidgetItem(values)
        self._set_item_style(item, folder, module_names)
        self.tree.addTopLevelItem(item)

    def _set_item_style(self,
                        item: QTreeWidgetItem,
                        folder,
                        module_names: list = None):
        if module_names is None:
            module_names = self._collect_module_names()

        overall = folder.overall_status

        row_bg = self._row_background(overall)
        row_fg = self._row_foreground(overall)

        base_col_count = 3 + len(module_names)
        for col in range(base_col_count):
            item.setBackground(col, QBrush(row_bg))
            item.setForeground(col, QBrush(row_fg))

        for col_idx, (mod_name, _, state) in enumerate(module_names, start=3):
            mod_info = folder.module_statuses.get(mod_name)
            if not mod_info:
                text = self._default_module_text(folder, mod_name, state)
                if text == self.tr("本次不执行"):
                    item.setForeground(col_idx, QColor("#607d8b"))
                continue
            s = mod_info.status_enum
            if s == ModuleExecStatus.COMPLETED:
                item.setForeground(col_idx, QColor("#2e7d32"))
            elif s == ModuleExecStatus.RUNNING:
                item.setForeground(col_idx, QColor("#e65100"))
            elif s == ModuleExecStatus.FAILED:
                item.setForeground(col_idx, QColor("#c62828"))
            elif s == ModuleExecStatus.SKIPPED:
                item.setForeground(col_idx, QColor("#607d8b"))
            elif s == ModuleExecStatus.SKIPPED_ON_FAILURE:
                item.setForeground(col_idx, QColor("#ef6c00"))
            elif s == ModuleExecStatus.ABORTED:
                item.setForeground(col_idx, QColor("#c62828"))
            elif s == ModuleExecStatus.SKIPPED_AFTER_INTERRUPT:
                item.setForeground(col_idx, QColor("#c62828"))

    def _row_background(self, overall: FolderOverallStatus) -> QColor:
        return {
            FolderOverallStatus.DONE: QColor("#1b3d1b"),
            FolderOverallStatus.RUNNING: QColor("#3d351b"),
            FolderOverallStatus.ERROR: QColor("#3d1b1b"),
            FolderOverallStatus.INTERRUPTED: QColor("#3d281b"),
            FolderOverallStatus.PENDING: QColor("transparent"),
        }.get(overall, QColor("transparent"))

    def _row_foreground(self, overall: FolderOverallStatus) -> QColor:
        return {
            FolderOverallStatus.DONE: QColor("#81c784"),
            FolderOverallStatus.RUNNING: QColor("#ffb74d"),
            FolderOverallStatus.ERROR: QColor("#ef9a9a"),
            FolderOverallStatus.INTERRUPTED: QColor("#ff8a65"),
            FolderOverallStatus.PENDING: QColor("#cccccc"),
        }.get(overall, QColor("#cccccc"))

    def _find_item_by_index(self, index: int):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.text(0) == str(index):
                return item
        return None

    def _on_folder_added(self, task_id: str, folder_info: dict):
        if task_id != self.task_id:
            return

        from ...models.folder import FolderInfo
        folder = FolderInfo.from_dict(folder_info)

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        if self._find_item_by_index(folder.index) is None:
            self._add_folder_item(folder, module_names)

        self._update_stats()

    def _on_folder_updated(self, task_id: str, folder_info: dict):
        if task_id != self.task_id:
            return

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        index = folder_info.get('index')
        folder = next((f for f in task.folders if f.index == index), None)
        if folder is None:
            return

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        item = self._find_item_by_index(index)
        if item is None:
            self._add_folder_item(folder, module_names)
            self._update_stats()
            return

        item.setText(0, str(folder.index))
        item.setText(1, folder.name)
        item.setText(2, folder.modified_time)
        for col_idx, (mod_name, _, state) in enumerate(module_names, start=3):
            mod_info = folder.module_statuses.get(mod_name)
            if mod_info:
                item.setText(col_idx, mod_info.display_text())
            else:
                item.setText(
                    col_idx, self._default_module_text(folder, mod_name,
                                                       state))

        self._set_item_style(item, folder, module_names)
        self._update_stats()

        if folder.overall_status == FolderOverallStatus.RUNNING:
            self.tree.scrollToItem(item, QAbstractItemView.PositionAtCenter)

    def _on_task_changed(self, task_id: str, status):
        if task_id == self.task_id:
            self._update_stats()

    def _on_settings_changed(self, task_id: str):
        """任务配置变更（模块启用/禁用等）时，重建表头和所有行"""
        if task_id == self.task_id:
            self.refresh()

    def _update_stats(self):
        task = self.controller.get_task(self.task_id)
        if not task:
            return

        from ...models.enums import FolderOverallStatus
        total = len(task.folders)
        done = sum(1 for f in task.folders
                   if f.overall_status == FolderOverallStatus.DONE)
        failed = sum(1 for f in task.folders
                     if f.overall_status == FolderOverallStatus.ERROR)
        skipped = sum(
            1 for f in task.folders
            if all(s == ModuleExecStatus.SKIPPED.value
                   for s in f.module_statuses.values()) and f.module_statuses)

        self.stats_label.setText(
            self.tr("总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4", total, done, failed,
                    skipped))

    def _apply_filter(self, filter_text: str):
        if filter_text == self.tr("全部"):
            for i in range(self.tree.topLevelItemCount()):
                self.tree.topLevelItem(i).setHidden(False)
            return

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        filter_status = None
        ft = filter_text
        if ft == self.tr("等待中"):
            filter_status = FolderOverallStatus.PENDING
        elif ft == self.tr("进行中"):
            filter_status = FolderOverallStatus.RUNNING
        elif ft == self.tr("已完成"):
            filter_status = FolderOverallStatus.DONE
        elif ft == self.tr("错误"):
            filter_status = FolderOverallStatus.ERROR

        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            folder_idx = int(item.text(0))
            folder = next((f for f in task.folders if f.index == folder_idx),
                          None)
            if folder is None:
                item.setHidden(True)
                continue
            if filter_status is None:
                item.setHidden(False)
            else:
                item.setHidden(folder.overall_status != filter_status)

    def _retranslate(self):
        self.filter_combo.blockSignals(True)
        self.filter_combo.clear()
        self.filter_combo.addItems([
            self.tr("全部"),
            self.tr("等待中"),
            self.tr("进行中"),
            self.tr("已完成"),
            self.tr("错误")
        ])
        self.filter_combo.blockSignals(False)
        self.refresh()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
