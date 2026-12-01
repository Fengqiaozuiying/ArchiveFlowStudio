# src/gui/content/overview_tab.py
"""
总览页 - 任务总览 + 活跃任务
"""

import html
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QFrame, QGridLayout, QScrollArea, QProgressBar,
                               QGraphicsOpacityEffect)
from PySide6.QtCore import Qt, QEvent, Signal, QTimer, QRectF
from PySide6.QtGui import QPainter, QMouseEvent, QPixmap, QTextDocumentFragment
from PySide6.QtSvg import QSvgRenderer

from ...controllers.task_controller import TaskController
from ...controllers.task_group_manager import STATUS_SORT_ORDER
from ...models.enums import TaskStatus
from ...models.settings import ThemeMode, OverviewSortMode
from ...gui.theme import get_theme_manager
from ...utils.constants import (STATUS_BLINK_INTERVAL_MS,
                                STATUS_BLINK_DIM_OPACITY)
from ...utils.path_utils import get_icons_dir
from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_colors

_LOGO_SCALE = 0.75
_LOGO_OPACITY = 0.10


def _is_dark() -> bool:
    return get_theme_manager().current_theme.is_dark


_STAT_CARD_QSS = {
    False:
    """
        QFrame#stat_card {
            background-color: white;
            border: 1px solid #e0e0e0;
            border-radius: 10px;
        }
    """,
    True:
    """
        QFrame#stat_card {
            background-color: #2a2a2e;
            border: 1px solid #3a3a40;
            border-radius: 10px;
        }
    """,
}

_TASK_ROW_QSS = {
    False:
    """
        QFrame#task_row {
            background-color: transparent;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
        }
        QFrame#task_row:hover {
            border-color: #3498db;
        }
    """,
    True:
    """
        QFrame#task_row {
            background-color: transparent;
            border: 1px solid #3a3a40;
            border-radius: 8px;
        }
        QFrame#task_row:hover {
            border-color: #5aa9e6;
        }
    """,
}


def _progress_qss(dark: bool, chunk_color: str) -> str:
    """按主题与状态色生成进度条样式。"""
    track = "#3c3c3c" if dark else "#d9d9d9"
    return f"""
        QProgressBar {{
            border: none;
            background: {track};
            border-radius: 3px;
        }}
        QProgressBar::chunk {{
            background: {chunk_color};
            border-radius: 3px;
        }}
    """


def _task_progress_percent(task) -> float:
    """任务进度百分比：模块口径优先，缺失时回退文件夹口径。"""
    total = task.current_run_total_modules or task.total_folders or 0
    done = task.current_run_modules_done or task.processed_folders or 0
    if total > 0:
        return min(100.0, (done / total) * 100)
    return 0.0


def _task_progress_count(task) -> tuple:
    """返回 (当前处理文件数量, 总文件数量)，以文件夹为统计口径。"""
    total = task.total_folders or 0
    done = task.processed_folders or 0
    return int(done), int(total)


def _looks_like_html(text: str) -> bool:
    return "<span" in text.lower() or "<br" in text.lower()


def status_progress_color(status) -> str:
    if status is None:
        return "#95a5a6"
    return status.progress_bar_color()


