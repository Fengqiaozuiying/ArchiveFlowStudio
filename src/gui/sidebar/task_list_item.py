# src/gui/sidebar/task_list_item.py
"""
任务列表项 - 支持内联编辑 + 倒计时显示 + 状态点闪烁动画
"""

from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout,
                               QGridLayout, QLabel, QLineEdit, QPushButton,
                               QSizePolicy, QGraphicsOpacityEffect)
from PySide6.QtCore import Qt, Signal, QTimer, QEvent, QPoint
from PySide6.QtGui import QKeyEvent

from ...models.enums import TaskStatus
from ...utils.constants import STATUS_BLINK_DIM_OPACITY, STATUS_BLINK_INTERVAL_MS
from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_status_color

_IDLE_QSS = """
    QWidget#task_list_item {
        background-color: transparent;
        border: none;
        border-radius: 4px;
    }
    QWidget#task_list_item:hover {
        background-color: @overlay_hover@;
    }
"""

_SELECTED_QSS = """
    QWidget#task_list_item {
        background-color: @selection@;
        border: none;
        border-radius: 4px;
    }
"""

_TITLE_QSS = """
    QLabel {
        color: @text@;
        font-size: 13px;
        font-weight: normal;
    }
"""

_TITLE_SELECTED_QSS = """
    QLabel {
        color: @selection_text@;
        font-size: 13px;
        font-weight: bold;
    }
"""

_EDITING_QSS = """
    QWidget#task_list_item {
        background-color: @selection_soft@;
        border: none;
        border-radius: 4px;
    }
"""

_EDIT_QSS = """
    QLineEdit {
        background-color: @inset_surface@;
        border: 1px solid @accent@;
        border-radius: 4px;
        color: @text@;
        padding: 2px 6px;
        font-size: 13px;
    }
"""

_EDIT_ERROR_QSS = """
    QLineEdit {
        background-color: @inset_surface@;
        border: 1px solid @status_error@;
        border-radius: 4px;
        color: @text@;
        padding: 2px 6px;
        font-size: 13px;
    }
"""

_STATUS_INFO_QSS = "font-size: 11px; font-weight: bold;"

_FALLBACK_ICON_QSS = "font-size: 14px; color: @muted@;"

_CONFIRM_QSS = """
    QPushButton#task_confirm_button {
        background-color: transparent;
        border: none;
        color: @status_success@;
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
"""

_CANCEL_QSS = """
    QPushButton#task_cancel_button {
        background-color: transparent;
        border: none;
        color: @status_error@;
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
"""

