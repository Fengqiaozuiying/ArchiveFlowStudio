# src/gui/content/task_files_tab.py
"""
任务文件列表Tab - 动态显示模块状态 + 模块单元格状态着色
"""

from pathlib import Path

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget,
                               QTreeWidgetItem, QLabel, QHeaderView,
                               QPushButton, QScrollBar, QMenu)
from PySide6.QtCore import Qt, Signal, QEvent, QUrl
from PySide6.QtGui import (QColor, QBrush, QPainter, QPainterPath,
                           QDesktopServices)
from PySide6.QtWidgets import QAbstractItemView

from ...controllers.task_controller import TaskController
from ...models.enums import (FolderOverallStatus, ModuleExecStatus, TaskStatus)
from ..widgets.spinbox import NoWheelComboBox
from ...utils.theme_palette import current_colors

# 列宽常量：初次建表与模块列重建共用同一组值，
# 避免两处写死不同宽度造成"保存设置后列宽跳一下"。
_COL_INDEX_WIDTH = 50
_COL_NAME_WIDTH = 240
_COL_TIME_WIDTH = 135
_COL_MODULE_WIDTH = 150

_HEADER_CORNER_RADIUS = 3


class HeaderOffsetScrollBar(QScrollBar):
    """竖向滚动条：整体从表头下方开始，不在表头那一行露面。

    QHeaderView 只铺到视口宽度，滚动条这一列本来会一直顶到表格最上沿——
    深色主题下它比表头暗一截，右上角看着像圆角被切成方块；浅色主题下则是
    一条白条把表头切断。把滚动条自己往下挪一个表头的高度、高度等量减掉，
    滑槽和把手就都停在表头线以下，空出来的那一段由 HeaderCornerPatch 补色。

    Qt 每次重新布局都会把滚动条摆回 (x, 0, w, host_h)，所以每次自己被
    resize 时把偏移再应用一遍；_applying 用来挡住 setGeometry 引起的递归。
    """

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Vertical, parent)
        self._top_offset = 0
        self._applying = False

    def set_top_offset(self, px: int):
        self._top_offset = max(0, int(px))
        self._apply_offset()

    def _apply_offset(self):
        host = self.parentWidget()
        if self._applying or not self._top_offset or host is None:
            return
        height = host.height() - self._top_offset
        if height <= 0:
            return
        self._applying = True
        try:
            self.setGeometry(self.x(), self._top_offset, self.width(), height)
        finally:
            self._applying = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_offset()


class HeaderCornerPatch(QWidget):
    """表头右端的补色块：铺在滚动条正上方、正好一个表头的高度。

    QHeaderView 只铺到视口宽度，右边滚动条那一列没有表头底色。滚动条已经被
    挪到表头线以下（见 HeaderOffsetScrollBar），这块空位就由这个小控件补成
    表头色，并沿外框画右上圆角。它是滚动条外层容器的兄弟控件，和滚动条不重叠，
    所以不存在"被 Qt 重新布局压回下面"的层叠问题。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("files_header_patch")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._color = None

    def set_color(self, color):
        if color != self._color:
            self._color = color
            self.update()

    def paintEvent(self, event):
        if not self._color:
            return
        w, h = float(self.width()), float(self.height())
        if w <= 0 or h <= 0:
            return
        r = min(float(_HEADER_CORNER_RADIUS), w / 2.0, h / 2.0)
        path = QPainterPath()
        path.moveTo(0.0, 0.0)
        path.lineTo(w - r, 0.0)
        path.quadTo(w, 0.0, w, r)
        path.lineTo(w, h)
        path.lineTo(0.0, h)
        path.closeSubpath()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._color))
        painter.drawPath(path)
        painter.end()


class FilesTreeWidget(QTreeWidget):
    """任务文件表格：滚动条停在表头下沿，表头那一列由补色块补齐。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._header_color = None
        bar = HeaderOffsetScrollBar(self)
        self.setVerticalScrollBar(bar)
        # 补色块挂在滚动条外层容器里（和滚动条同一层、互不重叠）
        self._bar_host = bar.parentWidget()
        self._header_patch = None
        if self._bar_host is not None:
            self._header_patch = HeaderCornerPatch(self._bar_host)
            self._bar_host.installEventFilter(self)
            self._header_patch.hide()
        # 内容增减会让滚动条显隐，偏移和补色块都要跟着重算
        bar.rangeChanged.connect(lambda *_: self._sync_layout())
        bar.installEventFilter(self)

    def set_header_corner_color(self, color):
        self._header_color = color
        self._sync_layout()

    def eventFilter(self, obj, event):
        if obj in (self._bar_host, self.verticalScrollBar()) and event.type(
        ) in (QEvent.Resize, QEvent.Show, QEvent.Hide, QEvent.LayoutRequest):
            self._sync_layout()
        return super().eventFilter(obj, event)

    def _sync_layout(self):
        header_height = self.header().height() if self._header_color else 0
        self.verticalScrollBar().set_top_offset(header_height)
        patch = self._header_patch
        if patch is None:
            return
        patch.set_color(self._header_color)
        if header_height <= 0:
            patch.hide()
            return
        patch.setGeometry(0, 0,
                          self.verticalScrollBar().width(), header_height)
        patch.raise_()
        patch.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_layout()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_layout()


