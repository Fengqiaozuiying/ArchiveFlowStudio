# src/gui/widgets/icon_button.py
"""
图标按钮组件 - 支持图标+文字的按钮
"""

from PySide6.QtWidgets import (QPushButton, QHBoxLayout, QLabel, QSizePolicy)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QFont, QPixmap


class IconButton(QPushButton):
    """
    图标按钮
    
    支持:
    - 左侧图标 + 文字
    - 仅图标
    - 自定义大小
    """

    clicked = Signal()

    def __init__(self,
                 icon: str = "",
                 text: str = "",
                 icon_size: int = 20,
                 parent=None):
        super().__init__(parent)

        self._icon = icon
        self._text = text
        self._icon_size = icon_size
        self._is_selected = False

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        """设置UI"""
        self.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 12, 4)
        layout.setSpacing(8)

        # 图标
        self.icon_label = QLabel(self._icon)
        self.icon_label.setFixedSize(self._icon_size, self._icon_size)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setStyleSheet(f"""
            QLabel {{
                font-size: {self._icon_size - 4}px;
                color: #cccccc;
            }}
        """)
        layout.addWidget(self.icon_label)

        # 文字
        self.text_label = QLabel(self._text)
        self.text_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 13px;
            }
        """)
        layout.addWidget(self.text_label)

        # 设置点击事件
        self.clicked.connect(self._on_click)

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.05);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.1);
            }
        """)

    def _on_click(self):
        """点击事件"""
        self.clicked.emit()

    def set_icon(self, icon: str):
        """设置图标"""
        self._icon = icon
        self.icon_label.setText(icon)

    def set_text(self, text: str):
        """设置文字"""
        self._text = text
        self.text_label.setText(text)

    def set_selected(self, selected: bool):
        """设置选中状态"""
        self._is_selected = selected
        if selected:
            self.setStyleSheet("""
                QPushButton {
                    background-color: rgba(0, 122, 204, 0.3);
                    border: none;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: rgba(0, 122, 204, 0.4);
                }
            """)
            self.text_label.setStyleSheet("""
                QLabel {
                    color: #ffffff;
                    font-size: 13px;
                    font-weight: bold;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: none;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: rgba(255, 255, 255, 0.05);
                }
            """)
            self.text_label.setStyleSheet("""
                QLabel {
                    color: #cccccc;
                    font-size: 13px;
                }
            """)

    def set_icon_only(self, icon_only: bool):
        """设置为仅图标模式"""
        self.text_label.setVisible(not icon_only)
        if icon_only:
            self.setFixedSize(self._icon_size + 16, self._icon_size + 16)
            self.layout().setContentsMargins(8, 8, 8, 8)
        else:
            self.setFixedSize(self.sizeHint().width(), self._icon_size + 16)
            self.layout().setContentsMargins(8, 4, 12, 4)
