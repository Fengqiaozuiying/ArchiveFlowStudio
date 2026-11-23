# src/gui/sidebar/task_list_item.py
"""
任务列表项 - 支持内联编辑 + 倒计时显示 + 状态点闪烁动画
"""

from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSizePolicy,
                               QGraphicsOpacityEffect)
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QEvent, QPoint
from PySide6.QtGui import QColor, QIcon, QKeyEvent

from ...models.enums import TaskStatus
from ...utils.constants import STATUS_BLINK_DIM_OPACITY, STATUS_BLINK_INTERVAL_MS
from ...utils.icon_loader import get_icon_loader

INDENT_WIDTH = 20


class TaskListItem(QWidget):
    """任务列表项 - 支持内联编辑"""

    clicked = Signal()
    right_clicked = Signal(QPoint)
    icon_clicked = Signal()
    edit_finish_requested = Signal()
    edit_focus_lost = Signal()
    edit_cancel_requested = Signal()
    icon_pause_clicked = Signal(str)
    icon_run_clicked = Signal(str)
    icon_stop_clicked = Signal(str)

    def __init__(self,
                 icon_name: str = "idle",
                 title: str = "",
                 status: str = "idle",
                 task_id: str = None,
                 is_home: bool = False,
                 is_settings: bool = False,
                 is_icon_clickable: bool = False,
                 is_top_item: bool = False,
                 show_status_dot: bool = True,
                 parent=None):
        super().__init__(parent)

        self.task_id = task_id
        self.is_home = is_home
        self.is_settings = is_settings
        self.is_top_item = is_top_item
        self._show_status_dot = show_status_dot
        self._indent = 0
        self._selected = False
        self._text_visible = True
        self._icon_size = 20
        self._status = TaskStatus.IDLE
        self._title = title
        self._is_editing = False
        self._is_dark = True

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._toggle_blink_dot)
        self._dot_blink_on = True
        self._dot_color = "#95a5a6"
        self._countdown_seconds = 0

        self._icon_blink_timer = QTimer(self)
        self._icon_blink_timer.timeout.connect(self._toggle_blink_icon)
        self._icon_blink_on = True
        self._icon_blink_effect = None
        self._current_pixmap = None

        self.setObjectName("task_list_item")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._setup_ui(icon_name, title, status)

    def _setup_ui(self, icon_name: str, title: str, status: str):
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
        layout.setSpacing(6)

        self.icon_label = QLabel()
        self.icon_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.icon_label.setFixedSize(self._icon_size, self._icon_size)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.mousePressEvent = self._on_icon_press
        layout.addWidget(self.icon_label)

        self.title_label = QLabel(title)
        self.title_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.title_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 13px;
                font-weight: normal;
            }
        """)
        layout.addWidget(self.title_label, stretch=1)

        self.title_edit = QLineEdit()
        self.title_edit.installEventFilter(self)
        self.title_edit.setVisible(False)
        self.title_edit.returnPressed.connect(self.edit_finish_requested.emit)
        self.title_edit.textChanged.connect(self._clear_error)
        layout.addWidget(self.title_edit)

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

        self.countdown_label = QLabel()
        self.countdown_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.countdown_label.setStyleSheet(
            "color: #3498db; font-size: 11px; font-weight: bold;")
        self.countdown_label.setFixedWidth(56)
        self.countdown_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.countdown_label.setVisible(False)
        layout.addWidget(self.countdown_label)

        self.status_dot = QLabel()
        self.status_dot.setAttribute(Qt.WA_TranslucentBackground, True)
        self.status_dot.setFixedWidth(12)
        self.status_dot.setAlignment(Qt.AlignCenter)
        self.status_dot.setStyleSheet("font-size: 12px;")
        if not self._show_status_dot:
            self.status_dot.setVisible(False)
        layout.addWidget(self.status_dot)

        self._apply_status(TaskStatus(status))

    # ------------------------------------------------------------------
    # 状态驱动渲染
    # ------------------------------------------------------------------

    def _apply_status(self, status: TaskStatus):
        self._status = status
        self._update_icon()
        self._update_dot_color()
        self._update_dot_blink()
        self._update_icon_blink()
        self._update_countdown()

    def _update_icon(self):
        loader = get_icon_loader()
        icon_state = self._status.sidebar_icon_state()

        if self.is_home:
            icon = loader.get_sidebar_icon("home", self._icon_size)
        elif self.is_settings:
            icon = loader.get_sidebar_icon("settings", self._icon_size)
        else:
            icon = loader.get_task_icon(icon_state, self._icon_size)

        if not icon.isNull():
            self._current_pixmap = icon.pixmap(self._icon_size,
                                               self._icon_size)
            self.icon_label.setPixmap(self._current_pixmap)
            self.icon_label.setText("")
            self.icon_label.setFixedWidth(self._icon_size)
        else:
            self._current_pixmap = None
            fallback_map = {
                "home": "🏠",
                "settings": "⚙️",
                "idle": "○",
                "countdown": "◐",
                "queued": "◉",
                "pending": "○",
                "running": "▶",
                "pausing": "▶",
                "wait_resume": "⏸",
                "stopping": "■",
                "completed": "✓",
                "failed": "✗",
                "interrupted": "■",
            }
            fallback = fallback_map.get(icon_state, "○")
            self.icon_label.setText(fallback)
            self.icon_label.setStyleSheet("font-size: 14px; color: #cccccc;")
            self.icon_label.setFixedWidth(20)

        clickable_states = ("idle", "countdown", "running", "pausing",
                            "wait_resume", "stopping", "completed", "failed",
                            "interrupted")
        if self.is_home or self.is_settings:
            self.icon_label.setCursor(Qt.ArrowCursor)
        elif self._status.sidebar_icon_state() in clickable_states:
            self.icon_label.setCursor(Qt.PointingHandCursor)
        else:
            self.icon_label.setCursor(Qt.ArrowCursor)

    def _update_dot_color(self):
        if self.is_home or self.is_settings or not self._show_status_dot:
            self.status_dot.setVisible(False)
            return
        self.status_dot.setVisible(True)
        self._dot_color = self._status.dot_color()
        self._dot_blink_on = True
        symbol = self._status.dot_symbol()
        self.status_dot.setText(symbol)
        self.status_dot.setStyleSheet(
            f"color: {self._dot_color}; font-size: 12px;")

    def _update_dot_blink(self):
        self._blink_timer.stop()
        self._dot_blink_on = True
        if self.is_home or self.is_settings or not self._show_status_dot:
            self.status_dot.setVisible(False)
            return
        self.status_dot.setVisible(True)
        symbol = self._status.dot_symbol()
        self.status_dot.setText(symbol)
        self.status_dot.setStyleSheet(
            f"color: {self._dot_color}; font-size: 12px;")

        blink_mode = self._status.dot_blink()
        if blink_mode == "fast":
            self._blink_timer.start(STATUS_BLINK_INTERVAL_MS)
        elif blink_mode == "slow":
            self._blink_timer.start(STATUS_BLINK_INTERVAL_MS * 2)

    def _update_icon_blink(self):
        self._icon_blink_timer.stop()
        self._icon_blink_on = True
        if self._icon_blink_effect is not None:
            self._icon_blink_effect.setOpacity(1.0)
            self.icon_label.setGraphicsEffect(None)
            self._icon_blink_effect = None
        if self.is_home or self.is_settings:
            return

        blink_mode = self._status.dot_blink()
        if blink_mode == "fast":
            self._start_icon_blink(STATUS_BLINK_INTERVAL_MS)
        elif blink_mode == "slow":
            self._start_icon_blink(STATUS_BLINK_INTERVAL_MS * 2)

    def _start_icon_blink(self, interval_ms: int):
        effect = QGraphicsOpacityEffect(self.icon_label)
        effect.setOpacity(1.0)
        self.icon_label.setGraphicsEffect(effect)
        self._icon_blink_effect = effect
        self._icon_blink_timer.start(interval_ms)

    @staticmethod
    def _hex_to_rgba(hex_color: str, alpha: float) -> str:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"rgba({r},{g},{b},{alpha})"

    def _toggle_blink_dot(self):
        self._dot_blink_on = not self._dot_blink_on
        if self.is_home or self.is_settings:
            return
        symbol = self._status.dot_symbol()
        if self._dot_blink_on:
            color = self._dot_color
        else:
            color = self._hex_to_rgba(
                self._dot_color, STATUS_BLINK_DIM_OPACITY)
        self.status_dot.setText(symbol)
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 12px;")

    def _toggle_blink_icon(self):
        if self._icon_blink_effect is None:
            return
        self._icon_blink_on = not self._icon_blink_on
        opacity = (1.0 if self._icon_blink_on else
                   STATUS_BLINK_DIM_OPACITY)
        self._icon_blink_effect.setOpacity(opacity)

    def _update_countdown(self):
        should_show = (self._status == TaskStatus.COUNTDOWN
                       and self._countdown_seconds > 0)
        self.countdown_label.setVisible(should_show and not self._is_editing
                                        and self._text_visible)
        if should_show:
            h = self._countdown_seconds // 3600
            m = (self._countdown_seconds % 3600) // 60
            s = self._countdown_seconds % 60
            self.countdown_label.setText(f"{h:02d}:{m:02d}:{s:02d}")

    def set_task_status(self, status: TaskStatus):
        self._apply_status(status)

    def set_countdown(self, seconds: int):
        self._countdown_seconds = max(0, seconds)
        self._update_countdown()

    # ------------------------------------------------------------------
    # 编辑 / 选中 / 主题 (原有)
    # ------------------------------------------------------------------

    def start_editing(self):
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
        self.countdown_label.setVisible(False)
        from ..theme import get_theme_manager
        from ...models.settings import ThemeColor
        from ...utils.theme_palette import palette_for
        theme_manager = get_theme_manager()
        colors = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors
        background = (colors["selection_soft"]
                      if theme_manager.current_theme_color != ThemeColor.NONE
                      else "rgba(0, 122, 204, 0.15)")
        self.setStyleSheet(f"""
            QWidget#task_list_item {{
                background-color: {background};
                border: none;
                border-radius: 4px;
            }}
        """)

    def finish_editing(self, name: str = None):
        self._finish_editing()

    def _finish_editing(self):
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
        self._update_countdown()
        self._update_dot_color()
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
        return self.title_edit.text()

    def show_edit_error(self, message: str):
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
        self.title_edit.setStyleSheet("")

    def eventFilter(self, watched, event):
        app = QApplication.instance()
        if app and event.type() == QEvent.MouseButtonPress:
            if not self._is_editing:
                return False
            click_pos = event.globalPosition().toPoint()
            local_pos = self.mapFromGlobal(click_pos)
            if not self.rect().contains(local_pos):
                self.edit_focus_lost.emit()
                return False
        if watched is self.title_edit and event.type() == QEvent.FocusOut:
            QTimer.singleShot(0, self._check_edit_focus)
        return False

    def _check_edit_focus(self):
        if not self._is_editing:
            return
        focus_widget = self.window().focusWidget()
        if focus_widget is self.confirm_btn:
            return
        if focus_widget is None or not self.isAncestorOf(focus_widget):
            self.edit_focus_lost.emit()

    def set_status(self, status: str, icon_name: str = None):
        self._apply_status(TaskStatus(status))

    def set_title(self, title: str):
        self._title = title
        self.title_label.setText(title)

    def _update_selected_style(self):
        if self._selected:
            from ..theme import get_theme_manager
            from ...models.settings import ThemeColor
            from ...utils.theme_palette import palette_for
            theme_manager = get_theme_manager()
            colors = palette_for(theme_manager.current_theme,
                                 theme_manager.current_theme_color).colors
            if theme_manager.current_theme_color != ThemeColor.NONE:
                background = colors["selection"]
                title_color = colors["selection_text"]
            else:
                background = ("rgba(0, 122, 204, 0.3)"
                              if self._is_dark else
                              "rgba(0, 122, 204, 0.2)")
                title_color = "#ffffff" if self._is_dark else "#1e1e1e"
            self.setStyleSheet(f"""
                QWidget#task_list_item {{
                    background-color: {background};
                    border: none;
                    border-radius: 4px;
                }}
            """)
            self.title_label.setStyleSheet(f"""
                QLabel {{
                    color: {title_color};
                    font-size: 13px;
                    font-weight: bold;
                }}
            """)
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
        self._selected = selected
        if not self._is_editing:
            self._update_selected_style()

    def set_text_visible(self, visible: bool):
        self._text_visible = visible
        if not self._is_editing:
            self.title_label.setVisible(visible)
        self._update_countdown()
        self._update_dot_color()

    def set_indent(self, level: int):
        self._indent = max(0, level)
        layout = self.layout()
        if layout:
            layout.setContentsMargins(10 + self._indent * INDENT_WIDTH, 4, 10,
                                      4)

    def refresh_icon(self):
        self._update_icon()

    def _on_icon_press(self, event):
        if event.button() == Qt.LeftButton:
            self.icon_clicked.emit()
            event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        elif event.button() == Qt.RightButton:
            self.right_clicked.emit(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def enterEvent(self, event):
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
        if event.key() == Qt.Key_Escape and self._is_editing:
            self._finish_editing()
        super().keyPressEvent(event)

    def _update_theme_style(self, is_dark: bool):
        self._is_dark = is_dark
        from ..theme import get_theme_manager
        from ...models.settings import ThemeColor
        from ...utils.theme_palette import palette_for
        theme_manager = get_theme_manager()
        has_accent = theme_manager.current_theme_color != ThemeColor.NONE
        colors = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors
        if is_dark:
            title_color = "#cccccc"
            hover_bg = "rgba(255, 255, 255, 0.05)"
            selected_bg = ("rgba(0, 122, 204, 0.3)" if not has_accent else
                           colors["selection"])
            edit_bg = "#3c3c3c"
            edit_text = "#cccccc"
        else:
            title_color = "#3b3b3b"
            hover_bg = "rgba(0, 0, 0, 0.05)"
            selected_bg = ("rgba(0, 122, 204, 0.2)" if not has_accent else
                           colors["selection"])
            edit_bg = "#f0f0f0"
            edit_text = "#3b3b3b"
        selected_text = (colors["selection_text"] if has_accent else
                         ("#ffffff" if is_dark else "#1e1e1e"))
        edit_border = colors["accent"]
        self.countdown_label.setStyleSheet(
            f"color: {colors['status_countdown']}; "
            "font-size: 11px; font-weight: bold;")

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
            """ % selected_text)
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
                    border: 1px solid {edit_border};
                    border-radius: 4px;
                    color: {edit_text};
                    padding: 2px 6px;
                    font-size: 13px;
                }}
            """)
