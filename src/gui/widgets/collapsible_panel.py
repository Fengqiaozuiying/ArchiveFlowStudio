# src/gui/widgets/collapsible_panel.py
"""
可折叠面板组件
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont


class CollapsiblePanel(QWidget):
    """
    可折叠面板
    
    支持:
    - 点击标题折叠/展开
    - 平滑动画
    - 自定义标题
    """

    toggled = Signal(bool)  # 是否展开

    def __init__(self, title: str = "", expanded: bool = True, parent=None):
        super().__init__(parent)

        self._title = title
        self._expanded = expanded
        self._animation = None

        self._setup_ui()
        self._setup_style()
        self.set_expanded(expanded, animated=False)

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 标题栏
        self.header = QWidget()
        self.header.setFixedHeight(36)
        self.header.setCursor(Qt.PointingHandCursor)

        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(10, 0, 10, 0)
        header_layout.setSpacing(8)

        # 展开/折叠图标
        self.arrow_label = QLabel("▶")
        self.arrow_label.setStyleSheet("font-size: 12px; color: #888888;")
        header_layout.addWidget(self.arrow_label)

        # 标题
        self.title_label = QLabel(self._title)
        self.title_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 13px;
                font-weight: bold;
            }
        """)
        header_layout.addWidget(self.title_label)

        header_layout.addStretch()

        # 状态标签
        self.status_label = QLabel()
        self.status_label.setStyleSheet("color: #888888; font-size: 11px;")
        header_layout.addWidget(self.status_label)

        layout.addWidget(self.header)

        # 内容区域
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(10, 10, 10, 10)
        self.content_layout.setSpacing(8)

        layout.addWidget(self.content)

        # 点击事件
        self.header.mousePressEvent = self._on_header_click

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget#header {
                background-color: transparent;
                border-bottom: 1px solid #3c3c3c;
            }
            QWidget#header:hover {
                background-color: rgba(255, 255, 255, 0.03);
            }
        """)
        self.header.setObjectName("header")

    def _on_header_click(self, event):
        """标题点击"""
        if event.button() == Qt.LeftButton:
            self.toggle()
            event.accept()

    def toggle(self):
        """切换展开/折叠"""
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool, animated: bool = True):
        """设置展开状态"""
        if self._expanded == expanded:
            return

        self._expanded = expanded

        if animated:
            self._animate_content(expanded)
        else:
            self.content.setVisible(expanded)
            self._update_arrow()

        self.toggled.emit(expanded)

    def _animate_content(self, expanded: bool):
        """动画展开/折叠"""
        if self._animation:
            self._animation.stop()

        if expanded:
            self.content.setVisible(True)
            start_height = 0
            end_height = self.content.sizeHint().height()
        else:
            start_height = self.content.height()
            end_height = 0

        self._animation = QPropertyAnimation(self.content, b"maximumHeight")
        self._animation.setDuration(200)
        self._animation.setEasingCurve(QEasingCurve.InOutQuad)
        self._animation.setStartValue(start_height)
        self._animation.setEndValue(end_height)
        self._animation.finished.connect(lambda: self.content.setVisible(
            expanded) if not expanded else None)
        self._animation.start()
        self._update_arrow()

    def _update_arrow(self):
        """更新箭头"""
        self.arrow_label.setText("▼" if self._expanded else "▶")

    def set_title(self, title: str):
        """设置标题"""
        self._title = title
        self.title_label.setText(title)

    def set_status(self, status: str):
        """设置状态"""
        self.status_label.setText(status)

    def add_widget(self, widget: QWidget):
        """添加子组件"""
        self.content_layout.addWidget(widget)

    def add_layout(self, layout):
        """添加布局"""
        self.content_layout.addLayout(layout)

    def clear(self):
        """清空内容"""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
