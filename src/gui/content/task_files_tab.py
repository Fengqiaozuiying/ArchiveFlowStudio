# src/gui/content/task_files_tab.py
"""
任务文件列表Tab - 动态显示模块状态 + 模块单元格状态着色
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

# 列宽常量：初次建表与模块列重建共用同一组值，
# 避免两处写死不同宽度造成"保存设置后列宽跳一下"。
_COL_INDEX_WIDTH = 50
_COL_NAME_WIDTH = 240
_COL_TIME_WIDTH = 135
_COL_MODULE_WIDTH = 150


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
        self.apply_theme(get_theme_manager().current_theme.is_dark,
                         refresh_rows=False)

    def apply_theme(self, is_dark: bool = None, refresh_rows: bool = True):
        """按当前主题重刷表格外观与已有行的行/单元格配色。

        is_dark 仅保留旧签名兼容（TaskView 会传），真正的颜色来源是
        theme_manager 当前的 palette，避免"调用方主题"与"实际主题"不一致。
        """
        colors = self._colors()
        self.tree.setStyleSheet(f"""
            QTreeWidget {{ background-color: {colors["base"]};
                border: 1px solid {colors["border"]};
                border-radius: 4px; color: {colors["text"]}; }}
            QTreeWidget::item {{ padding: 4px; }}
            QTreeWidget::item:selected {{ background-color: {colors["selection"]}; }}
            QHeaderView::section {{ background-color: {colors["title_surface"]};
                color: {colors["text"]}; padding: 4px 8px; border: none;
                border-right: 1px solid {colors["border"]}; }}
        """)
        self.stats_label.setStyleSheet(
            f"color: {colors['muted']}; font-size: 12px;")
        if refresh_rows:
            # 构造期 refresh() 已用同一份 palette 上色，此时不必再全表重刷
            self._refresh_item_styles(colors)

    def _colors(self) -> dict:
        """当前主题的语义色表（唯一取色入口）。"""
        from ..theme import get_theme_manager
        from ...utils.theme_palette import palette_for
        theme_manager = get_theme_manager()
        return palette_for(theme_manager.current_theme,
                           theme_manager.current_theme_color).colors

    def _refresh_item_styles(self, colors: dict = None):
        """主题切换后已存在的行不会自动变色，这里统一重刷一遍。"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return
        colors = colors or self._colors()
        module_names = self._collect_module_names()
        for folder in task.folders:
            item = self._find_item_by_index(folder.index)
            if item is not None:
                self._set_item_style(item, folder, module_names, colors)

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
        toolbar.addWidget(self.stats_label)

        layout.addLayout(toolbar)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([
            self.tr("序号"),
            self.tr("文件夹名"),
            self.tr("修改时间"),
        ])
        self.tree.setColumnWidth(0, _COL_INDEX_WIDTH)
        self.tree.setColumnWidth(1, _COL_NAME_WIDTH)
        self.tree.setColumnWidth(2, _COL_TIME_WIDTH)
        self.tree.setAlternatingRowColors(True)
        # QTreeWidget 默认把最后一列拉伸填满视口，导致最后一个模块列宽得离谱；
        # 关掉后最后一列保持设定宽度，右侧多出来的空间留白。
        self.tree.header().setStretchLastSection(False)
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
        # setColumnCount 后重申一次，避免表头重建时恢复"拉伸最后一列"
        self.tree.header().setStretchLastSection(False)

        self.tree.setColumnWidth(0, _COL_INDEX_WIDTH)
        self.tree.setColumnWidth(1, _COL_NAME_WIDTH)
        self.tree.setColumnWidth(2, _COL_TIME_WIDTH)
        for i in range(3, total_cols):
            self.tree.setColumnWidth(i, _COL_MODULE_WIDTH)

        self._current_module_names = new_keys

    def refresh(self):
        self.tree.clear()
        self._current_module_names = []

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        colors = self._colors()
        for folder in task.folders:
            self._add_folder_item(folder, module_names, colors)

        self._update_stats()

    def _default_module_text(self, folder, mod_name: str, state: str) -> str:
        task = self.controller.get_task(self.task_id)
        run_enabled = (task and task.running_config
                       and task.running_config.is_module_enabled(mod_name))
        if run_enabled:
            return self.tr("等待中")
        return self.tr("本次不执行")

    def _add_folder_item(self,
                         folder,
                         module_names: list = None,
                         colors: dict = None):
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
        self._set_item_style(item, folder, module_names, colors)
        self.tree.addTopLevelItem(item)

    # 模块状态 -> (背景 token, 前景 token)；背景为 None 表示只改文字色
    _CELL_STATUS_STYLE = {
        ModuleExecStatus.COMPLETED: ("cell_pass_bg", "cell_pass_fg"),
        ModuleExecStatus.RUNNING: ("cell_run_bg", "cell_run_fg"),
        ModuleExecStatus.FAILED: ("cell_fail_bg", "cell_fail_fg"),
        ModuleExecStatus.SKIPPED: (None, "cell_skip_fg"),
        ModuleExecStatus.SKIPPED_ON_FAILURE: ("cell_warn_bg", "cell_warn_fg"),
        ModuleExecStatus.ABORTED: ("cell_abort_bg", "cell_abort_fg"),
        ModuleExecStatus.SKIPPED_AFTER_INTERRUPT: ("cell_abort_bg",
                                                   "cell_abort_fg"),
    }

    def _set_item_style(self,
                        item: QTreeWidgetItem,
                        folder,
                        module_names: list = None,
                        colors: dict = None):
        """行不着色，只给"该模块的结果"单元格上状态色。

        行底色交还给斑马纹与选中态；序号、文件夹名、修改时间以及还没产生
        结果的模块列统一使用主题正文色。这样 Pass/Fail 的语义绿红只出现在
        小色块里，不会和苔绿、绛红这类主题色大面积撞色。
        """
        if module_names is None:
            module_names = self._collect_module_names()
        colors = colors or self._colors()

        total_cols = 3 + len(module_names)
        default_fg = QBrush(QColor(colors["text"]))
        for col in range(total_cols):
            # NoBrush 表示交还控件自身底色（斑马纹 / 选中高亮）
            item.setBackground(col, QBrush())
            item.setForeground(col, default_fg)

        for col_idx, (mod_name, _, state) in enumerate(module_names, start=3):
            mod_info = folder.module_statuses.get(mod_name)
            if mod_info is None:
                # 只有"本次不执行"需要弱化，等待中的模块保持正文色
                if (self._default_module_text(folder, mod_name, state)
                        == self.tr("本次不执行")):
                    item.setForeground(
                        col_idx,
                        QBrush(QColor(colors["cell_disabled_fg"])))
                continue
            style = self._CELL_STATUS_STYLE.get(mod_info.status_enum)
            if not style:
                continue
            bg_token, fg_token = style
            if bg_token:
                item.setBackground(col_idx, QBrush(QColor(colors[bg_token])))
            item.setForeground(col_idx, QBrush(QColor(colors[fg_token])))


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
