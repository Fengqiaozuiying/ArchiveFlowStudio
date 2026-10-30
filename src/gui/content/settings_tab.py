# src/gui/content/settings_tab.py
"""
全局设置页
"""

import json

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QComboBox, QSpinBox, QLineEdit,
                               QCheckBox, QGroupBox, QGridLayout, QPushButton,
                               QMessageBox)
from PySide6.QtCore import Qt, Signal, QEvent
from ..widgets.spinbox import NoWheelSpinBox
from PySide6.QtGui import QFont

from ...models.settings import GlobalSettings, ThemeMode, Language, StartupPage
from ...gui.theme import get_theme_manager
from ...utils.constants import DEFAULT_LANGUAGE
from ...utils.path_utils import get_config_path


class SettingsTab(QWidget):
    """全局设置页"""

    settings_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.settings = GlobalSettings()
        self._setup_ui()
        self._load_settings()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("""
            QScrollArea {
                background-color: transparent;
                border: none;
            }
        """)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(15)

        # 主题设置
        theme_group = self._create_theme_group()
        content_layout.addWidget(theme_group)

        # 启动页面设置
        startup_group = self._create_startup_group()
        content_layout.addWidget(startup_group)

        # 语言设置
        lang_group = self._create_language_group()
        content_layout.addWidget(lang_group)

        # 全局定时
        schedule_group = self._create_schedule_group()
        content_layout.addWidget(schedule_group)

        # 任务管理
        task_group = self._create_task_mgmt_group()
        content_layout.addWidget(task_group)

        # 提示框
        hint_group = self._create_hint_group()
        content_layout.addWidget(hint_group)

        # 底部弹簧
        content_layout.addStretch()

        # 保存按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.save_btn = QPushButton(self.tr("保存设置"))
        self.save_btn.clicked.connect(self._save_settings)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                font-weight: bold;
                padding: 8px 24px;
                border-radius: 4px;
                border: none;
            }
            QPushButton:hover {
                background-color: #1e8449;
            }
        """)
        btn_layout.addWidget(self.save_btn)
        content_layout.addLayout(btn_layout)

        scroll.setWidget(content)
        layout.addWidget(scroll)

    def _create_theme_group(self) -> QGroupBox:
        """创建主题设置组"""
        self.theme_group = QGroupBox(self.tr("主题设置"))
        layout = QGridLayout(self.theme_group)

        self.theme_label = QLabel(self.tr("主题模式:"))
        layout.addWidget(self.theme_label, 0, 0)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems([
            self.tr("跟随系统"),
            self.tr("浅色 (Light)"),
            self.tr("深色 (Dark)"),
        ])
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        layout.addWidget(self.theme_combo, 0, 1)

        return self.theme_group

    def _create_startup_group(self) -> QGroupBox:
        """创建启动页面设置组"""
        self.startup_group = QGroupBox(self.tr("启动设置"))
        layout = QGridLayout(self.startup_group)

        self.startup_label = QLabel(self.tr("打开软件时进入:"))
        layout.addWidget(self.startup_label, 0, 0)
        self.startup_combo = QComboBox()
        self.startup_combo.addItems([
            self.tr("上次打开的页面"),
            self.tr("主页 - 总览"),
            self.tr("主页 - 统计"),
            self.tr("信息 - 关于"),
            self.tr("信息 - 帮助"),
            self.tr("任务界面"),
            self.tr("模组界面"),
            self.tr("设置界面"),
        ])
        layout.addWidget(self.startup_combo, 0, 1)

        self.startup_hint = QLabel(
            self.tr("决定软件启动时默认打开哪个页面。选择「上次打开的页面」会自动记住并恢复上一次关闭前停留的页面。"))
        self.startup_hint.setWordWrap(True)
        self.startup_hint.setStyleSheet("color: #888;")
        layout.addWidget(self.startup_hint, 1, 0, 1, 2)

        self.minimize_to_tray_check = QCheckBox(self.tr("关闭按钮最小化到系统托盘"))
        layout.addWidget(self.minimize_to_tray_check, 2, 0, 1, 2)

        self.tray_hint = QLabel(
            self.tr("勾选后点击窗口关闭按钮只会隐藏界面，软件继续在托盘后台运行。\n托盘右键菜单可随时打开主窗口或完全退出。"))
        self.tray_hint.setWordWrap(True)
        self.tray_hint.setStyleSheet("color: #888;")
        layout.addWidget(self.tray_hint, 3, 0, 1, 2)

        return self.startup_group

    def _create_language_group(self) -> QGroupBox:
        """创建语言设置组"""
        self.lang_group = QGroupBox(self.tr("语言设置"))
        layout = QGridLayout(self.lang_group)

        self.lang_label = QLabel(self.tr("界面语言:"))
        layout.addWidget(self.lang_label, 0, 0)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems([
            self.tr("中文 (zh_cn)"),
            self.tr("English (en_us)"),
        ])
        layout.addWidget(self.lang_combo, 0, 1)

        return self.lang_group

    def _create_schedule_group(self) -> QGroupBox:
        """创建定时设置组"""
        self.schedule_group = QGroupBox(self.tr("全局定时设置"))
        layout = QGridLayout(self.schedule_group)

        self.schedule_hint = QLabel(
            self.tr("此时间作为全局默认值，每个任务可在自身设置中勾选\"使用全局设置\"来引用此处"))
        self.schedule_hint.setWordWrap(True)
        self.schedule_hint.setStyleSheet("color: #888;")
        layout.addWidget(self.schedule_hint, 0, 0, 1, 2)

        self.schedule_label = QLabel(self.tr("全局定时时间 (秒):"))
        layout.addWidget(self.schedule_label, 1, 0)
        self.schedule_spin = NoWheelSpinBox()
        self.schedule_spin.setRange(60, 86400)
        layout.addWidget(self.schedule_spin, 1, 1)

        return self.schedule_group

    def _create_task_mgmt_group(self) -> QGroupBox:
        self.task_mgmt_group = QGroupBox(self.tr("任务管理"))
        layout = QGridLayout(self.task_mgmt_group)

        self.max_completed_label = QLabel(self.tr("文件列表留存上限:"))
        layout.addWidget(self.max_completed_label, 0, 0)
        self.max_completed_spin = NoWheelSpinBox()
        self.max_completed_spin.setRange(0, 9999)
        self.max_completed_spin.setSpecialValueText(self.tr("0 = 不限制"))
        layout.addWidget(self.max_completed_spin, 0, 1)

        self.max_log_lines_label = QLabel(self.tr("运行日志最大行数:"))
        layout.addWidget(self.max_log_lines_label, 1, 0)
        self.max_log_lines_spin = NoWheelSpinBox()
        self.max_log_lines_spin.setRange(50, 50000)
        self.max_log_lines_spin.setSingleStep(50)
        layout.addWidget(self.max_log_lines_spin, 1, 1)

        self.task_mgmt_hint = QLabel(
            self.
            tr("超过此上限时自动清理最早的已完成任务；单个任务的文件夹列表也会在每次运行开始时裁剪到此上限。运行日志超过最大行数时自动删除最早的内容"
               ))
        self.task_mgmt_hint.setWordWrap(True)
        self.task_mgmt_hint.setStyleSheet("color: #888;")
        layout.addWidget(self.task_mgmt_hint, 2, 0, 1, 2)

        return self.task_mgmt_group

    def _create_hint_group(self) -> QGroupBox:
        """创建提示框"""
        self.hint_group = QGroupBox(self.tr("提示"))
        self.hint_group.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3498db;
                border-radius: 4px;
                background-color: rgba(52, 152, 219, 0.05);
            }
            QGroupBox::title {
                color: #3498db;
            }
        """)
        layout = QVBoxLayout(self.hint_group)

        self.hint_label = QLabel(self.tr("选择左侧项目查看详细说明"))
        self.hint_label.setStyleSheet("""
            QLabel {
                color: #7f8c8d;
                font-size: 12px;
                padding: 4px;
            }
        """)
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        return self.hint_group

    def _load_settings(self):
        """加载设置"""
        try:
            import json
            from ...utils.path_utils import get_config_path

            settings_path = get_config_path("settings.json")
            if settings_path.exists():
                with open(settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.settings = GlobalSettings.from_dict(data)
        except Exception as e:
            print(f"加载设置失败: {e}")

        theme_index = {
            ThemeMode.SYSTEM: 0,
            ThemeMode.LIGHT: 1,
            ThemeMode.DARK: 2
        }.get(self.settings.theme, 0)
        self.theme_combo.setCurrentIndex(theme_index)

        self.lang_combo.setCurrentIndex(1 if self.settings.language ==
                                        Language.EN_US else 0)

        startup_map = {
            StartupPage.LAST: 0,
            StartupPage.OVERVIEW: 1,
            StartupPage.STATISTICS: 2,
            StartupPage.ABOUT: 3,
            StartupPage.HELP: 4,
            StartupPage.TASKS: 5,
            StartupPage.MODULES: 6,
            StartupPage.SETTINGS: 7,
        }
        sp = getattr(self.settings, 'startup_page',
                     StartupPage.LAST) or StartupPage.LAST
        self.startup_combo.setCurrentIndex(startup_map.get(sp, 0))

        self.schedule_spin.setValue(self.settings.global_schedule_time or 3600)
        self.max_completed_spin.setValue(
            getattr(self.settings, 'max_completed_tasks', 10) or 0)
        self.max_log_lines_spin.setValue(
            getattr(self.settings, 'max_log_lines', 200) or 200)

        self.minimize_to_tray_check.setChecked(
            getattr(self.settings, 'minimize_to_tray', False))

    def _save_settings(self):
        """保存设置"""
        # 收集数据
        theme_map = {
            0: ThemeMode.SYSTEM,
            1: ThemeMode.LIGHT,
            2: ThemeMode.DARK
        }
        self.settings.theme = theme_map.get(self.theme_combo.currentIndex(),
                                            ThemeMode.SYSTEM)
        self.settings.language = Language.EN_US if self.lang_combo.currentIndex(
        ) == 1 else Language.ZH_CN

        startup_map = {
            0: StartupPage.LAST,
            1: StartupPage.OVERVIEW,
            2: StartupPage.STATISTICS,
            3: StartupPage.ABOUT,
            4: StartupPage.HELP,
            5: StartupPage.TASKS,
            6: StartupPage.MODULES,
            7: StartupPage.SETTINGS,
        }
        self.settings.startup_page = startup_map.get(
            self.startup_combo.currentIndex(), StartupPage.LAST)

        self.settings.global_schedule_time = self.schedule_spin.value()
        self.settings.max_completed_tasks = self.max_completed_spin.value()
        self.settings.max_log_lines = self.max_log_lines_spin.value()
        self.settings.minimize_to_tray = self.minimize_to_tray_check.isChecked(
        )

        try:
            import json
            from ...utils.path_utils import get_config_path

            settings_path = get_config_path("settings.json")
            settings_path.parent.mkdir(parents=True, exist_ok=True)

            with open(settings_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings.to_dict(),
                          f,
                          ensure_ascii=False,
                          indent=2)

            # 应用主题
            theme_manager = get_theme_manager()
            theme = self.settings.theme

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
                    except:
                        theme = ThemeMode.LIGHT
                else:
                    theme = ThemeMode.LIGHT

            theme_manager.set_theme(theme)

            from ...utils.translator import set_language
            set_language(self.settings.language.value)

            self.settings_changed.emit()

            QMessageBox.information(self, self.tr("成功"), self.tr("设置已保存"))

        except Exception as e:
            QMessageBox.critical(self, self.tr("错误"),
                                 self.tr("保存失败: %1", str(e)))

    def _on_theme_changed(self, index: int):
        """主题变化"""
        theme = ThemeMode.DARK if index == 1 else ThemeMode.LIGHT
        get_theme_manager().set_theme(theme)

    def show_hint(self, text: str):
        """显示提示"""
        self.hint_label.setText(text)

    def _retranslate(self):
        self.save_btn.setText(self.tr("保存设置"))
        self.theme_group.setTitle(self.tr("主题设置"))
        self.theme_label.setText(self.tr("主题模式:"))
        self.theme_combo.setItemText(0, self.tr("跟随系统"))
        self.theme_combo.setItemText(1, self.tr("浅色 (Light)"))
        self.theme_combo.setItemText(2, self.tr("深色 (Dark)"))
        self.startup_group.setTitle(self.tr("启动设置"))
        self.startup_label.setText(self.tr("打开软件时进入:"))
        self.startup_combo.setItemText(0, self.tr("上次打开的页面"))
        self.startup_combo.setItemText(1, self.tr("主页 - 欢迎"))
        self.startup_combo.setItemText(2, self.tr("主页 - 总览"))
        self.startup_combo.setItemText(3, self.tr("主页 - 帮助"))
        self.startup_combo.setItemText(4, self.tr("任务界面"))
        self.startup_combo.setItemText(5, self.tr("模组界面"))
        self.startup_combo.setItemText(6, self.tr("设置界面"))
        self.startup_hint.setText(
            self.tr("决定软件启动时默认打开哪个页面。选择「上次打开的页面」会自动记住并恢复上一次关闭前停留的页面。"))
        self.minimize_to_tray_check.setText(self.tr("关闭按钮最小化到系统托盘"))
        self.tray_hint.setText(
            self.tr("勾选后点击窗口关闭按钮只会隐藏界面，软件继续在托盘后台运行。\n托盘右键菜单可随时打开主窗口或完全退出。"))
        self.lang_group.setTitle(self.tr("语言设置"))
        self.lang_label.setText(self.tr("界面语言:"))
        self.lang_combo.setItemText(0, self.tr("中文 (zh_cn)"))
        self.lang_combo.setItemText(1, self.tr("English (en_us)"))
        self.schedule_group.setTitle(self.tr("全局定时设置"))
        self.schedule_hint.setText(
            self.tr("此时间作为全局默认值，每个任务可在自身设置中勾选\"使用全局设置\"来引用此处"))
        self.schedule_label.setText(self.tr("全局定时时间 (秒):"))
        self.task_mgmt_group.setTitle(self.tr("任务管理"))
        self.max_completed_label.setText(self.tr("文件列表留存上限:"))
        self.max_completed_spin.setSpecialValueText(self.tr("0 = 不限制"))
        self.max_log_lines_label.setText(self.tr("运行日志最大行数:"))
        self.task_mgmt_hint.setText(
            self.
            tr("超过此上限时自动清理最早的已完成任务；单个任务的文件夹列表也会在每次运行开始时裁剪到此上限。运行日志超过最大行数时自动删除最早的内容"
               ))
        self.hint_group.setTitle(self.tr("提示"))
        self.hint_label.setText(self.tr("选择左侧项目查看详细说明"))

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
