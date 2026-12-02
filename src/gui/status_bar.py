# src/gui/status_bar.py
"""状态栏 —— 背景与文字颜色由全局 QSS 令牌控制，这里只管内容。"""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel
from PySide6.QtCore import Qt, QEvent, QTimer

from ..utils.theme_palette import current_colors


class StatusBar(QWidget):
    """底部状态栏：运行状态 + 最新 tick + 任务统计。"""

    TICK_MAX_LENGTH = 60

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("status_bar")
        self.setFixedHeight(28)

        self._tick_buffer = ""
        self._tick_flash_count = 0
        self._has_tick = False

        self._setup_ui()

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(100)
        self._tick_timer.timeout.connect(self._tick_flash)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 10, 2)
        layout.setSpacing(15)

        self.status_label = QLabel(self.tr("就绪"))
        layout.addWidget(self.status_label)

        layout.addStretch()

        self.tick_label = QLabel("")
        self.tick_label.setMaximumWidth(380)
        self.tick_label.setTextInteractionFlags(Qt.NoTextInteraction)
        layout.addWidget(self.tick_label)

        layout.addStretch()

        self.task_count_label = QLabel(
            self.tr("任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4", 0, 0, 0, 0))
        layout.addWidget(self.task_count_label)

        self._apply_colors(idle=True)

    def _apply_colors(self, idle: bool = False, status_color: str = ""):
        colors = current_colors()
        if status_color:
            self.status_label.setStyleSheet(f"color: {status_color};")
        else:
            token = "status_idle" if idle else "status_success"
            self.status_label.setStyleSheet(f"color: {colors[token]};")
        self.tick_label.setStyleSheet(f"color: {colors['muted']}; "
                                      "font-style: italic;")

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
        colors = current_colors()
        if self._tick_flash_count % 8 < 4:
            self.tick_label.setStyleSheet(
                f"color: {colors['status_success']}; font-style: italic;")
        else:
            self.tick_label.setStyleSheet(
                f"color: {colors['muted']}; font-style: italic;")

        if self._tick_flash_count > 60:
            self._tick_timer.stop()
            self.tick_label.setStyleSheet(
                f"color: {colors['muted']}; font-style: italic;")
            self._has_tick = False

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------

    def refresh_icon(self):
        """主题切换后刷新标签颜色（主题管理器递归调用）。"""
        self._apply_colors(idle=True)

    def set_status(self, text: str, color: str = ""):
        """设置状态文本；color 缺省时按"就绪/空闲"与"正常"自动取状态色。"""
        idle = text == self.tr("就绪") or "IDLE" in text or text == "就绪"
        self.status_label.setText(text)
        self.status_label.setToolTip(text)
        self._apply_colors(idle=idle, status_color=color)

    def set_task_count(self, total: int, active: int, countdown: int,
                       running: int):
        self.task_count_label.setText(
            self.tr("任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4", total, active,
                    countdown, running))

    def _retranslate(self):
        self.task_count_label.setText(
            self.tr("任务: %1 | 活动: %2 -- 待运行: %3 | 运行中: %4", 0, 0, 0, 0))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
