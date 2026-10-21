"""模块总览及默认设置页。"""

import json

from PySide6.QtCore import Qt, QEvent
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QGroupBox, QLabel,
                               QHBoxLayout, QLineEdit, QMessageBox,
                               QPushButton, QSpinBox, QListWidget,
                               QListWidgetItem, QStackedWidget, QVBoxLayout,
                               QWidget)
from ..widgets.spinbox import NoWheelSpinBox

from ...core.core_Modules import ModuleRegistry
from ..widgets.array_editor import PathEdit


class ModulesTab(QWidget):
    """展示模块总览、编辑默认值并管理模块执行顺序。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.registry = ModuleRegistry()
        self.modules = {
            module.name: module
            for module in self.registry.discover()
        }
        self.controls = {}
        self.pages = {}
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)

        overview = QWidget()
        overview_layout = QVBoxLayout(overview)
        self._overview_title = QLabel(self.tr("已加载模块"))
        self._overview_title.setStyleSheet(
            "font-size: 22px; font-weight: bold;")
        overview_layout.addWidget(self._overview_title)
        self._overview_hint = QLabel(self.tr("拖拽模块卡片调整任务设置顺序。"))
        overview_layout.addWidget(self._overview_hint)

        self.order_list = QListWidget()
        self.order_list.setDragDropMode(QListWidget.InternalMove)
        self.order_list.setDefaultDropAction(Qt.MoveAction)
        self.order_list.setSpacing(8)
        self.order_list.setStyleSheet(
            "QListWidget { border: none; background: transparent; }"
            "QListWidget::item:selected { background-color: #007acc; "
            "border-radius: 6px; }")
        for module in self.modules.values():
            item = QListWidgetItem(self.order_list)
            item.setData(Qt.UserRole, module.name)
            item.setSizeHint(self._card_size())
            self.order_list.addItem(item)
            wrapper = QWidget()
            wrapper.setStyleSheet("background: transparent;")
            wrapper_layout = QHBoxLayout(wrapper)
            wrapper_layout.setContentsMargins(14, 2, 14, 8)
            wrapper_layout.addWidget(self._create_card(module))
            self.order_list.setItemWidget(item, wrapper)
        overview_layout.addWidget(self.order_list)

        self._save_order_btn = QPushButton(self.tr("保存模块顺序"))
        self._save_order_btn.clicked.connect(self._save_order)
        overview_layout.addWidget(self._save_order_btn)
        self.stack.addWidget(overview)

        for module in self.modules.values():
            self._add_module_page(module)

    @staticmethod
    def _card_size():
        from PySide6.QtCore import QSize
        return QSize(0, 96)

    def _create_card(self, module):
        card = QGroupBox()
        card.setObjectName("module_card")
        card.setFixedHeight(86)
        card.setStyleSheet(
            "QGroupBox#module_card { border: 1px solid #555; border-radius: 6px; }"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(3)
        title = QLabel(module.display_name)
        title.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(title)
        description = QLabel(module.description)
        description.setWordWrap(True)
        layout.addWidget(description)
        settings = ", ".join(setting.label for setting in module.settings)
        settings_label = QLabel(self.tr("设置：%1", settings))
        settings_label.setWordWrap(True)
        layout.addWidget(settings_label)
        return card

    def _add_module_page(self, module):
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel(module.display_name)
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)
        layout.addWidget(QLabel(module.description))

        group = QGroupBox(self.tr("默认设置"))
        form = QFormLayout(group)
        controls = {}
        for setting in module.settings:
            control = self._create_control(setting)
            form.addRow(setting.label, control)
            controls[setting.key] = control
        self.controls[module.name] = controls
        layout.addWidget(group)

        save_button = QPushButton(self.tr("保存默认设置"))
        save_button.clicked.connect(lambda: self._save_module(module))
        layout.addWidget(save_button)
        layout.addStretch()
        self.pages[module.name] = page
        self.stack.addWidget(page)

    @staticmethod
    def _create_control(setting):
        if setting.value_type == "boolean":
            control = QCheckBox()
            control.setChecked(bool(setting.default))
        elif setting.value_type == "integer":
            control = NoWheelSpinBox()
            control.setRange(0, 1000000)
            control.setValue(int(setting.default or 0))
        elif setting.value_type == "path":
            control = PathEdit(
                path_mode=getattr(setting, 'path_mode', 'directory'),
                value=str(setting.default or ""),
                placeholder=setting.description or "",
            )
        else:
            control = QLineEdit()
            value = setting.default
            control.setText(", ".join(value)
                            if isinstance(value, list) else str(value or ""))
        return control

    def show_module(self, module_name=None):
        """显示模块总览或指定模块设置。"""
        if not module_name or module_name == "module_overview":
            self.stack.setCurrentIndex(0)
        elif module_name in self.pages:
            self.stack.setCurrentWidget(self.pages[module_name])

    def _save_order(self):
        order = [
            self.order_list.item(index).data(Qt.UserRole)
            for index in range(self.order_list.count())
        ]
        try:
            self.registry.save_module_order(order)
            QMessageBox.information(self, self.tr("成功"), self.tr("模块顺序已保存"))
        except OSError as error:
            QMessageBox.critical(self, self.tr("错误"),
                                 self.tr("保存失败: %1", error))

    def _save_module(self, module):
        values = {}
        for setting in module.settings:
            control = self.controls[module.name][setting.key]
            if isinstance(control, QCheckBox):
                value = control.isChecked()
            elif isinstance(control, QSpinBox):
                value = control.value()
            else:
                value = control.text().strip()
                if setting.value_type == "list":
                    value = [
                        item.strip() for item in value.split(",")
                        if item.strip()
                    ]
            values[setting.key] = value

        path = self.registry._order_path.parent / f"{module.name}.json"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"settings": values},
                                       ensure_ascii=False,
                                       indent=2),
                            encoding="utf-8")
            QMessageBox.information(self, self.tr("成功"), self.tr("模块默认设置已保存"))
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(self, self.tr("错误"),
                                 self.tr("保存失败: %1", error))

    def _retranslate(self):
        self._overview_title.setText(self.tr("已加载模块"))
        self._overview_hint.setText(self.tr("拖拽模块卡片调整任务设置顺序。"))
        self._save_order_btn.setText(self.tr("保存模块顺序"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
