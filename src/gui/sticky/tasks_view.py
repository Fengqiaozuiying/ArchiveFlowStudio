# src/gui/sticky/tasks_view.py
"""
任务面板 - 按任务组Tab展示激活中的任务Widgets
"""

import math
import time
from datetime import datetime

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QFrame, QSizePolicy, QPushButton)
from PySide6.QtCore import Qt, Signal, QTimer, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QColor, QBrush, QFontMetrics

from ...controllers.task_controller import TaskController
from ...models.enums import TaskStatus
from ...utils.theme_palette import accent_rgba, runtime_accent, current_colors


class TasksView(QWidget):
    """任务面板主视图"""

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)
        self._controller = task_controller
        self._is_dark = True
        self._linger_seconds = 60
        # 已结束任务的保留计时: task_id -> 计时起点 (time.monotonic())
        self._finished_since = {}
        # 当前正在悬浮窗中展示的已结束任务, 供保留时间到期时触发刷新
        self._shown_finished = set()
        self._current_tab = 0
        self._grid_frames = []
        self._tab_buttons = []
        self._tab_names = []

        self._setup_ui()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._refresh)

        self._controller.task_status_changed.connect(
            self._on_task_status_changed)
        self._controller.countdown_tick.connect(self._on_countdown_tick)
        self._controller.groups_changed.connect(self._refresh)
        self._controller.group_renamed.connect(self._refresh)
        self._controller.task_removed.connect(self._on_task_removed)

        self._linger_timer = QTimer(self)
        self._linger_timer.setInterval(1000)
        self._linger_timer.timeout.connect(self._check_linger)
        self._linger_timer.start()

        from ..theme import get_theme_manager
        get_theme_manager().theme_changed.connect(self._on_theme_changed)

        QTimer.singleShot(200, self._refresh)

    def _setup_ui(self):
        self._tabs_layout = QHBoxLayout()
        self._tabs_layout.setContentsMargins(6, 6, 6, 0)
        self._tabs_layout.setSpacing(4)

        self._content_container = QFrame()
        self._content_container.setObjectName("sticky_task_content")
        self._content_container.setStyleSheet(
            "QFrame#sticky_task_content { background-color: transparent; border: none; }"
        )
        self._content_layout = QVBoxLayout(self._content_container)
        self._content_layout.setContentsMargins(6, 4, 6, 6)
        self._content_layout.setSpacing(6)

        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        main.addLayout(self._tabs_layout)
        main.addWidget(self._content_container, 1)

    def set_linger_seconds(self, seconds: int):
        self._linger_seconds = max(1, seconds)

    def _on_theme_changed(self, theme):
        from ..theme import ThemeMode
        self._is_dark = theme.is_dark
        self._refresh()

    def _on_task_status_changed(self, task_id: str, status: TaskStatus):
        if not status.is_finished():
            # 任务重新开始运行/进入等待时必须立刻取消保留隐藏状态
            self._finished_since.pop(task_id, None)
            self._shown_finished.discard(task_id)

        visible = self._get_visible_tasks()
        self._shown_finished = {
            tid
            for tid, task in visible.items() if task.status.is_finished()
        }
        task = visible.get(task_id)
        if task is not None:
            widgets = [
                widget for widget in self.findChildren(TaskWidget)
                if widget._task is task
            ]
            if widgets and all(widget._group_id == task.config.group_id
                               for widget in widgets):
                for widget in widgets:
                    widget.update_task(task, self._is_dark)
                return

        self._schedule_refresh()

    def _on_task_removed(self, task_id: str):
        self._finished_since.pop(task_id, None)
        self._shown_finished.discard(task_id)
        self._schedule_refresh()

    def _schedule_refresh(self):
        if not self._refresh_timer.isActive():
            self._refresh_timer.start(0)

    def _on_countdown_tick(self, task_id: str, remaining: int):
        pass

    def _finished_elapsed(self, task_id: str, task, now: float) -> float:
        """任务结束至今的秒数, 缺结束时间时以首次观察到结束态的时刻起算。"""
        anchor = self._finished_since.get(task_id)
        if anchor is None:
            end_time = getattr(task, "end_time", None)
            if isinstance(end_time, datetime):
                anchor = now - max(
                    (datetime.now() - end_time).total_seconds(), 0.0)
            else:
                anchor = now
            self._finished_since[task_id] = anchor
        return max(now - anchor, 0.0)

    def _check_linger(self):
        """每秒检查已结束任务的保留时间, 到期后移出悬浮窗。"""
        tasks = self._controller.get_all_tasks()
        now = time.monotonic()
        for tid in list(self._shown_finished):
            task = tasks.get(tid)
            if (task is None
                    or not task.status.is_finished() or self._finished_elapsed(
                        tid, task, now) >= self._linger_seconds):
                self._refresh()
                break

    def _get_visible_tasks(self) -> dict:
        tasks = self._controller.get_all_tasks()
        now = time.monotonic()
        visible = {}
        for tid, task in tasks.items():
            status = task.status
            if status.is_finished():
                # 终态任务只保留 _linger_seconds 秒, 到期后不再展示
                if (self._finished_elapsed(tid, task, now)
                        < self._linger_seconds):
                    visible[tid] = task
                continue
            self._finished_since.pop(tid, None)
            if (status.is_active() or status == TaskStatus.COUNTDOWN
                    or status == TaskStatus.QUEUED):
                visible[tid] = task
        return visible

    def _refresh(self):
        self._clear_layout(self._content_layout)
        self._grid_frames = []

        visible = self._get_visible_tasks()
        self._shown_finished = {
            tid
            for tid, task in visible.items() if task.status.is_finished()
        }
        groups = self._controller.get_all_groups()

        if not visible:
            self._current_tab = 0
            empty = QLabel(self.tr("暂无激活中的任务"))
            empty.setAlignment(Qt.AlignCenter)
            if self._is_dark:
                empty.setStyleSheet("color: #666; font-size: 12px;")
            else:
                empty.setStyleSheet("color: #999; font-size: 12px;")
            self._content_layout.addWidget(empty)
            self._add_tab_row([self.tr("全部")])
            return

        groups_with_tasks = {}
        for tid, task in visible.items():
            gid = task.config.group_id or "default"
            if gid not in groups_with_tasks:
                groups_with_tasks[gid] = []
            groups_with_tasks[gid].append(tid)

        display_names = {}
        for gid in groups_with_tasks:
            gname = groups.get(gid, None)
            display_names[gid] = gname.name if gname else self.tr("默认组")

        sorted_groups = sorted(
            groups_with_tasks.items(),
            key=lambda x: (x[0] == "default", display_names.get(x[0], "")))

        tab_names = [self.tr("全部")]
        all_tids = []
        for gid, tids in sorted_groups:
            tab_names.append(display_names[gid])
            all_tids.extend(tids)

        self._add_tab_row(tab_names)

        # Tab 0: 全部
        all_frame = QFrame()
        all_grid = FlowLayout(all_frame)
        all_grid.setSpacing(8)
        all_grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        for tid in all_tids:
            task = visible[tid]
            widget = TaskWidget(task, self._is_dark)
            all_grid.addWidget(widget)
        self._content_layout.addWidget(all_frame)
        self._grid_frames.append(all_frame)

        # Tab 1~N: 按分组
        for gid, tids in sorted_groups:
            grid_frame = QFrame()
            grid_layout = FlowLayout(grid_frame)
            grid_layout.setSpacing(8)
            grid_layout.setAlignment(Qt.AlignLeft | Qt.AlignTop)

            for tid in tids:
                task = visible[tid]
                widget = TaskWidget(task, self._is_dark)
                grid_layout.addWidget(widget)

            self._content_layout.addWidget(grid_frame)
            self._grid_frames.append(grid_frame)

        self._content_layout.setAlignment(Qt.AlignTop)

        if self._current_tab >= len(self._grid_frames):
            self._current_tab = 0
        self._apply_tab_selection()

    @staticmethod
    def _clear_layout(layout):
        """把布局里的控件立即摘出并销毁, 不依赖延迟删除, 避免旧控件残留叠在新控件上。"""
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                TasksView._clear_layout(item.layout())

    def _add_tab_row(self, names: list):
        """同步 Tab 按钮; 名称未变化时复用现有按钮, 只刷新文字与样式。"""
        names = list(names)
        if names == self._tab_names and len(self._tab_buttons) == len(names):
            for btn, name in zip(self._tab_buttons, names):
                btn.setText(self._truncate_tab_name(name))
            self._apply_tab_styles()
            return

        self._clear_layout(self._tabs_layout)
        self._tab_buttons = []
        self._tab_names = names

        for idx, name in enumerate(names):
            btn = QPushButton(self._truncate_tab_name(name))
            btn.setObjectName("sticky_tab")
            btn.setFixedHeight(22)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked, i=idx: self._select_tab(i))
            self._tab_buttons.append(btn)
            self._tabs_layout.addWidget(btn)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._tabs_layout.addWidget(spacer)

        self._apply_tab_styles()

    def _apply_tab_styles(self):
        for idx, btn in enumerate(self._tab_buttons):
            selected = (idx == self._current_tab)
            if self._is_dark:
                if selected:
                    btn.setStyleSheet(f"""
                        QPushButton#sticky_tab {{
                            background-color: {accent_rgba(0.25)};
                            border: 1px solid {accent_rgba(0.5)};
                            border-radius: 11px;
                            color: #ffffff;
                            font-size: 10px;
                            font-weight: bold;
                            padding: 0px 10px;
                        }}
                    """)
                else:
                    btn.setStyleSheet("""
                        QPushButton#sticky_tab {
                            background-color: transparent;
                            border: 1px solid #3c3c3c;
                            border-radius: 11px;
                            color: #888888;
                            font-size: 10px;
                            padding: 0px 10px;
                        }
                        QPushButton#sticky_tab:hover {
                            background-color: rgba(255, 255, 255, 0.06);
                            color: #cccccc;
                            border-color: #505050;
                        }
                    """)
            else:
                if selected:
                    btn.setStyleSheet(f"""
                        QPushButton#sticky_tab {{
                            background-color: {accent_rgba(0.15)};
                            border: 1px solid {accent_rgba(0.4)};
                            border-radius: 11px;
                            color: {runtime_accent()};
                            font-size: 10px;
                            font-weight: bold;
                            padding: 0px 10px;
                        }}
                    """)
                else:
                    btn.setStyleSheet("""
                        QPushButton#sticky_tab {
                            background-color: transparent;
                            border: 1px solid #d0d0d0;
                            border-radius: 11px;
                            color: #888888;
                            font-size: 10px;
                            padding: 0px 10px;
                        }
                        QPushButton#sticky_tab:hover {
                            background-color: rgba(0, 0, 0, 0.04);
                            color: #333333;
                            border-color: #b0b0b0;
                        }
                    """)

    def _select_tab(self, idx: int):
        if idx == self._current_tab:
            return
        self._current_tab = idx
        self._apply_tab_selection()

    def _apply_tab_selection(self):
        for i, frame in enumerate(self._grid_frames):
            frame.setVisible(i == self._current_tab)
        self._apply_tab_styles()

    def _truncate_tab_name(self, name: str) -> str:
        if len(name) <= 5:
            return name
        elif len(name) <= 10:
            return name
        else:
            return name[:10] + "..."


