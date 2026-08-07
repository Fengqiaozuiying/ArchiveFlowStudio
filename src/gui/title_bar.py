# src/gui/title_bar.py
"""
标题栏 - 显示应用标题
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont

from ..utils.constants import APP_NAME, VERSION, AUTHOR


class TitleBar(QWidget):
    """标题栏"""

    minimize_requested = Signal()
    maximize_requested = Signal()
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        """设置UI"""
        self.setFixedHeight(36)
        self.setObjectName("title_bar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 6, 2)
        layout.setSpacing(0)

        # 标题
        self.title_label = QLabel(f"{APP_NAME} - By {AUTHOR}")
        self.title_label.setStyleSheet("font-size: 13px; font-weight: bold;")
        layout.addWidget(self.title_label)

        # 弹性空间
        layout.addStretch()

        # 最小化按钮
        self.min_btn = QPushButton("─")
        self.min_btn.setFixedSize(30, 30)
        self.min_btn.setFlat(True)
        self.min_btn.setToolTip("最小化")
        self.min_btn.clicked.connect(self.minimize_requested)
        layout.addWidget(self.min_btn)

        # 最大化按钮
        self.max_btn = QPushButton("□")
        self.max_btn.setFixedSize(30, 30)
        self.max_btn.setFlat(True)
        self.max_btn.setToolTip("最大化")
        self.max_btn.clicked.connect(self.maximize_requested)
        layout.addWidget(self.max_btn)

        # 关闭按钮
        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.setFlat(True)
        self.close_btn.setToolTip("关闭")
        self.close_btn.clicked.connect(self.close_requested)
        layout.addWidget(self.close_btn)

    def _setup_style(self):
        """设置样式 - 适配浅色/深色主题"""
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 0px;
                font-size: 14px;
                color: #888888;
            }
            QPushButton:hover {
                background-color: rgba(128, 128, 128, 0.2);
                color: #1e1e1e;
            }
            QPushButton#close_btn:hover {
                background-color: #e74c3c;
                color: white;
            }
            QLabel {
                color: #1e1e1e;
            }
        """)

        self.close_btn.setObjectName("close_btn")

    def set_window_title(self, title: str):
        """设置窗口标题"""
        self.title_label.setText(title)

    def update_theme_icon(self, is_dark: bool):
        """更新主题图标 (保留兼容性，但不再使用)"""
        # 主题切换已移除，此方法保留用于兼容性
        pass
