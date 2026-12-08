# src/gui/dialogs/task_stop_dialog.py
"""
运行中任务停止确认对话框。
当任务正在运行且已开启循环模式时，供用户选择：
- 停止任务 (stop_task): 中止当前进程而不取消循环 (保留 task.loop_enabled = True)
- 终止循环 (stop_loop): 仅取消后续循环，让当前任务继续执行至本轮完成
- 停止任务并终止循环 (stop_all): 中止当前进程并立即取消循环
- 取消 (cancel): 关闭弹窗，继续运行
"""

from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
)

from ..styles import apply_style
from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_colors


class TaskStopDialog(QDialog):
    """运行中任务停止模式选择对话框（四选项）。"""

    ACTION_STOP_TASK = "stop_task"
    ACTION_STOP_LOOP = "stop_loop"
    ACTION_STOP_ALL = "stop_all"
    ACTION_CANCEL = "cancel"

    def __init__(self, task_name: str, parent=None):
        super().__init__(parent)
        self._task_name = task_name
        self._selected_action = self.ACTION_CANCEL

        self.setWindowTitle(self.tr("停止确认"))
        self.setModal(True)
        self.setFixedWidth(580)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 16)

        # 内容区域
        content_layout = QHBoxLayout()
        content_layout.setSpacing(15)

        # 图标
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(64, 64)
        self.icon_label.setAlignment(Qt.AlignCenter)
        colors = current_colors()
        icon = get_icon_loader().get_colored_icon(
            "dialogs/warning.svg", colors.get("status_warning", "#f39c12"), 56
        )
        self.icon_label.setPixmap(icon.pixmap(56, 56))
        content_layout.addWidget(self.icon_label, 0, Qt.AlignVCenter)

        self.icon_divider = QFrame()
        self.icon_divider.setFixedSize(1, 64)
        apply_style(
            self.icon_divider,
            """
            QFrame {
                background-color: @accent@;
                border: none;
            }
        """,
        )
        content_layout.addWidget(self.icon_divider)

        # 文本区域
        text_layout = QVBoxLayout()
        text_layout.setSpacing(6)

        self.title_label = QLabel(self.tr("停止确认"))
        apply_style(
            self.title_label,
            """
            QLabel {
                font-size: 15px;
                font-weight: bold;
                color: @accent@;
            }
        """,
        )
        text_layout.addWidget(self.title_label)

        self.message_label = QLabel(
            self.tr("任务 '%1' 正在运行且已开启循环模式。\n请选择停止操作：").replace(
                "%1", self._task_name
            )
        )
        apply_style(
            self.message_label,
            """
            QLabel {
                font-size: 13px;
                color: @text@;
            }
        """,
        )
        self.message_label.setWordWrap(True)
        text_layout.addWidget(self.message_label)

        content_layout.addLayout(text_layout, 1)
        layout.addLayout(content_layout)

        # 分隔线
        line = QFrame()
        line.setFixedHeight(1)
        apply_style(line, "QFrame { background-color: @soft_border@; border: none; }")
        layout.addWidget(line)

        # 按钮区域 (四个操作按钮)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        self.btn_stop_task = QPushButton(self.tr("停止任务"))
        self.btn_stop_task.setObjectName("danger")
        self.btn_stop_task.clicked.connect(self._on_stop_task)
        btn_layout.addWidget(self.btn_stop_task)

        self.btn_stop_loop = QPushButton(self.tr("终止循环"))
        self.btn_stop_loop.setObjectName("primary")
        self.btn_stop_loop.clicked.connect(self._on_stop_loop)
        btn_layout.addWidget(self.btn_stop_loop)

        self.btn_stop_all = QPushButton(self.tr("停止任务并终止循环"))
        self.btn_stop_all.setObjectName("danger")
        self.btn_stop_all.clicked.connect(self._on_stop_all)
        btn_layout.addWidget(self.btn_stop_all)

        self.btn_cancel = QPushButton(self.tr("取消"))
        self.btn_cancel.clicked.connect(self._on_cancel)
        btn_layout.addWidget(self.btn_cancel)

        layout.addLayout(btn_layout)

        # 默认聚焦取消按钮以防误触
        self.btn_cancel.setDefault(True)
        self.btn_cancel.setFocus()

    def _setup_style(self):
        apply_style(
            self,
            """
            QDialog {
                background-color: @window@;
                border-radius: @panel_radius@;
            }
            QPushButton {
                padding: 6px 14px;
                border: 1px solid @border@;
                border-radius: @control_radius@;
                background-color: @surface@;
                color: @text@;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: @hover@;
            }
            QPushButton:pressed {
                background-color: @pressed@;
            }
            QPushButton#primary {
                background-color: @accent@;
                border-color: @accent@;
                color: @primary_button_text@;
            }
            QPushButton#primary:hover {
                background-color: @accent_hover@;
            }
            QPushButton#danger {
                background-color: @status_error@;
                border-color: @status_error@;
                color: @close_text@;
            }
            QPushButton#danger:hover {
                background-color: @pressed@;
            }
        """,
        )

    @property
    def selected_action(self) -> str:
        return self._selected_action

    def _on_stop_task(self):
        self._selected_action = self.ACTION_STOP_TASK
        self.accept()

    def _on_stop_loop(self):
        self._selected_action = self.ACTION_STOP_LOOP
        self.accept()

    def _on_stop_all(self):
        self._selected_action = self.ACTION_STOP_ALL
        self.accept()

    def _on_cancel(self):
        self._selected_action = self.ACTION_CANCEL
        self.reject()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self._on_cancel()
            return
        super().keyPressEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self.setWindowTitle(self.tr("停止确认"))
            self.title_label.setText(self.tr("停止确认"))
            self.message_label.setText(
                self.tr("任务 '%1' 正在运行且已开启循环模式。\n请选择停止操作：").replace(
                    "%1", self._task_name
                )
            )
            self.btn_stop_task.setText(self.tr("停止任务"))
            self.btn_stop_loop.setText(self.tr("终止循环"))
            self.btn_stop_all.setText(self.tr("停止任务并终止循环"))
            self.btn_cancel.setText(self.tr("取消"))


def show_task_stop_dialog(task_name: str, parent=None) -> str:
    """显示任务停止模式选择对话框。

    Returns:
        "stop_task" | "stop_loop" | "stop_all" | "cancel"
    """
    dialog = TaskStopDialog(task_name=task_name, parent=parent)
    dialog.exec()
    return dialog.selected_action
