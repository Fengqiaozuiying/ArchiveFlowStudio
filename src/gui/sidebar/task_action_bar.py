# src/gui/sidebar/task_action_bar.py
"""
任务操作栏 - 横向按钮组
run_once_btn 会根据当前状态动态切换图标和功能：
    IDLE / COMPLETED → 绿色三角 ▶  单次运行
    COUNTDOWN        → 绿色三角 ▶  立即执行
    RUNNING          → 黄色双竖 ⏸  暂停
    PAUSING          → 黄色双竖 ⏸  暂停 (按钮闪烁)
    WAITING_RESUME   → 绿色三角 ▶  继续
"""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QSizePolicy, QGraphicsOpacityEffect
from PySide6.QtCore import Qt, Signal, QSize, QEvent, QTimer
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

from ...utils.path_utils import get_icons_dir


class TaskActionBar(QWidget):
    """任务操作栏"""

    MODE_RUN = "run"
    MODE_PAUSE = "pause"
    MODE_RESUME = "resume"

    add_clicked = Signal()
    delete_clicked = Signal()
    run_once_clicked = Signal()
    run_loop_clicked = Signal()
    stop_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._run_btn_mode = self.MODE_RUN

        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(500)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self._blink_button = None
        self._blink_effect = None

        self._setup_ui()
        self._setup_style()
        self.set_task_selected(False)

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)

        self.add_btn = TaskActionButton("add", self.tr("新建"))
        self.add_btn.clicked.connect(self.add_clicked)
        layout.addWidget(self.add_btn)

        self.delete_btn = TaskActionButton("delete", self.tr("删除"))
        self.delete_btn.clicked.connect(self.delete_clicked)
        layout.addWidget(self.delete_btn)

        layout.addStretch()

        self.run_once_btn = TaskActionButton("run_once", self.tr("单次运行"))
        self.run_once_btn.clicked.connect(self._on_run_once_clicked)
        layout.addWidget(self.run_once_btn)

        self.run_loop_btn = TaskActionButton("run_loop", self.tr("循环运行"))
        self.run_loop_btn.clicked.connect(self.run_loop_clicked)
        layout.addWidget(self.run_loop_btn)

        self.stop_btn = TaskActionButton("stop", self.tr("停止"))
        self.stop_btn.clicked.connect(self.stop_clicked)
        layout.addWidget(self.stop_btn)

    def _setup_style(self):
        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border-bottom: 1px solid #3c3c3c;
            }
        """)

    def set_task_selected(self, selected: bool):
        """设置任务选中状态 - 基础可用状态"""
        self.add_btn.setEnabled(True)
        self.delete_btn.setEnabled(selected)
        self.run_once_btn.setEnabled(selected)
        self.run_loop_btn.setEnabled(selected)
        self.stop_btn.setEnabled(selected)

    # ==================================================================
    # run_once_btn 动态模式切换
    # ==================================================================

    def set_run_btn_mode(self, mode: str):
        """
        设置 run_once_btn 的图标和功能模式:
            "run"    → 绿色三角, tooltip="单次运行"
            "pause"  → 黄色双竖, tooltip="暂停"
            "resume" → 绿色三角, tooltip="继续"
        """
        self._run_btn_mode = mode
        self._stop_blink()
        if mode == self.MODE_PAUSE:
            self.run_once_btn._load_icon("pause")
            self.run_once_btn.setToolTip(self.tr("暂停"))
        elif mode == self.MODE_RESUME:
            self.run_once_btn._load_icon("run_once")
            self.run_once_btn.setToolTip(self.tr("继续"))
        else:
            self.run_once_btn._load_icon("run_once")
            self.run_once_btn.setToolTip(self.tr("单次运行"))

    def start_run_btn_blink(self):
        """启动 run_once_btn 闪烁 (PAUSING 状态) — 用透明度切换"""
        self._start_blink(self.run_once_btn)

    def _start_blink(self, button: QPushButton):
        self._stop_blink()
        self._blink_button = button
        effect = QGraphicsOpacityEffect(button)
        effect.setOpacity(1.0)
        button.setGraphicsEffect(effect)
        self._blink_effect = effect
        self._blink_timer.start()

    def _stop_blink(self):
        if self._blink_timer.isActive():
            self._blink_timer.stop()
        if self._blink_button and self._blink_effect:
            self._blink_effect.setOpacity(1.0)
            self._blink_button.setGraphicsEffect(None)
        self._blink_button = None
        self._blink_effect = None

    def _toggle_blink(self):
        if self._blink_button is None or self._blink_effect is None:
            return
        current = self._blink_effect.opacity()
        self._blink_effect.setOpacity(0.15 if current > 0.5 else 1.0)

    # ==================================================================
    # 闪烁控制 - 外部调用
    # ==================================================================

    def start_stop_blink(self):
        """停止按钮闪烁 (STOPPING 状态)"""
        self._start_blink(self.stop_btn)

    def stop_blink(self):
        """停止所有按钮闪烁 - 公开接口"""
        self._stop_blink()

    # ==================================================================

    def _on_run_once_clicked(self):
        """run_once_btn 点击 → 统一由 SidebarWidget 按状态处理"""
        self.run_once_clicked.emit()

    def _retranslate(self):
        self.add_btn.setToolTip(self.tr("新建"))
        self.delete_btn.setToolTip(self.tr("删除"))
        self.run_loop_btn.setToolTip(self.tr("循环运行"))
        self.stop_btn.setToolTip(self.tr("停止"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()


class TaskActionButton(QPushButton):
    """任务操作按钮 - 使用 SVG 图标"""

    def __init__(self, icon_name: str, tooltip: str, parent=None):
        super().__init__(parent)

        self.setFixedSize(36, 32)
        self.setToolTip(tooltip)
        self.setCursor(Qt.PointingHandCursor)

        self._load_icon(icon_name)
        self._setup_style()

    def _load_icon(self, icon_name: str):
        """加载 SVG 图标"""
        icons_dir = get_icons_dir() / "sidebar" / "tasks" / "button"
        svg_path = icons_dir / f"{icon_name}.svg"

        if svg_path.exists():
            try:
                renderer = QSvgRenderer(str(svg_path))
                pixmap = QPixmap(20, 20)
                pixmap.fill(Qt.transparent)
                painter = QPainter(pixmap)
                renderer.render(painter)
                painter.end()
                self.setIcon(QIcon(pixmap))
                self.setIconSize(QSize(20, 20))
                self.setText("")
                return
            except Exception:
                pass

        fallback = {
            "add": "➕",
            "delete": "🗑",
            "run_once": "▶",
            "run_loop": "⟳",
            "pause": "⏸",
            "resume": "▶",
            "stop": "⏹"
        }
        self.setText(fallback.get(icon_name, "❓"))
        self.setIcon(QIcon())

    def _setup_style(self):
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 2px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.08);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.15);
            }
            QPushButton:disabled {
                opacity: 0.4;
            }
        """)
