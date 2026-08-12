# src/gui/sidebar/add_task_item.py
"""
添加任务项 - 使用 QIcon
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSizePolicy, QApplication)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QKeyEvent

from ...utils.icon_loader import get_icon_loader


class AddTaskItem(QWidget):
    """添加任务项 - 使用 QIcon"""

    add_requested = Signal()
    task_name_submitted = Signal(str)
    editing_canceled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._is_editing = False
        self._task_counter = 0
        self._icon_size = 20

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        """设置UI"""
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        # 图标 - 使用 QLabel + QIcon
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(self._icon_size, self._icon_size)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setCursor(Qt.PointingHandCursor)
        self.icon_label.mousePressEvent = self._on_icon_press

        loader = get_icon_loader()
        icon = loader.get_sidebar_icon("add", self._icon_size)
        if not icon.isNull():
            self.icon_label.setPixmap(
                icon.pixmap(self._icon_size, self._icon_size))
        else:
            self.icon_label.setText("➕")
            self.icon_label.setStyleSheet("font-size: 16px;")

        layout.addWidget(self.icon_label)

        # 标题
        self.title_label = QLabel("添加任务")
        self.title_label.setStyleSheet("""
            QLabel {
                color: #4caf50;
                font-size: 13px;
            }
        """)
        layout.addWidget(self.title_label)

        # 编辑框 (默认隐藏)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("输入任务名称...")
        self.name_edit.setVisible(False)
        self.name_edit.returnPressed.connect(self._on_submit)
        self.name_edit.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.name_edit)

        # 确认/取消按钮 (默认隐藏)
        self.confirm_btn = QPushButton("✓")
        self.confirm_btn.setFixedSize(24, 24)
        self.confirm_btn.setFlat(True)
        self.confirm_btn.setVisible(False)
        self.confirm_btn.clicked.connect(self._on_submit)
        layout.addWidget(self.confirm_btn)

        self.cancel_btn = QPushButton("✕")
        self.cancel_btn.setFixedSize(24, 24)
        self.cancel_btn.setFlat(True)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._on_cancel)
        layout.addWidget(self.cancel_btn)

        # 错误提示 (默认隐藏)
        self.error_label = QLabel()
        self.error_label.setVisible(False)
        self.error_label.setStyleSheet("""
            QLabel {
                color: #e74c3c;
                font-size: 11px;
            }
        """)
        layout.addWidget(self.error_label)

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QWidget:hover {
                background-color: rgba(255, 255, 255, 0.05);
            }
            QLineEdit {
                background-color: #3c3c3c;
                border: 1px solid #4caf50;
                border-radius: 4px;
                color: #cccccc;
                padding: 2px 6px;
                font-size: 13px;
            }
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                color: #cccccc;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
            QPushButton#confirm_btn {
                color: #4caf50;
                font-weight: bold;
            }
            QPushButton#confirm_btn:hover {
                background-color: rgba(76, 175, 80, 0.2);
            }
            QPushButton#cancel_btn {
                color: #e74c3c;
                font-weight: bold;
            }
            QPushButton#cancel_btn:hover {
                background-color: rgba(231, 76, 60, 0.2);
            }
        """)

        self.confirm_btn.setObjectName("confirm_btn")
        self.cancel_btn.setObjectName("cancel_btn")
        self.error_label.setObjectName("error_label")

    def refresh_icon(self):
        """刷新图标 (主题切换时调用)"""
        loader = get_icon_loader()
        icon = loader.get_sidebar_icon("add", self._icon_size)
        if not icon.isNull():
            self.icon_label.setPixmap(
                icon.pixmap(self._icon_size, self._icon_size))

    def _on_icon_press(self, event):
        """图标点击事件"""
        if event.button() == Qt.LeftButton and not self._is_editing:
            self.add_requested.emit()
            event.accept()

    def _on_text_changed(self, text: str):
        """文本变化"""
        if text:
            self.error_label.setVisible(False)

    def start_editing(self):
        """开始编辑"""
        self._is_editing = True

        self.title_label.setVisible(False)
        self.name_edit.setVisible(True)
        self.name_edit.setFocus()
        self.confirm_btn.setVisible(True)
        self.cancel_btn.setVisible(True)
        self.error_label.setVisible(False)

        self._task_counter += 1
        self.name_edit.setText(f"新增任务{self._task_counter}")
        self.name_edit.selectAll()

    def reset(self):
        """重置状态"""
        self._is_editing = False

        self.title_label.setVisible(True)
        self.name_edit.setVisible(False)
        self.confirm_btn.setVisible(False)
        self.cancel_btn.setVisible(False)
        self.error_label.setVisible(False)
        self.name_edit.setText("")

        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QWidget:hover {
                background-color: rgba(255, 255, 255, 0.05);
            }
        """)

    def show_error(self, message: str):
        """显示错误"""
        self.error_label.setText(message)
        self.error_label.setVisible(True)
        self.name_edit.setStyleSheet("""
            QLineEdit {
                background-color: #3c3c3c;
                border: 1px solid #e74c3c;
                border-radius: 4px;
                color: #cccccc;
                padding: 2px 6px;
                font-size: 13px;
            }
        """)
        QTimer.singleShot(100, self.name_edit.setFocus)

    def set_text_visible(self, visible: bool):
        """设置文本可见性"""
        if not self._is_editing:
            self.title_label.setVisible(visible)

    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.LeftButton and not self._is_editing:
            self.add_requested.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def enterEvent(self, event):
        """鼠标进入事件"""
        if not self._is_editing:
            self.setStyleSheet("""
                QWidget {
                    background-color: rgba(255, 255, 255, 0.05);
                    border: none;
                    border-radius: 4px;
                }
            """)
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标离开事件"""
        if not self._is_editing:
            self.setStyleSheet("""
                QWidget {
                    background-color: transparent;
                    border: none;
                    border-radius: 4px;
                }
            """)
        super().leaveEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        """键盘事件"""
        if event.key() == Qt.Key_Escape and self._is_editing:
            self._on_cancel()
        super().keyPressEvent(event)

    def _on_submit(self):
        """提交任务名称"""
        name = self.name_edit.text().strip()
        if name:
            self.task_name_submitted.emit(name)

    def _on_cancel(self):
        """取消编辑"""
        self.reset()
        self.editing_canceled.emit()


