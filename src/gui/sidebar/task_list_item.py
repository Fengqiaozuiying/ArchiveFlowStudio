# src/gui/sidebar/task_list_item.py
"""
任务列表项 - 使用 QIcon 支持主题切换
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QIcon

from ...utils.icon_loader import get_icon_loader


class TaskListItem(QWidget):
    """任务列表项 - 使用 QIcon"""

    clicked = Signal()
    icon_clicked = Signal()

    def __init__(self,
                 icon_name: str = "idle",
                 title: str = "",
                 status: str = "pending",
                 task_id: str = None,
                 is_home: bool = False,
                 is_settings: bool = False,
                 is_icon_clickable: bool = False,
                 is_top_item: bool = False,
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
        self._status = status
        self._icon_name = icon_name

        self._setup_ui(icon_name, title, status)

    def _setup_ui(self, icon_name: str, title: str, status: str):
        """设置UI"""
        height = 40 if self.is_top_item else 32
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        # 基础样式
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

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        # 图标 - 使用 QLabel + QIcon
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(self._icon_size, self._icon_size)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setCursor(Qt.PointingHandCursor if self.
                                  is_icon_clickable else Qt.ArrowCursor)
        self.icon_label.mousePressEvent = self._on_icon_press
        layout.addWidget(self.icon_label)

        # 加载图标
        self._update_icon(icon_name, status)

        # 标题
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

        # 状态指示器 (小圆点)
        self.status_dot = QLabel("●")
        self.status_dot.setFixedWidth(12)
        self.status_dot.setAlignment(Qt.AlignCenter)
        self.status_dot.setStyleSheet("font-size: 10px;")
        layout.addWidget(self.status_dot)

        self._set_status_color(status)

    def _update_icon(self, icon_name: str = None, status: str = None):
        """更新图标"""
        loader = get_icon_loader()

        if icon_name:
            self._icon_name = icon_name
        if status:
            self._status = status

        if self.is_home:
            icon = loader.get_sidebar_icon("home", self._icon_size)
        elif self.is_settings:
            icon = loader.get_sidebar_icon("settings", self._icon_size)
        else:
            icon = loader.get_task_icon(self._status, self._icon_size)

        # 应用到 QLabel
        if not icon.isNull():
            self.icon_label.setPixmap(
                icon.pixmap(self._icon_size, self._icon_size))
        else:
            # 备用文字
            fallback_map = {
                "home": "🏠",
                "settings": "⚙️",
                "idle": "⏸️",
                "pending": "⏳",
                "running": "▶️",
                "completed": "✅",
                "failed": "❌",
                "interrupted": "⏸️"
            }
            fallback = fallback_map.get(self._status, "📋")
            self.icon_label.setText(fallback)
            self.icon_label.setStyleSheet("font-size: 14px;")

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
            "paused": "#3498db"
        }
        color = color_map.get(status, "#7f8c8d")
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 10px;")

        # 更新图标 (状态变化时更新颜色)
        self._update_icon()

    def set_status(self, status: str, icon_name: str = None):
        """设置状态"""
        self._status = status
        self._set_status_color(status)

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

    def refresh_icon(self):
        """刷新图标 (主题切换时调用)"""
        self._update_icon()

    def _on_icon_press(self, event):
        """图标点击事件"""
        if event.button() == Qt.LeftButton and self.is_icon_clickable:
            self.icon_clicked.emit()
            event.accept()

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


# 添加 _update_theme_style 方法

    def _update_theme_style(self, is_dark: bool):
        """更新主题样式"""
        if is_dark:
            title_color = "#cccccc"
            hover_bg = "rgba(255, 255, 255, 0.05)"
            selected_bg = "rgba(0, 122, 204, 0.3)"
        else:
            title_color = "#3b3b3b"
            hover_bg = "rgba(0, 0, 0, 0.05)"
            selected_bg = "rgba(0, 122, 204, 0.2)"

        if not self._selected:
            self.title_label.setStyleSheet(f"""
                QLabel {{
                    color: {title_color};
                    font-size: 13px;
                    font-weight: normal;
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
            """)
        else:
            self.title_label.setStyleSheet("""
                QLabel {
                    color: #ffffff;
                    font-size: 13px;
                    font-weight: bold;
                }
            """)
            self.setStyleSheet(f"""
                QWidget {{
                    background-color: {selected_bg};
                    border: none;
                    border-radius: 4px;
                }}
            """)
