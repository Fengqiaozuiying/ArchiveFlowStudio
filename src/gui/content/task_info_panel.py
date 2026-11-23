# src/gui/content/task_info_panel.py
"""
任务信息面板 - 显示任务状态、进度和开始/停止按钮
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QProgressBar, QPushButton, QSizePolicy,
                               QGraphicsOpacityEffect)
from PySide6.QtCore import Qt, QTimer, Signal, QEvent, QSize
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QPalette

from ...controllers.task_controller import TaskController
from ...models.enums import TaskStatus
from ...utils.constants import STATUS_BLINK_DIM_OPACITY, STATUS_BLINK_INTERVAL_MS
from ...utils.icon_loader import get_icon_loader


class DualTextProgressBar(QProgressBar):
    """同时在左侧显示计数、右侧显示百分比的进度条"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._left_text = ""
        self._right_text = ""
        self._text_color = "#cccccc"

    def set_left_text(self, text: str):
        self._left_text = text
        self.update()

    def set_right_text(self, text: str):
        self._right_text = text
        self.update()

    def set_text_color(self, color: str):
        self._text_color = color
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        pen = QPen(QColor(self._text_color))
        painter.setPen(pen)

        rect = self.rect().adjusted(10, 0, -10, 0)
        if self._left_text:
            painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter,
                             self._left_text)
        if self._right_text:
            painter.drawText(rect, Qt.AlignRight | Qt.AlignVCenter,
                             self._right_text)
        painter.end()


