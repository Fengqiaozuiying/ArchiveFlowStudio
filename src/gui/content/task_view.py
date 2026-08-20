# src/gui/content/task_view.py
"""
任务详情视图 - 显示单个任务的完整信息
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTabWidget, QTextEdit,
                               QSplitter, QSizePolicy)
from PySide6.QtCore import Qt, Signal

from ...controllers.task_controller import TaskController
from ...models.task import TaskStatus
from .task_info_panel import TaskInfoPanel
from .task_files_tab import TaskFilesTab
from .task_logs_tab import TaskLogsTab
from .task_settings_tab import TaskSettingsTab


class TaskView(QWidget):
    """任务详情视图"""

    settings_saved = Signal(str)

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self.task_info = controller.get_task(task_id)

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 任务信息面板 (顶部)
        self.info_panel = TaskInfoPanel(self.task_id, self.controller)
        layout.addWidget(self.info_panel)

        # 分割线
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: #3c3c3c;")
        layout.addWidget(line)

        # 中间区域 - Tab切换
        self.tab_widget = QTabWidget()
        self.tab_widget.setObjectName("task_tabs")
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background-color: #252526;
            }
            QTabBar::tab {
                padding: 8px 16px;
                background-color: transparent;
                color: #888888;
                border: none;
            }
            QTabBar::tab:selected {
                background-color: #2d2d2d;
                border-bottom: 2px solid #007acc;
                color: #ffffff;
            }
            QTabBar::tab:hover:!selected {
                background-color: #2d2d2d;
                color: #cccccc;
            }
        """)

        # 文件列表Tab
        self.files_tab = TaskFilesTab(self.task_id, self.controller)
        self.tab_widget.addTab(self.files_tab, "📁 文件列表")

        # 日志Tab
        self.logs_tab = TaskLogsTab(self.task_id, self.controller)
        self.tab_widget.addTab(self.logs_tab, "📋 运行日志")

        # 设置Tab
        self.settings_tab = TaskSettingsTab(self.task_id, self.controller)
        self.tab_widget.addTab(self.settings_tab, "⚙️ 任务设置")

        layout.addWidget(self.tab_widget)

        # 底部 - 最新日志
        bottom_line = QWidget()
        bottom_line.setFixedHeight(1)
        bottom_line.setStyleSheet("background-color: #3c3c3c;")
        layout.addWidget(bottom_line)

        self.log_preview = QTextEdit()
        self.log_preview.setReadOnly(True)
        self.log_preview.setMaximumHeight(60)
        self.log_preview.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                border: none;
                color: #cccccc;
                font-family: Consolas;
                font-size: 11px;
                padding: 4px 8px;
            }
        """)
        layout.addWidget(self.log_preview)

        # 如果任务是 IDLE 状态，切换到设置Tab
        if self.task_info and self.task_info.status == TaskStatus.IDLE:
            self.tab_widget.setCurrentIndex(2)  # 设置Tab

    def set_settings_lock_border(self, color: str):
        """设置任务 Tab 主体区域的锁定边框"""
        border = ("none" if not color or color == "transparent" else
                  f"2px solid {color}")
        self.tab_widget.setStyleSheet(f"""
            QTabWidget#task_tabs::pane {{
                border: {border};
                border-radius: 4px;
                background-color: #252526;
            }}
            QTabBar::tab {{
                padding: 8px 16px;
                background-color: transparent;
                color: #888888;
                border: none;
            }}
            QTabBar::tab:selected {{
                background-color: #2d2d2d;
                border-bottom: 2px solid #007acc;
                color: #ffffff;
            }}
            QTabBar::tab:hover:!selected {{
                background-color: #2d2d2d;
                color: #cccccc;
            }}
        """)

    def _connect_signals(self):
        """连接信号"""
        self.controller.task_log_received.connect(self._on_log_received)
        self.controller.task_status_changed.connect(self._on_status_changed)
        self.settings_tab.settings_saved.connect(self.settings_saved.emit)
        self.settings_tab.settings_saved.connect(self._on_settings_saved)

        # 连接开始/停止信号
        if hasattr(self.info_panel, 'start_requested'):
            self.info_panel.start_requested.connect(self._on_start_requested)
        if hasattr(self.info_panel, 'stop_requested'):
            self.info_panel.stop_requested.connect(self._on_stop_requested)

    def _on_log_received(self, task_id: str, message: str):
        """日志接收回调"""
        if task_id == self.task_id:
            # 显示在底部预览
            self.log_preview.append(message)
            # 滚动到底部
            scrollbar = self.log_preview.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def _on_status_changed(self, task_id: str, status: TaskStatus):
        """状态变化回调"""
        if task_id == self.task_id:
            self.info_panel.refresh()
            # IDLE 状态时切换到设置Tab
            if status == TaskStatus.IDLE:
                self.tab_widget.setCurrentIndex(2)  # 设置Tab

    def _on_settings_saved(self, task_id: str):
        """保存任务设置后刷新顶部任务摘要"""
        if task_id == self.task_id:
            self.task_info = self.controller.get_task(task_id)
            self.info_panel.mark_settings_saved()

    def _on_start_requested(self, task_id: str):
        """启动任务请求"""
        self.controller.start_task(task_id)

    def _on_stop_requested(self, task_id: str):
        """停止任务请求"""
        self.controller.stop_task(task_id)

    def refresh(self):
        """刷新视图"""
        self.info_panel.refresh()
        self.files_tab.refresh()
        self.logs_tab.refresh()
        self.settings_tab.refresh()
