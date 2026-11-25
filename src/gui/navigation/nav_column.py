# src/gui/navigation/nav_column.py
"""
总导航列 - 主页、设置、任务 (纯图标)
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QPushButton, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize, QEvent
from PySide6.QtGui import QIcon

from ...utils.icon_loader import get_icon_loader
from ..styles import apply_style


class NavColumn(QWidget):
    """总导航列 - 纯图标"""

    home_clicked = Signal()
    settings_clicked = Signal()
    modules_clicked = Signal()
    tasks_clicked = Signal()
    info_clicked = Signal()
    toggle_sidebar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._current_selection = "home"
        self._icon_size = 32

        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        self.setObjectName("nav_column")
        self.setFixedWidth(56)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 16, 8, 16)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignTop)

        # 主页按钮
        self.home_btn = NavIconButton("home", self.tr("主页"))
        self.home_btn.clicked.connect(self._on_home_clicked)
        self.home_btn.set_selected(True)
        layout.addWidget(self.home_btn, alignment=Qt.AlignHCenter)

        self.tasks_btn = NavIconButton("tasks", self.tr("任务"))
        self.tasks_btn.clicked.connect(self._on_tasks_clicked)
        layout.addWidget(self.tasks_btn, alignment=Qt.AlignHCenter)

        self.modules_btn = NavIconButton("modules", self.tr("模块"))
        self.modules_btn.clicked.connect(self._on_modules_clicked)
        layout.addWidget(self.modules_btn, alignment=Qt.AlignHCenter)

        self.info_btn = NavIconButton("info", self.tr("信息"))
        self.info_btn.clicked.connect(self._on_info_clicked)
        layout.addWidget(self.info_btn, alignment=Qt.AlignHCenter)

        layout.addStretch()

        self.settings_btn = NavIconButton("settings", self.tr("设置"))
        self.settings_btn.clicked.connect(self._on_settings_clicked)
        layout.addWidget(self.settings_btn, alignment=Qt.AlignHCenter)

    def _on_home_clicked(self):
        """主页点击"""
        if self._current_selection == "home":
            self.toggle_sidebar.emit()
        else:
            self._select_item("home")
            self.home_clicked.emit()

    def _on_settings_clicked(self):
        """设置点击"""
        if self._current_selection == "settings":
            self.toggle_sidebar.emit()
        else:
            self._select_item("settings")
            self.settings_clicked.emit()

    def _on_tasks_clicked(self):
        """任务点击"""
        if self._current_selection == "tasks":
            self.toggle_sidebar.emit()
        else:
            self._select_item("tasks")
            self.tasks_clicked.emit()

    def _on_modules_clicked(self):
        """模块点击"""
        if self._current_selection == "modules":
            self.toggle_sidebar.emit()
        else:
            self._select_item("modules")
            self.modules_clicked.emit()

    def _on_info_clicked(self):
        """信息点击"""
        if self._current_selection == "info":
            self.toggle_sidebar.emit()
        else:
            self._select_item("info")
            self.info_clicked.emit()

    def _select_item(self, item_id: str):
        """选中导航项"""
        self._current_selection = item_id
        self.home_btn.set_selected(item_id == "home")
        self.settings_btn.set_selected(item_id == "settings")
        self.tasks_btn.set_selected(item_id == "tasks")
        self.modules_btn.set_selected(item_id == "modules")
        self.info_btn.set_selected(item_id == "info")

    def select_home(self):
        self._select_item("home")

    def select_settings(self):
        self._select_item("settings")

    def select_tasks(self):
        self._select_item("tasks")

    def select_modules(self):
        self._select_item("modules")

    def select_info(self):
        self._select_item("info")

    def _retranslate(self):
        self.home_btn.setToolTip(self.tr("主页"))
        self.tasks_btn.setToolTip(self.tr("任务"))
        self.modules_btn.setToolTip(self.tr("模块"))
        self.settings_btn.setToolTip(self.tr("设置"))
        self.info_btn.setToolTip(self.tr("信息"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()


class NavIconButton(QPushButton):
    """导航图标按钮 —— 背景随选中状态与主题令牌变化。"""

    clicked = Signal()

    _SELECTED_QSS = """
        #nav_icon_button {
            background-color: @selection@;
            border: none;
            border-radius: 8px;
            padding: 4px;
        }
        #nav_icon_button:hover {
            background-color: @selection_soft@;
        }
    """

    _IDLE_QSS = """
        #nav_icon_button {
            background-color: transparent;
            border: none;
            border-radius: 8px;
            padding: 4px;
        }
        #nav_icon_button:hover {
            background-color: @overlay_hover@;
        }
    """

    _FALLBACK_QSS = """
        #nav_icon_button {
            background-color: transparent;
            border: none;
            border-radius: 8px;
            font-size: 20px;
            padding: 4px;
        }
        #nav_icon_button:hover {
            background-color: @overlay_hover@;
        }
    """

    def __init__(self, icon_name: str, tooltip: str, parent=None):
        super().__init__(parent)

        self._icon_name = icon_name
        self._selected = False
        self._icon_size = 32

        self.setObjectName("nav_icon_button")
        self.setFixedSize(44, 44)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)

        self._apply_style()
        self._load_icon()

    def _apply_style(self):
        apply_style(self, self._SELECTED_QSS if self._selected
                    else self._IDLE_QSS)

    def _load_icon(self):
        """加载图标 - 使用导航图标"""
        self._apply_style()
        loader = get_icon_loader()
        icon = loader.get_navigation_icon(self._icon_name, self._icon_size)

        if not icon.isNull():
            self.setIcon(icon)
            self.setIconSize(QSize(self._icon_size, self._icon_size))
            return

        fallback = {
            "home": "🏠",
            "settings": "⚙️",
            "tasks": "📋",
            "modules": "🧩",
            "info": "ℹ️"
        }
        self.setIcon(QIcon())
        self.setText(fallback.get(self._icon_name, "❓"))
        apply_style(self, self._FALLBACK_QSS)

    def refresh_icon(self):
        """主题切换后重新渲染图标（主题管理器递归调用）。"""
        self._load_icon()

    def set_selected(self, selected: bool):
        """设置选中状态"""
        if self._selected == selected:
            return
        self._selected = selected
        self._apply_style()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)
