# src/gui/content/task_logs_tab.py
"""
任务日志Tab - 显示运行日志
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
                               QPushButton, QFileDialog, QMessageBox, QLabel)
from PySide6.QtCore import Qt, Signal, QEvent, QTimer

from ...controllers.task_controller import TaskController


class TaskLogsTab(QWidget):
    """任务日志Tab"""

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller

        self._setup_ui()
        self._connect_signals()
        from ..theme import get_theme_manager
        self.apply_theme(get_theme_manager().current_theme.is_dark)

    def apply_theme(self, is_dark: bool):
        """更新运行日志主题颜色"""
        background = "#1e1e1e" if is_dark else "#ffffff"
        text = "#d4d4d4" if is_dark else "#1e1e1e"
        border = "#3c3c3c" if is_dark else "#d0d0d0"
        self.log_text.setStyleSheet(f"""
            /* 右侧内边距必须为 0：全局 QLineEdit/QTextEdit 的 padding 是 4px 8px，
               QSS 的 padding 会算进 QAbstractScrollArea 的 frame 宽度，等于把
               滚动条整体往左挤 8px，还在它右边留一条同宽的空白通道——滑槽就
               没地方安放、滑条看着又窄又不贴边。
               上下留 2px：这 2px 会在滚动条外侧再垫一次，配合 handle 的 0 上下
               外边距，让把手到上、下边框的距离和到右边框的距离同为 3px
               （1px 边框 + 2px），同时把日志文字的顶部留白从 5px 拉回 7px。 */
            QTextEdit {{ background-color: {background}; border: 1px solid {border};
                border-radius: 4px; color: {text}; padding: 2px 0px 2px 8px;
                font-family: Consolas, "Courier New", monospace; font-size: 12px; }}
            /* 滑槽不刷底色，否则日志框右侧会多出一条矩形色块、压住右上圆角 */
            /* 尺寸照抄任务设置页（QScrollArea#settings_scroll）：滑槽 14px、把手
               净宽 10px（靠 2px 左右外边距内缩）、圆角 4px、最小长度 30px */
            QScrollBar:vertical {{
                background: transparent; width: 14px; margin: 0px; }}
            QScrollBar:horizontal {{
                background: transparent; height: 14px; margin: 0px; }}
            /* 去掉滚动条两端的箭头按钮，避免它挡住日志框的圆角 */
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {{
                width: 0px; height: 0px; background: none; border: none; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {{ background: transparent; }}
            QScrollBar::handle:vertical {{
                border-radius: 4px; min-height: 30px; margin: 0px 2px; }}
            QScrollBar::handle:horizontal {{
                border-radius: 4px; min-width: 30px; margin: 0px 2px; }}
        """)
        self.line_count_label.setStyleSheet(
            f"color: {'#888888' if is_dark else '#666666'}; font-size: 12px;")

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        # 工具栏
        toolbar = QHBoxLayout()

        clear_btn = QPushButton(self.tr("清空"))
        clear_btn.clicked.connect(self.clear_logs)
        toolbar.addWidget(clear_btn)

        save_btn = QPushButton(self.tr("保存日志"))
        save_btn.clicked.connect(self.save_logs)
        toolbar.addWidget(save_btn)

        toolbar.addStretch()

        self.line_count_label = QLabel(self.tr("行数: %1", 0))
        self.line_count_label.setStyleSheet("color: #888888; font-size: 12px;")
        toolbar.addWidget(self.line_count_label)

        layout.addLayout(toolbar)

        # 日志显示
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

        self._auto_scroll = True
        sb = self.log_text.verticalScrollBar()
        sb.valueChanged.connect(self._on_scroll_changed)

    def _connect_signals(self):
        """连接信号"""
        self.controller.task_log_received.connect(self._on_log_received)
        self.controller.task_status_changed.connect(
            self._on_task_status_changed)

    def _on_task_status_changed(self, task_id: str, status):
        """任务状态变化 —— 全新一轮运行时清空旧日志"""
        if task_id != self.task_id:
            return
        from ...models.enums import TaskStatus
        if status == TaskStatus.RUNNING:
            prev = getattr(self, '_prev_status', None)
            if prev is None or not prev.is_active():
                self.log_text.clear()
                self._update_line_count()
        self._prev_status = status

    def refresh(self):
        """刷新日志行数统计 (不清空)"""
        self._update_line_count()

    def _on_scroll_changed(self, value: int):
        """用户手动上滚时暂停自动滚动，滚回底部时恢复"""
        sb = self.log_text.verticalScrollBar()
        self._auto_scroll = (value >= sb.maximum() - 2)

    def _scroll_to_bottom(self):
        sb = self.log_text.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_log_received(self, task_id: str, message: str):
        """日志接收回调"""
        if task_id != self.task_id:
            return

        self.log_text.append(message)

        try:
            gs = self.controller.get_global_settings()
            max_lines = getattr(gs, 'max_log_lines', 200) or 200
        except Exception:
            max_lines = 200

        if max_lines > 0:
            doc = self.log_text.document()
            if doc.blockCount() > max_lines:
                text = self.log_text.toPlainText()
                lines = text.split('\n')
                self.log_text.setPlainText('\n'.join(lines[-max_lines:]))

        self._update_line_count()

        if self._auto_scroll:
            QTimer.singleShot(0, self._scroll_to_bottom)

    def _update_line_count(self):
        """更新行数"""
        count = self.log_text.document().blockCount()
        self.line_count_label.setText(self.tr("行数: %1", count))

    def clear_logs(self):
        """清空日志"""
        self.log_text.clear()
        self._update_line_count()

    def save_logs(self):
        """保存日志"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, self.tr("保存日志"), f"task_{self.task_id}_log.txt",
            self.tr("文本文件 (*.txt);;所有文件 (*.*)"))
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.log_text.toPlainText())
                QMessageBox.information(self, self.tr("成功"),
                                        self.tr("日志已保存到: %1", file_path))
            except Exception as e:
                QMessageBox.critical(self, self.tr("错误"),
                                     self.tr("保存失败: %1", e))

    def _retranslate(self):
        self.line_count_label.setText(
            self.tr("行数: %1",
                    self.log_text.document().blockCount()))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
