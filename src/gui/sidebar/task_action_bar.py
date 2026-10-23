from PySide6.QtCore import Signal, Qt, QSize, QTimer, QPropertyAnimation, QEasingCurve, QEvent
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
        self._opacity_anim = None
        self._opacity_effect = None

        self.setFixedSize(36, 34)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setIconSize(QSize(20, 20))
        self._setup_style()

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
                border: none;
                border-radius: 4px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(0, 188, 212, 30);
            }
            QPushButton:pressed {
                background: rgba(0, 188, 212, 50);
            }
            QPushButton:disabled {
                background: transparent;
                opacity: 0.4;
            }
        """)

    def start_blink(self):
        if self._opacity_effect is None:
            self._opacity_effect = QGraphicsOpacityEffect(self)
            self._opacity_effect.setOpacity(1.0)
            self.setGraphicsEffect(self._opacity_effect)

        if self._opacity_anim is not None:
            self._opacity_anim.stop()

        self._opacity_anim = QPropertyAnimation(self._opacity_effect,
                                                b"opacity")
        self._opacity_anim.setDuration(500)
        self._opacity_anim.setStartValue(1.0)
        self._opacity_anim.setKeyValueAt(0.5, 0.2)
        self._opacity_anim.setEndValue(1.0)
        self._opacity_anim.setLoopCount(-1)
        self._opacity_anim.setEasingCurve(QEasingCurve.InOutSine)
        self._opacity_anim.start()

    def stop_blink(self):
        if self._opacity_anim is not None:
            self._opacity_anim.stop()
            self._opacity_anim = None
        if self._opacity_effect is not None:
            self._opacity_effect.setOpacity(1.0)
            self.setGraphicsEffect(None)
            self._opacity_effect = None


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

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.run_once_btn = TaskActionButton("run_once", self.tr("单次运行"))
        self.run_once_btn.set_task_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/run_once.svg"
        )
        self.run_once_btn.clicked.connect(self.run_once_clicked)
        layout.addWidget(self.run_once_btn, 1)

        self.run_btn = TaskActionButton("run", self.tr("循环运行"))
        self.run_btn.set_task_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/run_loop.svg"
        )
        self.run_btn.set_group_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/run_batch.svg"
        )
        self.run_btn.clicked.connect(self._on_run_btn_clicked)
        layout.addWidget(self.run_btn, 1)

        self.stop_btn = TaskActionButton("stop", self.tr("停止"))
        self.stop_btn.set_task_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/stop.svg"
        )
        self.stop_btn.set_group_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/stop_batch.svg"
        )
        self.stop_btn.clicked.connect(self.stop_clicked)
        layout.addWidget(self.stop_btn, 1)

        self.add_btn = TaskActionButton("add", self.tr("新建"))
        self.add_btn.set_task_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/add.svg"
        )
        self.add_btn.clicked.connect(self.add_clicked)
        layout.addWidget(self.add_btn, 1)

        self.clone_btn = TaskActionButton("clone", self.tr("创建副本"))
        self.clone_btn.set_task_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/clone.svg"
        )
        self.clone_btn.clicked.connect(self.clone_clicked)
        layout.addWidget(self.clone_btn, 1)

        self.delete_btn = TaskActionButton("delete", self.tr("删除"))
        self.delete_btn.set_task_icon(
            "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button/delete.svg"
        )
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

        base = "C:/MyCodeSpace/90.Self Develop/Python/LogFiles_Auto_CleanZip/src/resources/icons/sidebar/tasks/button"

        if mode == self.MODE_PAUSE:
            self.run_once_btn.set_task_icon(f"{base}/pause.svg")
        elif mode == self.MODE_RESUME:
            self.run_once_btn.set_task_icon(f"{base}/resume.svg")
        else:
            self.run_once_btn.set_task_icon(f"{base}/run_once.svg")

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
        if self._context == "task":
            self.run_btn.setToolTip(self.tr("循环运行"))
        elif self._context == "group":
            self.run_btn.setToolTip(self.tr("组批量运行"))
        else:
            self.run_btn.setToolTip(self.tr("循环运行"))
        self.stop_btn.setToolTip(self.tr("停止"))
        self.add_btn.setToolTip(self.tr("新建"))
        self.clone_btn.setToolTip(self.tr("创建副本"))
        self.delete_btn.setToolTip(self.tr("删除"))
