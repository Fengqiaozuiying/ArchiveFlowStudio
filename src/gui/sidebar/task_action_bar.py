# src/gui/sidebar/task_action_bar.py
"""
任务操作栏 - 横向按钮组
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QPushButton, QLabel,
                               QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize, QEvent
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

from ...utils.path_utils import get_icons_dir


class TaskActionBar(QWidget):
    """任务操作栏"""

    # 信号
    add_clicked = Signal()
    delete_clicked = Signal()
    run_once_clicked = Signal()
    run_loop_clicked = Signal()
    stop_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._setup_ui()
        self._setup_style()
        self.set_task_selected(False)

    def _setup_ui(self):
        """设置UI"""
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

        self.run_once_btn = TaskActionButton("run_once", self.tr("单次"))
        self.run_once_btn.clicked.connect(self.run_once_clicked)
        layout.addWidget(self.run_once_btn)

        self.run_loop_btn = TaskActionButton("run_loop", self.tr("循环"))
        self.run_loop_btn.clicked.connect(self.run_loop_clicked)
        layout.addWidget(self.run_loop_btn)

        self.stop_btn = TaskActionButton("stop", self.tr("停止"))
        self.stop_btn.clicked.connect(self.stop_clicked)
        layout.addWidget(self.stop_btn)

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border-bottom: 1px solid #3c3c3c;
            }
        """)

    def set_task_selected(self, selected: bool):
        """设置任务选中状态"""
        self.delete_btn.setEnabled(selected)
        self.run_once_btn.setEnabled(selected)
        self.run_loop_btn.setEnabled(selected)
        self.stop_btn.setEnabled(selected)

    def set_task_running(self, running: bool):
        """设置任务运行状态"""
        self.stop_btn.setEnabled(running)

    def _retranslate(self):
        self.add_btn.setToolTip(self.tr("新建"))
        self.delete_btn.setToolTip(self.tr("删除"))
        self.run_once_btn.setToolTip(self.tr("单次"))
        self.run_loop_btn.setToolTip(self.tr("循环"))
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
        """加载 SVG 图标 - 从正确路径加载"""
        # 图标路径: icons/sidebar/tasks/button/{icon_name}.svg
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
                return
            except Exception as e:
                print(f"[DEBUG] 加载图标失败 {icon_name}: {e}")

        # 备用文字
        fallback = {
            "add": "➕",
            "delete": "🗑",
            "run_once": "▶",
            "run_loop": "⟳",
            "stop": "⏹"
        }
        self.setText(fallback.get(icon_name, "❓"))
        self.setStyleSheet("font-size: 16px;")

    def _setup_style(self):
        """设置样式"""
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
