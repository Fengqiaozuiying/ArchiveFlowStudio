# src/gui/status_bar.py
"""
状态栏 - 背景色由主题控制
底部最新日志 tick 动画区域
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QEvent, QTimer
from PySide6.QtGui import QFont


class StatusBar(QWidget):
    """状态栏 - 背景色由主题控制"""

    TICK_MAX_LENGTH = 60

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("status_bar")
        self.setFixedHeight(28)

        self._tick_buffer = ""
        self._tick_flash_count = 0
        self._has_tick = False

        self._setup_ui()

        from .theme import get_theme_manager
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(100)
        self._tick_timer.timeout.connect(self._tick_flash)

    def _setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 10, 2)
        layout.setSpacing(15)

        self.status_label = QLabel(self.tr("就绪"))
        self.status_label.setStyleSheet("color: #27ae60;")
        layout.addWidget(self.status_label)

        layout.addStretch()

        self.tick_label = QLabel("")
        self.tick_label.setStyleSheet("color: #888888; font-style: italic;")
        self.tick_label.setMaximumWidth(380)
        self.tick_label.setTextInteractionFlags(Qt.NoTextInteraction)
        layout.addWidget(self.tick_label)

        layout.addStretch()

        self.task_count_label = QLabel(
            self.tr("任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4", 0, 0, 0, 0))
        layout.addWidget(self.task_count_label)

        self._web_status_label = QLabel(self.tr("🌐 Web 监控: 已停止"))
        self._web_status_label.setStyleSheet("color: #e74c3c;")
        layout.addWidget(self._web_status_label)

    # ------------------------------------------------------------------
    # Tick (动画过程) — 不进日志 Tab, 只显示在底部
    # ------------------------------------------------------------------

    def on_tick_message(self, task_id: str, text: str):
        """接收来自 TaskController 的 tick 消息"""
        if not text:
            return
        self._tick_buffer = text
        self._has_tick = True
        self._tick_flash_count = 0

        if not self._tick_timer.isActive():
            self._tick_timer.start()

        self.tick_label.setText(text[:self.TICK_MAX_LENGTH])

    def _tick_flash(self):
        """闪烁 tick 标签模拟动画感"""
        self._tick_flash_count += 1
        if self._tick_flash_count % 8 < 4:
            self.tick_label.setStyleSheet(
                "color: #27ae60; font-style: italic;")
        else:
            self.tick_label.setStyleSheet(
                "color: #888888; font-style: italic;")

        if self._tick_flash_count > 60:
            self._tick_timer.stop()
            self.tick_label.setStyleSheet(
                "color: #888888; font-style: italic;")
            self._has_tick = False

    # ------------------------------------------------------------------
    # 主题 & 状态
    # ------------------------------------------------------------------

    def _on_theme_changed(self, theme):
        """主题变更回调"""
        is_dark = (theme.value == "dark")

        if is_dark:
            self.setStyleSheet("""
                QWidget#status_bar {
                    background-color: #2c2c2c;
                    border-bottom-left-radius: 7px;
                    border-bottom-right-radius: 7px;
                    border-top: 1px solid #3c3c3c;
                }
                QWidget#status_bar QLabel {
                    color: #cccccc;
                    font-size: 12px;
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget#status_bar {
                    background-color: #e8e8e8;
                    border-bottom-left-radius: 7px;
                    border-bottom-right-radius: 7px;
                    border-top: 1px solid #d0d0d0;
                }
                QWidget#status_bar QLabel {
                    color: #3b3b3b;
                    font-size: 12px;
                }
            """)

    def set_status(self, text: str, color: str = "#27ae60"):
        """设置状态文本"""
        if text == self.tr("就绪") or "IDLE" in text or text == "就绪":
            color = "#95a5a6"
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};")

    def set_task_count(self, total: int, active: int, countdown: int,
                       running: int):
        """设置任务统计"""
        self.task_count_label.setText(
            self.tr("任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4", total, active,
                    countdown, running))

    def set_web_server_status(self, running: bool, connections: int = 0):
        """设置 Web 监控服务状态"""
        if running:
            if connections > 0:
                self._web_status_label.setText(
                    self.tr("🌐 Web 监控: 运行中 · %1 连接", connections))
            else:
                self._web_status_label.setText(self.tr("🌐 Web 监控: 运行中"))
            self._web_status_label.setStyleSheet("color: #27ae60;")
        else:
            self._web_status_label.setText(self.tr("🌐 Web 监控: 已停止"))
            self._web_status_label.setStyleSheet("color: #e74c3c;")

    def _retranslate(self):
        self.status_label.setText(self.tr("就绪"))
        self.task_count_label.setText(
            self.tr("任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4", 0, 0, 0, 0))
        self._web_status_label.setText(self.tr("🌐 Web 监控: 已停止"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