# 添加 _update_theme_style 方法

    def _update_theme_style(self, is_dark: bool):
        """更新主题样式"""
        if is_dark:
            text_color = "#cccccc"
            input_bg = "#3c3c3c"
            input_border = "#4caf50"
            hover_bg = "rgba(255, 255, 255, 0.05)"
        else:
            text_color = "#3b3b3b"
            input_bg = "#f0f0f0"
            input_border = "#4caf50"
            hover_bg = "rgba(0, 0, 0, 0.05)"

        self.title_label.setStyleSheet(f"""
            QLabel {{
                color: #4caf50;
                font-size: 13px;
            }}
        """)

        self.setStyleSheet(f"""
            QWidget {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }}
            QWidget:hover {{
                background-color: {hover_bg};
            }}
            QLineEdit {{
                background-color: {input_bg};
                border: 1px solid {input_border};
                border-radius: 4px;
                color: {text_color};
                padding: 2px 6px;
                font-size: 13px;
            }}
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                color: {text_color};
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.1);
            }}
            QPushButton#confirm_btn {{
                color: #4caf50;
                font-weight: bold;
            }}
            QPushButton#confirm_btn:hover {{
                background-color: rgba(76, 175, 80, 0.2);
            }}
            QPushButton#cancel_btn {{
                color: #e74c3c;
                font-weight: bold;
            }}
            QPushButton#cancel_btn:hover {{
                background-color: rgba(231, 76, 60, 0.2);
            }}
        """)
