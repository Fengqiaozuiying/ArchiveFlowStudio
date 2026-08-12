# src/gui/content/settings_tab.py
"""
全局设置页
"""

import json

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QComboBox, QSpinBox, QLineEdit,
                               QCheckBox, QGroupBox, QGridLayout, QPushButton,
                               QMessageBox)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from ...models.settings import GlobalSettings, ThemeMode, Language
from ...gui.theme import get_theme_manager
from ...utils.constants import DEFAULT_LANGUAGE
from ...utils.path_utils import get_config_path  # ← 使用正确的导入


class SettingsTab(QWidget):
    """全局设置页"""

    settings_changed = Signal()  # 确保这个信号存在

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

        # 语言设置
        lang_group = self._create_language_group()
        content_layout.addWidget(lang_group)

        # 默认时间阈值
        time_group = self._create_time_group()
        content_layout.addWidget(time_group)

        # 默认压缩设置
        zip_group = self._create_zip_group()
        content_layout.addWidget(zip_group)

        # 全局定时
        schedule_group = self._create_schedule_group()
        content_layout.addWidget(schedule_group)

        # 提示框
        hint_group = self._create_hint_group()
        content_layout.addWidget(hint_group)

        # 底部弹簧
        content_layout.addStretch()

        # 保存按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        save_btn = QPushButton("保存设置")
        save_btn.clicked.connect(self._save_settings)
        save_btn.setStyleSheet("""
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
        btn_layout.addWidget(save_btn)
        content_layout.addLayout(btn_layout)

        scroll.setWidget(content)
        layout.addWidget(scroll)

    def _create_theme_group(self) -> QGroupBox:
        """创建主题设置组"""
        group = QGroupBox("主题设置")
        layout = QGridLayout(group)

        layout.addWidget(QLabel("主题模式:"), 0, 0)
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["跟随系统", "浅色 (Light)", "深色 (Dark)"])
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        layout.addWidget(self.theme_combo, 0, 1)

        return group

    def _create_language_group(self) -> QGroupBox:
        """创建语言设置组"""
        group = QGroupBox("语言设置")
        layout = QGridLayout(group)

        layout.addWidget(QLabel("界面语言:"), 0, 0)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["中文 (zh_cn)", "English (en_us)"])
        layout.addWidget(self.lang_combo, 0, 1)

        return group

    def _create_time_group(self) -> QGroupBox:
        """创建时间阈值设置组"""
        group = QGroupBox("默认时长阈值")
        layout = QGridLayout(group)

        layout.addWidget(QLabel("清理时间 (秒):"), 0, 0)
        self.cc_time_spin = QSpinBox()
        self.cc_time_spin.setRange(0, 3600)
        self.cc_time_spin.setToolTip("文件存在超过此时间将被清理")
        layout.addWidget(self.cc_time_spin, 0, 1)

        layout.addWidget(QLabel("压缩时间 (秒):"), 1, 0)
        self.zip_time_spin = QSpinBox()
        self.zip_time_spin.setRange(0, 3600)
        self.zip_time_spin.setToolTip("文件存在超过此时间将被压缩")
        layout.addWidget(self.zip_time_spin, 1, 1)

        return group

    def _create_zip_group(self) -> QGroupBox:
        """创建压缩设置组"""
        group = QGroupBox("默认压缩设置")
        layout = QGridLayout(group)

        layout.addWidget(QLabel("单次压缩数量:"), 0, 0)
        self.zip_qty_spin = QSpinBox()
        self.zip_qty_spin.setRange(1, 10000)
        layout.addWidget(self.zip_qty_spin, 0, 1)

        layout.addWidget(QLabel("压缩参数:"), 1, 0)
        self.zip_args_edit = QLineEdit()
        self.zip_args_edit.setToolTip("例如: t7z-mx5-mmt2")
        layout.addWidget(self.zip_args_edit, 1, 1)

        return group

    def _create_schedule_group(self) -> QGroupBox:
        """创建定时设置组"""
        group = QGroupBox("全局定时设置")
        layout = QGridLayout(group)

        self.enable_schedule_check = QCheckBox("启用全局定时")
        self.enable_schedule_check.toggled.connect(
            lambda checked: self.schedule_spin.setEnabled(checked))
        layout.addWidget(self.enable_schedule_check, 0, 0, 1, 2)

        layout.addWidget(QLabel("定时时间 (秒):"), 1, 0)
        self.schedule_spin = QSpinBox()
        self.schedule_spin.setRange(60, 86400)
        self.schedule_spin.setEnabled(False)
        layout.addWidget(self.schedule_spin, 1, 1)

        return group

    def _create_hint_group(self) -> QGroupBox:
        """创建提示框"""
        group = QGroupBox("提示")
        group.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3498db;
                border-radius: 4px;
                background-color: rgba(52, 152, 219, 0.05);
            }
            QGroupBox::title {
                color: #3498db;
            }
        """)
        layout = QVBoxLayout(group)

        self.hint_label = QLabel("选择左侧项目查看详细说明")
        self.hint_label.setStyleSheet("""
            QLabel {
                color: #7f8c8d;
                font-size: 12px;
                padding: 4px;
            }
        """)
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        return group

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

        # 更新UI - 主题索引: system=0, light=1, dark=2
        theme_index = {
            ThemeMode.SYSTEM: 0,
            ThemeMode.LIGHT: 1,
            ThemeMode.DARK: 2
        }.get(self.settings.theme, 0)
        self.theme_combo.setCurrentIndex(theme_index)

        self.lang_combo.setCurrentIndex(1 if self.settings.language ==
                                        Language.EN_US else 0)
        self.cc_time_spin.setValue(self.settings.default_cc_time)
        self.zip_time_spin.setValue(self.settings.default_zip_time)
        self.zip_qty_spin.setValue(self.settings.default_zip_qty)
        self.zip_args_edit.setText(self.settings.default_zip_args)
        self.enable_schedule_check.setChecked(
            self.settings.enable_global_schedule)
        self.schedule_spin.setValue(self.settings.global_schedule_time or 3600)
        self.schedule_spin.setEnabled(self.settings.enable_global_schedule)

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
        self.settings.default_cc_time = self.cc_time_spin.value()
        self.settings.default_zip_time = self.zip_time_spin.value()
        self.settings.default_zip_qty = self.zip_qty_spin.value()
        self.settings.default_zip_args = self.zip_args_edit.text().strip()
        self.settings.enable_global_schedule = self.enable_schedule_check.isChecked(
        )
        self.settings.global_schedule_time = self.schedule_spin.value()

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

            # 通知设置已更改
            self.settings_changed.emit()

            QMessageBox.information(self, "成功", "设置已保存")

        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败: {e}")

    def _on_theme_changed(self, index: int):
        """主题变化"""
        theme = ThemeMode.DARK if index == 1 else ThemeMode.LIGHT
        # 实时预览
        get_theme_manager().set_theme(theme)

    def show_hint(self, text: str):
        """显示提示"""
        self.hint_label.setText(text)
