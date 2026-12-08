from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QSizePolicy
from PySide6.QtCore import Qt, Signal, QPoint, QTimer, QEvent
from PySide6.QtGui import QPainter, QPolygon, QColor, QIcon, QAction

from ...models.enums import TaskStatus
from ...models.group import (SORT_MODE_CREATED, SORT_MODE_NAME,
                             SORT_MODE_STATUS)
from ...utils.constants import STATUS_BLINK_INTERVAL_MS
from ...utils.theme_palette import current_colors, current_status_color
from ..styles import apply_style
from ..widgets.rounded_menu import RoundedMenu

_SELECTED_QSS = """
    QWidget#task_group_item {
        background-color: @selection@;
        border: none;
        border-radius: 4px;
    }
"""

_IDLE_QSS = """
    QWidget#task_group_item {
        background-color: transparent;
        border: none;
        border-radius: 4px;
    }
    QWidget#task_group_item:hover {
        background-color: @overlay_hover@;
    }
"""

_NAME_QSS = """
    QLabel {
        color: @text@;
        font-size: 13px;
        font-weight: bold;
    }
"""

_NAME_SELECTED_QSS = """
    QLabel {
        color: @selection_text@;
        font-size: 13px;
        font-weight: bold;
    }
"""

_SUMMARY_QSS = "color: @muted@; font-size: 12px; font-weight: bold;"

COLLAPSE_ICON_SIZE = 14
INDENT_WIDTH = COLLAPSE_ICON_SIZE + 6

DOT_SIZE = 12
DOT_SPACING = 3
MAX_DOTS = 10
PAGE_SIZE = MAX_DOTS
DOTS_AREA_WIDTH = (DOT_SIZE + DOT_SPACING) * PAGE_SIZE - DOT_SPACING
PAGER_WIDTH = 22
NAME_MIN_WIDTH = 24

STATUS_ORDER = [
    "#27ae60",
    "#f39c12",
    "#f1c40f",
    "#e67e22",
    "#3498db",
    "#95a5a6",
    "#e74c3c",
    "#5eaa83",
]

_STATUS_DETAIL_ORDER = [
    TaskStatus.RUNNING,
    TaskStatus.PAUSING,
    TaskStatus.STOPPING,
    TaskStatus.PENDING,
    TaskStatus.QUEUED,
    TaskStatus.WAITING_RESUME,
    TaskStatus.COUNTDOWN,
    TaskStatus.COMPLETED,
    TaskStatus.IDLE,
    TaskStatus.FAILED,
    TaskStatus.INTERRUPTED,
]


def _make_arrow_icon(collapsed: bool,
                     size: int = COLLAPSE_ICON_SIZE,
                     color: str | None = None) -> QIcon:
    from PySide6.QtGui import QPixmap
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color) if color else QColor("#cccccc"))

    cx = size / 2
    cy = size / 2
    r = size * 0.35

    if collapsed:
        tri = QPolygon([
            QPoint(int(cx - r * 0.6), int(cy - r)),
            QPoint(int(cx + r * 0.6), int(cy)),
            QPoint(int(cx - r * 0.6), int(cy + r)),
        ])
    else:
        tri = QPolygon([
            QPoint(int(cx - r), int(cy - r * 0.6)),
            QPoint(int(cx + r), int(cy - r * 0.6)),
            QPoint(int(cx), int(cy + r * 0.6)),
        ])
    painter.drawPolygon(tri)
    painter.end()
    return QIcon(pixmap)