class _StatCard(QFrame):
    """统计卡片"""

    def __init__(self,
                 title: str,
                 value: str,
                 color: str = "#2c3e50",
                 icon: str = "",
                 icon_path: str = "",
                 parent=None):
        super().__init__(parent)
        self.setObjectName("stat_card")
        self._color = color
        self._icon_path = icon_path
        self._has_icon = bool(icon or icon_path)

        self._build_ui(title, value, icon)
        self._apply_theme_style()

        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _build_ui(self, title: str, value: str, icon: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(6)

        if self._icon_path:
            self._icon_lbl = QLabel()
            self._icon_lbl.setFixedSize(20, 20)
            top.addWidget(self._icon_lbl)
        elif icon:
            self._icon_lbl = QLabel(icon)
            top.addWidget(self._icon_lbl)

        self._title_lbl = QLabel(title)
        top.addWidget(self._title_lbl)
        top.addStretch()
        layout.addLayout(top)

        self._value_label = QLabel(value)
        layout.addWidget(self._value_label)

    def _apply_theme_style(self):
        dark = _is_dark()
        self.setStyleSheet(_STAT_CARD_QSS[dark])
        title_color = "#aaaaaa" if dark else "#888888"
        text_color = "#e8e8e8" if dark else self._color
        icon_color = "#aaaaaa" if dark else "#888888"
        if self._has_icon:
            if self._icon_path:
                self._icon_lbl.setStyleSheet("background: transparent;")
                loader = get_icon_loader()
                icon = loader.get_colored_icon(self._icon_path, icon_color, 20)
                self._icon_lbl.setPixmap(icon.pixmap(20, 20))
            else:
                self._icon_lbl.setStyleSheet(
                    f"font-size:20px; background: transparent; color: {icon_color};"
                )
        self._title_lbl.setStyleSheet(f"""
            QLabel {{
                font-size: 12px;
                color: {title_color};
                font-weight: 500;
                background: transparent;
            }}
        """)
        self._value_label.setStyleSheet(f"""
            QLabel {{
                font-size: 28px;
                font-weight: bold;
                color: {text_color};
                background: transparent;
            }}
        """)

    def _on_theme_changed(self, theme):
        self._apply_theme_style()

    def set_value(self, value: str):
        self._value_label.setText(value)


class _TaskRow(QFrame):
    """任务行卡片（按 task_id 复用，不重建）"""

    clicked = Signal(str)

    def __init__(self, task_id: str, parent=None):
        super().__init__(parent)
        self._task_id = task_id
        self.setObjectName("task_row")

        self._icon_size = 20
        self._ring_pixmap = None
        self._inner_pixmap = None
        self._icon_blink_on = True
        self._icon_blink_effect = None
        self._prev_status = None

        self._task_name = ""
        self._group_name = ""
        self._current_folder = ""
        self._current_module = ""

        self._icon_blink_timer = QTimer(self)
        self._icon_blink_timer.timeout.connect(self._toggle_blink_icon)

        self._build_ui()
        self._apply_theme_style()

        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    @property
    def task_id(self) -> str:
        return self._task_id

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        self._icon_container = QWidget()
        self._icon_container.setFixedSize(self._icon_size, self._icon_size)
        icon_layout = QGridLayout(self._icon_container)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setSpacing(0)

        self._ring_lbl = QLabel(self._icon_container)
        self._ring_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._ring_lbl.setAttribute(Qt.WA_TranslucentBackground)
        self._ring_lbl.setAlignment(Qt.AlignCenter)
        icon_layout.addWidget(self._ring_lbl, 0, 0)

        self._inner_lbl = QLabel(self._icon_container)
        self._inner_lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._inner_lbl.setAttribute(Qt.WA_TranslucentBackground)
        self._inner_lbl.setAlignment(Qt.AlignCenter)
        icon_layout.addWidget(self._inner_lbl, 0, 0)

        layout.addWidget(self._icon_container)

        left = QVBoxLayout()
        left.setSpacing(2)
        self._name = QLabel()
        self._name.setAttribute(Qt.WA_TransparentForMouseEvents)
        left.addWidget(self._name)

        self._sub = QLabel()
        self._sub.setWordWrap(False)
        self._sub.setAttribute(Qt.WA_TransparentForMouseEvents)
        left.addWidget(self._sub)
        layout.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(2)

        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self._status = QLabel()
        self._status.setAttribute(Qt.WA_TransparentForMouseEvents)
        status_row.addWidget(self._status)

        status_row.addStretch()

        self._file_count = QLabel()
        self._file_count.setAttribute(Qt.WA_TransparentForMouseEvents)
        status_row.addWidget(self._file_count)
        right.addLayout(status_row)

        self._progress = QProgressBar()
        self._progress.setFixedSize(120, 6)
        self._progress.setRange(0, 100)
        self._progress.setTextVisible(False)
        self._progress.setAttribute(Qt.WA_TransparentForMouseEvents)
        right.addWidget(self._progress, 0, Qt.AlignRight)
        layout.addLayout(right)

    def _apply_theme_style(self):
        dark = _is_dark()
        self._dark = dark
        theme_manager = get_theme_manager()
        accent = current_colors()["accent"]
        row_style = _TASK_ROW_QSS[dark].replace("#3498db", accent).replace(
            "#5aa9e6", accent)
        self.setStyleSheet(row_style)
        self._name_color = "#e0e0e0" if dark else "#2c3e50"
        self._sub_color = "#888888" if dark else "#999999"
        self._group_color = accent
        self._name.setTextFormat(Qt.RichText)
        self._name.setStyleSheet("""
            QLabel { background: transparent; }
        """)
        self._sub.setStyleSheet(f"""
            QLabel {{ font-size: 11px; color: {self._sub_color}; background: transparent; }}
        """)
        self._status.setStyleSheet(f"""
            QLabel {{ font-size: 12px; font-weight: 600; background: transparent; }}
        """)
        self._file_count.setStyleSheet(f"""
            QLabel {{ font-size: 10px; color: {self._sub_color}; background: transparent; }}
        """)
        self._progress.setStyleSheet(
            _progress_qss(dark, status_progress_color(self._prev_status)))
        self._render_name()

    def _on_theme_changed(self, theme):
        self._apply_theme_style()
        if self._prev_status is not None:
            self._refresh_icon(self._prev_status)

    def _refresh_icon(self, status: TaskStatus):
        loader = get_icon_loader()
        ring_pixmap, inner_pixmap = loader.get_task_icon_layers(
            status.value, self._icon_size)
        self._ring_pixmap = ring_pixmap
        self._inner_pixmap = inner_pixmap
        if ring_pixmap:
            self._ring_lbl.setPixmap(ring_pixmap)
        else:
            self._ring_lbl.clear()
        if inner_pixmap:
            self._inner_lbl.setPixmap(inner_pixmap)
        else:
            self._inner_lbl.clear()

        self._icon_blink_timer.stop()
        self._icon_blink_on = True
        if self._icon_blink_effect is not None:
            self._icon_blink_effect.setOpacity(1.0)
            self._inner_lbl.setGraphicsEffect(None)
            self._icon_blink_effect = None

        blink_mode = status.dot_blink()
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

    def _toggle_blink_icon(self):
        if self._icon_blink_effect is None:
            return
        self._icon_blink_on = not self._icon_blink_on
        opacity = 1.0 if self._icon_blink_on else STATUS_BLINK_DIM_OPACITY
        self._icon_blink_effect.setOpacity(opacity)

    def _build_folder_module_text(self) -> str:
        """拼接当前执行的文件夹与模块名称。"""
        folder = (self._current_folder or "").strip()
        module = (self._current_module or "").strip()
        if folder and module:
            return f"{folder} · {module}"
        return folder or module

    def _render_name(self):
        """以富文本渲染：任务名 + 任务组 + 当前文件夹/模块。"""
        parts = [
            f'<span style="font-size:14px; font-weight:bold; '
            f'color:{self._name_color};">{html.escape(self._task_name)}</span>'
        ]
        if self._group_name:
            parts.append(
                f'<span style="font-size:11px; color:{self._group_color};">'
                f'&nbsp;&nbsp;&nbsp;&nbsp;{html.escape(self._group_name)}</span>'
            )
        folder_module = self._build_folder_module_text()
        if folder_module:
            parts.append(
                f'<span style="font-size:11px; color:{self._sub_color};">'
                f'&nbsp;&nbsp;&nbsp;&nbsp;{html.escape(folder_module)}</span>')
        self._name.setText("".join(parts))

    def update_info(self,
                    task_name: str,
                    status: TaskStatus,
                    countdown: int = 0,
                    progress: float = 0,
                    current_folder: str = "",
                    current_module: str = "",
                    group_name: str = "",
                    file_count: str = "",
                    tick_message: str = ""):
        self._task_name = task_name
        self._group_name = group_name
        self._current_folder = current_folder
        self._current_module = current_module
        self._render_name()

        if status != self._prev_status:
            self._refresh_icon(status)
            self._prev_status = status

        dot_color = status.dot_color()
        self._status.setText(status.display_name())
        self._status.setStyleSheet(
            f"font-size:12px; font-weight:600; background: transparent; color: {dot_color};"
        )

        countdown_text = ""
        if status == TaskStatus.COUNTDOWN and countdown > 0:
            h = countdown // 3600
            m = (countdown % 3600) // 60
            s = countdown % 60
            if h > 0:
                countdown_text = f"倒计时 {h:02d}:{m:02d}:{s:02d}"
            elif m > 0:
                countdown_text = f"倒计时 {m:02d}:{s:02d}"
            else:
                countdown_text = f"倒计时 {s}s"

        if tick_message and _looks_like_html(tick_message):
            # GUI 模式 tick 帧是带色块进度条的 HTML, 总览页保留富文本渲染,
            # 避免色块被转纯文本后丢失。
            self._sub.setTextFormat(Qt.RichText)
            prefix = (html.escape(countdown_text) +
                      " | " if countdown_text else "")
            self._sub.setText(prefix + tick_message)
        else:
            self._sub.setTextFormat(Qt.PlainText)
            sub_parts = []
            if countdown_text:
                sub_parts.append(countdown_text)
            if tick_message:
                plain = QTextDocumentFragment.fromHtml(
                    tick_message).toPlainText()
                sub_parts.append(plain[:60])
            self._sub.setText(" | ".join(sub_parts) if sub_parts else "")

        self._file_count.setText(file_count)
        self._file_count.setVisible(bool(file_count))

        self._progress.setValue(int(progress))
        self._progress.setStyleSheet(
            _progress_qss(self._dark, status.progress_bar_color()))
        self._progress.setVisible(status.is_active()
                                  or status == TaskStatus.COUNTDOWN)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        self.clicked.emit(self._task_id)
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        event.accept()


class OverviewTab(QWidget):
    """总览页"""

    open_task_requested = Signal(str)

    def __init__(self,
                 task_controller: TaskController,
                 parent=None,
                 bg_logo_path: Optional[Path] = None):
        super().__init__(parent)

        self.task_controller = task_controller
        self._rows: dict[str, _TaskRow] = {}
        self._bg_logo_renderer = None
        self._bg_logo_path = bg_logo_path
        self._tick_messages: dict[str, str] = {}
        self._countdown_remaining: dict[str, int] = {}
        self._setup_ui()
        self._load_bg_logo()
        self._refresh()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(1000)

        task_controller.task_added.connect(self._refresh)
        task_controller.task_removed.connect(self._refresh)
        task_controller.task_status_changed.connect(self._refresh)
        task_controller.task_updates_ready.connect(
            self._on_task_updates_ready)
        task_controller.countdown_tick.connect(self._on_countdown_tick)
        task_controller.task_tick_message.connect(self._on_tick_message)

        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _on_task_updates_ready(self, updates: dict):
        relevant_changes = {"progress", "module_progress", "task_info"}
        if any(entry["changes"].intersection(relevant_changes)
               for entry in updates.values()):
            self._refresh()

    def _on_countdown_tick(self, task_id: str, remaining: int):
        self._countdown_remaining[task_id] = remaining
        if remaining <= 0:
            self._countdown_remaining.pop(task_id, None)
        self._refresh()

    def _on_tick_message(self,
                         task_id: str,
                         msg_type: str,
                         text: str,
                         color: str = ""):
        if msg_type == 'stop':
            self._tick_messages.pop(task_id, None)
        elif msg_type in ('tick', 'static'):
            self._tick_messages[task_id] = text
        self._refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 32, 40, 32)
        layout.setSpacing(20)

        self._title = QLabel(self.tr("任务总览"))
        layout.addWidget(self._title)

        cards_layout = QGridLayout()
        cards_layout.setHorizontalSpacing(14)
        cards_layout.setVerticalSpacing(14)

        self._card_total = _StatCard(self.tr("总任务数"),
                                     "0",
                                     "#2c3e50",
                                     icon_path="content/home_total.svg")
        self._card_running = _StatCard(self.tr("运行中"),
                                       "0",
                                       "#27ae60",
                                       icon_path="content/home_running.svg")
        self._card_countdown = _StatCard(self.tr("倒计时中"),
                                         "0",
                                         "#3498db",
                                         icon_path="content/home_sheduled.svg")
        self._card_idle = _StatCard(self.tr("就绪 / 空闲"),
                                    "0",
                                    "#95a5a6",
                                    icon_path="content/home_ready.svg")

        cards_layout.addWidget(self._card_total, 0, 0)
        cards_layout.addWidget(self._card_running, 0, 1)
        cards_layout.addWidget(self._card_countdown, 0, 2)
        cards_layout.addWidget(self._card_idle, 0, 3)

        layout.addLayout(cards_layout)

        self._section_title = QLabel(self.tr("活跃任务"))
        layout.addWidget(self._section_title)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.NoFrame)
        self._scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea QScrollBar:vertical {
                width: 8px;
                background: transparent;
            }
            QScrollArea QScrollBar::handle:vertical {
                background: rgba(0,0,0,0.18);
                border-radius: 4px;
            }
        """)

        self._scroll_content = QWidget()
        self._scroll_content.setStyleSheet("background: transparent;")
        self._rows_layout = QVBoxLayout(self._scroll_content)
        self._rows_layout.setContentsMargins(0, 0, 0, 0)
        self._rows_layout.setSpacing(8)
        self._rows_layout.addStretch()

        self._scroll.setWidget(self._scroll_content)
        layout.addWidget(self._scroll, 1)

        self._empty_label = QLabel(self.tr("暂无任务，请点击左侧「任务」按钮创建"))
        self._empty_label.setAlignment(Qt.AlignCenter)

        self._idle_label = None

        self._apply_theme_style()

    def _apply_theme_style(self):
        dark = _is_dark()
        title_color = "#e8e8e8" if dark else "#2c3e50"
        self._title.setStyleSheet(f"""
            QLabel {{ font-size: 24px; font-weight: bold; color: {title_color}; background: transparent; }}
        """)
        self._section_title.setStyleSheet(f"""
            QLabel {{ font-size: 15px; font-weight: bold; color: {title_color}; margin-top: 8px; background: transparent; }}
        """)
        empty_color = "#666666" if dark else "#aaaaaa"
        self._empty_label.setStyleSheet(f"""
            QLabel {{ color: {empty_color}; font-size: 14px; padding: 40px; background: transparent; }}
        """)

        scrollbar_color = "rgba(255,255,255,0.22)" if dark else "rgba(0,0,0,0.18)"
        self._scroll.setStyleSheet(f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollArea QScrollBar:vertical {{
                width: 8px;
                background: transparent;
            }}
            QScrollArea QScrollBar::handle:vertical {{
                background: {scrollbar_color};
                border-radius: 4px;
            }}
        """)

    def _on_theme_changed(self, theme):
        self._apply_theme_style()
        self._refresh()

    def _load_bg_logo(self):
        try:
            svg_path = self._bg_logo_path
            if svg_path and svg_path.exists():
                r = QSvgRenderer(str(svg_path))
                if r.isValid():
                    self._bg_logo_renderer = r
        except Exception:
            pass

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._bg_logo_renderer and self._bg_logo_renderer.isValid():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.setRenderHint(QPainter.Antialiasing)

            default = self._bg_logo_renderer.defaultSize()
            target_w = default.width() * _LOGO_SCALE
            target_h = default.height() * _LOGO_SCALE

            margin = 20
            x = self.width() - target_w - margin
            y = self.height() - target_h - margin
            target_rect = QRectF(max(x, 0), max(y, 0), target_w, target_h)

            painter.setOpacity(_LOGO_OPACITY)
            self._bg_logo_renderer.render(painter, target_rect)
            painter.end()

    def _remove_row(self, task_id: str):
        row = self._rows.pop(task_id, None)
        if row:
            row.deleteLater()

    def _remove_idle_label(self):
        if self._idle_label:
            self._idle_label.deleteLater()
            self._idle_label = None

    def _refresh(self):
        tasks = self.task_controller.get_all_tasks()

        total = len(tasks)
        running = 0
        countdown = 0
        idle = 0
        queued = 0

        active_task_ids: list[str] = []
        for tid, task in tasks.items():
            s = task.status
            if s in (TaskStatus.RUNNING, TaskStatus.PENDING,
                     TaskStatus.PAUSING, TaskStatus.WAITING_RESUME,
                     TaskStatus.STOPPING):
                running += 1
            elif s == TaskStatus.COUNTDOWN:
                countdown += 1
            elif s == TaskStatus.QUEUED:
                queued += 1
            else:
                idle += 1

            if s.is_active(
            ) or s == TaskStatus.COUNTDOWN or s == TaskStatus.QUEUED:
                active_task_ids.append(tid)

        self._card_total.set_value(str(total))
        self._card_running.set_value(str(running))
        self._card_countdown.set_value(str(countdown))
        self._card_idle.set_value(str(idle))

        if not tasks:
            for tid in list(self._rows.keys()):
                self._remove_row(tid)
            self._remove_idle_label()
            self._rows_layout.insertWidget(0, self._empty_label)
            self._empty_label.setVisible(True)
            return

        self._empty_label.setVisible(False)

        current_ids = set(self._rows.keys())
        needed_ids = set(active_task_ids)

        for tid in current_ids - needed_ids:
            self._remove_row(tid)

        if not active_task_ids:
            self._remove_idle_label()
            dark = _is_dark()
            idle_color = "#666666" if dark else "#bbbbbb"
            self._idle_label = QLabel(self.tr("所有任务均处于空闲状态"))
            self._idle_label.setAlignment(Qt.AlignCenter)
            self._idle_label.setStyleSheet(
                f"QLabel {{ color: {idle_color}; padding: 30px; font-size: 13px; background: transparent; }}"
            )
            self._rows_layout.insertWidget(0, self._idle_label)
            return
        self._remove_idle_label()

        # 按全局设置的总览排序模式对活跃任务进行固定排序
        settings = self.task_controller.get_global_settings()
        sort_mode = getattr(settings, 'overview_sort',
                            OverviewSortMode.NAME) or OverviewSortMode.NAME
        groups = self.task_controller.get_all_groups()

        def group_name_of(task):
            gid = getattr(task.config, 'group_id', '') or 'default'
            group = groups.get(gid)
            return group.name if group else ""

        def sort_key(tid):
            task = tasks[tid]
            if sort_mode == OverviewSortMode.CREATED:
                return (task.created_at, task.config.task_name.lower())
            if sort_mode == OverviewSortMode.STATUS:
                try:
                    idx = STATUS_SORT_ORDER.index(task.status)
                except ValueError:
                    idx = len(STATUS_SORT_ORDER)
                return (idx, task.config.task_name.lower())
            if sort_mode == OverviewSortMode.GROUP:
                return (group_name_of(task).lower(),
                        task.config.task_name.lower())
            return (task.config.task_name.lower(), )

        active_task_ids.sort(key=sort_key)

        for i, tid in enumerate(active_task_ids):
            task = tasks.get(tid)
            if task is None:
                continue

            row = self._rows.get(tid)
            if row is None:
                row = _TaskRow(tid)
                row.clicked.connect(self.open_task_requested.emit)
                self._rows[tid] = row
            # 按排序结果将行移动到对应位置（末尾的拉伸项保持不变）
            self._rows_layout.insertWidget(i, row)

            remaining = self._countdown_remaining.get(tid, 0)
            progress = _task_progress_percent(task)
            current_folder = getattr(task, 'current_file', '')
            current_module = getattr(task, 'current_module', '')
            done_count, total_count = _task_progress_count(task)
            file_count = f"{done_count}/{total_count}" if total_count > 0 else ""
            tick_msg = self._tick_messages.get(tid, '')
            row.update_info(
                task_name=task.config.task_name,
                status=task.status,
                countdown=remaining,
                progress=progress,
                current_folder=current_folder,
                current_module=current_module,
                group_name=group_name_of(task),
                file_count=file_count,
                tick_message=tick_msg,
            )

    def stop_refresh(self):
        if self._timer.isActive():
            self._timer.stop()

    def start_refresh(self):
        if not self._timer.isActive():
            self._timer.start(1000)

    def refresh(self):
        self._refresh()

    def _retranslate(self):
        self._title.setText(self.tr("任务总览"))
        self._empty_label.setText(self.tr("暂无任务，请点击左侧「任务」按钮创建"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