class TaskFilesTab(QWidget):
    """任务文件列表Tab"""

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self._current_module_names: list = []
        self._module_names_cache: list | None = None
        self._items_by_index: dict[int, QTreeWidgetItem] = {}
        self._folders_by_index = {}
        self._folder_stats_by_index: dict[int, tuple[bool, bool, bool]] = {}
        self._done_count = 0
        self._failed_count = 0
        self._skipped_count = 0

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
        # viewport 与表头都是矩形子控件，各自刷一层不透明底色会把 QTreeWidget
        # 的 4px 圆角切成直角：这里让它们留空，由 QTreeWidget 自己的圆角背景
        # 描边，并给首列表头补上左上圆角。
        self.tree.setStyleSheet(f"""
            QTreeWidget {{ background-color: {colors["base"]};
                border: 1px solid {colors["border"]};
                border-radius: 4px; color: {colors["text"]}; }}
            QWidget#files_tree_viewport {{ background: transparent; }}
            QWidget#files_header_patch {{ background: transparent; }}
            QTreeWidget::item {{ padding: 4px; }}
            QTreeWidget::item:selected {{ background-color: {colors["selection"]}; }}
            QHeaderView {{ background-color: {colors["title_surface"]};
                border-top-left-radius: 4px; }}
            QHeaderView::section {{ background-color: {colors["title_surface"]};
                color: {colors["text"]}; padding: 4px 8px; border: none;
                border-right: 1px solid {colors["border"]}; }}
            QHeaderView::section:first {{ border-top-left-radius: 3px; }}
            /* 滑槽（滚动条自身）不刷底色：它是矩形子控件，一旦有底色就会在
               viewport 右侧留下一条浅色竖条，并把右上圆角切成方块 */
            /* 尺寸与任务设置页、运行日志统一：滑槽 14px，把手净宽 10px */
            QScrollBar:vertical {{
                background: transparent; width: 14px; margin: 0px; }}
            QScrollBar:horizontal {{
                background: transparent; height: 14px; margin: 0px; }}
            /* 去掉滚动条两端的箭头按钮：它们会在表格边角留下方块，也挡圆角 */
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {{
                width: 0px; height: 0px; background: none; border: none; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {{ background: transparent; }}
            /* 把手与设置页同款（圆角 4px、最小 30px）。竖向的 margin 取 3px 2px：
               左右 2px 加上表格 1px 边框 = 距右边框 3px；上边 3px 就是距表头
               下沿的距离（滚动条自身已经从表头下沿开始，见 HeaderOffsetScrollBar）
               ——"距上边"在这里的含义就是"距表头"。 */
            QScrollBar::handle:vertical {{
                border-radius: 4px; min-height: 30px; margin: 3px 2px; }}
            QScrollBar::handle:horizontal {{
                border-radius: 4px; min-width: 30px; margin: 2px 3px; }}
        """)
        self.stats_label.setStyleSheet(
            f"color: {colors['muted']}; font-size: 12px;")
        # 竖向滚动条那一列没有表头底色，把这条补成表头色（见 FilesTreeWidget）
        self.tree.set_header_corner_color(colors["title_surface"])
        if refresh_rows:
            # 构造期 refresh() 已用同一份 palette 上色，此时不必再全表重刷
            self._refresh_item_styles(colors)

    def _colors(self) -> dict:
        """当前主题的语义色表（唯一取色入口）。"""
        from ..theme import get_theme_manager
        theme_manager = get_theme_manager()
        return current_colors()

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

        self.clear_btn = QPushButton(self.tr("清空文件列表"))
        self.clear_btn.clicked.connect(self.clear_file_list)
        toolbar.addWidget(self.clear_btn)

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

        self.tree = FilesTreeWidget()
        # 视口单独命名，配合上面 apply_theme 里的透明规则，避免它盖掉表格圆角
        self.tree.viewport().setObjectName("files_tree_viewport")
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.setHeaderLabels([
            self.tr("序号"),
            self.tr("文件夹名"),
            self.tr("修改时间"),
        ])
        self.tree.headerItem().setTextAlignment(
            0, Qt.AlignRight | Qt.AlignVCenter)
        self.tree.header().setMinimumSectionSize(_COL_INDEX_WIDTH)
        self.tree.header().setSectionResizeMode(0,
                                                QHeaderView.ResizeToContents)
        self.tree.setColumnWidth(1, _COL_NAME_WIDTH)
        self.tree.setColumnWidth(2, _COL_TIME_WIDTH)
        self.tree.setAlternatingRowColors(True)
        # QTreeWidget 默认把最后一列拉伸填满视口，导致最后一个模块列宽得离谱；
        # 关掉后最后一列保持设定宽度，右侧多出来的空间留白。
        self.tree.header().setStretchLastSection(False)
        layout.addWidget(self.tree)

    def _connect_signals(self):
        self.controller.task_updates_ready.connect(
            self._on_task_updates_ready)
        self.controller.task_status_changed.connect(self._on_task_changed)
        self.controller.task_settings_updated.connect(
            self._on_settings_changed)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)

    def _collect_module_names(self) -> list:
        """返回 [(module_name, display_name, effective_state), ...]"""
        if self._module_names_cache is not None:
            return self._module_names_cache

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

        self._module_names_cache = result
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
        self.tree.headerItem().setTextAlignment(
            0, Qt.AlignRight | Qt.AlignVCenter)
        # setColumnCount 后重申一次，避免表头重建时恢复"拉伸最后一列"
        self.tree.header().setStretchLastSection(False)

        self.tree.header().setSectionResizeMode(0,
                                                QHeaderView.ResizeToContents)
        self.tree.setColumnWidth(1, _COL_NAME_WIDTH)
        self.tree.setColumnWidth(2, _COL_TIME_WIDTH)
        for i in range(3, total_cols):
            self.tree.setColumnWidth(i, _COL_MODULE_WIDTH)

        self._current_module_names = new_keys

    def refresh(self):
        self.tree.clear()
        self._current_module_names = []
        self._module_names_cache = None
        self._items_by_index.clear()
        self._folders_by_index.clear()
        self._folder_stats_by_index.clear()
        self._done_count = 0
        self._failed_count = 0
        self._skipped_count = 0

        task = self.controller.get_task(self.task_id)
        if not task:
            return
        self._folders_by_index = {folder.index: folder for folder in task.folders}

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        colors = self._colors()
        for folder in task.folders:
            self._add_folder_item(folder, module_names, colors)

        self._update_stats()

    def _default_module_text(self, folder, mod_name: str, state: str) -> str:
        if getattr(folder, 'skip_this_time', False):
            return self.tr("被跳过")
        task = self.controller.get_task(self.task_id)
        run_enabled = (task and task.running_config
                       and task.running_config.is_module_enabled(mod_name))
        if run_enabled:
            return self.tr("等待中")
        return self.tr("本次不执行")

    def _folder_name_text(self, folder) -> str:
        """文件夹名显示文本：被"此次跳过"时追加标记。"""
        text = folder.name
        if getattr(folder, 'skip_this_time', False):
            text = f"{text}  {self.tr('（此次跳过）')}"
        return text

    def _add_folder_item(self,
                         folder,
                         module_names: list = None,
                         colors: dict = None):
        if module_names is None:
            module_names = self._collect_module_names()

        values = [
            str(folder.index),
            self._folder_name_text(folder),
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
        self._set_module_tooltips(item, folder, module_names)
        self.tree.addTopLevelItem(item)
        self._items_by_index[folder.index] = item
        self._record_folder_stats(folder)

    @staticmethod
    def _set_module_tooltips(item: QTreeWidgetItem, folder,
                             module_names: list):
        for col_idx, (mod_name, _, _) in enumerate(module_names, start=3):
            mod_info = folder.module_statuses.get(mod_name)
            item.setToolTip(col_idx,
                            mod_info.error_message if mod_info else "")

    # 模块状态 -> (背景 token, 前景 token)；背景为 None 表示只改文字色
    _CELL_STATUS_STYLE = {
        ModuleExecStatus.COMPLETED: ("cell_pass_bg", "cell_pass_fg"),
        ModuleExecStatus.RUNNING: ("cell_run_bg", "cell_run_fg"),
        ModuleExecStatus.FAILED: ("cell_fail_bg", "cell_fail_fg"),
        ModuleExecStatus.SKIPPED: (None, "cell_skip_fg"),
        ModuleExecStatus.SKIPPED_ON_FAILURE: ("cell_warn_bg", "cell_warn_fg"),
        ModuleExecStatus.ABORTED: ("cell_abort_bg", "cell_abort_fg"),
        ModuleExecStatus.SKIPPED_AFTER_INTERRUPT:
        ("cell_abort_bg", "cell_abort_fg"),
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
        item.setTextAlignment(0, Qt.AlignRight | Qt.AlignVCenter)
        for col in range(total_cols):
            # NoBrush 表示交还控件自身底色（斑马纹 / 选中高亮）
            item.setBackground(col, QBrush())
            item.setForeground(col, default_fg)

        # 被"此次跳过"的文件夹：序号与文件夹名弱化显示
        if getattr(folder, 'skip_this_time', False):
            skip_fg = QBrush(QColor(colors.get("cell_skip_fg",
                                               colors["text"])))
            item.setForeground(0, skip_fg)
            item.setForeground(1, skip_fg)

        for col_idx, (mod_name, _, state) in enumerate(module_names, start=3):
            mod_info = folder.module_statuses.get(mod_name)
            if mod_info is None:
                # "本次不执行"与"被跳过"都需要弱化，等待中的模块保持正文色
                text = self._default_module_text(folder, mod_name, state)
                if text == self.tr("本次不执行"):
                    item.setForeground(
                        col_idx, QBrush(QColor(colors["cell_disabled_fg"])))
                elif text == self.tr("被跳过"):
                    item.setForeground(
                        col_idx,
                        QBrush(
                            QColor(colors.get("cell_skip_fg",
                                              colors["text"]))))
                continue
            style = self._CELL_STATUS_STYLE.get(mod_info.status_enum)
            if not style:
                continue
            bg_token, fg_token = style
            if bg_token:
                item.setBackground(col_idx, QBrush(QColor(colors[bg_token])))
            item.setForeground(col_idx, QBrush(QColor(colors[fg_token])))

    def _find_item_by_index(self, index: int):
        return self._items_by_index.get(index)

    def _record_folder_stats(self, folder):
        status = folder.overall_status
        skipped = (bool(folder.module_statuses) and all(
            info.status == ModuleExecStatus.SKIPPED.value
            for info in folder.module_statuses.values()))
        counts = (status == FolderOverallStatus.DONE,
                  status == FolderOverallStatus.ERROR, skipped)
        previous = self._folder_stats_by_index.get(folder.index)
        if previous == counts:
            return
        if previous is not None:
            self._done_count -= int(previous[0])
            self._failed_count -= int(previous[1])
            self._skipped_count -= int(previous[2])
        self._done_count += int(counts[0])
        self._failed_count += int(counts[1])
        self._skipped_count += int(counts[2])
        self._folder_stats_by_index[folder.index] = counts

    def _on_task_updates_ready(self, updates: dict):
        entry = updates.get(self.task_id)
        if not entry:
            return

        folders = entry.get("folders", ())
        if not folders:
            return

        for change, folder_info in folders:
            if change == "added":
                self._on_folder_added(self.task_id, folder_info, False)
            else:
                self._on_folder_updated(self.task_id, folder_info, False)
        self._update_stats()

    def _on_folder_added(self,
                         task_id: str,
                         folder_info: dict,
                         update_stats: bool = True):
        if task_id != self.task_id:
            return

        task = self.controller.get_task(self.task_id)
        index = folder_info.get("index")
        folder = self._folders_by_index.get(index)
        if folder is None and task:
            folder = next((item for item in task.folders
                           if item.index == index), None)
        if folder is None:
            from ...models.folder import FolderInfo
            folder = FolderInfo.from_dict(folder_info)
        self._folders_by_index[folder.index] = folder

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        if self._find_item_by_index(folder.index) is None:
            self._add_folder_item(folder, module_names)

        self._record_folder_stats(folder)
        if update_stats:
            self._update_stats()

    def _on_folder_updated(self,
                           task_id: str,
                           folder_info: dict,
                           update_stats: bool = True):
        if task_id != self.task_id:
            return

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        index = folder_info.get('index')
        folder = self._folders_by_index.get(index)
        if folder is None:
            folder = next((f for f in task.folders if f.index == index), None)
            if folder is not None:
                self._folders_by_index[index] = folder
        if folder is None:
            return

        module_names = self._collect_module_names()
        self._ensure_module_columns(module_names)

        item = self._find_item_by_index(index)
        if item is None:
            self._add_folder_item(folder, module_names)
            if update_stats:
                self._update_stats()
            return

        item.setText(0, str(folder.index))
        item.setText(1, self._folder_name_text(folder))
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
        self._set_module_tooltips(item, folder, module_names)
        self._record_folder_stats(folder)
        if update_stats:
            self._update_stats()

        if folder.overall_status == FolderOverallStatus.RUNNING:
            self.tree.scrollToItem(item, QAbstractItemView.PositionAtCenter)

    def _on_task_changed(self, task_id: str, status):
        if task_id != self.task_id:
            return
        if status == TaskStatus.PENDING:
            self._module_names_cache = None
            self.refresh()
        else:
            self._update_stats()

    def _on_settings_changed(self, task_id: str):
        """任务配置变更（模块启用/禁用等）时，重建表头和所有行"""
        if task_id == self.task_id:
            self._module_names_cache = None
            self.refresh()

    def _update_stats(self):
        task = self.controller.get_task(self.task_id)
        if not task:
            return

        total = len(task.folders)
        self.stats_label.setText(
            self.tr("总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4", total,
                    self._done_count, self._failed_count, self._skipped_count))

    def clear_file_list(self):
        """清空文件列表（运行时数据）。"""
        self.controller.clear_task_folders(self.task_id)
        self.refresh()

    # ==================================================================
    # 右键菜单 (打开所在目录 / 优先处理 / 处理前暂停 / 此次跳过 / 恢复处理)
    # ==================================================================

    def _item_to_folder(self, item: QTreeWidgetItem):
        """根据树节点定位对应的文件夹数据。"""
        if item is None:
            return None
        task = self.controller.get_task(self.task_id)
        if not task:
            return None
        try:
            index = int(item.text(0))
        except (TypeError, ValueError):
            return None
        folder = self._folders_by_index.get(index)
        if folder is None:
            folder = next((f for f in task.folders if f.index == index), None)
            if folder is not None:
                self._folders_by_index[index] = folder
        return folder

    def _folder_is_controllable(self, folder) -> bool:
        """文件夹控制项只对"未执行且任务仍在运行"的文件夹开放。"""
        if folder is None:
            return False
        has_runner = self.controller.runners.get(self.task_id) is not None
        return (folder.overall_status == FolderOverallStatus.PENDING
                and has_runner)

    def _show_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        folder = self._item_to_folder(item)
        if folder is None:
            return

        menu = QMenu(self)

        open_act = menu.addAction(self.tr("打开文件夹所在目录"))
        open_act.triggered.connect(lambda: self._open_folder_parent(folder))

        menu.addSeparator()

        controllable = self._folder_is_controllable(folder)

        priority_act = menu.addAction(self.tr("优先处理"))
        priority_act.setEnabled(controllable)
        priority_act.triggered.connect(lambda: self._on_priority(folder))

        pause_act = menu.addAction(self.tr("处理前暂停"))
        pause_act.setEnabled(controllable)
        pause_act.triggered.connect(lambda: self._on_pause_before(folder))

        menu.addSeparator()

        if getattr(folder, 'skip_this_time', False):
            resume_act = menu.addAction(self.tr("恢复处理"))
            resume_act.setEnabled(controllable)
            resume_act.triggered.connect(lambda: self._on_resume_skip(folder))
        else:
            skip_act = menu.addAction(self.tr("此次跳过"))
            skip_act.setEnabled(controllable)
            skip_act.triggered.connect(lambda: self._on_skip(folder))

        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _open_folder_parent(self, folder):
        """打开文件夹的上级目录。"""
        try:
            parent = Path(folder.path).parent
        except Exception:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(parent)))

    def _on_priority(self, folder):
        """优先处理：运行完当前文件夹后处理该文件夹。"""
        if not self.controller.mark_folder_priority(self.task_id,
                                                    folder.index):
            return
        # 优先处理会取消"此次跳过"状态
        if getattr(folder, 'skip_this_time', False):
            folder.skip_this_time = False
        self._refresh_folder_item(folder)

    def _on_pause_before(self, folder):
        """处理前暂停：顺序运行到该文件夹后程序暂停。"""
        self.controller.mark_folder_pause_before(self.task_id, folder.index)

    def _on_skip(self, folder):
        """此次跳过：该文件夹直接跳过，列表标记为此次不处理。"""
        if not self.controller.mark_folder_skip(self.task_id, folder.index):
            return
        folder.skip_this_time = True
        self._refresh_folder_item(folder)

    def _on_resume_skip(self, folder):
        """恢复处理：取消该文件夹的"此次跳过"。"""
        if not self.controller.cancel_folder_skip(self.task_id, folder.index):
            return
        folder.skip_this_time = False
        self._refresh_folder_item(folder)

    def _refresh_folder_item(self, folder):
        """跳过后仅刷新该行，避免整表重建。"""
        item = self._find_item_by_index(folder.index)
        if item is None:
            return
        item.setText(1, self._folder_name_text(folder))
        item.setToolTip(
            1,
            self.tr("此次跳过，本次运行不处理该文件夹")
            if getattr(folder, 'skip_this_time', False) else "")
        module_names = self._collect_module_names()
        # 模块单元格：未产生结果的列需同步"被跳过"标记
        for col_idx, (mod_name, _, state) in enumerate(module_names, start=3):
            mod_info = folder.module_statuses.get(mod_name)
            if mod_info is None:
                item.setText(
                    col_idx, self._default_module_text(folder, mod_name,
                                                       state))
        self._set_module_tooltips(item, folder, module_names)
        self._set_item_style(item, folder, module_names)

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
            folder = self._folders_by_index.get(folder_idx)
            if folder is None:
                item.setHidden(True)
                continue
            if filter_status is None:
                item.setHidden(False)
            else:
                item.setHidden(folder.overall_status != filter_status)

    def _retranslate(self):
        self.clear_btn.setText(self.tr("清空文件列表"))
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
