# src/gui/status_bar.py
"""
状态栏 - 背景色由主题控制
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QFont


class StatusBar(QWidget):
    """状态栏 - 背景色由主题控制"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("status_bar")
        self.setFixedHeight(28)

        self._setup_ui()

        # 连接主题变更
        from .theme import get_theme_manager
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 10, 2)
        layout.setSpacing(15)

        self.status_label = QLabel(self.tr("就绪"))
        self.status_label.setStyleSheet("color: #27ae60;")
        layout.addWidget(self.status_label)

        layout.addStretch()

        self.task_count_label = QLabel(self.tr("任务: %1 | 活动: %2", 0, 0))
        layout.addWidget(self.task_count_label)

        self.api_status_label = QLabel(self.tr("🔗 外部接口: 运行中"))
        self.api_status_label.setStyleSheet("color: #27ae60;")
        layout.addWidget(self.api_status_label)

    def _on_theme_changed(self, theme):
        """主题变更回调"""
        is_dark = (theme.value == "dark")

        if is_dark:
            self.setStyleSheet("""
                QWidget#status_bar {
                    background-color: #2c2c2c;
                    border-bottom-left-radius: 7px;
                    border-bottom-right-radius: 7px;
                    border-top: 1px solid #3c3c3c;
                }
                QWidget#status_bar QLabel {
                    color: #cccccc;
                    font-size: 12px;
                }
            """)
        else:
            self.setStyleSheet("""
                QWidget#status_bar {
                    background-color: #e8e8e8;
                    border-bottom-left-radius: 7px;
                    border-bottom-right-radius: 7px;
                    border-top: 1px solid #d0d0d0;
                }
                QWidget#status_bar QLabel {
                    color: #3b3b3b;
                    font-size: 12px;
                }
            """)

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget {
                background-color: #2c2c2c;
                border-top: 1px solid #3c3c3c;
            }
            QLabel {
                color: #cccccc;
                font-size: 12px;
            }
        """)

    def set_status(self, text: str, color: str = "#27ae60"):
        """设置状态文本"""
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};")

    def set_task_count(self, total: int, active: int):
        """设置任务统计"""
        self.task_count_label.setText(self.tr("任务: %1 | 活动: %2", total,
                                              active))

    def set_api_status(self, running: bool):
        """设置API状态"""
        if running:
            self.api_status_label.setText(self.tr("🔗 外部接口: 运行中"))
            self.api_status_label.setStyleSheet("color: #27ae60;")
        else:
            self.api_status_label.setText(self.tr("🔗 外部接口: 已停止"))
            self.api_status_label.setStyleSheet("color: #e74c3c;")

    def set_status(self, text: str, color: str = "#27ae60"):
        """设置状态文本"""
        if text == self.tr("就绪") or "IDLE" in text or text == "就绪":
            color = "#95a5a6"
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};")

    def _retranslate(self):
        self.status_label.setText(self.tr("就绪"))
        self.task_count_label.setText(self.tr("任务: %1 | 活动: %2", 0, 0))
        self.api_status_label.setText(self.tr("🔗 外部接口: 运行中"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
