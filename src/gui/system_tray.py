# src/gui/system_tray.py
"""
系统托盘图标 —— 常驻显示，右键菜单 + 悬停统计提示
"""

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QSystemTrayIcon
from .widgets.rounded_menu import RoundedMenu
from .dialogs.message_dialog import show_question

from ..utils.constants import APP_NAME
from ..utils.user_operation_logger import operation_logger
from ..models.enums import TaskStatus

_STATUS_DETAIL_ORDER = [
    TaskStatus.RUNNING,
    TaskStatus.PAUSING,
    TaskStatus.STOPPING,
    TaskStatus.PENDING,
    TaskStatus.WAITING_RESUME,
    TaskStatus.COUNTDOWN,
    TaskStatus.COMPLETED,
    TaskStatus.IDLE,
    TaskStatus.FAILED,
    TaskStatus.INTERRUPTED,
]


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
    request_show_sticky = Signal()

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
        menu = RoundedMenu()

        self.open_action = QAction(self.tr("打开 %1", APP_NAME), self)
        self.open_action.triggered.connect(self.request_show_window)
        menu.addAction(self.open_action)

        menu.addSeparator()

        self.sticky_action = QAction(self.tr("打开悬浮窗"), self)
        self.sticky_action.triggered.connect(self.request_show_sticky)
        menu.addAction(self.sticky_action)

        menu.addSeparator()

        self.quit_action = QAction(self.tr("退出程序"), self)
        self.quit_action.triggered.connect(self._on_quit_triggered)
        menu.addAction(self.quit_action)

        self.setContextMenu(menu)

    # ---------- 事件 ----------
    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            operation_logger.log_tray_action("双击托盘图标 → 请求显示主窗口")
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

        operation_logger.log_tray_action(
            f"点击退出菜单 (active_tasks={active_count})")

        if active_count > 0:
            message = self.tr(
                "还有 %1 个任务正在运行。\n\n确定要退出 %2 吗？\n退出后所有运行中的任务都将停止。",
                active_count,
                APP_NAME,
            )
        else:
            message = self.tr("确定要退出 %1 吗？", APP_NAME)

        should_exit = show_question(
            self.tr("确认退出"),
            message,
            yes_text=self.tr("退出"),
            no_text=self.tr("取消"),
        )
        if not should_exit:
            return

        operation_logger.log_tray_action(f"确认退出 (active_tasks={active_count})")
        self.request_quit.emit()

    # ---------- Tooltip 刷新 ----------
    def _refresh_tooltip(self):
        """根据 TaskController 统计任务状态并更新 tooltip（详细模式）"""
        lines = [APP_NAME]

        if self._task_controller:
            try:
                all_tasks = self._task_controller.get_all_tasks()
                total = len(all_tasks)

                status_counts = {}
                for task in all_tasks.values():
                    st = getattr(task, 'status', None)
                    if st is not None:
                        status_counts[st] = status_counts.get(st, 0) + 1

                detail_parts = []
                for st in _STATUS_DETAIL_ORDER:
                    count = status_counts.get(st, 0)
                    if count > 0:
                        blink = st.dot_blink()
                        name = st.display_name()
                        if blink == "fast":
                            label = f"{name}(快闪)×{count}"
                        elif blink == "slow":
                            label = f"{name}(慢闪)×{count}"
                        else:
                            label = f"{name}×{count}"
                        detail_parts.append(f"●{label}")

                if detail_parts:
                    lines.append(self.tr("共 %1 个任务", total))
                    lines.append("  ".join(detail_parts))
                else:
                    lines.append(self.tr("共 %1 个任务", total))
                    lines.append(self.tr("无任务"))
            except Exception:
                pass

        self.setToolTip("\n".join(lines))

    # ---------- 多语言 ----------
    def _retranslate(self):
        self.open_action.setText(self.tr("打开 %1", APP_NAME))
        self.quit_action.setText(self.tr("退出程序"))
