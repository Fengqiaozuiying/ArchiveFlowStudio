# src/gui/sidebar/task_list_item.py
"""
任务列表项 - 支持内联编辑
"""

from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QEvent
from PySide6.QtGui import QColor, QIcon, QKeyEvent

from ...utils.icon_loader import get_icon_loader


class TaskListItem(QWidget):
    """任务列表项 - 支持内联编辑"""

    clicked = Signal()
    icon_clicked = Signal()
    edit_finish_requested = Signal()
    edit_focus_lost = Signal()
    edit_cancel_requested = Signal()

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
        self._title = title
        self._is_editing = False
        self._is_dark = True

        self.setObjectName("task_list_item")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._setup_ui(icon_name, title, status)

    def _setup_ui(self, icon_name: str, title: str, status: str):
        """设置UI"""
        height = 40 if self.is_top_item else 32
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.setStyleSheet("""
            QWidget#task_list_item {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QWidget#task_list_item:hover {
                background-color: rgba(255, 255, 255, 0.05);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        # 图标
        self.icon_label = QLabel()
        self.icon_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.icon_label.setFixedSize(self._icon_size, self._icon_size)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setCursor(Qt.PointingHandCursor if self.
                                  is_icon_clickable else Qt.ArrowCursor)
        self.icon_label.mousePressEvent = self._on_icon_press
        layout.addWidget(self.icon_label)

        # 标题 (显示模式)
        self.title_label = QLabel(title)
        self.title_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.title_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 13px;
                font-weight: normal;
            }
        """)
        layout.addWidget(self.title_label)

        # 标题编辑框 (编辑模式)
        self.title_edit = QLineEdit()
        self.title_edit.installEventFilter(self)
        self.title_edit.setVisible(False)
        self.title_edit.returnPressed.connect(self.edit_finish_requested.emit)
        self.title_edit.textChanged.connect(self._clear_error)
        layout.addWidget(self.title_edit)

        # 确认按钮 (编辑模式)
        self.confirm_btn = QPushButton("✓")
        self.confirm_btn.setObjectName("task_confirm_button")
        self.confirm_btn.setFixedSize(24, 24)
        self.confirm_btn.setFlat(True)
        self.confirm_btn.setStyleSheet("""
            QPushButton#task_confirm_button {
                background-color: transparent;
                border: none;
                color: #4caf50;
                padding: 0px;
                font-size: 18px;
                font-weight: bold;
            }
            QPushButton#task_confirm_button:hover {
                background-color: rgba(76, 175, 80, 0.16);
                border-radius: 4px;
            }
            QPushButton#task_confirm_button:pressed {
                background-color: rgba(76, 175, 80, 0.28);
            }
        """)
        self.confirm_btn.setVisible(False)
        self.confirm_btn.clicked.connect(self.edit_finish_requested.emit)
        layout.addWidget(self.confirm_btn)

        self.cancel_btn = QPushButton("✗")
        self.cancel_btn.setObjectName("task_cancel_button")
        self.cancel_btn.setFixedSize(24, 24)
        self.cancel_btn.setFlat(True)
        self.cancel_btn.setStyleSheet("""
            QPushButton#task_cancel_button {
                background-color: transparent;
                border: none;
                color: #e74c3c;
                padding: 0px;
                font-size: 18px;
                font-weight: bold;
            }
            QPushButton#task_cancel_button:hover {
                background-color: rgba(231, 76, 60, 0.16);
                border-radius: 4px;
            }
            QPushButton#task_cancel_button:pressed {
                background-color: rgba(231, 76, 60, 0.28);
            }
        """)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.edit_cancel_requested.emit)
        layout.addWidget(self.cancel_btn)

        # 状态指示器
        self.status_dot = QLabel("●")
        self.status_dot.setAttribute(Qt.WA_TranslucentBackground, True)
        self.status_dot.setFixedWidth(12)
        self.status_dot.setAlignment(Qt.AlignCenter)
        self.status_dot.setStyleSheet("font-size: 10px;")
        layout.addWidget(self.status_dot)

        self._update_icon(icon_name, status)
        self._set_status_color(status)

    def start_editing(self):
        """开始编辑"""
        self._is_editing = True
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
        self.title_label.setVisible(False)
        self.title_edit.setVisible(True)
        self.title_edit.setText(self._title)
        self.title_edit.selectAll()
        self.title_edit.setFocus()
        self.confirm_btn.setVisible(True)
        self.cancel_btn.setVisible(True)
        self.status_dot.setVisible(False)
        self.setStyleSheet("""
            QWidget#task_list_item {
                background-color: rgba(0, 122, 204, 0.15);
                border: none;
                border-radius: 4px;
            }
        """)

    def finish_editing(self, name: str = None):
        """完成编辑"""
        self._finish_editing()

    def _finish_editing(self):
        """完成编辑内部"""
        if not self._is_editing:
            return

        name = self.title_edit.text().strip()
        if name:
            self.title_label.setText(name)
            self._title = name

        self._is_editing = False
        app = QApplication.instance()
        if app:
            app.removeEventFilter(self)
        self.title_label.setVisible(True)
        self.title_edit.setVisible(False)
        self.confirm_btn.setVisible(False)
        self.cancel_btn.setVisible(False)
        self.status_dot.setVisible(self._text_visible
                                   and not (self.is_home or self.is_settings))
        self._set_status_color(self._status)
        self.title_edit.setStyleSheet("")
        self.setStyleSheet("""
            QWidget#task_list_item {
                background-color: transparent;
                border: none;
                border-radius: 4px;
            }
            QWidget#task_list_item:hover {
                background-color: rgba(255, 255, 255, 0.05);
            }
        """)
        self._update_selected_style()

    def get_edit_text(self) -> str:
        """获取编辑框文本"""
        return self.title_edit.text()

    def show_edit_error(self, message: str):
        """显示编辑错误"""
        self.title_edit.setStyleSheet("""
            QLineEdit {
                background-color: #3c3c3c;
                border: 1px solid #e74c3c;
                border-radius: 4px;
                color: #cccccc;
                padding: 2px 6px;
                font-size: 13px;
            }
        """)
        self.title_edit.setFocus()

    def _clear_error(self):
        """清除错误状态"""
        self.title_edit.setStyleSheet("")

    def eventFilter(self, watched, event):
        """标题输入框失去外部焦点时请求提交"""
        app = QApplication.instance()
        if app and event.type() == QEvent.MouseButtonPress:
            if not self._is_editing:
                return super().eventFilter(watched, event)
            click_pos = event.globalPosition().toPoint()
            local_pos = self.mapFromGlobal(click_pos)
            if not self.rect().contains(local_pos):
                self.edit_focus_lost.emit()
                return super().eventFilter(watched, event)
        if watched is self.title_edit and event.type() == QEvent.FocusOut:
            QTimer.singleShot(0, self._check_edit_focus)
        return super().eventFilter(watched, event)

    def _check_edit_focus(self):
        """区分点击确认按钮和真正离开编辑区域"""
        if not self._is_editing:
            return
        focus_widget = self.window().focusWidget()
        if focus_widget is self.confirm_btn:
            return
        if focus_widget is None or not self.isAncestorOf(focus_widget):
            self.edit_focus_lost.emit()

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

        if not icon.isNull():
            self.icon_label.setPixmap(
                icon.pixmap(self._icon_size, self._icon_size))
        else:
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
        self._update_icon("", status)

    def set_status(self, status: str, icon_name: str = None):
        """设置状态"""
        self._status = status
        self._set_status_color(status)

    def set_title(self, title: str):
        """设置标题"""
        self._title = title
        self.title_label.setText(title)

    def _update_selected_style(self):
        """更新选中样式"""
        if self._selected:
            self.setStyleSheet("""
                QWidget#task_list_item {
                    background-color: rgba(0, 122, 204, 0.3);
                    border: none;
                    border-radius: 4px;
                }
            """)
            self.title_label.setStyleSheet("""
                QLabel {
                    color: %s;
                    font-size: 13px;
                    font-weight: bold;
                }
            """ % ("#ffffff" if self._is_dark else "#1e1e1e"))
        else:
            self.setStyleSheet("""
                QWidget#task_list_item {
                    background-color: transparent;
                    border: none;
                    border-radius: 4px;
                }
                QWidget#task_list_item:hover {
                    background-color: rgba(255, 255, 255, 0.05);
                }
            """)
            self.title_label.setStyleSheet("""
                QLabel {
                    color: %s;
                    font-size: 13px;
                    font-weight: normal;
                }
            """ % ("#cccccc" if self._is_dark else "#555555"))

    def set_selected(self, selected: bool):
        """设置选中状态"""
        self._selected = selected
        if not self._is_editing:
            self._update_selected_style()

    def set_text_visible(self, visible: bool):
        """设置文本可见性"""
        self._text_visible = visible
        if not self._is_editing:
            self.title_label.setVisible(visible)
        self.status_dot.setVisible(visible
                                   and not (self.is_home or self.is_settings))

    def refresh_icon(self):
        """刷新图标"""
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
        if not self._selected and not self._is_editing:
            self.setStyleSheet("""
                QWidget#task_list_item {
                    background-color: rgba(255, 255, 255, 0.05);
                    border: none;
                    border-radius: 4px;
                }
            """)
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标离开事件"""
        if not self._selected and not self._is_editing:
            self.setStyleSheet("""
                QWidget#task_list_item {
                    background-color: transparent;
                    border: none;
                    border-radius: 4px;
                }
            """)
        super().leaveEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        """键盘事件 - ESC取消编辑"""
        if event.key() == Qt.Key_Escape and self._is_editing:
            self._finish_editing()
        super().keyPressEvent(event)

    def _update_theme_style(self, is_dark: bool):
        """更新主题样式"""
        self._is_dark = is_dark
        if is_dark:
            title_color = "#cccccc"
            hover_bg = "rgba(255, 255, 255, 0.05)"
            selected_bg = "rgba(0, 122, 204, 0.3)"
            edit_bg = "#3c3c3c"
            edit_text = "#cccccc"
        else:
            title_color = "#3b3b3b"
            hover_bg = "rgba(0, 0, 0, 0.05)"
            selected_bg = "rgba(0, 122, 204, 0.2)"
            edit_bg = "#f0f0f0"
            edit_text = "#3b3b3b"

        if not self._selected and not self._is_editing:
            self.title_label.setStyleSheet(f"""
                QLabel {{
                    color: {title_color};
                    font-size: 13px;
                    font-weight: normal;
                }}
            """)
            self.setStyleSheet(f"""
                QWidget#task_list_item {{
                    background-color: transparent;
                    border: none;
                    border-radius: 4px;
                }}
                QWidget#task_list_item:hover {{
                    background-color: {hover_bg};
                }}
            """)
        elif self._selected:
            self.title_label.setStyleSheet("""
                QLabel {
                    color: %s;
                    font-size: 13px;
                    font-weight: bold;
                }
            """ % ("#ffffff" if is_dark else "#1e1e1e"))
            self.setStyleSheet(f"""
                QWidget#task_list_item {{
                    background-color: {selected_bg};
                    border: none;
                    border-radius: 4px;
                }}
            """)
        elif self._is_editing:
            self.title_edit.setStyleSheet(f"""
                QLineEdit {{
                    background-color: {edit_bg};
                    border: 1px solid #4caf50;
                    border-radius: 4px;
                    color: {edit_text};
                    padding: 2px 6px;
                    font-size: 13px;
                }}
            """)
