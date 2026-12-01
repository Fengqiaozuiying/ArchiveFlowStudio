"""Paginated completed-run history for one task."""

from datetime import datetime

from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem,
                               QHeaderView)

from ...controllers.task_controller import TaskController
from ...utils.theme_palette import current_colors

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
        padding: 8px;
    }
"""


class CompletedRecordsTab(QWidget):
    """Displays bounded history records for a single task."""

    def __init__(self,
                 task_id: str,
                 controller: TaskController,
                 parent=None):
        super().__init__(parent)
        self.task_id = task_id
        self.controller = controller
        self._records: list[dict] = []
        self._current_page = 0
        self._page_size = 1
        self._stale = True
        self._error_message = ""

        self._setup_ui()
        self.controller.completed_records_updated.connect(
            self._on_records_updated)
        self.controller.completed_records_error.connect(
            self._on_records_error)
        self.apply_theme()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        toolbar = QHBoxLayout()
        self.refresh_button = QPushButton(self.tr("刷新"))
        self.refresh_button.clicked.connect(self._refresh_latest)
        toolbar.addWidget(self.refresh_button)
        toolbar.addStretch()

        self.range_label = QLabel()
        self.range_label.setAlignment(Qt.AlignCenter)
        toolbar.addWidget(self.range_label)
        toolbar.addStretch()

        self.previous_button = QPushButton(self.tr("上一页"))
        self.previous_button.clicked.connect(self._show_previous_page)
        toolbar.addWidget(self.previous_button)
        self.page_label = QLabel()
        self.page_label.setAlignment(Qt.AlignCenter)
        toolbar.addWidget(self.page_label)
        self.next_button = QPushButton(self.tr("下一页"))
        self.next_button.clicked.connect(self._show_next_page)
        toolbar.addWidget(self.next_button)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(self._headers())
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setWordWrap(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 200)
        self.table.setColumnWidth(2, 155)
        self.table.setColumnWidth(3, 155)
        layout.addWidget(self.table, 1)

        self.empty_label = QLabel(self.tr("暂无完成记录"))
        self.empty_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty_label, 1)
        self.empty_label.hide()
        self._populate_table()

    def _headers(self) -> list[str]:
        return [
            self.tr("批次"),
            self.tr("文件夹名"),
            self.tr("开始时间"),
            self.tr("结束时间"),
            self.tr("模块执行总结"),
        ]

    def refresh(self, show_latest: bool = False):
        try:
            self._records = self.controller.get_completed_records(self.task_id)
        except (OSError, TypeError, ValueError) as exc:
            self._records = []
            self._current_page = 0
            self._error_message = self.tr("完成记录加载失败: %1", str(exc))
            self._stale = False
            self._populate_table()
            return

        self._error_message = ""
        self._stale = False
        if self._records:
            self.empty_label.hide()
            self.table.show()
            self.layout().activate()
        self._update_page_size(redraw=False)
        page_count = self._page_count()
        if show_latest:
            self._current_page = page_count - 1
        else:
            self._current_page = min(self._current_page, page_count - 1)
        self._populate_table()

    def _refresh_latest(self):
        self.refresh(show_latest=True)

    def _on_records_updated(self, task_id: str):
        if task_id != self.task_id:
            return
        self._stale = True

    def _on_records_error(self, task_id: str, message: str):
        if task_id != self.task_id:
            return
        self._error_message = self.tr("完成记录保存失败: %1", message)
        self._populate_table()

    def _show_previous_page(self):
        if self._current_page > 0:
            self._current_page -= 1
            self._populate_table()

    def _show_next_page(self):
        page_count = self._page_count()
        if self._current_page + 1 < page_count:
            self._current_page += 1
            self._populate_table()

    def _populate_table(self):
        if self._error_message:
            self.table.hide()
            self.empty_label.setText(self._error_message)
            self.empty_label.show()
            self._update_pagination_controls()
            return

        start = self._current_page * self._page_size
        page_records = self._records[start:start + self._page_size]
        self.table.setRowCount(len(page_records))
        if not page_records:
            self.table.hide()
            self.empty_label.setText(self.tr("暂无完成记录"))
            self.empty_label.show()
        else:
            self.table.show()
            self.empty_label.hide()

        dark = self._is_dark()
        summary_background = QColor("#294c39" if dark else "#dff2e4")
        summary_foreground = QColor("#eaffef" if dark else "#225b35")

        for row, record in enumerate(page_records):
            is_summary = record.get("kind") == "summary"
            batch_label = record.get("batch", "")
            sequence = record.get("sequence")
            if not is_summary and sequence is not None:
                batch_label = f"{batch_label}-{sequence}"
            values = (
                batch_label,
                self.tr("批次总结") if is_summary else record.get(
                    "folder_name", ""),
                self._format_time(record.get("start_time", "")),
                self._format_time(record.get("end_time", "")),
                record.get("summary", ""),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                item.setToolTip(str(value))
                if is_summary:
                    item.setBackground(summary_background)
                    item.setForeground(summary_foreground)
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(row, column, item)

        self._update_pagination_controls()

    def _update_pagination_controls(self):
        page_count = self._page_count()
        self._current_page = min(self._current_page, page_count - 1)
        self.page_label.setText(
            self.tr("%1 / %2 页", self._current_page + 1, page_count))
        total = len(self._records)
        if total:
            start = self._current_page * self._page_size + 1
            end = min(start + self._page_size - 1, total)
        else:
            start = end = 0
        self.range_label.setText(self.tr("%1-%2/%3", start, end, total))
        self.previous_button.setEnabled(self._current_page > 0)
        self.next_button.setEnabled(self._current_page + 1 < page_count)

    def _page_count(self) -> int:
        return max(1, (len(self._records) + self._page_size - 1) //
                   self._page_size)

    def _update_page_size(self, redraw: bool = True):
        if not hasattr(self, "table"):
            return
        row_height = max(1, self.table.verticalHeader().defaultSectionSize())
        new_page_size = max(1, self.table.viewport().height() // row_height)
        if new_page_size == self._page_size:
            return

        was_latest_page = self._current_page == self._page_count() - 1
        first_record = self._current_page * self._page_size
        self._page_size = new_page_size
        if was_latest_page:
            self._current_page = self._page_count() - 1
        else:
            self._current_page = first_record // self._page_size
            self._current_page = min(self._current_page,
                                     self._page_count() - 1)
        if redraw:
            self._populate_table()

    @staticmethod
    def _format_time(value: str) -> str:
        if not value:
            return ""
        try:
            return datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            return value

    @staticmethod
    def _is_dark() -> bool:
        from ..theme import get_theme_manager
        return get_theme_manager().current_theme.is_dark

    def apply_theme(self):
        from ..styles import apply_style
        apply_style(self.table, _TABLE_STYLE)
        colors = current_colors()
        self.refresh_button.setStyleSheet(
            f"color: {colors['text']};")
        self.range_label.setStyleSheet(f"color: {colors['text']};")
        self.page_label.setStyleSheet(f"color: {colors['text']};")
        self.previous_button.setStyleSheet(
            f"color: {colors['text']};")
        self.next_button.setStyleSheet(
            f"color: {colors['text']};")
        self.empty_label.setStyleSheet(
            f"color: {colors['muted']}; font-size: 15px;")
        if self.table.rowCount():
            self._populate_table()

    def showEvent(self, event):
        super().showEvent(event)
        self._update_page_size()
        if self._stale:
            self.refresh(show_latest=True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_page_size()

    def _retranslate(self):
        self.refresh_button.setText(self.tr("刷新"))
        self.previous_button.setText(self.tr("上一页"))
        self.next_button.setText(self.tr("下一页"))
        self.table.setHorizontalHeaderLabels(self._headers())
        self._populate_table()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
