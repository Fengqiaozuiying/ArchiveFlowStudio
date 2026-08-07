# src/gui/sidebar/task_list_item.py
"""
任务列表项 - 支持顶部项特殊样式
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor


class TaskListItem(QWidget):
    """任务列表项"""

    clicked = Signal()
    icon_clicked = Signal()

    def __init__(
            self,
            icon: str = "📋",
            title: str = "",
            status: str = "pending",
            task_id: str = None,
            is_home: bool = False,
            is_settings: bool = False,
            is_icon_clickable: bool = False,
            is_top_item: bool = False,  # 是否顶部项
            parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.is_home = is_home
        self.is_settings = is_settings
        self.is_icon_clickable = is_icon_clickable
        self.is_top_item = is_top_item
        self._selected = False
        self._text_visible = True
        self._icon_size = 20

        self._setup_ui(icon, title, status)
        self._setup_style()

    def _setup_ui(self, icon: str, title: str, status: str):
        """设置UI"""
        # 顶部项稍微高一点，视觉上更突出
        height = 40 if self.is_top_item else 32
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        # 图标 - 可点击切换侧边栏
        self.icon_label = QLabel(icon)
        self.icon_label.setFixedWidth(20)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 14px;")

        if self.is_icon_clickable:
            self.icon_label.setCursor(Qt.PointingHandCursor)
            self.icon_label.mousePressEvent = self._on_icon_press
        else:
            self.icon_label.setCursor(Qt.ArrowCursor)

        layout.addWidget(self.icon_label)

        # 标题 - 顶部项使用稍大字体
        font_size = "14px" if self.is_top_item else "13px"
        font_weight = "bold" if self.is_top_item else "normal"
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(f"""
            QLabel {{
                color: #cccccc;
                font-size: {font_size};
                font-weight: {font_weight};
            }}
        """)
        layout.addWidget(self.title_label)

        # 状态指示器
        self.status_dot = QLabel("●")
        self.status_dot.setFixedWidth(12)
        self.status_dot.setAlignment(Qt.AlignCenter)
        self.status_dot.setStyleSheet("font-size: 10px;")
        layout.addWidget(self.status_dot)

        self._set_status_color(status)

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
        """)

    def _on_icon_press(self, event):
        """图标点击事件"""
        if event.button() == Qt.LeftButton and self.is_icon_clickable:
            self.icon_clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def _set_status_color(self, status: str):
        """设置状态颜色"""
        if self.is_home or self.is_settings:
            self.status_dot.setVisible(False)
            return

        self.status_dot.setVisible(True)

        color_map = {
            "idle": "#95a5a6",
            "pending": "#95a5a6",
            "running": "#f39c12",
            "completed": "#27ae60",
            "failed": "#e74c3c",
            "interrupted": "#e67e22",
            "paused": "#3498db",
            "home": "#2980b9",
            "settings": "#9b59b6"
        }
        color = color_map.get(status, "#7f8c8d")
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 10px;")

        icon_map = {
            "idle": "⏸️",
            "pending": "⏳",
            "running": "▶️",
            "completed": "✅",
            "failed": "❌",
            "interrupted": "⏸️",
            "paused": "⏸️"
        }
        if status in icon_map:
            self.icon_label.setText(icon_map[status])

    def set_status(self, status: str, icon: str = None):
        """设置状态"""
        self._set_status_color(status)
        if icon:
            self.icon_label.setText(icon)

    def set_title(self, title: str):
        """设置标题"""
        self.title_label.setText(title)

    def set_selected(self, selected: bool):
        """设置选中状态"""
        self._selected = selected
        if selected:
            self.setStyleSheet("""
                QWidget {
                    background-color: rgba(0, 122, 204, 0.3);
                    border: none;
                    border-radius: 4px;
                }
            """)
            self.title_label.setStyleSheet("""
                QLabel {
                    color: #ffffff;
                    font-size: 13px;
                    font-weight: bold;
                }
            """)
        else:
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
            self.title_label.setStyleSheet("""
                QLabel {
                    color: #cccccc;
                    font-size: 13px;
                    font-weight: normal;
                }
            """)

    def set_text_visible(self, visible: bool):
        """设置文本可见性"""
        self._text_visible = visible
        self.title_label.setVisible(visible)
        self.status_dot.setVisible(visible
                                   and not (self.is_home or self.is_settings))

    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def enterEvent(self, event):
        """鼠标进入事件"""
        if not self._selected:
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
        if not self._selected:
            self.setStyleSheet("""
                QWidget {
                    background-color: transparent;
                    border: none;
                    border-radius: 4px;
                }
            """)
        super().leaveEvent(event)
