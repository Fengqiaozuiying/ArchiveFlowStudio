# src/gui/dialogs/task_conflict_dialog.py
"""
任务导入冲突解决对话框。
当导入的任务配置与现有任务名称重复时，供用户选择冲突解决策略：
- 重命名创建新副本 (rename)
- 覆盖现有任务配置 (overwrite)
- 跳过同名任务 (skip)
"""

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QFrame,
)

from ..styles import apply_style
from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_colors


class TaskConflictDialog(QDialog):
    """任务导入冲突解决对话框。"""

    def __init__(self, conflicting_names: List[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("任务导入冲突"))
        self.setModal(True)
        self.setFixedWidth(520)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self.selected_policy: Optional[str] = None
        colors = current_colors()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # 头部：图标 + 提示文本
        header_layout = QHBoxLayout()
        header_layout.setSpacing(16)

        icon_label = QLabel()
        icon_label.setFixedSize(56, 56)
        icon_label.setAlignment(Qt.AlignCenter)
        warning_icon = get_icon_loader().get_colored_icon(
            "dialogs/warning.svg", colors.get("accent", "#e67e22"), 48
        )
        icon_label.setPixmap(warning_icon.pixmap(48, 48))
        header_layout.addWidget(icon_label, 0, Qt.AlignTop)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(6)

        title_label = QLabel(self.tr("检测到同名任务冲突"))
        apply_style(
            title_label,
            """
            QLabel {
                font-size: 15px;
                font-weight: bold;
                color: @accent@;
            }
        """,
        )
        text_layout.addWidget(title_label)

        desc_label = QLabel(
            self.tr("导入的配置文件中存在与现有任务同名的配置。请选择冲突解决策略：")
        )
        desc_label.setStyleSheet("font-size: 12px; color: #888;")
        desc_label.setWordWrap(True)
        text_layout.addWidget(desc_label)

        header_layout.addLayout(text_layout, 1)
        layout.addLayout(header_layout)

        # 冲突任务列表
        list_label = QLabel(
            self.tr("冲突任务列表 (%1 项)：").replace("%1", str(len(conflicting_names)))
        )
        list_label.setStyleSheet("font-size: 12px; font-weight: bold;")
        layout.addWidget(list_label)

        self.list_widget = QListWidget()
        self.list_widget.setFixedHeight(120)
        for name in conflicting_names:
            self.list_widget.addItem(f"•  {name}")
        apply_style(
            self.list_widget,
            """
            QListWidget {
                border: 1px solid @border@;
                border-radius: 6px;
                background-color: @surface@;
                padding: 4px;
                font-size: 12px;
            }
            QListWidget::item {
                padding: 4px 8px;
            }
        """,
        )
        layout.addWidget(self.list_widget)

        # 分割线
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFrameShadow(QFrame.Sunken)
        layout.addWidget(divider)

        # 按钮栏：重命名 (默认/推荐) | 覆盖 | 跳过 | 取消
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self.btn_cancel = QPushButton(self.tr("取消"))
        self.btn_cancel.clicked.connect(self._on_cancel)
        btn_layout.addWidget(self.btn_cancel)

        btn_layout.addStretch(1)

        self.btn_skip = QPushButton(self.tr("跳过同名"))
        self.btn_skip.setToolTip(self.tr("忽略同名任务，仅导入其他不重名的任务"))
        self.btn_skip.clicked.connect(self._on_skip)
        btn_layout.addWidget(self.btn_skip)

        self.btn_overwrite = QPushButton(self.tr("覆盖现有"))
        self.btn_overwrite.setToolTip(
            self.tr("使用导入的配置覆盖同名任务（空闲任务生效，运行中任务将阻止覆盖）")
        )
        self.btn_overwrite.clicked.connect(self._on_overwrite)
        btn_layout.addWidget(self.btn_overwrite)

        self.btn_rename = QPushButton(self.tr("重命名创建副本"))
        self.btn_rename.setToolTip(
            self.tr("自动为导入任务重命名（如：任务名 (1)），保留现有任务")
        )
        self.btn_rename.setDefault(True)
        apply_style(
            self.btn_rename,
            """
            QPushButton {
                background-color: @accent@;
                color: #ffffff;
                font-weight: bold;
                border: none;
                border-radius: 4px;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background-color: @accent_hover@;
            }
        """,
        )
        self.btn_rename.clicked.connect(self._on_rename)
        btn_layout.addWidget(self.btn_rename)

        layout.addLayout(btn_layout)

    def _on_rename(self):
        self.selected_policy = "rename"
        self.accept()

    def _on_overwrite(self):
        self.selected_policy = "overwrite"
        self.accept()

    def _on_skip(self):
        self.selected_policy = "skip"
        self.accept()

    def _on_cancel(self):
        self.selected_policy = None
        self.reject()

    @classmethod
    def prompt_conflict(cls, conflicting_names: List[str], parent=None) -> Optional[str]:
        """弹出冲突解决对话框，返回 'rename' | 'overwrite' | 'skip' 或 None (取消)。"""
        dialog = cls(conflicting_names, parent=parent)
        if dialog.exec() == QDialog.Accepted:
            return dialog.selected_policy
        return None
