# src/gui/content/statistics_tab.py
"""
统计页面 - 按模块展示成功/失败/跳过/运行次数等累计统计数据

特性:
- 模块卸载后统计不消失
- 列表选中行可重置或删除
- 重置: 已安装模块可清零统计
- 删除: 未安装模块可移除记录
"""

from typing import List

from PySide6.QtCore import Qt, QEvent, QSize, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...controllers.task_controller import TaskController
from ...core.core_Modules import ModuleRegistry
from ...models.module_statistics import ModuleStatistics
from ...models.statistics import StatisticsManager
from ..styles import apply_style
from ..theme import get_theme_manager
from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_colors


def _is_dark() -> bool:
    return get_theme_manager().current_theme.is_dark


_TABLE_STYLE = """
    QTableWidget {
        background-color: @surface@;
        alternate-background-color: @alternate@;
        border: 1px solid @border@;
        border-radius: 6px;
        gridline-color: @border@;
        color: @text@;
        selection-background-color: @selection@;
        selection-color: @selection_text@;
    }
    QHeaderView::section {
        background-color: @inset_surface@;
        color: @muted@;
        font-weight: bold;
        border: none;
        border-bottom: 2px solid @border@;
        padding: 8px 12px;
    }
    QTableWidget::item {
        padding: 6px 12px;
    }
"""

_EMPTY_STYLE = """
    color: @muted@;
    font-size: 18px;
"""

_ACTION_BTN_STYLE = """
    QPushButton {
        background-color: @primary_button@;
        color: @primary_button_text@;
        border: none;
        border-radius: 4px;
        padding: 6px 18px;
        font-size: 13px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: @primary_button_hover@; }
    QPushButton:pressed { background-color: @primary_button_pressed@; }
    QPushButton:disabled {
        background-color: @disabled_accent@;
        color: @disabled_text@;
    }
"""

_COLUMNS = [
    "module_name",
    "display_name",
    "run_count",
    "success_count",
    "failed_count",
    "skipped_count",
    "aborted_count",
    "total_processed",
    "last_run_time",
]

_COL_HEADERS = {
    "module_name": "模块名",
    "display_name": "显示名",
    "run_count": "运行次数",
    "success_count": "成功",
    "failed_count": "失败",
    "skipped_count": "跳过",
    "aborted_count": "中止",
    "total_processed": "总计处理",
    "last_run_time": "最后运行",
}


