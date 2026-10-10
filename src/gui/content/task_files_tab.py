# src/gui/content/task_files_tab.py
"""
任务文件列表Tab - 显示文件夹列表和状态
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget,
                               QTreeWidgetItem, QLabel, QHeaderView,
                               QPushButton, QComboBox)
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QColor

from ...controllers.task_controller import TaskController


class TaskFilesTab(QWidget):
    """任务文件列表Tab"""

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller

        self._setup_ui()
        self._connect_signals()
        self.refresh()
        from ..theme import get_theme_manager
        self.apply_theme(get_theme_manager().current_theme.value == "dark")

    def apply_theme(self, is_dark: bool):
        """更新文件列表主题颜色"""
        background = "#1e1e1e" if is_dark else "#ffffff"
        text = "#cccccc" if is_dark else "#1e1e1e"
        header = "#2d2d2d" if is_dark else "#e8e8e8"
        border = "#3c3c3c" if is_dark else "#d0d0d0"
        selected = "#2d2d2d" if is_dark else "#dceeff"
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
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        toolbar = QHBoxLayout()

        self.filter_combo = QComboBox()
        self.filter_combo.addItems([
            self.tr("全部"),
            self.tr("等待中"),
            self.tr("处理中"),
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
            self.tr("CC状态"),
            self.tr("压缩状态")
        ])
        self.tree.setColumnWidth(0, 50)
        self.tree.setColumnWidth(1, 250)
        self.tree.setColumnWidth(2, 140)
        self.tree.setColumnWidth(3, 120)
        self.tree.setColumnWidth(4, 120)
        self.tree.setAlternatingRowColors(True)
        layout.addWidget(self.tree)

    def _connect_signals(self):
        """连接信号"""
        self.controller.folder_added.connect(self._on_folder_added)
        self.controller.folder_updated.connect(self._on_folder_updated)
        self.controller.task_status_changed.connect(self._on_task_changed)

    def refresh(self):
        """刷新列表"""
        self.tree.clear()

        task = self.controller.get_task(self.task_id)
        if not task:
            return

        for folder in task.folders:
            self._add_folder_item(folder)

        self._update_stats()

    def _add_folder_item(self, folder):
        """添加文件夹项"""
        item = QTreeWidgetItem([
            str(folder.index), folder.name, folder.modified_time,
            self._tr_status(folder.cc_status),
            self._tr_status(folder.archive_status)
        ])

        self._set_item_style(item, folder)

        self.tree.addTopLevelItem(item)

    def _tr_status(self, status: str) -> str:
        s = status.strip()
        mapping = {
            "等待中": self.tr("等待中"),
            "处理中": self.tr("处理中"),
            "压缩中": self.tr("压缩中"),
            "已完成": self.tr("已完成"),
            "已处理": self.tr("已处理"),
            "错误": self.tr("错误"),
            "跳过": self.tr("跳过"),
            "✓ 已完成": self.tr("✓ 已完成"),
            "✓ 完成": self.tr("✓ 完成"),
            "✗ 错误": self.tr("✗ 错误"),
        }
        if s in mapping:
            return mapping[s]
        return status

    def _set_item_style(self, item: QTreeWidgetItem, folder):
        """设置项目样式"""
        archive_status = folder.archive_status
        if archive_status == "✓ 已完成":
            item.setForeground(4, QColor("#27ae60"))
            item.setBackground(4, QColor("#1a3a1a"))
        elif archive_status == "压缩中":
            item.setForeground(4, QColor("#f39c12"))
            item.setBackground(4, QColor("#3a2a1a"))
        elif "✗" in archive_status or archive_status == "错误":
            item.setForeground(4, QColor("#e74c3c"))
            item.setBackground(4, QColor("#3a1a1a"))
        elif "跳过" in archive_status:
            item.setForeground(4, QColor("#7f8c8d"))

        cc_status = folder.cc_status
        if cc_status == "✓ 完成":
            item.setForeground(3, QColor("#27ae60"))
            item.setBackground(3, QColor("#1a3a1a"))
        elif "已处理" in cc_status:
            item.setForeground(3, QColor("#2980b9"))
            item.setBackground(3, QColor("#1a2a3a"))
        elif "✗" in cc_status:
            item.setForeground(3, QColor("#e74c3c"))
            item.setBackground(3, QColor("#3a1a1a"))

    def _on_folder_added(self, task_id: str, folder_info: dict):
        """文件夹添加回调"""
        if task_id != self.task_id:
            return

        from ...models.folder import FolderInfo
        folder = FolderInfo.from_dict(folder_info)
        self._add_folder_item(folder)
        self._update_stats()

    def _on_folder_updated(self, task_id: str, folder_info: dict):
        """文件夹更新回调"""
        if task_id != self.task_id:
            return

        index = folder_info.get('index')
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.text(0) == str(index):
                item.setText(
                    3, self._tr_status(folder_info.get('cc_status', '等待中')))
                item.setText(
                    4, self._tr_status(folder_info.get('archive_status',
                                                       '等待中')))

                from ...models.folder import FolderInfo
                folder = FolderInfo.from_dict(folder_info)
                self._set_item_style(item, folder)
                break

        self._update_stats()

    def _on_task_changed(self, task_id: str, status):
        """任务状态变化回调"""
        if task_id == self.task_id:
            self._update_stats()

    def _update_stats(self):
        """更新统计信息"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return

        completed = sum(1 for f in task.folders if f.is_completed)
        failed = sum(1 for f in task.folders
                     if f.archive_status == "✗ 错误" or f.archive_status == "错误")
        skipped = sum(1 for f in task.folders if "跳过" in f.archive_status)

        self.stats_label.setText(
            self.tr("总计: %1 | 已完成: %2 | 失败: %3 | 跳过: %4", len(task.folders),
                    completed, failed, skipped))

    def _apply_filter(self, filter_text: str):
        """应用过滤器"""
        if filter_text == self.tr("全部"):
            for i in range(self.tree.topLevelItemCount()):
                self.tree.topLevelItem(i).setHidden(False)
            return

        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            status = item.text(4)
            cc_status = item.text(3)

            if filter_text == self.tr("等待中"):
                hidden = not (status == self.tr("等待中")
                              and cc_status == self.tr("等待中"))
            elif filter_text == self.tr("处理中"):
                hidden = not (self.tr("处理中") in status or self.tr("压缩中")
                              in status or self.tr("已处理") in cc_status)
            elif filter_text == self.tr("已完成"):
                hidden = not (status == self.tr("✓ 已完成"))
            elif filter_text == self.tr("错误"):
                hidden = not (self.tr("✗") in status
                              or self.tr("错误") in status)
            else:
                hidden = False

            item.setHidden(hidden)

    def _retranslate(self):
        self.filter_combo.blockSignals(True)
        self.filter_combo.clear()
        self.filter_combo.addItems([
            self.tr("全部"),
            self.tr("等待中"),
            self.tr("处理中"),
            self.tr("已完成"),
            self.tr("错误")
        ])
        self.filter_combo.blockSignals(False)
        self.tree.setHeaderLabels([
            self.tr("序号"),
            self.tr("文件夹名"),
            self.tr("修改时间"),
            self.tr("CC状态"),
            self.tr("压缩状态")
        ])
        self.refresh()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
