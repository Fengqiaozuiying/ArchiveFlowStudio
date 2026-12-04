# src/gui/system_tray.py
"""
系统托盘图标 —— 常驻显示，右键菜单 + 悬停统计提示
"""

from typing import cast

from PySide6.QtCore import QEvent, Qt, Signal, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QSystemTrayIcon
from .widgets.rounded_menu import RoundedMenu
from .dialogs.message_dialog import MessageDialog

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
        self._quit_confirmation_dialog = None
        self._popup_blocking_tray = False
        self._modal_sticky_window = None
        self._modal_sticky_was_topmost = False
        self._stopping = False
        self._tooltip_timer = QTimer(self)
        self._tooltip_timer.setInterval(2000)
        self._tooltip_timer.timeout.connect(self._refresh_tooltip)

        self._build_menu()
        self.activated.connect(self._on_activated)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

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
        self._stopping = True
        self._tooltip_timer.stop()
        self.hide()
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)

    # ---------- 菜单 ----------
    def _build_menu(self):
        menu = RoundedMenu()
        self._context_menu = menu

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
        dialog = self._visible_dialog()
        if dialog is not None:
            self._block_tray_for_popup()
            self._activate_dialog(dialog)
            return
        if reason == QSystemTrayIcon.DoubleClick:
            operation_logger.log_tray_action("双击托盘图标 → 请求显示主窗口")
            self.request_show_window.emit()

    def eventFilter(self, watched, event):
        if isinstance(watched, QDialog):
            if event.type() == QEvent.Show:
                self._block_tray_for_popup()
                QTimer.singleShot(0, self._activate_visible_dialog)
            elif event.type() in (QEvent.Hide, QEvent.Close):
                QTimer.singleShot(0, self._sync_dialog_state)
        return super().eventFilter(watched, event)

    def _visible_dialog(self):
        app = QApplication.instance()
        if app is None:
            return None

        dialog = QApplication.activeModalWidget()
        if isinstance(dialog, QDialog) and dialog.isVisible():
            return dialog

        dialog = QApplication.activeWindow()
        if isinstance(dialog, QDialog) and dialog.isVisible():
            return dialog

        return next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget, QDialog) and widget.isVisible()),
                    None)

    def _block_tray_for_popup(self):
        if not self._popup_blocking_tray:
            self._popup_blocking_tray = True
            self.setContextMenu(cast(QMenu, None))
            if self._context_menu.isVisible():
                self._context_menu.close()

            sticky_window = getattr(self.parent(), "_sticky_window", None)
            self._modal_sticky_was_topmost = bool(
                sticky_window is not None
                and sticky_window._always_on_top)
            self._modal_sticky_window = (
                sticky_window if self._modal_sticky_was_topmost else None)
            if (sticky_window is not None
                    and self._modal_sticky_was_topmost):
                sticky_window._set_always_on_top(False)
                sticky_window.lower()
    def _activate_dialog(self, dialog):
        QApplication.alert(dialog, 0)
        dialog.raise_()
        dialog.activateWindow()

    def _activate_visible_dialog(self):
        dialog = self._visible_dialog()
        if dialog is not None:
            dialog.raise_()
            dialog.activateWindow()

    def _sync_dialog_state(self):
        if self._stopping:
            return
        dialog = self._visible_dialog()
        if dialog is not None:
            self._block_tray_for_popup()
            return
        if not self._popup_blocking_tray:
            return

        self._popup_blocking_tray = False
        self.setContextMenu(self._context_menu)
        sticky_window = self._modal_sticky_window
        self._modal_sticky_window = None
        if (self._modal_sticky_was_topmost and not self._stopping
                and sticky_window is not None
                and getattr(self.parent(), "_sticky_window", None)
                is sticky_window):
            sticky_window._set_always_on_top(True)
            if sticky_window.isVisible():
                sticky_window.raise_()
        self._modal_sticky_was_topmost = False

    def _on_quit_triggered(self):
        """
        从托盘菜单触发退出 —— 这里只做弹窗确认,
        真正的退出由 MainWindow.request_quit 的接收方处理, 以便复用 closeEvent 逻辑。
        """
        dialog = self._visible_dialog()
        if dialog is not None or self._quit_confirmation_dialog is not None:
            dialog = dialog or self._quit_confirmation_dialog
            self._activate_dialog(dialog)
            return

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

        parent = self.parent()
        dialog = None
        try:
            dialog = MessageDialog(
                self.tr("确认退出"),
                message,
                MessageDialog.TYPE_QUESTION,
                parent=parent,
                yes_text=self.tr("退出"),
                no_text=self.tr("取消"),
            )
            dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            self._quit_confirmation_dialog = dialog
            should_exit = dialog.exec() == QDialog.Accepted
        finally:
            self._quit_confirmation_dialog = None
            if dialog is not None:
                dialog.deleteLater()
            self._sync_dialog_state()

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
