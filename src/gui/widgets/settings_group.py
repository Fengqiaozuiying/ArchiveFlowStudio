# src/gui/widgets/settings_group.py
"""
设置组组件 - 用于设置页面的分组
"""

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QGridLayout,
    QFrame,
    QSizePolicy,
    QPushButton  # ← 添加 QPushButton
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor


class SettingsGroup(QWidget):
    """
    设置组
    
    用于设置页面的分组显示，包含标题、描述和内容
    """

    def __init__(self, title: str = "", description: str = "", parent=None):
        super().__init__(parent)

        self._title = title
        self._description = description

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        """设置UI"""
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # 标题
        self.title_label = QLabel(self._title)
        self.title_label.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                color: #ffffff;
            }
        """)
        layout.addWidget(self.title_label)

        # 描述
        if self._description:
            self.desc_label = QLabel(self._description)
            self.desc_label.setStyleSheet("""
                QLabel {
                    color: #888888;
                    font-size: 12px;
                    word-wrap: true;
                }
            """)
            self.desc_label.setWordWrap(True)
            layout.addWidget(self.desc_label)

        # 分割线
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        line.setStyleSheet("background-color: #3c3c3c; max-height: 1px;")
        layout.addWidget(line)

        # 内容容器 (使用网格布局)
        self.content_widget = QWidget()
        self.content_layout = QGridLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 8, 0, 8)
        self.content_layout.setHorizontalSpacing(15)
        self.content_layout.setVerticalSpacing(8)
        self.content_layout.setColumnStretch(1, 1)

        layout.addWidget(self.content_widget)

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget {
                background-color: #252526;
                border: 1px solid #3c3c3c;
                border-radius: 6px;
            }
        """)

    def add_row(self,
                label: str,
                widget: QWidget,
                row: int = None,
                label_col: int = 0,
                widget_col: int = 1,
                hint: str = ""):
        """
        添加一行设置
        
        Args:
            label: 标签文字
            widget: 设置控件
            row: 行号 (自动计算)
            label_col: 标签列
            widget_col: 控件列
            hint: 提示文字
        """
        if row is None:
            row = self.content_layout.rowCount()

        # 标签
        label_widget = QLabel(label)
        label_widget.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 13px;
            }
        """)
        label_widget.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.content_layout.addWidget(label_widget, row, label_col)

        # 控件
        self.content_layout.addWidget(widget, row, widget_col, 1, 1)

        # 提示
        if hint:
            hint_label = QLabel(hint)
            hint_label.setStyleSheet("""
                QLabel {
                    color: #666666;
                    font-size: 11px;
                }
            """)
            self.content_layout.addWidget(hint_label, row, widget_col + 1)

    def add_row_with_layout(self,
                            label: str,
                            layout: QHBoxLayout,
                            row: int = None,
                            label_col: int = 0,
                            widget_col: int = 1):
        """添加一行使用布局的设置"""
        if row is None:
            row = self.content_layout.rowCount()

        label_widget = QLabel(label)
        label_widget.setStyleSheet("color: #cccccc; font-size: 13px;")
        label_widget.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.content_layout.addWidget(label_widget, row, label_col)

        container = QWidget()
        container.setLayout(layout)
        self.content_layout.addWidget(container, row, widget_col, 1, 1)

    def add_separator(self, row: int = None):
        """添加分隔线"""
        if row is None:
            row = self.content_layout.rowCount()

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #3c3c3c; max-height: 1px;")
        self.content_layout.addWidget(line, row, 0, 1, 3)

    def set_title(self, title: str):
        """设置标题"""
        self._title = title
        self.title_label.setText(title)

    def set_description(self, description: str):
        """设置描述"""
        self._description = description
        if hasattr(self, 'desc_label'):
            self.desc_label.setText(description)
            self.desc_label.setVisible(bool(description))

    def get_widget_at(self, row: int, col: int) -> QWidget:
        """获取指定位置的控件"""
        item = self.content_layout.itemAtPosition(row, col)
        if item:
            return item.widget()
        return None

    def clear(self):
        """清空内容"""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()


class SettingsRow:
    """
    设置行辅助类
    
    用于方便地创建设置行
    """

    @staticmethod
    def create_label(text: str, bold: bool = False) -> QLabel:
        """创建标签"""
        label = QLabel(text)
        style = "color: #cccccc; font-size: 13px;"
        if bold:
            style += " font-weight: bold;"
        label.setStyleSheet(style)
        label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        return label

    @staticmethod
    def create_hint(text: str) -> QLabel:
        """创建提示"""
        label = QLabel(text)
        label.setStyleSheet("color: #666666; font-size: 11px;")
        label.setWordWrap(True)
        return label

    @staticmethod
    def create_button(text: str, primary: bool = False) -> QPushButton:
        """创建按钮"""
        btn = QPushButton(text)
        if primary:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #007acc;
                    border: none;
                    border-radius: 4px;
                    color: #ffffff;
                    padding: 6px 16px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #005a9e;
                }
            """)
        return btn
