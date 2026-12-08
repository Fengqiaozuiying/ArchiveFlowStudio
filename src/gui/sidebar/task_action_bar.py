from PySide6.QtCore import Signal, Qt, QSize, QTimer, QEvent
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QGraphicsOpacityEffect,
    QToolButton,
)
from PySide6.QtCore import QByteArray

from src.utils.logger import get_logger
from ...utils.constants import STATUS_BLINK_DIM_OPACITY, STATUS_BLINK_INTERVAL_MS
from ...utils.path_utils import get_icons_dir

logger = get_logger(__name__)


class TaskActionButton(QPushButton):
    """统一的任务操作按钮

    特性:
    - 支持两个 SVG 图标动态切换 (task_icon / group_icon)
      set_context("task") 或 set_context("group") 切换显示
    - 统一图标大小 20x20, 按钮 36x34
    - 禁用时 40% 透明度
    - 支持闪烁效果
    """

    def __init__(self, name: str, tooltip: str, parent=None):
        super().__init__(parent)
        self._name = name
        self._task_svg_path = None
        self._group_svg_path = None
        self._current_context = "task"
        self._opacity_effect = None
        self._blink_on = True
        self._is_active = None
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(STATUS_BLINK_INTERVAL_MS)
        self._blink_timer.timeout.connect(self._toggle_blink)

        self.setFixedSize(36, 34)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setIconSize(QSize(20, 20))
        self._setup_style()
        self.set_active(False)

    def set_active(self, active: bool):
        active = bool(active)
        if getattr(self, "_is_active", None) == active:
            return
        self._is_active = active
        self.setProperty("active", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def set_task_icon(self, svg_path: str):
        self._task_svg_path = svg_path
        self._refresh_icon()

    def set_group_icon(self, svg_path: str):
        self._group_svg_path = svg_path
        self._refresh_icon()

    def set_context(self, context: str):
        """切换显示的图标: 'task' 或 'group'"""
        if context != self._current_context:
            self._current_context = context
            self._refresh_icon()

    def _refresh_icon(self):
        svg_path = self._task_svg_path if self._current_context == "task" else self._group_svg_path
        if not svg_path:
            return
        renderer = QSvgRenderer(svg_path)
        pixmap = QPixmap(20, 20)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        self.setIcon(QIcon(pixmap))

    def _setup_style(self):
        self.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 3px;
            }
            QPushButton:hover {
                background: rgba(0, 188, 212, 30);
            }
            QPushButton:pressed {
                background: rgba(0, 188, 212, 50);
            }
            QPushButton[active="true"] {
                background: rgba(0, 188, 212, 45);
                border: 1px solid rgba(0, 188, 212, 100);
            }
            QPushButton[active="true"]:hover {
                background: rgba(0, 188, 212, 65);
                border: 1px solid rgba(0, 188, 212, 140);
            }
            QPushButton[active="true"]:pressed {
                background: rgba(0, 188, 212, 90);
                border: 1px solid rgba(0, 188, 212, 180);
            }
            QPushButton:disabled {
                background: transparent;
                opacity: 0.4;
            }
        """)

    def start_blink(self):
        if self._opacity_effect is None:
            self._opacity_effect = QGraphicsOpacityEffect(self)
            self.setGraphicsEffect(self._opacity_effect)
        self._blink_on = True
        self._opacity_effect.setOpacity(1.0)
        self._blink_timer.start()

    def stop_blink(self):
        self._blink_timer.stop()
        self._blink_on = True
        if self._opacity_effect is not None:
            self._opacity_effect.setOpacity(1.0)
            self.setGraphicsEffect(None)
            self._opacity_effect = None

    def _toggle_blink(self):
        if self._opacity_effect is None:
            return
        self._blink_on = not self._blink_on
        opacity = 1.0 if self._blink_on else STATUS_BLINK_DIM_OPACITY
        self._opacity_effect.setOpacity(opacity)


class TaskActionBar(QWidget):
    """统一任务操作栏

    最终按钮顺序:
    [run_once]  [run_loop/batch]  [stop/batch_stop]  [add]  [delete]

    其中:
    - run 按钮: 选中任务时显示 run_loop.svg (循环运行)
                选中组时显示 run_batch.svg (组批量运行)
    - stop 按钮: 选中任务时显示 stop.svg (停止任务)
                 选中组时显示 stop_batch.svg (停止组全部)
    """

    run_clicked = Signal(str)
    run_once_clicked = Signal()
    stop_clicked = Signal()
    add_clicked = Signal()
    clone_clicked = Signal()
    delete_clicked = Signal()

    MODE_RUN = "run"
    MODE_PAUSE = "pause"
    MODE_RESUME = "resume"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._task_run_btn_mode = self.MODE_RUN
        self._blink_btn = None
        self._context = "none"
        self._loop_on = False
        self._is_running = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        icons_base = get_icons_dir() / "sidebar"

        self.run_once_btn = TaskActionButton("run_once", self.tr("单次运行"))
        self.run_once_btn.set_task_icon(
            str(icons_base / "tasks_button_run_once.svg"))
        self.run_once_btn.clicked.connect(self.run_once_clicked)
        layout.addWidget(self.run_once_btn, 1)

        self.run_btn = TaskActionButton("run", self.tr("循环运行"))
        self.run_btn.set_task_icon(
            str(icons_base / "tasks_button_run_loop.svg"))
        self.run_btn.set_group_icon(
            str(icons_base / "tasks_button_run_batch.svg"))
        self.run_btn.clicked.connect(self._on_run_btn_clicked)
        layout.addWidget(self.run_btn, 1)

        self.stop_btn = TaskActionButton("stop", self.tr("停止"))
        self.stop_btn.set_task_icon(str(icons_base / "tasks_button_stop.svg"))
        self.stop_btn.set_group_icon(
            str(icons_base / "tasks_button_stop_batch.svg"))
        self.stop_btn.clicked.connect(self.stop_clicked)
        layout.addWidget(self.stop_btn, 1)

        self.add_btn = TaskActionButton("add", self.tr("新建"))
        self.add_btn.set_task_icon(str(icons_base / "tasks_button_add.svg"))
        self.add_btn.clicked.connect(self.add_clicked)
        layout.addWidget(self.add_btn, 1)

        self.clone_btn = TaskActionButton("clone", self.tr("创建副本"))
        self.clone_btn.set_task_icon(str(icons_base /
                                         "tasks_button_clone.svg"))
        self.clone_btn.clicked.connect(self.clone_clicked)
        layout.addWidget(self.clone_btn, 1)

        self.delete_btn = TaskActionButton("delete", self.tr("删除"))
        self.delete_btn.set_task_icon(
            str(icons_base / "tasks_button_delete.svg"))
        self.delete_btn.clicked.connect(self.delete_clicked)
        layout.addWidget(self.delete_btn, 1)

        self.setContextMenuPolicy(Qt.NoContextMenu)
        self._retranslate()

    # ==================================================================
    # 上下文切换 (任务 / 组 / 无)
    # ==================================================================

    def set_task_context(self, has_loop: bool, has_stoppable: bool):
        """选中任务时的状态"""
        self._context = "task"
        self.run_btn.set_context("task")
        self.stop_btn.set_context("task")
        self.add_btn.setEnabled(True)
        self.clone_btn.setEnabled(True)
        self.delete_btn.setEnabled(True)
        self.run_once_btn.setEnabled(True)
        self.run_btn.setEnabled(has_loop)
        self.stop_btn.setEnabled(has_stoppable)

    def set_group_context(self, has_idle: bool, has_stoppable: bool):
        """选中组时的状态"""
        self._context = "group"
        self._loop_on = False
        self._is_running = False
        self.run_btn.set_active(False)
        self.run_btn.setGraphicsEffect(None)
        self.run_btn.setToolTip(self.tr("组批量运行"))
        self.run_btn.set_context("group")
        self.stop_btn.set_context("group")
        self.add_btn.setEnabled(True)
        self.clone_btn.setEnabled(False)
        self.delete_btn.setEnabled(False)
        self.run_once_btn.setEnabled(False)
        self.run_btn.setEnabled(has_idle)
        self.stop_btn.setEnabled(has_stoppable)

    def set_no_context(self):
        """无选中项"""
        self._context = "none"
        self._loop_on = False
        self._is_running = False
        self.run_btn.set_active(False)
        self.run_btn.setGraphicsEffect(None)
        self.run_btn.setToolTip(self.tr("循环运行"))
        self.add_btn.setEnabled(True)
        self.clone_btn.setEnabled(False)
        self.delete_btn.setEnabled(False)
        self.run_once_btn.setEnabled(False)
        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)

    # ==================================================================
    # run_once 按钮模式 (仅任务上下文生效)
    # ==================================================================

    def set_run_once_btn_mode(self, mode: str):
        """设置 run_once_btn 的模式: run(单三角)/pause(暂停双竖)/resume(恢复)"""
        if mode == self._task_run_btn_mode:
            return
        self._task_run_btn_mode = mode

        base = get_icons_dir() / "sidebar"

        if mode == self.MODE_PAUSE:
            self.run_once_btn.set_task_icon(
                str(base / "tasks_button_pause.svg"))
        elif mode == self.MODE_RESUME:
            self.run_once_btn.set_task_icon(
                str(base / "tasks_button_resume.svg"))
        else:
            self.run_once_btn.set_task_icon(
                str(base / "tasks_button_run_once.svg"))

    def set_run_btn_loop_mode(self, loop_on: bool, is_running: bool = False):
        """设置 run_btn 的循环模式状态与 tooltip (可用性由 sidebar 控制)"""
        self._loop_on = bool(loop_on)
        self._is_running = bool(is_running)
        self.run_btn.set_active(self._loop_on)
        if self._is_running:
            if self._loop_on:
                self.run_btn.setToolTip(self.tr("取消循环 (本轮后停止)"))
            else:
                self.run_btn.setToolTip(self.tr("循环运行 (本轮后循环)"))
        else:
            if self._loop_on:
                self.run_btn.setToolTip(self.tr("取消循环"))
            else:
                self.run_btn.setToolTip(self.tr("循环运行"))

    # ==================================================================
    # 闪烁控制
    # ==================================================================

    def start_run_once_btn_blink(self):
        self._start_blink(self.run_once_btn)

    def start_stop_blink(self):
        self._start_blink(self.stop_btn)

    def stop_blink(self):
        self._stop_blink()

    def _start_blink(self, btn):
        self._stop_blink()
        btn.start_blink()
        self._blink_btn = btn

    def _stop_blink(self):
        if self._blink_btn is not None:
            self._blink_btn.stop_blink()
            self._blink_btn = None

    # ==================================================================
    # 内部槽
    # ==================================================================

    def _on_run_btn_clicked(self):
        """run_btn 被点击 —— 对外统一发出 run_clicked 信号，附带上下文"""
        self.run_clicked.emit(self._context)

    # ==================================================================
    # 翻译
    # ==================================================================

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    def _retranslate(self):
        self.run_once_btn.setToolTip(self.tr("单次运行"))
        if self._context == "group":
            self.run_btn.setToolTip(self.tr("组批量运行"))
        elif self._context == "task":
            self.set_run_btn_loop_mode(self._loop_on, self._is_running)
        else:
            self.run_btn.setToolTip(self.tr("循环运行"))
        self.stop_btn.setToolTip(self.tr("停止"))
        self.add_btn.setToolTip(self.tr("新建"))
        self.clone_btn.setToolTip(self.tr("创建副本"))
        self.delete_btn.setToolTip(self.tr("删除"))
