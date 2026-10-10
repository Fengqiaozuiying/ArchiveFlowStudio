# src/gui/content/welcome_tab.py
"""
欢迎页 - 仅显示欢迎信息
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QTextEdit, QScrollArea)
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QFont

from ...utils.constants import APP_NAME, VERSION, AUTHOR


class WelcomeTab(QWidget):
    """欢迎页 - 仅显示欢迎信息"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)

        self._title = QLabel(f"{APP_NAME}")
        self._title.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                color: #2c3e50;
            }
        """)
        self._title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._title)

        self._version = QLabel(self.tr("版本 %1 - 作者: %2", VERSION, AUTHOR))
        self._version.setStyleSheet("""
            QLabel {
                font-size: 14px;
                color: #7f8c8d;
            }
        """)
        self._version.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._version)

        layout.addSpacing(20)

        self._info = QTextEdit()
        self._info.setReadOnly(True)
        self._info.setStyleSheet("""
            QTextEdit {
                border: none;
                background-color: transparent;
                font-size: 13px;
                color: #cccccc;
            }
        """)
        self._retranslate_info()
        layout.addWidget(self._info)

        layout.addStretch()

    def _retranslate_info(self):
        self._info.setHtml(f"""
        <h3>{self.tr('📋 功能特点')}</h3>
        <ul>
            <li><b>{self.tr('命令行模式')}</b> - {self.tr('带参数运行时使用原有功能')}</li>
            <li><b>{self.tr('GUI模式')}</b> - {self.tr('双击运行时启动可视化界面')}</li>
            <li><b>{self.tr('实时日志显示')}</b> - {self.tr('完整显示所有输出')}</li>
            <li><b>{self.tr('文件夹列表监控')}</b> - {self.tr('显示每个文件夹的处理状态')}</li>
            <li><b>{self.tr('多任务并行处理')}</b> - {self.tr('每个任务独立管理')}</li>
            <li><b>{self.tr('配置管理')}</b> - {self.tr('保存/加载常用配置')}</li>
            <li><b>{self.tr('深色/浅色主题')}</b> - {self.tr('支持VSCode风格主题切换')}</li>
        </ul>

        <h3>{self.tr('🚀 快速开始')}</h3>
        <p>{self.tr('点击左侧 <b>「＋ 添加任务」</b> 创建新的归档任务')}</p>

        <h4>{self.tr('快捷键')}</h4>
        <ul>
            <li><b>Ctrl+N</b> - {self.tr('新建任务')}</li>
            <li><b>Ctrl+W</b> - {self.tr('关闭当前标签')}</li>
            <li><b>Ctrl+Q</b> - {self.tr('退出程序')}</li>
            <li><b>F5</b> - {self.tr('刷新视图')}</li>
        </ul>
        """)

    def _retranslate(self):
        self._version.setText(self.tr("版本 %1 - 作者: %2", VERSION, AUTHOR))
        self._retranslate_info()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
