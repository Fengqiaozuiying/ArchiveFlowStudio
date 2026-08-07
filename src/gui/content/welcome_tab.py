# src/gui/content/welcome_tab.py
"""
欢迎页 - 包含欢迎信息和全局设置Tab
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QTextEdit, QTabWidget, QScrollArea)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from ...utils.constants import APP_NAME, VERSION, AUTHOR
from .settings_tab import SettingsTab


class WelcomeTab(QWidget):
    """欢迎页 - 包含欢迎信息和全局设置Tab"""

    settings_changed = Signal()  # 设置变更信号

    def __init__(self, parent=None):
        super().__init__(parent)

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Tab切换
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background-color: #1e1e1e;
            }
            QTabBar::tab {
                padding: 8px 20px;
                background-color: transparent;
                color: #888888;
                border: none;
                border-bottom: 2px solid transparent;
            }
            QTabBar::tab:selected {
                color: #ffffff;
                border-bottom: 2px solid #007acc;
            }
            QTabBar::tab:hover:!selected {
                color: #cccccc;
            }
        """)

        # Tab 1: 欢迎页
        self.welcome_widget = self._create_welcome_widget()
        self.tab_widget.addTab(self.welcome_widget, "🏠 欢迎")

        # Tab 2: 全局设置
        self.settings_widget = SettingsTab()
        self.tab_widget.addTab(self.settings_widget, "⚙️ 全局设置")

        layout.addWidget(self.tab_widget)

    def _connect_signals(self):
        """连接信号"""
        if hasattr(self.settings_widget, 'settings_changed'):
            self.settings_widget.settings_changed.connect(
                self.settings_changed.emit)

    def _create_welcome_widget(self) -> QWidget:
        """创建欢迎页内容"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(40, 40, 40, 40)

        # 标题
        title = QLabel(f"{APP_NAME}")
        title.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                color: #2c3e50;
            }
        """)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        # 版本信息
        version = QLabel(f"版本 {VERSION} - 作者: {AUTHOR}")
        version.setStyleSheet("""
            QLabel {
                font-size: 14px;
                color: #7f8c8d;
            }
        """)
        version.setAlignment(Qt.AlignCenter)
        layout.addWidget(version)

        layout.addSpacing(20)

        # 功能说明
        info = QTextEdit()
        info.setReadOnly(True)
        info.setStyleSheet("""
            QTextEdit {
                border: none;
                background-color: transparent;
                font-size: 13px;
                color: #cccccc;
            }
        """)
        info.setHtml("""
        <h3>📋 功能特点</h3>
        <ul>
            <li><b>命令行模式</b> - 带参数运行时使用原有功能</li>
            <li><b>GUI模式</b> - 双击运行时启动可视化界面</li>
            <li><b>实时日志显示</b> - 完整显示所有输出</li>
            <li><b>文件夹列表监控</b> - 显示每个文件夹的处理状态</li>
            <li><b>多任务并行处理</b> - 每个任务独立管理</li>
            <li><b>配置管理</b> - 保存/加载常用配置</li>
            <li><b>深色/浅色主题</b> - 支持VSCode风格主题切换</li>
        </ul>
        
        <h3>🚀 快速开始</h3>
        <p>点击左侧 <b>「＋ 添加任务」</b> 创建新的归档任务</p>
        
        <h4>快捷键</h4>
        <ul>
            <li><b>Ctrl+N</b> - 新建任务</li>
            <li><b>Ctrl+W</b> - 关闭当前标签</li>
            <li><b>Ctrl+Q</b> - 退出程序</li>
            <li><b>F5</b> - 刷新视图</li>
        </ul>
        """)
        layout.addWidget(info)

        # 底部弹簧
        layout.addStretch()

        return widget
