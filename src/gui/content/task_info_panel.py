# src/gui/content/task_info_panel.py
"""
任务信息面板 - 显示任务状态、进度和开始/停止按钮
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QProgressBar, QPushButton, QSizePolicy)
from PySide6.QtCore import Qt, QTimer, Signal

from ...controllers.task_controller import TaskController
from ...models.task import TaskStatus


class TaskInfoPanel(QWidget):
    """任务信息面板"""

    start_requested = Signal(str)  # task_id
    stop_requested = Signal(str)  # task_id

    def __init__(self, task_id: str, controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.controller = controller

        self._setup_ui()
        self._setup_timer()
        self.refresh()

    def _setup_ui(self):
        """设置UI"""
        self.setFixedHeight(80)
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
                padding: 6px 16px;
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
            QPushButton:disabled {
                background-color: #555555;
                color: #888888;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        layout.setSpacing(20)

        # 左侧：机器名称
        self.machine_label = QLabel("机器: --")
        self.machine_label.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #ffffff;")
        layout.addWidget(self.machine_label)

        # 中间：状态和进度
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setSpacing(4)

        # 状态行
        status_layout = QHBoxLayout()
        self.status_label = QLabel("状态: 就绪")
        self.status_label.setStyleSheet("font-size: 13px;")
        status_layout.addWidget(self.status_label)

        status_layout.addStretch()

        self.progress_label = QLabel("0%")
        self.progress_label.setStyleSheet(
            "font-size: 13px; font-weight: bold; color: #95a5a6;")
        status_layout.addWidget(self.progress_label)

        center_layout.addLayout(status_layout)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                border-radius: 3px;
                background-color: #3c3c3c;
                height: 6px;
            }
            QProgressBar::chunk {
                background-color: #95a5a6;
                border-radius: 3px;
            }
        """)
        center_layout.addWidget(self.progress_bar)

        layout.addWidget(center_widget, stretch=1)

        # 右侧：耗时和统计 + 控制按钮
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setSpacing(2)
        right_layout.setAlignment(Qt.AlignRight)

        self.duration_label = QLabel("耗时: 00:00:00")
        self.duration_label.setStyleSheet("color: #888888; font-size: 12px;")
        right_layout.addWidget(self.duration_label)

        self.count_label = QLabel("0 / 0")
        self.count_label.setStyleSheet("color: #888888; font-size: 12px;")
        right_layout.addWidget(self.count_label)

        layout.addWidget(right_widget)

        # 控制按钮
        self.control_btn = QPushButton("▶ 开始")
        self.control_btn.clicked.connect(self._on_control_clicked)
        layout.addWidget(self.control_btn)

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
        self.machine_label.setText(f"机器: {task.machine_name}")

        # 状态
        status_map = {
            TaskStatus.IDLE: ("就绪", "#95a5a6"),
            TaskStatus.PENDING: ("等待中", "#95a5a6"),
            TaskStatus.RUNNING: ("运行中", "#f39c12"),
            TaskStatus.COMPLETED: ("已完成", "#27ae60"),
            TaskStatus.FAILED: ("失败", "#e74c3c"),
            TaskStatus.INTERRUPTED: ("已中断", "#e67e22"),
            TaskStatus.PAUSED: ("已暂停", "#3498db")
        }
        status_text, color = status_map.get(task.status, ("未知", "#7f8c8d"))
        self.status_label.setText(f"状态: {status_text}")
        self.status_label.setStyleSheet(f"font-size: 13px; color: {color};")

        # 进度
        progress = int(task.progress_percent)
        self.progress_bar.setValue(progress)
        self.progress_label.setText(f"{progress}%")

        # 计数
        self.count_label.setText(
            f"{task.processed_folders} / {task.total_folders}")

        # 进度条颜色
        if task.status == TaskStatus.COMPLETED:
            self.progress_bar.setStyleSheet("""
                QProgressBar {
                    border: none;
                    border-radius: 3px;
                    background-color: #3c3c3c;
                    height: 6px;
                }
                QProgressBar::chunk {
                    background-color: #27ae60;
                    border-radius: 3px;
                }
            """)
        elif task.status == TaskStatus.FAILED:
            self.progress_bar.setStyleSheet("""
                QProgressBar {
                    border: none;
                    border-radius: 3px;
                    background-color: #3c3c3c;
                    height: 6px;
                }
                QProgressBar::chunk {
                    background-color: #e74c3c;
                    border-radius: 3px;
                }
            """)
        elif task.status == TaskStatus.RUNNING:
            self.progress_bar.setStyleSheet("""
                QProgressBar {
                    border: none;
                    border-radius: 3px;
                    background-color: #3c3c3c;
                    height: 6px;
                }
                QProgressBar::chunk {
                    background-color: #f39c12;
                    border-radius: 3px;
                }
            """)
        else:
            self.progress_bar.setStyleSheet("""
                QProgressBar {
                    border: none;
                    border-radius: 3px;
                    background-color: #3c3c3c;
                    height: 6px;
                }
                QProgressBar::chunk {
                    background-color: #95a5a6;
                    border-radius: 3px;
                }
            """)

        # 更新控制按钮
        self._update_control_btn(task)

    def _update_control_btn(self, task):
        """更新控制按钮"""
        if task.status == TaskStatus.IDLE:
            self.control_btn.setText("▶ 开始")
            self.control_btn.setEnabled(True)
            self.control_btn.setStyleSheet("background-color: #27ae60;")
        elif task.status == TaskStatus.PENDING:
            self.control_btn.setText("⏳ 等待中...")
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #555555;")
        elif task.status == TaskStatus.RUNNING:
            self.control_btn.setText("⏹ 停止")
            self.control_btn.setEnabled(True)
            self.control_btn.setObjectName("stop_btn")
            self.control_btn.setStyleSheet("""
                QPushButton {
                    background-color: #e74c3c;
                    border: none;
                    border-radius: 4px;
                    color: white;
                    font-weight: bold;
                    padding: 6px 16px;
                }
                QPushButton:hover {
                    background-color: #c0392b;
                }
            """)
        elif task.status == TaskStatus.COMPLETED:
            self.control_btn.setText("✅ 已完成")
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #27ae60;")
        elif task.status == TaskStatus.FAILED:
            self.control_btn.setText("❌ 失败")
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #e74c3c;")
        elif task.status == TaskStatus.INTERRUPTED:
            self.control_btn.setText("⏹ 已停止")
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #e67e22;")
        else:
            self.control_btn.setText("▶ 开始")
            self.control_btn.setEnabled(False)
            self.control_btn.setStyleSheet("background-color: #555555;")

    def _on_control_clicked(self):
        """控制按钮点击"""
        task = self.controller.get_task(self.task_id)
        if not task:
            return

        if task.status == TaskStatus.IDLE:
            # 启动任务
            self.start_requested.emit(self.task_id)
        elif task.status == TaskStatus.RUNNING:
            # 停止任务
            self.stop_requested.emit(self.task_id)

    def _update_duration(self):
        """更新耗时"""
        task = self.controller.get_task(self.task_id)
        if task:
            if task.status == TaskStatus.IDLE:
                self.duration_label.setText("耗时: --:--:--")
            else:
                self.duration_label.setText(f"耗时: {task.duration_str}")