class StatisticsTab(QWidget):
    """统计页面主组件"""

    stats_updated = Signal()

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)
        self._task_controller = task_controller
        self._stats_mgr = StatisticsManager()
        self._registry = ModuleRegistry()
        self._registry.discover()

        self._all_stats: List[ModuleStatistics] = []
        self._installed_names: set = self._get_installed_module_names()

        self._setup_ui()
        self._load_data()
        self._update_buttons()
        self._equalize_action_buttons()

        get_theme_manager().theme_changed.connect(self._on_theme_changed)
        self._task_controller.statistics_updated.connect(self.refresh)

    def _get_installed_module_names(self) -> set:
        self._registry.discover()
        return {m.name for m in self._registry.modules()}

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        self._title = QLabel(self.tr("模块统计"))
        self._title.setStyleSheet("font-size: 22px; font-weight: bold;")
        header.addWidget(self._title)
        header.addStretch()

        self._reset_btn = QPushButton("  " + self.tr("重置"))
        self._reset_btn.setMinimumHeight(34)
        self._reset_btn.setIconSize(QSize(18, 18))
        self._reset_btn.clicked.connect(self._on_reset)
        header.addWidget(self._reset_btn)

        self._delete_btn = QPushButton("  " + self.tr("删除记录"))
        self._delete_btn.setMinimumHeight(34)
        self._delete_btn.setIconSize(QSize(18, 18))
        self._delete_btn.clicked.connect(self._on_delete)
        header.addWidget(self._delete_btn)
        layout.addLayout(header)

        self._hint = QLabel(
            self.tr("统计模块每次运行的成功/失败/跳过等数量。"
                    "卸载模块后记录不会消失，可删除历史记录。"
                    "已安装模块仅允许重置，未安装模块可删除记录。"))
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(_HINT_QSS)
        layout.addWidget(self._hint)

        self._table = QTableWidget()
        self._table.setColumnCount(len(_COLUMNS))
        self._table.setHorizontalHeaderLabels(
            [self.tr(_COL_HEADERS[c]) for c in _COLUMNS])
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setSelectionMode(QTableWidget.SingleSelection)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(True)
        self._table.setSortingEnabled(False)

        header_view = self._table.horizontalHeader()
        header_view.setStretchLastSection(True)
        header_view.setSectionResizeMode(QHeaderView.Interactive)
        self._table.setColumnWidth(0, 140)
        self._table.setColumnWidth(1, 140)
        self._table.setColumnWidth(2, 90)
        self._table.setColumnWidth(3, 80)
        self._table.setColumnWidth(4, 80)
        self._table.setColumnWidth(5, 80)
        self._table.setColumnWidth(6, 80)
        self._table.setColumnWidth(7, 90)
        self._table.horizontalHeader().setStretchLastSection(True)

        self._table.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self._table, 1)

        self._empty_label = QLabel(self.tr("暂无统计数据"))
        self._empty_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._empty_label)
        self._empty_label.hide()

        self._apply_theme()

    def _apply_theme(self):
        colors = current_colors()
        apply_style(self._table, _TABLE_STYLE)
        apply_style(self._empty_label, _EMPTY_STYLE)
        apply_style(self._reset_btn, _ACTION_BTN_STYLE)
        apply_style(self._delete_btn, _ACTION_BTN_STYLE)

        loader = get_icon_loader()
        self._reset_btn.setIcon(
            loader.get_colored_icon("content/home_empdata.svg",
                                    colors["primary_button_text"], 18))
        self._delete_btn.setIcon(
            loader.get_colored_icon("content/home_deldata.svg",
                                    colors["primary_button_text"], 18))

    def _on_theme_changed(self, _theme):
        self._apply_theme()
        self._equalize_action_buttons()

    def _equalize_action_buttons(self):
        width = max(self._reset_btn.sizeHint().width(),
                    self._delete_btn.sizeHint().width()) + 16
        self._reset_btn.setFixedWidth(width)
        self._delete_btn.setFixedWidth(width)

    # ------------------------------------------------------------------
    # 数据加载
    # ------------------------------------------------------------------

    def _load_data(self):
        self._registry.discover()
        self._installed_names = self._get_installed_module_names()

        for mod in self._registry.modules():
            self._stats_mgr.update_display_name(mod.name, mod.display_name)

        self._all_stats = self._stats_mgr.get_all()
        self._all_stats.sort(key=lambda s: s.module_name)
        self._populate_table()

    def _populate_table(self):
        self._table.setRowCount(0)

        if not self._all_stats:
            self._table.hide()
            self._empty_label.show()
            return

        self._table.show()
        self._empty_label.hide()

        for row_idx, stat in enumerate(self._all_stats):
            self._table.insertRow(row_idx)

            items = [
                stat.module_name,
                stat.display_name,
                str(stat.run_count),
                str(stat.success_count),
                str(stat.failed_count),
                str(stat.skipped_count),
                str(stat.aborted_count),
                str(stat.total_processed),
                stat.last_run_time or "-",
            ]

            for col_idx, text in enumerate(items):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignCenter if col_idx >=
                                      2 else Qt.AlignLeft | Qt.AlignVCenter)
                self._table.setItem(row_idx, col_idx, item)

            is_installed = stat.module_name in self._installed_names
            if not is_installed:
                for col_idx in range(len(_COLUMNS)):
                    w = self._table.item(row_idx, col_idx)
                    if w:
                        w.setForeground(Qt.gray if _is_dark() else Qt.darkGray)

    # ------------------------------------------------------------------
    # 按钮更新
    # ------------------------------------------------------------------

    def _update_buttons(self):
        selected_rows = self._table.selectionModel().selectedRows()
        if not selected_rows:
            self._reset_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            return

        row = selected_rows[0].row()
        if row < 0 or row >= len(self._all_stats):
            self._reset_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            return

        stat = self._all_stats[row]
        is_installed = stat.module_name in self._installed_names

        self._reset_btn.setEnabled(is_installed)
        self._reset_btn.setToolTip(
            self.tr("将 %1 的统计数据清零", stat.display_name
                    ) if is_installed else self.tr("模块未安装，无法重置。请使用「删除记录」移除。"))

        self._delete_btn.setEnabled(not is_installed)
        self._delete_btn.setToolTip(
            self.tr("删除 %1 的统计记录", stat.display_name)
            if not is_installed else self.tr("模块正在使用中，无法删除记录。请先卸载模块。"))

    # ------------------------------------------------------------------
    # 操作
    # ------------------------------------------------------------------

    def _on_reset(self):
        selected_rows = self._table.selectionModel().selectedRows()
        if not selected_rows:
            return
        row = selected_rows[0].row()
        if row < 0 or row >= len(self._all_stats):
            return

        stat = self._all_stats[row]
        if stat.module_name not in self._installed_names:
            return

        self._stats_mgr.reset(stat.module_name)
        self._load_data()
        self._update_buttons()
        self.stats_updated.emit()

    def _on_delete(self):
        selected_rows = self._table.selectionModel().selectedRows()
        if not selected_rows:
            return
        row = selected_rows[0].row()
        if row < 0 or row >= len(self._all_stats):
            return

        stat = self._all_stats[row]
        if stat.module_name in self._installed_names:
            return

        self._stats_mgr.delete(stat.module_name)
        self._load_data()
        self._update_buttons()
        self.stats_updated.emit()

    # ------------------------------------------------------------------
    # 外部接口
    # ------------------------------------------------------------------

    def refresh(self):
        self._load_data()
        self._update_buttons()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._title.setText(self.tr("模块统计"))
            self._hint.setText(
                self.tr("统计模块每次运行的成功/失败/跳过等数量。"
                        "卸载模块后记录不会消失，可删除历史记录。"
                        "已安装模块仅允许重置，未安装模块可删除记录。"))
            self._reset_btn.setText("  " + self.tr("重置"))
            self._delete_btn.setText("  " + self.tr("删除记录"))
            self._empty_label.setText(self.tr("暂无统计数据"))
            self._table.setHorizontalHeaderLabels(
                [self.tr(_COL_HEADERS[c]) for c in _COLUMNS])
            self._equalize_action_buttons()


_HINT_QSS = """
    color: #888888;
    font-size: 13px;
"""
