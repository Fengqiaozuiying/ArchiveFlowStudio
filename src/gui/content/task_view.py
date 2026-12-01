# src/gui/content/task_view.py
"""
任务详情视图 - 显示单个任务的完整信息
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTabWidget, QTextEdit,
                               QSplitter, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QEvent, QSize, QTimer
from PySide6.QtGui import QFontMetrics, QIcon
from typing import Optional

from ...controllers.task_controller import TaskController
from ...models.task import TaskStatus
from ...utils.icon_loader import get_icon_loader
from ...utils.performance_profiler import profiler
from .task_info_panel import TaskInfoPanel
from .task_files_tab import TaskFilesTab
from .completed_records_tab import CompletedRecordsTab
from .task_logs_tab import TaskLogsTab
from .task_settings_tab import TaskSettingsTab
from ..theme import get_theme_manager
from ...utils.theme_palette import current_colors


class TaskView(QWidget):
    """任务详情视图"""

    settings_saved = Signal(str)
    task_stop_requested = Signal(str)

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self.task_info = controller.get_task(task_id)
        self._settings_border_color = "transparent"
        self._tick_active = False

        self._setup_ui()
        self._connect_signals()

        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)
        self._on_theme_changed(theme_manager.current_theme)

        self._prefetch_scheduled = False

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        with profiler.trace_block("TaskView → TaskInfoPanel"):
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

        with profiler.trace_block("TaskView → TaskFilesTab"):
            self.files_tab = TaskFilesTab(self.task_id, self.controller)
        self.tab_widget.addTab(self.files_tab, self.tr("文件列表"))

        self.completed_records_tab = CompletedRecordsTab(
            self.task_id, self.controller)
        self.tab_widget.addTab(self.completed_records_tab,
                               self.tr("完成记录"))

        with profiler.trace_block("TaskView → TaskLogsTab"):
            self.logs_tab = TaskLogsTab(self.task_id, self.controller)
        self.tab_widget.addTab(self.logs_tab, self.tr("运行日志"))

        with profiler.trace_block("TaskView → TaskSettingsTab (最重!)"):
            self.settings_tab = TaskSettingsTab(self.task_id, self.controller)
        self.tab_widget.addTab(self.settings_tab, self.tr("任务设置"))

        self.tab_widget.tabBar().setIconSize(QSize(16, 16))
        self._update_tab_icons(is_dark=True)

        layout.addWidget(self.tab_widget)

        # 底部 - 最新日志
        bottom_line = QWidget()
        bottom_line.setFixedHeight(1)
        layout.addWidget(bottom_line)

        self.log_preview = QTextEdit()
        self.log_preview.setReadOnly(True)
        self.log_preview.setFixedHeight(32)
        self.log_preview.setLineWrapMode(QTextEdit.NoWrap)
        self.log_preview.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.log_preview.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout.addWidget(self.log_preview)
        self._set_tab_style(True)

    def _set_tab_style(self, is_dark: bool):
        """按主题更新任务页签和日志预览样式"""
        theme_manager = get_theme_manager()
        accent = current_colors()["accent"]
        pane = "#252526" if is_dark else "#ffffff"
        selected = "#2d2d2d" if is_dark else "#ffffff"
        hover = "#3a3a3a" if is_dark else "#e8e8e8"
        text = "#cccccc" if is_dark else "#555555"
        selected_text = "#ffffff" if is_dark else "#1e1e1e"
        preview = "#1e1e1e" if is_dark else "#ffffff"
        preview_text = "#cccccc" if is_dark else "#3b3b3b"
        border = "#3c3c3c" if is_dark else "#d0d0d0"
        settings_border = ("none"
                           if self._settings_border_color == "transparent" else
                           f"2px solid {self._settings_border_color}")
        self.tab_widget.setStyleSheet(f"""
            QTabWidget::pane {{
                border: {settings_border};
                background-color: {pane};
            }}
            QTabBar::tab {{
                padding: 8px 16px;
                background-color: transparent;
                color: {text};
                border: none;
            }}
            QTabBar::tab:selected {{
                background-color: {selected};
                border-bottom: 2px solid {accent};
                color: {selected_text};
            }}
            QTabBar::tab:hover:!selected {{
                background-color: {hover};
                color: {selected_text};
            }}
        """)
        self.log_preview.setStyleSheet(f"""
            QTextEdit {{
                background-color: {preview};
                border: none;
                color: {preview_text};
                font-size: 11px;
                padding: 4px 8px;
            }}
        """)
        for child in self.findChildren(QWidget):
            if child.height() == 1:
                child.setStyleSheet(f"background-color: {border};")

    def _update_tab_icons(self, is_dark: bool):
        color = "#cccccc" if is_dark else "#555555"
        loader = get_icon_loader()
        self.tab_widget.setTabIcon(
            0, loader.get_colored_icon("content/tasks_filelists.svg", color,
                                       16))
        self.tab_widget.setTabIcon(
            1,
            loader.get_colored_icon("content/tasks_donelist.svg", color, 16))
        self.tab_widget.setTabIcon(
            2, loader.get_colored_icon("content/tasks_logs.svg", color, 16))
        self.tab_widget.setTabIcon(
            3, loader.get_colored_icon("content/tasks_settings.svg", color,
                                       16))

    def set_settings_lock_border(self, color: str):
        """设置任务设置页锁定边框"""
        self._settings_border_color = color or "transparent"
        self._set_tab_style(get_theme_manager().current_theme.is_dark)

    def _on_theme_changed(self, theme):
        is_dark = theme.is_dark
        self._set_tab_style(is_dark)
        self._update_tab_icons(is_dark)
        self.info_panel.apply_theme(is_dark)
        self.files_tab.apply_theme(is_dark)
        self.completed_records_tab.apply_theme()
        self.logs_tab.apply_theme(is_dark)
        self.settings_tab.apply_theme(is_dark)

    def _connect_signals(self):
        """连接信号"""
        self.controller.task_log_received.connect(self._on_log_received)
        self.controller.task_tick_message.connect(self._on_tick_message)
        self.controller.task_status_changed.connect(self._on_status_changed)
        self.settings_tab.settings_saved.connect(self.settings_saved.emit)
        self.settings_tab.settings_saved.connect(self._on_settings_saved)

        # 连接开始/停止信号
        if hasattr(self.info_panel, 'start_requested'):
            self.info_panel.start_requested.connect(self._on_start_requested)
        if hasattr(self.info_panel, 'stop_requested'):
            self.info_panel.stop_requested.connect(self._on_stop_requested)
        if hasattr(self.info_panel, 'pause_requested'):
            self.info_panel.pause_requested.connect(self._on_pause_requested)
        if hasattr(self.info_panel, 'resume_requested'):
            self.info_panel.resume_requested.connect(self._on_resume_requested)
        if hasattr(self.info_panel, 'cancel_pause_requested'):
            self.info_panel.cancel_pause_requested.connect(
                self._on_cancel_pause_requested)

    def _on_log_received(self, task_id: str, message: str):
        """日志接收回调 — 只写入 Run log Tab, 不刷新底部 tick 区域"""
        if task_id != self.task_id:
            return

        self._tick_active = False

    def _on_tick_message(self,
                         task_id: str,
                         msg_type: str,
                         text: str,
                         color: str = ""):
        """tick 消息 — 分 tick/static/stop 三类分别渲染"""
        if task_id != self.task_id:
            return

        if msg_type == 'stop':
            self._tick_active = False
            self.log_preview.setStyleSheet(self._tick_idle_style())
            return

        if msg_type == 'tick':
            self._tick_active = True
            # tick 帧在 GUI 模式下已是 HTML (色块进度条), 直接渲染
            self.log_preview.setHtml(text)
            self.log_preview.setStyleSheet(self._tick_active_style())
            return

        if msg_type == 'static':
            self._tick_active = False
            width = max(120, self.log_preview.viewport().width() - 16)
            display = QFontMetrics(self.log_preview.font()).elidedText(
                text, Qt.ElideRight, width)
            self.log_preview.setPlainText(display)
            self.log_preview.setStyleSheet(
                self._static_style(color or "#ffffff"))

    def _tick_active_style(self) -> str:
        is_dark = get_theme_manager().current_theme.is_dark
        bg = "#1e1e1e" if is_dark else "#f5f5f5"
        fg = "#ffffff" if is_dark else "#333333"
        return f"""
            QTextEdit {{
                background-color: {bg};
                border: none;
                color: {fg};
                font-size: 11px;
                padding: 4px 8px;
            }}
        """

    def _static_style(self, color: str = "#ffffff") -> str:
        is_dark = get_theme_manager().current_theme.is_dark
        bg = "#1e1e1e" if is_dark else "#f5f5f5"
        return f"""
            QTextEdit {{
                background-color: {bg};
                border: none;
                color: {color};
                font-size: 11px;
                padding: 4px 8px;
            }}
        """

    def _tick_idle_style(self) -> str:
        is_dark = get_theme_manager().current_theme.is_dark
        preview = "#1e1e1e" if is_dark else "#ffffff"
        preview_text = "#cccccc" if is_dark else "#3b3b3b"
        return f"""
            QTextEdit {{
                background-color: {preview};
                border: none;
                color: {preview_text};
                font-size: 11px;
                padding: 4px 8px;
            }}
        """

    def _on_status_changed(self, task_id: str, status: TaskStatus):
        """状态变化 — 终态时重置 tick 样式"""
        if task_id != self.task_id:
            return
        if status.is_finished():
            self._tick_active = False
        self.info_panel.refresh()

    def _on_settings_saved(self, task_id: str):
        """保存任务设置后刷新顶部任务摘要"""
        if task_id == self.task_id:
            self.task_info = self.controller.get_task(task_id)
            self.info_panel.mark_settings_saved()

    def _on_start_requested(self, task_id: str):
        """启动任务请求"""
        self.controller.start_task(task_id)

    def _on_stop_requested(self, task_id: str):
        """停止任务请求 —— 委托给 main_window 做统一决策（弹窗确认等）"""
        self.task_stop_requested.emit(task_id)

    def _on_pause_requested(self, task_id: str):
        self.controller.request_pause(task_id)

    def _on_resume_requested(self, task_id: str):
        self.controller.request_resume(task_id)

    def _on_cancel_pause_requested(self, task_id: str):
        self.controller.cancel_pause(task_id)

    def refresh(self):
        """刷新视图"""
        self.info_panel.refresh()
        self.files_tab.refresh()
        self.completed_records_tab.refresh(show_latest=True)
        self.logs_tab.refresh()
        self.settings_tab.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._prefetch_scheduled and not self.settings_tab._modules_built:
            self._prefetch_scheduled = True
            QTimer.singleShot(300, self.settings_tab._async_build_modules)

    def _retranslate(self):
        self.tab_widget.setTabText(0, self.tr("文件列表"))
        self.tab_widget.setTabText(1, self.tr("完成记录"))
        self.tab_widget.setTabText(2, self.tr("运行日志"))
        self.tab_widget.setTabText(3, self.tr("任务设置"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