class TaskGroupItem(QWidget):
    clicked = Signal(str)
    double_clicked = Signal(str)
    right_clicked = Signal(str, QPoint)
    rename_requested = Signal(str)
    new_task_requested = Signal(str)
    start_loop_requested = Signal(str)
    stop_loop_requested = Signal(str)
    new_group_requested = Signal()
    delete_requested = Signal(str)
    move_up_requested = Signal(str)
    move_down_requested = Signal(str)
    sort_requested = Signal(str, str)
    export_group_requested = Signal(str)
    import_config_requested = Signal(str)

    def __init__(self,
                 group_id: str,
                 name: str,
                 collapsed: bool = False,
                 is_default: bool = False,
                 parent=None):
        super().__init__(parent)
        self.group_id = group_id
        self._name = name
        self._collapsed = collapsed
        self._is_default = is_default
        self._selected = False
        self._status_dots = []
        self._all_statuses = []
        self._hovered = False
        self._summary_hovered = False
        self._summary_blink_on = True
        self._current_page = 0
        self._index = 0
        self._group_count = 1

        self.setObjectName("task_group_item")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self._setup_ui()

    def _setup_ui(self):
        apply_style(self, _IDLE_QSS)

        self._root_layout = QHBoxLayout(self)
        self._root_layout.setContentsMargins(6, 2, 6, 2)
        self._root_layout.setSpacing(4)

        self.arrow_label = QLabel()
        self.arrow_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.arrow_label.setAlignment(Qt.AlignCenter)
        self.arrow_label.setFixedSize(COLLAPSE_ICON_SIZE + 4,
                                      COLLAPSE_ICON_SIZE + 4)
        self._refresh_arrow()
        self._root_layout.addWidget(self.arrow_label)

        self.name_label = QLabel(self._name)
        self.name_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.name_label.setMinimumWidth(NAME_MIN_WIDTH)
        self.name_label.setWordWrap(False)
        apply_style(self.name_label, _NAME_QSS)
        self._root_layout.addWidget(self.name_label, 1)

        self.dots_container = QWidget()
        self.dots_container.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.dots_container.installEventFilter(self)
        self.dots_layout = QHBoxLayout(self.dots_container)
        self.dots_layout.setContentsMargins(0, 0, 0, 0)
        self.dots_layout.setSpacing(DOT_SPACING)
        self.dots_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._root_layout.addWidget(self.dots_container)

        self.summary_label = QLabel()
        self.summary_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.summary_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        apply_style(self.summary_label, _SUMMARY_QSS)
        self.summary_label.setVisible(False)
        self.summary_label.installEventFilter(self)
        self._root_layout.addWidget(self.summary_label)

        self._summary_blink_timer = QTimer(self)
        self._summary_blink_timer.timeout.connect(self._toggle_summary_blink)

    def _refresh_arrow(self):
        icon = _make_arrow_icon(self._collapsed,
                                color=current_colors()["muted"])
        self.arrow_label.setPixmap(
            icon.pixmap(COLLAPSE_ICON_SIZE, COLLAPSE_ICON_SIZE))

    def set_name(self, name: str):
        self._name = name
        self.name_label.setText(name)

    def set_position(self, index: int, group_count: int):
        self._index = max(0, index)
        self._group_count = max(1, group_count)

    def set_collapsed(self, collapsed: bool):
        self._collapsed = collapsed
        self._refresh_arrow()
        self._rebuild_dots()

    def is_collapsed(self) -> bool:
        return self._collapsed

    def set_status_dots(self, statuses: list):
        self._all_statuses = list(statuses)
        self._rebuild_dots()

    def _rebuild_dots(self):
        self._clear_dots()
        self.dots_container.setVisible(True)
        self.summary_label.setVisible(False)

        if not self._all_statuses:
            self.dots_container.setVisible(False)
            return

        if self._collapsed:
            self._build_dots_collapsed()
        else:
            self._build_summary_expanded()

    def _clear_dots(self):
        for entry in self._status_dots:
            if entry["timer"]:
                entry["timer"].stop()
                entry["timer"].deleteLater()
            entry["label"].deleteLater()
        self._status_dots = []

    def _build_dots_collapsed(self):
        total = len(self._all_statuses)

        if total <= PAGE_SIZE:
            indices = list(range(total))
            pager_text = None
        else:
            if self._hovered:
                max_page = (total - 1) // PAGE_SIZE
                page = max(0, min(self._current_page, max_page))
                self._current_page = page
            else:
                page = 0
            start = page * PAGE_SIZE
            end = min(start + PAGE_SIZE, total)
            indices = list(range(start, end))

            if self._hovered:
                pager_text = f"P{page + 1}"
            else:
                pager_text = "++"

        for idx in indices:
            status = self._all_statuses[idx]
            color = current_status_color(status.value, status.dot_color())
            blink_mode = status.dot_blink()

            lbl = QLabel("●")
            lbl.setAttribute(Qt.WA_TranslucentBackground, True)
            lbl.setFixedWidth(DOT_SIZE)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(f"color: {color}; font-size: 10px;")
            self.dots_layout.addWidget(lbl)

            entry = {
                "label": lbl,
                "color": color,
                "blink_on": True,
                "timer": None,
            }

            if blink_mode != "none":
                timer = QTimer(self)
                timer.timeout.connect(lambda e=entry: self._toggle_dot(e))
                interval = (STATUS_BLINK_INTERVAL_MS if blink_mode == "fast"
                            else STATUS_BLINK_INTERVAL_MS * 2)
                timer.start(interval)
                entry["timer"] = timer

            self._status_dots.append(entry)

        if pager_text is not None:
            lbl = QLabel(pager_text)
            lbl.setAttribute(Qt.WA_TranslucentBackground, True)
            lbl.setFixedWidth(PAGER_WIDTH)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "color: #888888; font-size: 10px; font-weight: bold;")
            self.dots_layout.addWidget(lbl)
            self._status_dots.append({
                "label": lbl,
                "color": "#888888",
                "blink_on": True,
                "timer": None,
            })

    def _build_summary_expanded(self):
        self.dots_container.setVisible(False)
        self.summary_label.setVisible(True)
        self._summary_blink_timer.stop()

        if self._summary_hovered:
            self._render_summary_detail()
        else:
            self._render_summary_simple()

    def _render_summary_simple(self):
        color_counts = {}
        for status in self._all_statuses:
            c = current_status_color(status.value, status.dot_color())
            color_counts[c] = color_counts.get(c, 0) + 1

        parts = []
        status_order = [
            current_status_color("countdown", "#3498db")
            if color == "#3498db" else color
            for color in STATUS_ORDER
        ]
        for color in status_order:
            count = color_counts.get(color, 0)
            if count > 0:
                parts.append(f'<span style="color:{color};">●</span>{count}')

        if parts:
            self.summary_label.setText(" ".join(parts))
        else:
            self.summary_label.setText("")

    def _render_summary_detail(self):
        status_counts = {}
        for status in self._all_statuses:
            status_counts[status] = status_counts.get(status, 0) + 1

        parts = []
        for st in _STATUS_DETAIL_ORDER:
            count = status_counts.get(st, 0)
            if count > 0:
                color = current_status_color(st.value, st.dot_color())
                blink = st.dot_blink()
                name = st.display_name()

                if blink != "none":
                    if self._summary_blink_on:
                        dot_html = f'<span style="color:{color};">●</span>'
                    else:
                        dot_html = f'<span style="color:{self._hex_to_rgba(color, 0.15)};">●</span>'
                else:
                    dot_html = f'<span style="color:{color};">●</span>'
                parts.append(f'{dot_html}{name}×{count}')

        if parts:
            self.summary_label.setText("  ".join(parts))
        else:
            self.summary_label.setText("")

        if any(st.dot_blink() != "none" and status_counts.get(st, 0) > 0
               for st in _STATUS_DETAIL_ORDER):
            self._summary_blink_timer.start(STATUS_BLINK_INTERVAL_MS)

    def _toggle_summary_blink(self):
        self._summary_blink_on = not self._summary_blink_on
        if self._summary_hovered:
            self._render_summary_detail()

    def eventFilter(self, obj, event):
        if obj == self.dots_container:
            if event.type() == QEvent.Enter:
                if not self._hovered:
                    self._hovered = True
                    self._rebuild_dots()
            elif event.type() == QEvent.Leave:
                if self._hovered:
                    self._hovered = False
                    self._current_page = 0
                    self._rebuild_dots()
        elif obj == self.summary_label:
            if event.type() == QEvent.Enter:
                if not self._summary_hovered:
                    self._summary_hovered = True
                    self._summary_blink_on = True
                    self._build_summary_expanded()
            elif event.type() == QEvent.Leave:
                if self._summary_hovered:
                    self._summary_hovered = False
                    self._summary_blink_timer.stop()
                    self._build_summary_expanded()
        return super().eventFilter(obj, event)

    @staticmethod
    def _hex_to_rgba(hex_color: str, alpha: float) -> str:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"rgba({r},{g},{b},{alpha})"

    def _toggle_dot(self, entry: dict):
        entry["blink_on"] = not entry["blink_on"]
        c = entry["color"] if entry["blink_on"] else self._hex_to_rgba(
            entry["color"], 0.15)
        entry["label"].setStyleSheet(f"color: {c}; font-size: 10px;")

    def set_selected(self, selected: bool):
        self._selected = selected
        self._refresh_style()

    def _refresh_style(self):
        apply_style(self, _SELECTED_QSS if self._selected else _IDLE_QSS)
        apply_style(self.name_label,
                    _NAME_SELECTED_QSS if self._selected else _NAME_QSS)

    def _update_theme_style(self, is_dark: bool = None):
        """跟随主题刷新颜色（is_dark 参数为兼容旧调用保留）。"""
        self._refresh_style()
        self._refresh_arrow()
        apply_style(self.summary_label, _SUMMARY_QSS)

    # ------------ 鼠标事件 ------------

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.group_id)
            event.accept()
        elif event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit(self.group_id)
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event):
        if not self._collapsed or not self._hovered:
            super().wheelEvent(event)
            return
        total = len(self._all_statuses)
        if total <= PAGE_SIZE:
            super().wheelEvent(event)
            return
        max_page = (total - 1) // PAGE_SIZE
        delta = event.angleDelta().y()
        if delta < 0:
            self._current_page = min(self._current_page + 1, max_page)
        elif delta > 0:
            self._current_page = max(self._current_page - 1, 0)
        self._rebuild_dots()
        event.accept()

    def _show_context_menu(self, global_pos: QPoint):
        menu = RoundedMenu(parent=self.window())
        menu.setAttribute(Qt.WA_TranslucentBackground, False)

        # 第一组：循环控制
        act_start_loop = QAction(self.tr("开始循环组"), menu)
        act_start_loop.triggered.connect(
            lambda: self.start_loop_requested.emit(self.group_id))
        menu.addAction(act_start_loop)

        act_stop_loop = QAction(self.tr("停止循环组"), menu)
        act_stop_loop.triggered.connect(
            lambda: self.stop_loop_requested.emit(self.group_id))
        menu.addAction(act_stop_loop)

        menu.addSeparator()

        # 第二组：移动与组内排序
        act_move_up = QAction(self.tr("上移一组"), menu)
        act_move_up.setEnabled(self._index > 0)
        act_move_up.triggered.connect(
            lambda: self.move_up_requested.emit(self.group_id))
        menu.addAction(act_move_up)

        act_move_down = QAction(self.tr("下移一组"), menu)
        act_move_down.setEnabled(self._index < self._group_count - 1)
        act_move_down.triggered.connect(
            lambda: self.move_down_requested.emit(self.group_id))
        menu.addAction(act_move_down)

        sort_menu = RoundedMenu(self.tr("组内排序"), menu)
        sort_menu.setAttribute(Qt.WA_TranslucentBackground, False)
        menu.addMenu(sort_menu)
        sort_options = [
            (SORT_MODE_NAME, self.tr("按任务名")),
            (SORT_MODE_CREATED, self.tr("按创建时间")),
            (SORT_MODE_STATUS, self.tr("按状态")),
        ]
        for mode, label in sort_options:
            act = QAction(label, sort_menu)
            act.triggered.connect(lambda _checked, _mode=mode: self.
                                  sort_requested.emit(self.group_id, _mode))
            sort_menu.addAction(act)

        menu.addSeparator()

        # 第三组：重命名 / 新建任务 / 新建组 / 删除
        if not self._is_default:
            act_rename = QAction(self.tr("重命名组"), menu)
            act_rename.triggered.connect(
                lambda: self.rename_requested.emit(self.group_id))
            menu.addAction(act_rename)

        act_new_task = QAction(self.tr("组内创建任务"), menu)
        act_new_task.triggered.connect(
            lambda: self.new_task_requested.emit(self.group_id))
        menu.addAction(act_new_task)

        act_new_group = QAction(self.tr("在下方创建新组"), menu)
        act_new_group.triggered.connect(
            lambda: self.new_group_requested.emit())
        menu.addAction(act_new_group)

        if not self._is_default:
            act_delete = QAction(self.tr("删除组"), menu)
            act_delete.triggered.connect(
                lambda: self.delete_requested.emit(self.group_id))
            menu.addAction(act_delete)

        menu.addSeparator()

        # 第四组：导入 / 导出
        act_export_group = QAction(self.tr("导出分组"), menu)
        act_export_group.triggered.connect(
            lambda: self.export_group_requested.emit(self.group_id))
        menu.addAction(act_export_group)

        act_import_config = QAction(self.tr("导入配置..."), menu)
        act_import_config.triggered.connect(
            lambda: self.import_config_requested.emit(self.group_id))
        menu.addAction(act_import_config)

        self.right_clicked.emit(self.group_id, global_pos)
        menu.exec(global_pos)