from ..styles import apply_style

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
                 task_id: str | None = None,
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
        self._runtime_seconds = 0
        self._queue_position = 0

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._toggle_blink_dot)
        self._dot_blink_on = True
        self._dot_color = "#95a5a6"
        self._countdown_seconds = 0

        self._icon_blink_timer = QTimer(self)
        self._icon_blink_timer.timeout.connect(self._toggle_blink_icon)
        self._icon_blink_on = True
        self._icon_blink_effect = None

        self._runtime_timer = QTimer(self)
        self._runtime_timer.setInterval(1000)
        self._runtime_timer.timeout.connect(self._tick_runtime)

        self.setObjectName("task_list_item")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._setup_ui(icon_name, title, status)

    def _setup_ui(self, icon_name: str, title: str, status: str):
        height = 40 if self.is_top_item else 32
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        apply_style(self, _IDLE_QSS)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self._icon_container = QWidget()
        self._icon_container.setFixedSize(self._icon_size, self._icon_size)
        icon_layout = QGridLayout(self._icon_container)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setSpacing(0)

        self._ring_lbl = QLabel(self._icon_container)
        self._ring_lbl.setAttribute(Qt.WA_TranslucentBackground, True)
        self._ring_lbl.setAlignment(Qt.AlignCenter)
        self._ring_lbl.mousePressEvent = self._on_icon_press
        icon_layout.addWidget(self._ring_lbl, 0, 0)

        self._inner_lbl = QLabel(self._icon_container)
        self._inner_lbl.setAttribute(Qt.WA_TranslucentBackground, True)
        self._inner_lbl.setAlignment(Qt.AlignCenter)
        self._inner_lbl.mousePressEvent = self._on_icon_press
        icon_layout.addWidget(self._inner_lbl, 0, 0)

        layout.addWidget(self._icon_container)

        self.title_label = QLabel(title)
        self.title_label.setAttribute(Qt.WA_TranslucentBackground, True)
        apply_style(self.title_label, _TITLE_QSS)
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
        apply_style(self.confirm_btn, _CONFIRM_QSS)
        self.confirm_btn.setVisible(False)
        self.confirm_btn.clicked.connect(self.edit_finish_requested.emit)
        layout.addWidget(self.confirm_btn)

        self.cancel_btn = QPushButton("✗")
        self.cancel_btn.setObjectName("task_cancel_button")
        self.cancel_btn.setFixedSize(24, 24)
        self.cancel_btn.setFlat(True)
        apply_style(self.cancel_btn, _CANCEL_QSS)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.edit_cancel_requested.emit)
        layout.addWidget(self.cancel_btn)

        self.countdown_label = QLabel()
        self.countdown_label.setAttribute(Qt.WA_TranslucentBackground, True)
        apply_style(self.countdown_label, _STATUS_INFO_QSS)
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
        was_active = self._status.is_active()
        self._status = status
        if status.is_active():
            if not was_active:
                self._runtime_seconds = 0
            self._runtime_timer.start()
        else:
            self._runtime_timer.stop()
        self._update_icon()
        self._update_dot_color()
        self._update_dot_blink()
        self._update_icon_blink()
        self._update_status_info()

    def _update_icon(self):
        loader = get_icon_loader()
        icon_state = self._status.sidebar_icon_state()

        self._ring_lbl.clear()
        self._inner_lbl.clear()

        if self.is_home or self.is_settings:
            name = "home" if self.is_home else "settings"
            icon = loader.get_sidebar_icon(name, self._icon_size)
            if not icon.isNull():
                self._ring_lbl.setPixmap(icon.pixmap(self._icon_size,
                                                     self._icon_size))
            else:
                self._ring_lbl.setText("\U0001F3E0" if self.is_home else "\u2699")
                apply_style(self._ring_lbl, _FALLBACK_ICON_QSS)
        else:
            ring_pixmap, inner_pixmap = loader.get_task_icon_layers(
                icon_state, self._icon_size)
            if ring_pixmap is not None:
                self._ring_lbl.setPixmap(ring_pixmap)
            if inner_pixmap is not None:
                self._inner_lbl.setPixmap(inner_pixmap)

        clickable_states = ("idle", "countdown", "running", "pausing",
                            "wait_resume", "stopping", "completed", "failed",
                            "interrupted")
        if self.is_home or self.is_settings:
            cursor = Qt.ArrowCursor
        elif self._status.sidebar_icon_state() in clickable_states:
            cursor = Qt.PointingHandCursor
        else:
            cursor = Qt.ArrowCursor
        self._ring_lbl.setCursor(cursor)
        self._inner_lbl.setCursor(cursor)

    def _update_dot_color(self):
        if self.is_home or self.is_settings or not self._show_status_dot:
            self.status_dot.setVisible(False)
            return
        self.status_dot.setVisible(True)
        self._dot_color = current_status_color(self._status.value,
                                               self._status.dot_color())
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
            self._inner_lbl.setGraphicsEffect(None)
            self._icon_blink_effect = None
        if self.is_home or self.is_settings:
            return

        blink_mode = self._status.dot_blink()
        if blink_mode == "fast":
            self._start_icon_blink(STATUS_BLINK_INTERVAL_MS)
        elif blink_mode == "slow":
            self._start_icon_blink(STATUS_BLINK_INTERVAL_MS * 2)

    def _start_icon_blink(self, interval_ms: int):
        effect = QGraphicsOpacityEffect(self._inner_lbl)
        effect.setOpacity(1.0)
        self._inner_lbl.setGraphicsEffect(effect)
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
            color = self._hex_to_rgba(self._dot_color,
                                      STATUS_BLINK_DIM_OPACITY)
        self.status_dot.setText(symbol)
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 12px;")

    def _toggle_blink_icon(self):
        if self._icon_blink_effect is None:
            return
        self._icon_blink_on = not self._icon_blink_on
        opacity = (1.0 if self._icon_blink_on else STATUS_BLINK_DIM_OPACITY)
        self._icon_blink_effect.setOpacity(opacity)

    def _update_status_info(self):
        text = ""
        if (self._status == TaskStatus.COUNTDOWN
                and self._countdown_seconds > 0):
            hours, remainder = divmod(self._countdown_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        elif self._status == TaskStatus.QUEUED and self._queue_position > 0:
            text = f"#{self._queue_position}"
        elif self._status.is_active():
            hours, remainder = divmod(self._runtime_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

        self.countdown_label.setText(text)
        color = current_status_color(self._status.value,
                                     self._status.dot_color())
        self.countdown_label.setStyleSheet(
            f"color: {color}; {_STATUS_INFO_QSS}")
        self.countdown_label.setVisible(
            bool(text) and not self._is_editing and self._text_visible)

    def _tick_runtime(self):
        if not self._status.is_active():
            self._runtime_timer.stop()
            return
        self._runtime_seconds += 1
        self._update_status_info()

    def set_task_status(self, status: TaskStatus):
        self._apply_status(status)

    def set_countdown(self, seconds: int):
        self._countdown_seconds = max(0, seconds)
        self._update_status_info()

    def set_runtime_seconds(self, seconds: int):
        self._runtime_seconds = max(0, seconds)
        self._update_status_info()

    def set_queue_position(self, position: int):
        self._queue_position = max(0, position)
        self._update_status_info()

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
        apply_style(self, _EDITING_QSS)
        apply_style(self.title_edit, _EDIT_QSS)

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
        self._update_status_info()
        self._update_dot_color()
        self.title_edit.setStyleSheet("")
        self._update_selected_style()

    def get_edit_text(self) -> str:
        return self.title_edit.text()

    def show_edit_error(self, message: str):
        apply_style(self.title_edit, _EDIT_ERROR_QSS)
        self.title_edit.setFocus()

    def _clear_error(self):
        apply_style(self.title_edit, _EDIT_QSS)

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
            apply_style(self, _SELECTED_QSS)
            apply_style(self.title_label, _TITLE_SELECTED_QSS)
        else:
            apply_style(self, _IDLE_QSS)
            apply_style(self.title_label, _TITLE_QSS)

    def set_selected(self, selected: bool):
        self._selected = selected
        if not self._is_editing:
            self._update_selected_style()

    def set_text_visible(self, visible: bool):
        self._text_visible = visible
        if not self._is_editing:
            self.title_label.setVisible(visible)
        self._update_status_info()
        self._update_dot_color()

    def set_indent(self, level: int):
        self._indent = max(0, level)
        layout = self.layout()
        if layout:
            layout.setContentsMargins(10 + self._indent * INDENT_WIDTH, 4, 10,
                                      4)

    def refresh_icon(self):
        self._update_icon()
        self._update_status_info()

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

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape and self._is_editing:
            self._finish_editing()
        super().keyPressEvent(event)

    def _update_theme_style(self, is_dark: bool = None):
        """跟随主题刷新选中/标题颜色（is_dark 参数为兼容旧调用保留）。"""
        self._update_selected_style()
