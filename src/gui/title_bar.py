# src/gui/title_bar.py
"""
标题栏 - 使用系统标准图标
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QPushButton,
                               QStyle)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon

from ..utils.constants import APP_NAME, VERSION, AUTHOR


class TitleBar(QWidget):
    """自定义标题栏 - 使用系统图标"""

    minimize_requested = Signal()
    maximize_requested = Signal()
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("title_bar")
        self.setFixedHeight(36)
        self._is_maximized = False

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 6, 2)
        layout.setSpacing(0)

        # 标题
        self.title_label = QLabel(f"{APP_NAME} - By {AUTHOR}")
        self.title_label.setStyleSheet("font-size: 13px; font-weight: bold;")
        layout.addWidget(self.title_label)

        layout.addStretch()

        # 获取标准图标
        style = self.style()

        # 最小化按钮
        self.min_btn = QPushButton()
        self.min_btn.setIcon(style.standardIcon(QStyle.SP_TitleBarMinButton))
        self.min_btn.setFixedSize(30, 30)
        self.min_btn.setFlat(True)
        self.min_btn.setToolTip("最小化")
        self.min_btn.clicked.connect(self.minimize_requested)
        layout.addWidget(self.min_btn)

        # 最大化按钮
        self.max_btn = QPushButton()
        self.max_btn.setIcon(style.standardIcon(QStyle.SP_TitleBarMaxButton))
        self.max_btn.setFixedSize(30, 30)
        self.max_btn.setFlat(True)
        self.max_btn.setToolTip("最大化")
        self.max_btn.clicked.connect(self.maximize_requested)
        layout.addWidget(self.max_btn)

        # 关闭按钮
        self.close_btn = QPushButton()
        self.close_btn.setIcon(
            style.standardIcon(QStyle.SP_TitleBarCloseButton))
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.setFlat(True)
        self.close_btn.setToolTip("关闭")
        self.close_btn.clicked.connect(self.close_requested)
        layout.addWidget(self.close_btn)

        # 关闭按钮特殊ID，用于悬停效果
        self.close_btn.setObjectName("close_btn")

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget#title_bar {
                background-color: #2c2c2c;
                border-bottom: 1px solid #3c3c3c;
            }
            QWidget#title_bar QLabel {
                color: #ffffff;
                font-size: 13px;
                font-weight: bold;
            }
            QWidget#title_bar QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 0px;
                padding: 4px;
            }
            QWidget#title_bar QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
            QWidget#title_bar QPushButton#close_btn:hover {
                background-color: #e74c3c;
            }
            QWidget#title_bar QPushButton QIcon {
                color: #cccccc;
            }
        """)

    def update_maximize_icon(self, is_maximized: bool):
        """更新最大化按钮图标"""
        self._is_maximized = is_maximized
        style = self.style()
        icon = style.standardIcon(
            QStyle.SP_TitleBarRestoreButton if is_maximized else QStyle.
            SP_TitleBarMaxButton)
        self.max_btn.setIcon(icon)
        self.max_btn.setToolTip("还原" if is_maximized else "最大化")

    def set_window_title(self, title: str):
        """设置窗口标题"""
        self.title_label.setText(title)
