# src/gui/main_window.py
"""
主窗口 - 整合所有UI组件
"""

from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QSplitter, QMessageBox, QApplication)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont

from ..controllers.task_controller import TaskController
from ..models.task import TaskStatus
from ..utils.constants import APP_NAME, VERSION
from .theme import get_theme_manager, ThemeMode
from .title_bar import TitleBar
from .status_bar import StatusBar
from .sidebar.sidebar_widget import SidebarWidget
from .content.content_widget import ContentWidget


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self, config_path: str):
        super().__init__()

        self.config_path = config_path
        self.task_controller = TaskController(config_path)

        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._setup_ui()
        self._connect_signals()
        self._setup_timers()

        self.setWindowTitle(f"{APP_NAME} - v{VERSION}")
        self.resize(1400, 900)
        self.setMinimumSize(1000, 700)

    def _setup_ui(self):
        """设置UI"""
        central_widget = QWidget()
        central_widget.setStyleSheet("""
            QWidget {
                border-radius: 8px;
            }
        """)
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 标题栏
        self.title_bar = TitleBar()
        main_layout.addWidget(self.title_bar)

        # 内容区域
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # 侧边栏
        self.sidebar = SidebarWidget(self.task_controller)
        content_layout.addWidget(self.sidebar)

        # 分割线 - 仅用于视觉分隔，不可双击切换
        divider = QWidget()
        divider.setFixedWidth(1)
        divider.setStyleSheet("background-color: #3c3c3c;")
        content_layout.addWidget(divider)

        # 内容区域
        self.content = ContentWidget(self.task_controller)
        content_layout.addWidget(self.content)

        main_layout.addLayout(content_layout)

        # 状态栏
        self.status_bar = StatusBar()
        main_layout.addWidget(self.status_bar)

    def _connect_signals(self):
        """连接信号"""
        self.title_bar.minimize_requested.connect(self.showMinimized)
        self.title_bar.maximize_requested.connect(self._toggle_maximize)
        self.title_bar.close_requested.connect(self.close)
        # 移除主题切换连接（标题栏没有主题切换按钮）

        self.sidebar.task_selected.connect(self._on_task_selected)
        self.sidebar.home_selected.connect(self._on_home_selected)
        self.sidebar.settings_selected.connect(self._on_settings_selected)

        self.task_controller.task_added.connect(self._on_task_added)
        self.task_controller.task_removed.connect(self._on_task_removed)
        self.task_controller.task_status_changed.connect(
            self._on_task_status_changed)

    def _setup_timers(self):
        """设置定时器 - 并应用全局设置"""
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self._update_status)
        self.status_timer.start(1000)

        # 加载并应用全局设置
        self._apply_global_settings()

    def _toggle_maximize(self):
        """切换最大化"""
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _toggle_theme(self):
        """切换主题 - 保留方法但不再被调用"""
        theme_manager = get_theme_manager()
        if theme_manager.current_theme == ThemeMode.LIGHT:
            theme_manager.set_theme(ThemeMode.DARK)
        else:
            theme_manager.set_theme(ThemeMode.LIGHT)

    def _on_task_selected(self, task_id: str):
        """任务选择回调"""
        self.content.show_task(task_id)
        self.sidebar.select_task(task_id)

    def _on_home_selected(self):
        """主页选择回调"""
        self.content.show_home()
        self.sidebar.select_home()

    def _on_settings_selected(self):
        """设置选择回调"""
        self.content.show_settings()
        self.sidebar.select_settings()

    def _on_task_added(self, task_id: str):
        """任务添加回调"""
        task = self.task_controller.get_task(task_id)
        if task:
            self.status_bar.set_status(f"任务 '{task.config.task_name}' 已创建",
                                       "#95a5a6")

    def _on_task_removed(self, task_id: str):
        """任务移除回调"""
        self.content.remove_task(task_id)

    def _on_task_status_changed(self, task_id: str, status: TaskStatus):
        """任务状态变化回调"""
        task = self.task_controller.get_task(task_id)
        if task:
            status_map = {
                TaskStatus.IDLE: ("就绪", "#95a5a6"),
                TaskStatus.PENDING: ("等待中", "#95a5a6"),
                TaskStatus.RUNNING: ("运行中", "#f39c12"),
                TaskStatus.COMPLETED: ("已完成", "#27ae60"),
                TaskStatus.FAILED: ("失败", "#e74c3c"),
                TaskStatus.INTERRUPTED: ("已中断", "#e67e22")
            }
            text, color = status_map.get(status, (status.value, "#7f8c8d"))
            self.status_bar.set_status(f"任务 '{task.config.task_name}': {text}",
                                       color)

    def _update_status(self):
        """更新状态栏"""
        active = len(self.task_controller.get_active_tasks())
        total = len(self.task_controller.get_all_tasks())
        self.status_bar.set_task_count(total, active)

    def mousePressEvent(self, event):
        """鼠标按下 - 实现窗口拖动"""
        if event.button() == Qt.LeftButton:
            self.drag_position = event.globalPos() - self.frameGeometry(
            ).topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        """鼠标移动 - 实现窗口拖动"""
        if hasattr(self, 'drag_position') and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_position)
            event.accept()

    def closeEvent(self, event):
        """关闭事件"""
        active = self.task_controller.get_active_tasks()
        if active:
            reply = QMessageBox.question(
                self, "确认退出", f"还有 {len(active)} 个任务正在运行，\n"
                "关闭窗口不会停止这些任务。\n\n确定要退出吗？", QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.No:
                event.ignore()
                return

        try:
            self.task_controller.cleanup()
        except Exception as e:
            print(f"清理资源时出错: {e}")

        event.accept()

    def _apply_global_settings(self):
        """应用全局设置"""
        try:
            from ..models.settings import ThemeMode
            from .theme import get_theme_manager

            # 获取全局设置
            global_settings = self.task_controller.get_global_settings()

            # 应用主题
            theme_manager = get_theme_manager()
            theme = global_settings.theme

            # 如果是跟随系统，检测系统主题
            if theme == ThemeMode.SYSTEM:
                import sys
                if sys.platform == 'win32':
                    try:
                        import winreg
                        key = winreg.OpenKey(
                            winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
                        )
                        value, _ = winreg.QueryValueEx(key,
                                                       "AppsUseLightTheme")
                        theme = ThemeMode.LIGHT if value == 1 else ThemeMode.DARK
                        print(
                            f"[DEBUG] 系统主题检测: {'浅色' if value == 1 else '深色'}")
                    except:
                        theme = ThemeMode.LIGHT
                else:
                    theme = ThemeMode.LIGHT

            theme_manager.set_theme(theme)
            print(f"[DEBUG] 应用主题: {theme.value}")

        except Exception as e:
            print(f"[ERROR] 应用全局设置失败: {e}")