class TaskInfoPanel(QWidget):
    """任务信息面板"""

    start_requested = Signal(str)  # task_id
    stop_requested = Signal(str)  # task_id
    pause_requested = Signal(str)  # task_id
    resume_requested = Signal(str)  # task_id
    cancel_pause_requested = Signal(str)  # task_id

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller
        self._settings_saved = False
        self._is_dark = True
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(STATUS_BLINK_INTERVAL_MS)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self._blink_button = None
        self._blink_effect = None
        task = controller.get_task(task_id)
        self._is_new_task = bool(task
                                 and task.config.task_name.startswith("新建任务"))

        self._setup_ui()
        self._setup_timer()
        self.refresh()

    def apply_theme(self, is_dark: bool):
        """更新任务信息面板主题颜色"""
        from ..theme import get_theme_manager
        from ...utils.theme_palette import palette_for
        theme_manager = get_theme_manager()
        colors = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors
        self._is_dark = is_dark
        background = "#2d2d2d" if is_dark else "#ffffff"
        text = "#cccccc" if is_dark else "#1e1e1e"
        secondary = "#888888" if is_dark else "#666666"
        disabled = "#555555" if is_dark else "#d0d0d0"
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {background};
            }}
            QLabel {{
                color: {text};
            }}
            QPushButton {{
                background-color: {colors["primary_button"]};
                border: none;
                border-radius: 4px;
                color: {colors["primary_button_text"]};
                font-weight: bold;
                padding: 8px 16px;
            }}
            QPushButton:hover {{
                background-color: {colors["primary_button_hover"]};
            }}
            QPushButton#stop_btn {{
                background-color: #e74c3c;
            }}
            QPushButton#stop_btn:hover {{
                background-color: #c0392b;
            }}
            QPushButton#stop_btn:disabled {{
                background-color: #4a4a4a;
                color: #777777;
            }}
            QPushButton:disabled {{
                background-color: {disabled};
                color: {secondary};
            }}
            QWidget#task_summary, QWidget#task_status,
            QLabel#task_name, QLabel#task_machine, QLabel#task_status_label,
            QLabel#task_duration_label {{
                background-color: transparent;
            }}
        """)
        self.task_name_label.setStyleSheet(
            f"font-size: 16px; font-weight: bold; color: {text};")
        self.machine_label.setStyleSheet(
            f"font-size: 11px; color: {secondary};")
        self.duration_label.setStyleSheet(
            f"color: {secondary}; font-size: 12px;")
        self.progress_bar.set_text_color(text)
        self.refresh()

    def _setup_ui(self):
        """设置UI"""
        self.setFixedHeight(90)
        self.setStyleSheet("""
            QWidget {
                background-color: #2d2d2d;
            }
            QLabel {
                color: #cccccc;
            }
            QPushButton {
                background-color: #27ae60;
                border: none;
                border-radius: 4px;
                color: white;
                font-weight: bold;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background-color: #1e8449;
            }
            QPushButton#stop_btn {
                background-color: #e74c3c;
            }
            QPushButton#stop_btn:hover {
                background-color: #c0392b;
            }
            QPushButton#stop_btn:disabled {
                background-color: #4a4a4a;
                color: #777777;
            }
            QPushButton:disabled {
                background-color: #555555;
                color: #888888;
            }
            QWidget#task_summary,
            QWidget#task_status,
            QLabel#task_name,
            QLabel#task_machine,
            QLabel#task_status_label,
            QLabel#task_duration_label {
                background-color: transparent;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        layout.setSpacing(20)

        # 右侧：任务名称和机器类型
        summary_widget = QWidget()
        summary_widget.setObjectName("task_summary")
        summary_widget.setFixedWidth(160)
        summary_layout = QVBoxLayout(summary_widget)
        summary_layout.setContentsMargins(0, 0, 0, 0)
        summary_layout.setSpacing(2)

        self.task_name_label = QLabel("")
        self.task_name_label.setObjectName("task_name")
        self.task_name_label.setStyleSheet(
            "font-size: 16px; font-weight: bold; color: #ffffff;")
        self.task_name_label.setWordWrap(False)
        self.task_name_label.setMinimumWidth(100)
        summary_layout.addWidget(self.task_name_label)

        self.machine_label = QLabel("")
        self.machine_label.setObjectName("task_machine")
        self.machine_label.setStyleSheet("font-size: 11px; color: #888888;")
        summary_layout.addWidget(self.machine_label)
        summary_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(summary_widget)

        # 中间：状态、进度条、耗时
        center_widget = QWidget()
        center_widget.setObjectName("task_status")
        center_layout = QVBoxLayout(center_widget)
        center_layout.setSpacing(4)

        # 状态行
        status_layout = QHBoxLayout()
        self.status_label = QLabel(self.tr("状态: 就绪"))
        self.status_label.setObjectName("task_status_label")
        self.status_label.setStyleSheet("font-size: 13px;")
        status_layout.addWidget(self.status_label)

        status_layout.addStretch()

        self.duration_label = QLabel(self.tr("耗时: 00:00:00"))
        self.duration_label.setObjectName("task_duration_label")
        self.duration_label.setStyleSheet("color: #888888; font-size: 12px;")
        status_layout.addWidget(self.duration_label)

        center_layout.addLayout(status_layout)

        self.progress_bar = DualTextProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("")
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                border-radius: 4px;
                background-color: #3c3c3c;
                height: 18px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #95a5a6;
                border-radius: 4px;
            }
        """)
        center_layout.addWidget(self.progress_bar)

        layout.addWidget(center_widget, stretch=1)

        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(12)
        self._icon_run_path = "content/tasks_run.svg"
        self._icon_pause_path = "content/tasks_pause.svg"
        self._icon_stop_path = "content/tasks_stop.svg"

        self.control_btn = QPushButton("  " + self.tr("开始"))
        self.control_btn.setIconSize(QSize(18, 18))
        self.control_btn.setMinimumWidth(110)
        self.control_btn.clicked.connect(self._on_control_clicked)
        controls_layout.addWidget(self.control_btn)

        self.stop_btn = QPushButton("  " + self.tr("停止"))
        self.stop_btn.setObjectName("stop_btn")
        self.stop_btn.setIconSize(QSize(18, 18))
        self.stop_btn.setMinimumWidth(110)
        self.stop_btn.clicked.connect(
            lambda: self.stop_requested.emit(self.task_id))
        controls_layout.addWidget(self.stop_btn)
        layout.addLayout(controls_layout)

    def _setup_timer(self):
        """设置定时器"""
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_duration)
        self.timer.start(1000)

    def refresh(self):
        """刷新信息"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return

        # 机器名称
        self.task_name_label.setText(task.config.task_name)
        show_machine = (self._settings_saved or bool(task.config.directory)
                        or not self._is_new_task)
        self.machine_label.setText(task.machine_name if show_machine else "")

        # 状态
        status_text = task.status.display_name()
        color = task.status.dot_color()
        self.status_label.setText(self.tr("状态: %1", status_text))
        self.status_label.setStyleSheet(f"font-size: 13px; color: {color};")

        # 进度
        progress = int(task.progress_percent)
        self.progress_bar.setValue(progress)
        self.progress_bar.set_left_text(
            f"{task.processed_folders} / {task.total_folders}")
        self.progress_bar.set_right_text(f"{progress}%")

        self._update_progress_style(task.status)

        # 更新控制按钮
        self._update_control_btn(task)

    def _update_progress_style(self, status: TaskStatus):
        """按主题和任务状态更新进度条"""
        track_color = "#3c3c3c" if self._is_dark else "#d9d9d9"
        chunk_color = status.progress_bar_color()
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                border: none;
                border-radius: 4px;
                background-color: {track_color};
                height: 18px;
                text-align: center;
            }}
            QProgressBar::chunk {{
                background-color: {chunk_color};
                border-radius: 4px;
            }}
        """)

    def mark_settings_saved(self):
        """标记任务设置已保存"""
        self._settings_saved = True
        self.refresh()

    def _set_btn_icon(self, btn: QPushButton, svg_path: str, color=None):
        btn.style().unpolish(btn)
        btn.style().polish(btn)
        if color is None:
            color = btn.palette().color(QPalette.ButtonText).name()
        btn.setIcon(get_icon_loader().get_colored_icon(svg_path, color, 18))

    def _update_control_btn(self, task):
        """更新控制按钮 (根据当前状态显示 开始/暂停/继续)"""
        from ..theme import get_theme_manager
        from ...utils.theme_palette import palette_for
        theme_manager = get_theme_manager()
        colors = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors
        s = task.status
        self._stop_blink()
        loader = get_icon_loader()

        if s == TaskStatus.IDLE:
            self.control_btn.setText("  " + self.tr("开始"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(
                f"background-color: {colors['status_success']};")
            self.stop_btn.setEnabled(False)

        elif s == TaskStatus.COUNTDOWN:
            self.control_btn.setText("  " + self.tr("立即执行"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(
                f"background-color: {colors['status_countdown']};")
            self.stop_btn.setEnabled(True)

        elif s == TaskStatus.QUEUED:
            self.control_btn.setText("  " + self.tr("队列中等待..."))
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #555555;")
            self.stop_btn.setEnabled(True)

        elif s == TaskStatus.PENDING:
            self.control_btn.setText("  " + self.tr("启动中..."))
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #555555;")
            self.stop_btn.setEnabled(True)

        elif s == TaskStatus.RUNNING:
            self.control_btn.setText("  " + self.tr("暂停"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet("""
                QPushButton {
                    background-color: #f39c12;
                    border: none;
                    border-radius: 4px;
                    color: white;
                    font-weight: bold;
                    padding: 8px 16px;
                }
                QPushButton:hover { background-color: #d68910; }
            """)
            self.stop_btn.setEnabled(True)

        elif s == TaskStatus.PAUSING:
            self.control_btn.setText("  " + self.tr("取消暂停"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {colors['status_pausing']};
                    border: none;
                    border-radius: 4px;
                    color: white;
                    font-weight: bold;
                    padding: 8px 16px;
                }}
                QPushButton:hover {{ background-color: #d35400; }}
            """)
            self._start_blink(self.control_btn)
            self.stop_btn.setEnabled(True)

        elif s == TaskStatus.WAITING_RESUME:
            self.control_btn.setText("  " + self.tr("继续"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(
                f"background-color: {colors['status_success']};")
            self.stop_btn.setEnabled(True)

        elif s == TaskStatus.STOPPING:
            self.control_btn.setText("  " + self.tr("停止中..."))
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("")
            self.stop_btn.setEnabled(False)
            self._start_blink(self.stop_btn)

        elif s == TaskStatus.COMPLETED:
            self.control_btn.setText("  " + self.tr("再次运行"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(
                f"background-color: {colors['status_success']};")
            self.stop_btn.setEnabled(False)

        elif s == TaskStatus.FAILED:
            self.control_btn.setText("  " + self.tr("重试"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(
                f"background-color: {colors['status_success']};")
            self.stop_btn.setEnabled(False)

        elif s == TaskStatus.INTERRUPTED:
            self.control_btn.setText("  " + self.tr("开始"))
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet(
                f"background-color: {colors['status_success']};")
            self.stop_btn.setEnabled(False)

        else:
            self.control_btn.setText("  " + self.tr("开始"))
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #555555;")
            self.stop_btn.setEnabled(False)

        icon_path = self._icon_stop_path if s == TaskStatus.STOPPING else (
            self._icon_pause_path if s in (
                TaskStatus.RUNNING,
                TaskStatus.PAUSING) else self._icon_run_path)
        self._set_btn_icon(self.control_btn, icon_path,
                           colors["primary_button_text"])
        self._set_btn_icon(self.stop_btn, self._icon_stop_path)

        self.stop_btn.style().unpolish(self.stop_btn)
        self.stop_btn.style().polish(self.stop_btn)

    def _on_control_clicked(self):
        """控制按钮点击 - 按当前状态派发正确信号"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return
        s = task.status

        if s in (TaskStatus.IDLE, TaskStatus.INTERRUPTED, TaskStatus.COMPLETED,
                 TaskStatus.FAILED):
            self.start_requested.emit(self.task_id)
        elif s == TaskStatus.COUNTDOWN:
            self.start_requested.emit(self.task_id)
        elif s == TaskStatus.RUNNING:
            self.pause_requested.emit(self.task_id)
        elif s == TaskStatus.PAUSING:
            self.cancel_pause_requested.emit(self.task_id)
        elif s == TaskStatus.WAITING_RESUME:
            self.resume_requested.emit(self.task_id)

    def _update_duration(self):
        """更新耗时"""
        task = self.controller.get_task(self.task_id)
        if task:
            if task.status == TaskStatus.IDLE:
                self.duration_label.setText(self.tr("耗时: --:--:--"))
            elif task.status == TaskStatus.COUNTDOWN:
                remaining = max(0, int(task.countdown_remaining))
                hours = remaining // 3600
                minutes = (remaining % 3600) // 60
                seconds = remaining % 60
                time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                self.duration_label.setText(self.tr("倒计时: %1", time_str))
            else:
                self.duration_label.setText(
                    self.tr("耗时: %1", task.duration_str))

    def _retranslate(self):
        self.stop_btn.setText("  " + self.tr("停止"))
        self.refresh()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()

    def _start_blink(self, button: QPushButton):
        self._stop_blink()
        self._blink_button = button
        effect = QGraphicsOpacityEffect(button)
        effect.setOpacity(1.0)
        button.setGraphicsEffect(effect)
        self._blink_effect = effect
        self._blink_timer.start()

    def _stop_blink(self):
        if self._blink_timer.isActive():
            self._blink_timer.stop()
        if self._blink_button and self._blink_effect:
            self._blink_effect.setOpacity(1.0)
            self._blink_button.setGraphicsEffect(None)
        self._blink_button = None
        self._blink_effect = None

    def _toggle_blink(self):
        if self._blink_button is None or self._blink_effect is None:
            return
        current = self._blink_effect.opacity()
        self._blink_effect.setOpacity(STATUS_BLINK_DIM_OPACITY if current >
                                      0.5 else 1.0)
