# src/gui/system_tray.py
"""
系统托盘图标 —— 常驻显示，右键菜单 + 悬停统计提示
"""

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QMessageBox

from ..utils.constants import APP_NAME


class SystemTrayIcon(QSystemTrayIcon):
    """
    系统托盘图标

    职责:
    - 提供右键菜单 (打开/退出)
    - 悬停 tooltip 实时显示任务统计
    - 双击恢复/显示主窗口
    - 从菜单触发退出时弹窗确认
    """

    request_show_window = Signal()
    request_quit = Signal()

    def __init__(self, icon: QIcon, parent=None):
        super().__init__(icon, parent)

        self._task_controller = None
        self._tooltip_timer = QTimer(self)
        self._tooltip_timer.setInterval(2000)
        self._tooltip_timer.timeout.connect(self._refresh_tooltip)

        self._build_menu()
        self.activated.connect(self._on_activated)

    def set_task_controller(self, controller):
        """注入 TaskController，用于统计任务状态"""
        self._task_controller = controller
        self._refresh_tooltip()

    def start(self):
        """显示托盘图标并启动 tooltip 刷新"""
        self.show()
        self._tooltip_timer.start()

    def stop(self):
        """停止刷新并隐藏"""
        self._tooltip_timer.stop()
        self.hide()

    # ---------- 菜单 ----------
    def _build_menu(self):
        menu = QMenu()

        self.open_action = QAction(self.tr("打开 %1", APP_NAME), self)
        self.open_action.triggered.connect(self.request_show_window)
        menu.addAction(self.open_action)

        menu.addSeparator()

        self.quit_action = QAction(self.tr("退出程序"), self)
        self.quit_action.triggered.connect(self._on_quit_triggered)
        menu.addAction(self.quit_action)

        self.setContextMenu(menu)

    # ---------- 事件 ----------
    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.request_show_window.emit()

    def _on_quit_triggered(self):
        """
        从托盘菜单触发退出 —— 这里只做弹窗确认,
        真正的退出由 MainWindow.request_quit 的接收方处理, 以便复用 closeEvent 逻辑。
        """
        active_count = 0
        if self._task_controller:
            try:
                active_count = len(self._task_controller.get_active_tasks())
            except Exception:
                active_count = 0

        if active_count > 0:
            reply = QMessageBox.question(
                None,
                self.tr("确认退出"),
                self.tr(
                    "还有 %1 个任务正在运行。\n\n确定要退出 %2 吗？\n退出后所有运行中的任务都将停止。",
                    active_count,
                    APP_NAME,
                ),
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        self.request_quit.emit()

    # ---------- Tooltip 刷新 ----------
    def _refresh_tooltip(self):
        """根据 TaskController 统计任务状态并更新 tooltip"""
        lines = [APP_NAME]

        if self._task_controller:
            try:
                all_tasks = self._task_controller.get_all_tasks()
                total = len(all_tasks)
                active_count = len(self._task_controller.get_active_tasks())

                countdown_count = 0
                from ..models.enums import TaskStatus
                for task in all_tasks.values():
                    if getattr(task, 'status', None) == TaskStatus.COUNTDOWN:
                        countdown_count += 1

                lines.append(self.tr("任务总数: %1", total))
                lines.append(self.tr("运行中: %1", active_count))
                lines.append(self.tr("等待中: %1", countdown_count))
            except Exception:
                pass

        self.setToolTip("\n".join(lines))

    # ---------- 多语言 ----------
    def _retranslate(self):
        self.open_action.setText(self.tr("打开 %1", APP_NAME))
        self.quit_action.setText(self.tr("退出程序"))
