# src/gui/content/content_widget.py
"""
内容区域主组件 - 管理欢迎页、设置页和任务视图
"""

import random
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QStackedWidget, QLabel)
from PySide6.QtCore import Qt, Signal, QEvent

from ...controllers.task_controller import TaskController
from ...models.settings import GlobalSettings
from ...utils.path_utils import get_icons_dir
from ...utils.performance_profiler import profiler
from .welcome_tab import WelcomeTab
from .overview_tab import OverviewTab
from .help_tab import HelpTab
from .settings_tab import SettingsTab
from .task_view import TaskView
from .modules_tab import ModuleHomePage, ModuleEditPage, ModuleDefaultsPage
from .statistics_tab import StatisticsTab


def _pick_random_logo() -> Optional[Path]:
    """从 Yingest 目录随机选一个 Logo SVG，应用启动时选一次，主页三页共享"""
    try:
        svg_files = list((get_icons_dir() / "Yingest").glob("Logo*.svg"))
        if svg_files:
            return random.choice(svg_files)
    except Exception:
        pass
    return None


class ContentWidget(QWidget):
    """内容区域主组件"""

    task_selected = Signal(str)
    task_settings_saved = Signal(str)
    task_stop_requested = Signal(str)
    status_message = Signal(str, str)

    PAGE_OVERVIEW = 0
    PAGE_STATISTICS = 1
    PAGE_ABOUT = 2
    PAGE_HELP = 3
    PAGE_SETTINGS = 4
    PAGE_TASKS_OVERVIEW = 5
    PAGE_MODULES_HOME = 6
    PAGE_MODULES_EDIT = 7
    PAGE_MODULES_DEFAULTS = 8
    PAGE_TASK_OFFSET = 10

    PAGE_MAP = {
        "overview": 0,
        "statistics": 1,
        "about": 2,
        "help": 3,
        "settings": 4,
        "tasks": 5,
        "loaded_modules": 6,
        "edit_modules": 7,
        "module_defaults": 8,
    }

    def __init__(self,
                 task_controller: TaskController,
                 parent=None,
                 global_settings: Optional[GlobalSettings] = None):
        super().__init__(parent)

        self.task_controller = task_controller
        self._global_settings = global_settings
        self.current_task_id: Optional[str] = None
        self.task_views: dict[str, TaskView] = {}
        self._last_home_subpage: str = "overview"
        self._last_info_subpage: str = "about"
        self._last_task_id: Optional[str] = None

        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.stacked = QStackedWidget()
        layout.addWidget(self.stacked)

        shared_logo_path = _pick_random_logo()

        self.overview_tab = OverviewTab(self.task_controller,
                                        bg_logo_path=shared_logo_path)
        self.overview_tab.open_task_requested.connect(self.task_selected.emit)
        self.stacked.addWidget(self.overview_tab)

        self.statistics_tab = StatisticsTab(self.task_controller)
        self.stacked.addWidget(self.statistics_tab)

        self.about_tab = WelcomeTab(bg_logo_path=shared_logo_path)
        self.stacked.addWidget(self.about_tab)

        self.help_tab = HelpTab(bg_logo_path=shared_logo_path)
        self.stacked.addWidget(self.help_tab)

        self.settings_tab = SettingsTab(global_settings=self._global_settings)
        self.settings_tab.settings_changed.connect(self._on_settings_changed)
        self.stacked.addWidget(self.settings_tab)

        self.tasks_overview = QWidget()
        tasks_layout = QVBoxLayout(self.tasks_overview)
        tasks_layout.setContentsMargins(20, 20, 20, 20)
        tasks_layout.setAlignment(Qt.AlignCenter)

        self._no_task_label = QLabel(self.tr('暂无任务\n\n请点击侧边栏顶部的"＋"按钮添加任务'))
        self._no_task_label.setAlignment(Qt.AlignCenter)
        self._no_task_label.setStyleSheet(
            "font-size: 16px; color: #888888; line-height: 1.5;")
        tasks_layout.addWidget(self._no_task_label)

        self.stacked.addWidget(self.tasks_overview)

        self.module_home_page = ModuleHomePage(self.task_controller)
        self.stacked.addWidget(self.module_home_page)

        self.module_edit_page = ModuleEditPage(self.task_controller)
        self.stacked.addWidget(self.module_edit_page)

        self.module_defaults_page = ModuleDefaultsPage(self.task_controller)
        self.stacked.addWidget(self.module_defaults_page)

        self.module_edit_page._on_modules_changed = self._on_modules_changed

    def _on_modules_changed(self):
        self.module_home_page.refresh_all()
        self.module_defaults_page.refresh_all()
        # 模块安装/卸载后，已缓存的任务视图也要刷新，让其设置页重建分组
        for view in self.task_views.values():
            view.refresh()

    def _on_settings_changed(self):
        pass

    def show_home(self, subpage: Optional[str] = None):
        """显示主页指定子页，若 subpage=None 则恢复上次"""
        self.current_task_id = None
        if subpage is None:
            subpage = self._last_home_subpage
        else:
            self._last_home_subpage = subpage
        index = self.PAGE_MAP.get(subpage, self.PAGE_OVERVIEW)
        self.stacked.setCurrentIndex(index)

    def show_home_overview(self):
        self.show_home("overview")

    def show_home_statistics(self):
        self.show_home("statistics")
        self.statistics_tab.refresh()

    def show_info(self, subpage: Optional[str] = None):
        """显示信息窗格指定子页"""
        self.current_task_id = None
        if subpage is None:
            subpage = self._last_info_subpage
        else:
            self._last_info_subpage = subpage
        index = self.PAGE_MAP.get(subpage, self.PAGE_ABOUT)
        self.stacked.setCurrentIndex(index)

    def show_info_about(self):
        self.show_info("about")

    def show_info_help(self):
        self.show_info("help")

    def show_settings(self):
        """显示全局设置页"""
        self.stacked.setCurrentIndex(self.PAGE_SETTINGS)
        self.current_task_id = None
        self.settings_tab._load_settings()

    def show_tasks(self):
        """显示任务导航页的空状态"""
        self.stacked.setCurrentIndex(self.PAGE_TASKS_OVERVIEW)
        self.current_task_id = None

    def show_modules_home(self):
        self.module_home_page.refresh_all()
        self.stacked.setCurrentIndex(self.PAGE_MODULES_HOME)
        self.current_task_id = None

    def show_modules_edit(self):
        self.module_edit_page.refresh_all()
        self.stacked.setCurrentIndex(self.PAGE_MODULES_EDIT)
        self.current_task_id = None

    def show_modules_defaults(self):
        self.module_defaults_page.refresh_all()
        self.stacked.setCurrentIndex(self.PAGE_MODULES_DEFAULTS)
        self.current_task_id = None

    def show_modules(self, page: str = "loaded_modules"):
        """显示模块相关页面，page 取值：loaded_modules / edit_modules / module_defaults。"""
        if page == "edit_modules":
            self.show_modules_edit()
        elif page == "module_defaults":
            self.show_modules_defaults()
        else:
            self.show_modules_home()

    def _create_task_view(self, task_id: str) -> Optional[TaskView]:
        task = self.task_controller.get_task(task_id)
        if not task:
            return None
        with profiler.trace_block(f"新建 TaskView [{task_id}]"):
            view = TaskView(task_id, self.task_controller)
        self.task_views[task_id] = view
        view.settings_saved.connect(self.task_settings_saved.emit)
        view.task_stop_requested.connect(self.task_stop_requested.emit)
        view.settings_tab.status_message.connect(self.status_message.emit)
        self.stacked.addWidget(view)
        return view

    def warmup_tasks(self, task_ids: list, progress_callback=None):
        total = len(task_ids)
        for idx, tid in enumerate(task_ids):
            if tid in self.task_views:
                continue
            self._create_task_view(tid)
            if progress_callback:
                progress_callback(idx + 1, total)

    def show_task(self, task_id: str, initial_tab: Optional[int] = None):
        """显示任务详情"""
        profiler.section(f"切换到任务 [{task_id}]")
        profiler.info(
            f"show_task 开始, task_views 缓存已有 {len(self.task_views)} 个")

        self.current_task_id = task_id
        self._last_task_id = task_id
        view_created = False

        if task_id not in self.task_views:
            if self._create_task_view(task_id):
                view_created = True
                profiler.info(f"TaskView 已创建, 初始tab={initial_tab}")

        view = self.task_views.get(task_id)
        if view:
            self.stacked.setCurrentWidget(view)
            with profiler.trace_block(f"refresh TaskView [{task_id}]"):
                view.refresh()
            if view_created or initial_tab is not None:
                with profiler.trace_block(f"切换tab到 index={initial_tab or 0}"):
                    view.tab_widget.setCurrentIndex(0 if initial_tab is
                                                    None else initial_tab)

    def get_current_page_id(self) -> str:
        """获取当前页面标识（用于保存到 settings.last_page）"""
        if self.current_task_id:
            return "tasks"
        idx = self.stacked.currentIndex()
        for key, val in self.PAGE_MAP.items():
            if val == idx:
                return key
        return "overview"

    def restore_last_task(self) -> bool:
        """恢复上次查看的任务，若任务已删除则返回 False"""
        if self._last_task_id and self._last_task_id in self.task_controller.get_all_tasks(
        ):
            self.show_task(self._last_task_id)
            return True
        return False

    def refresh_task(self, task_id: str):
        """刷新任务视图"""
        if task_id in self.task_views:
            self.task_views[task_id].refresh()

    def remove_task(self, task_id: str):
        """移除任务视图"""
        if task_id in self.task_views:
            view = self.task_views[task_id]
            self.stacked.removeWidget(view)
            view.deleteLater()
            del self.task_views[task_id]

        if self.current_task_id == task_id:
            self.current_task_id = None
            self.show_home_overview()

    def _retranslate(self):
        self._no_task_label.setText(self.tr('暂无任务\n\n请点击侧边栏顶部的"＋"按钮添加任务'))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
