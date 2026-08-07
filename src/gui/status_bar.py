# src/gui/status_bar.py
"""
状态栏 - 显示当前状态信息
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QSizePolicy)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont


class StatusBar(QWidget):
    """状态栏"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._setup_ui()
        self._setup_style()

        self.setFixedHeight(28)

    def _setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 10, 2)
        layout.setSpacing(15)

        # 状态信息
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #27ae60;")
        layout.addWidget(self.status_label)

        # 弹性空间
        layout.addStretch()

        # 任务统计
        self.task_count_label = QLabel("任务: 0 | 活动: 0")
        layout.addWidget(self.task_count_label)

        # API状态
        self.api_status_label = QLabel("🔗 外部接口: 运行中")
        self.api_status_label.setStyleSheet("color: #27ae60;")
        layout.addWidget(self.api_status_label)

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget {
                background-color: #2c2c2c;
                border-top: 1px solid #3c3c3c;
            }
            QLabel {
                color: #cccccc;
                font-size: 12px;
            }
        """)

    def set_status(self, text: str, color: str = "#27ae60"):
        """设置状态文本"""
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};")

    def set_task_count(self, total: int, active: int):
        """设置任务统计"""
        self.task_count_label.setText(f"任务: {total} | 活动: {active}")

    def set_api_status(self, running: bool):
        """设置API状态"""
        if running:
            self.api_status_label.setText("🔗 外部接口: 运行中")
            self.api_status_label.setStyleSheet("color: #27ae60;")
        else:
            self.api_status_label.setText("🔗 外部接口: 已停止")
            self.api_status_label.setStyleSheet("color: #e74c3c;")

    def set_status(self, text: str, color: str = "#27ae60"):
        """设置状态文本"""
        # 处理IDLE状态
        if "就绪" in text or "IDLE" in text:
            color = "#95a5a6"
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};")