class FlowLayout(QVBoxLayout):
    """简单的流式布局 - 每行放满后换行"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSpacing(8)
        self.setContentsMargins(0, 0, 0, 0)
        self._row_layouts = []

    def addWidget(self, widget):
        if not self._row_layouts:
            row = QHBoxLayout()
            row.setSpacing(8)
            row.setContentsMargins(0, 0, 0, 0)
            row.setAlignment(Qt.AlignLeft)
            self._row_layouts.append(row)
            super().addLayout(row)

        row = self._row_layouts[-1]
        if row.count() >= 4:
            row = QHBoxLayout()
            row.setSpacing(8)
            row.setContentsMargins(0, 0, 0, 0)
            row.setAlignment(Qt.AlignLeft)
            self._row_layouts.append(row)
            super().addLayout(row)

        row.addWidget(widget)


class TaskWidget(QWidget):
    """单个任务的方形widget - 进度环 + 呼吸灯"""

    def __init__(self, task, is_dark: bool, parent=None):
        super().__init__(parent)
        self._task = task
        self._group_id = task.config.group_id
        self._is_dark = is_dark
        self._breath_phase = 0.0

        self.setFixedSize(70, 92)
        self.setCursor(Qt.ArrowCursor)

        self._breath_timer = QTimer(self)
        self._breath_timer.setInterval(50)
        self._breath_timer.timeout.connect(self._advance_breath)
        self._breath_timer.start()

    def update_task(self, task, is_dark: bool):
        self._task = task
        self._group_id = task.config.group_id
        self._is_dark = is_dark
        self.update()

    def _advance_breath(self):
        self._breath_phase += 0.08
        if self._breath_phase > 6.28:
            self._breath_phase -= 6.28
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        from ..theme import get_theme_manager
        theme_manager = get_theme_manager()
        colors = current_colors()

        w = self.width() - 2
        h = self.height() - 2
        x = 1
        y = 1

        if self._is_dark:
            bg = QColor(colors["surface"])
            border = QColor(colors["border"])
            text_color = QColor(colors["text"])
            dim_color = QColor(colors["muted"])
        else:
            bg = QColor(colors["base"])
            border = QColor(colors["border"])
            text_color = QColor(colors["text"])
            dim_color = QColor(colors["muted"])

        painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(x, y, w, h, 8, 8)

        painter.setPen(QPen(border, 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(x, y, w, h, 8, 8)

        status = self._task.status
        circle_cx = w / 2 + x
        circle_cy = 32 + y
        circle_r = 22

        arc_rect = QRectF(circle_cx - circle_r, circle_cy - circle_r,
                          circle_r * 2, circle_r * 2)

        bg_arc = QPen(
            QColor("#3c3c3c") if self._is_dark else QColor("#d0d0d0"), 3)
        bg_arc.setCapStyle(Qt.RoundCap)
        painter.setPen(bg_arc)
        painter.drawArc(arc_rect, 0, 360 * 16)

        progress = self._get_progress()
        color = self._get_status_color()

        if status == TaskStatus.COMPLETED:
            arc_pen = QPen(color, 3)
            arc_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(arc_pen)
            painter.drawArc(arc_rect, 90 * 16, -360 * 16)
        elif progress > 0:
            arc_pen = QPen(color, 3)
            arc_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(arc_pen)
            span = int(-progress * 360 * 16)
            painter.drawArc(arc_rect, 90 * 16, span)

        breath_alpha = int(40 + 100 *
                           (math.sin(self._breath_phase * 0.5) + 0.5))
        breath_color = QColor(color.red(), color.green(), color.blue(),
                              breath_alpha)

        inner_r = circle_r - 3
        if status.is_active(
        ) or status == TaskStatus.COUNTDOWN or status == TaskStatus.QUEUED:
            painter.setPen(Qt.NoPen)
            painter.setBrush(breath_color)
            painter.drawEllipse(QPointF(circle_cx, circle_cy), inner_r,
                                inner_r)

        font = painter.font()
        font.setPointSize(7)
        painter.setFont(font)
        painter.setPen(text_color)

        circle_text = self._get_circle_text()
        fm = QFontMetrics(font)
        cw = fm.horizontalAdvance(circle_text)
        painter.drawText(int(circle_cx - cw / 2), int(circle_cy + 3),
                         circle_text)

        painter.setPen(color)
        font = painter.font()
        font.setPointSize(7)
        painter.setFont(font)
        fm = QFontMetrics(font)

        mid_text = self._get_mid_text()
        mw = fm.horizontalAdvance(mid_text)
        painter.drawText(int(circle_cx - mw / 2),
                         int(circle_cy + circle_r + 13), mid_text)

        font = painter.font()
        font.setPointSize(8)
        painter.setFont(font)

        name = self._task.config.task_name
        fm = QFontMetrics(font)
        name_w = fm.horizontalAdvance(name)
        if name_w > w - 10:
            while fm.horizontalAdvance(name +
                                       "...") > w - 10 and len(name) > 1:
                name = name[:-1]
            name = name + "..."

        painter.setPen(text_color)
        painter.drawText(x + 5, h - 16 + y, w - 10, 14,
                         Qt.AlignHCenter | Qt.AlignBottom, name)

        timer_text = self._get_bottom_timer()
        if timer_text:
            if self._is_dark:
                painter.setPen(QColor("#888888"))
            else:
                painter.setPen(QColor("#999999"))
            font = painter.font()
            font.setPointSize(6)
            painter.setFont(font)
            fm = QFontMetrics(font)
            tw = fm.horizontalAdvance(timer_text)
            painter.drawText(int(x + w / 2 - tw / 2), h - 6 + y, timer_text)

    def _get_progress(self) -> float:
        status = self._task.status
        if status == TaskStatus.COMPLETED:
            return 1.0
        if status.is_active():
            module_total = self._task.current_run_total_modules or 0
            if module_total > 0:
                module_done = self._task.current_run_modules_done or 0
                return min(module_done / module_total, 1.0)

            folder_total = self._task.total_folders or 0
            folder_done = self._task.processed_folders or 0
            if folder_total > 0:
                return min(folder_done / folder_total, 1.0)
            return 0.0
        if status == TaskStatus.COUNTDOWN:
            remaining = getattr(self._task, 'countdown_remaining', 0) or 0
            if remaining > 0:
                schedule = self._task.config.schedule_time or 1
                return 1.0 - min(remaining / max(schedule, 1), 1.0)
            return 0.0
        return 0.0

    def _get_status_color(self) -> QColor:
        status = self._task.status
        return QColor(status.dot_color())

    def _get_circle_text(self) -> str:
        status = self._task.status
        if status == TaskStatus.QUEUED:
            return "◉"
        if status == TaskStatus.COUNTDOWN:
            remaining = getattr(self._task, 'countdown_remaining', 0) or 0
            mm = remaining // 60
            ss = remaining % 60
            return f"{mm:02d}:{ss:02d}"
        if status.is_active():
            if self._task.start_time:
                delta = datetime.now() - self._task.start_time
                seconds = int(delta.total_seconds())
                mm = seconds // 60
                ss = seconds % 60
                return f"{mm:02d}:{ss:02d}"
            return "--:--"
        if self._task.end_time and self._task.start_time:
            delta = self._task.end_time - self._task.start_time
            seconds = int(delta.total_seconds())
            mm = seconds // 60
            ss = seconds % 60
            return f"{mm:02d}:{ss:02d}"
        return "--:--"

    def _get_mid_text(self) -> str:
        status = self._task.status
        if status == TaskStatus.QUEUED:
            return self.tr("队列等待中")
        if status == TaskStatus.COUNTDOWN:
            return self.tr("待执行")
        if status.is_active():
            mod_total = self._task.current_run_total_modules or 0
            if mod_total > 0:
                # 只显示已完成模块：模块内的部分进度不计入整数计数
                done = min(int(self._task.current_run_modules_done or 0),
                           mod_total)
                return f"{done}/{mod_total}"
            folder_total = self._task.total_folders or 0
            if folder_total > 0:
                done = min(int(self._task.processed_folders or 0),
                           folder_total)
                return f"{done}/{folder_total}"
            p = self._get_progress()
            if p > 0:
                return f"{int(p * 100)}%"
            return self.tr("运行中")
        if status == TaskStatus.COMPLETED:
            return self.tr("已完成")
        if status.is_finished():
            return self.tr("已结束")
        return ""

    def _get_bottom_timer(self) -> str:
        return ""
