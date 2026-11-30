"""模块管理三页面 - 已加载模块 / 编辑模块 / 默认配置。

三个页面在 content_widget 的 QStackedWidget 中是独立页面，
在侧边栏上显示为三个独立条目。
"""

import json
from typing import Any

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog,
                               QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QPlainTextEdit,
                               QScrollArea, QSizePolicy, QSpinBox, QSplitter,
                               QVBoxLayout, QWidget)
from PySide6.QtGui import QFontMetrics, QIcon, QTextCursor
from ..widgets import (NoWheelComboBox, SVGCheckBox, create_control,
                       read_control)

from ...core.core_Modules import ModuleRegistry, group_settings_into_rows
from ...controllers.task_controller import TaskController
from ...models.enums import TaskStatus
from ...utils.translator import tr as translate
from ...utils.theme_palette import palette_for
from ..theme import get_theme_manager


# =====================================================================
#  公共基类：持有 registry + task_controller，提供 refresh_all
# =====================================================================
class _ModulePageBase(QWidget):
    """三个页面的公共基类。"""

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)
        self.task_controller = task_controller
        self._registry = ModuleRegistry()
        self._registry.discover()

    def refresh_registry(self):
        ModuleRegistry.invalidate_cache()
        self._registry.discover()

    def refresh_all(self):
        self.refresh_registry()
        self._refresh()

    def _refresh(self):
        raise NotImplementedError


# =====================================================================
#  页面一：已加载模块（主页，只展示）
# =====================================================================
class ModuleHomePage(_ModulePageBase):
    """只读卡片列表，展示已加载模块。"""

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(task_controller, parent)
        self._title_text = self.tr("已加载模块")
        self._hint_text = self.tr("以下显示当前已启用的模块，编辑/管理请切换到「编辑模块」页。")
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)

        self._home_title = QLabel(self._title_text)
        self._home_title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(self._home_title)

        self._home_hint = QLabel(self._hint_text)
        self._home_hint.setStyleSheet("color: #888;")
        self._home_hint.setWordWrap(True)
        layout.addWidget(self._home_hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }")
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self._home_container = QWidget()
        self._home_layout = QVBoxLayout(self._home_container)
        self._home_layout.setContentsMargins(0, 8, 0, 8)
        self._home_layout.setSpacing(10)
        self._home_layout.addStretch()
        scroll.setWidget(self._home_container)
        layout.addWidget(scroll, 1)

        self._refresh()

    def _refresh(self):
        while self._home_layout.count() > 1:
            item = self._home_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        loaded_mods = self._registry.modules_in_loaded_order()
        for mod in loaded_mods:
            self._home_layout.insertWidget(
                self._home_layout.count() - 1,
                self._build_module_card(mod),
            )

        if not loaded_mods:
            empty = QLabel(self.tr("暂无可显示的模块，请在「编辑模块」页添加。"))
            empty.setStyleSheet("color: #888; padding: 20px;")
            empty.setAlignment(Qt.AlignCenter)
            self._home_layout.insertWidget(0, empty)

    def _build_module_card(self, module) -> QWidget:
        card = QGroupBox()
        card.setObjectName("module_card_home")
        card.setStyleSheet("QGroupBox#module_card_home {"
                           " border: 1px solid #555;"
                           " border-radius: 6px;"
                           " margin-top: 12px;"
                           " padding-top: 8px;"
                           "}"
                           "QGroupBox#module_card_home::title {"
                           " subcontrol-origin: margin;"
                           " left: 12px;"
                           " padding: 0 6px;"
                           "}")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        header = QHBoxLayout()
        name_label = QLabel(module.display_name)
        name_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        header.addWidget(name_label)
        header.addStretch()
        ver = QLabel(f"v{module.version}")
        ver.setStyleSheet("color: #888; font-size: 12px;")
        header.addWidget(ver)
        layout.addLayout(header)

        desc = QLabel(module.description or "")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #aaa;")
        layout.addWidget(desc)

        meta_parts = []
        if module.author:
            meta_parts.append(self.tr("作者: %1", module.author))
        settings_list = ", ".join(s.label for s in module.settings)
        if settings_list:
            meta_parts.append(self.tr("设置: %1", settings_list))
        if meta_parts:
            meta = QLabel("  |  ".join(meta_parts))
            meta.setStyleSheet("color: #777; font-size: 12px;")
            layout.addWidget(meta)

        return card


# =====================================================================
#  页面二：编辑模块（左右列表 + 中间按钮 + 安装/卸载 + 保存）
# =====================================================================
class ModuleEditPage(_ModulePageBase):
    """左右列表布局，控制模块加载/禁用和顺序。"""

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(task_controller, parent)
        self._setup_ui()
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._apply_info_theme)
        self._apply_info_theme(theme_manager.current_theme)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter, 1)

        splitter.addWidget(self._build_left())
        splitter.addWidget(self._build_center())
        splitter.addWidget(self._build_right())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 3)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._save_edit_btn = QPushButton("  " + self.tr("保存模块设置"))
        self._save_edit_btn.setMinimumHeight(36)
        self._save_edit_btn.setIconSize(QSize(20, 20))
        self._save_edit_btn.setStyleSheet(
            "QPushButton { padding: 6px 24px; font-weight: bold; }")
        self._save_edit_btn.clicked.connect(self._save_edit)
        btn_row.addWidget(self._save_edit_btn)
        layout.addLayout(btn_row)

        install_row = QHBoxLayout()
        self._install_btn = QPushButton(self.tr("安装模块"))
        self._install_btn.setIconSize(QSize(20, 20))
        self._install_btn.clicked.connect(self._on_install_module)
        install_row.addWidget(self._install_btn)
        self._uninstall_btn = QPushButton(self.tr("卸载模块"))
        self._uninstall_btn.setIconSize(QSize(20, 20))
        self._uninstall_btn.clicked.connect(self._on_uninstall_module)
        install_row.addWidget(self._uninstall_btn)
        self._action_icon_buttons = (
            (self._install_btn, "content/modules_install.svg"),
            (self._uninstall_btn, "content/modules_uninstall.svg"),
            (self._save_edit_btn, "content/modules_save.svg"),
        )
        install_row.addStretch()
        layout.addLayout(install_row)

        self._refresh()

    # ---- 构建子区域 ----
    def _build_left(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        title = QLabel(self.tr("所有模块"))
        title.setStyleSheet("font-weight: bold;")
        v.addWidget(title)
        self._left_list = QListWidget()
        self._left_list.currentItemChanged.connect(
            lambda *_: (self._update_buttons(), self._show_module_info()))
        v.addWidget(self._left_list, 1)

        info_box = QGroupBox(self.tr("模块信息"))
        info_layout = QVBoxLayout(info_box)
        info_layout.setContentsMargins(8, 10, 8, 8)
        self._info_label = QPlainTextEdit()
        self._info_label.setObjectName("module_info_scroll")
        self._info_label.setReadOnly(True)
        self._info_label.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self._info_label.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._info_label.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._info_label.setFrameShape(QFrame.NoFrame)
        info_font = self._info_label.font()
        info_font.setPixelSize(12)
        self._info_label.setFont(info_font)
        self._info_label.document().setDocumentMargin(0)
        line_height = QFontMetrics(info_font).lineSpacing()
        self._info_label.setFixedHeight(line_height * 8 + 2)
        info_layout.addWidget(self._info_label)
        info_box.setFixedHeight(self._info_label.height() +
                                info_layout.contentsMargins().top() +
                                info_layout.contentsMargins().bottom() +
                                QFontMetrics(info_box.font()).lineSpacing() +
                                8)
        v.addWidget(info_box)
        return w

    def _apply_info_theme(self, theme):
        from ..theme import get_theme_manager
        colors = palette_for(theme,
                             get_theme_manager().current_theme_color).colors
        color = colors["text"]
        self._info_label.setStyleSheet(
            f"QPlainTextEdit {{ color: {color}; font-size: 12px; "
            "background: transparent; border: none; }")
        from ...utils.icon_loader import get_icon_loader
        loader = get_icon_loader()
        icon_color = colors["primary_button_text"]
        for button, icon_path in (self._move_icon_buttons +
                                  self._action_icon_buttons):
            icon = loader.get_colored_icon(icon_path, icon_color, 20)
            disabled_icon = loader.get_colored_icon(icon_path,
                                                    colors["disabled_text"],
                                                    20)
            icon.addPixmap(disabled_icon.pixmap(QSize(20, 20)), QIcon.Disabled)
            button.setIcon(icon)

    def _build_right(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        title = QLabel(self.tr("已加载（执行顺序）"))
        title.setStyleSheet("font-weight: bold;")
        v.addWidget(title)
        self._right_list = QListWidget()
        self._right_list.currentItemChanged.connect(
            lambda *_: self._update_buttons())
        v.addWidget(self._right_list, 1)
        return w

    def _build_center(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        v.addStretch()

        self._btn_up = QPushButton()
        self._btn_up.setFixedWidth(38)
        self._btn_up.setIconSize(QSize(20, 20))
        self._btn_up.clicked.connect(self._on_move_up)
        v.addWidget(self._btn_up, 0, Qt.AlignHCenter)

        self._btn_down = QPushButton()
        self._btn_down.setFixedWidth(38)
        self._btn_down.setIconSize(QSize(20, 20))
        self._btn_down.clicked.connect(self._on_move_down)
        v.addWidget(self._btn_down, 0, Qt.AlignHCenter)

        v.addSpacing(20)

        self._btn_right = QPushButton()
        self._btn_right.setFixedWidth(38)
        self._btn_right.setIconSize(QSize(20, 20))
        self._btn_right.clicked.connect(self._on_move_right)
        v.addWidget(self._btn_right, 0, Qt.AlignHCenter)

        self._btn_left = QPushButton()
        self._btn_left.setFixedWidth(38)
        self._btn_left.setIconSize(QSize(20, 20))
        self._btn_left.clicked.connect(self._on_move_left)
        v.addWidget(self._btn_left, 0, Qt.AlignHCenter)

        self._move_icon_buttons = (
            (self._btn_up, "content/modules_up.svg"),
            (self._btn_down, "content/modules_down.svg"),
            (self._btn_right, "content/modules_right.svg"),
            (self._btn_left, "content/modules_left.svg"),
        )
        v.addStretch()
        return w

    # ---- 按钮启用状态 ----
    def _update_buttons(self):
        left_item = self._left_list.currentItem()
        left_loaded = bool(left_item and left_item.data(Qt.UserRole))
        self._btn_right.setEnabled(left_item is not None and not left_loaded)

        right_item = self._right_list.currentItem()
        self._btn_left.setEnabled(right_item is not None)

        if right_item is not None:
            idx = self._right_list.row(right_item)
            self._btn_up.setEnabled(idx > 0)
            self._btn_down.setEnabled(idx < self._right_list.count() - 1)
        else:
            self._btn_up.setEnabled(False)
            self._btn_down.setEnabled(False)

        if left_item is not None:
            mod = left_item.data(Qt.UserRole + 1)
            self._uninstall_btn.setEnabled(
                mod is not None and getattr(mod, "source", "") == "user")
        else:
            self._uninstall_btn.setEnabled(False)

    # ---- 刷新 ----
    def _refresh(self):
        self._left_list.blockSignals(True)
        self._right_list.blockSignals(True)
        self._left_list.clear()
        self._right_list.clear()

        all_mods = self._registry.modules_all()
        loaded_names = set(self._registry.get_loaded_module_names())

        for mod in all_mods:
            item = QListWidgetItem()
            item.setText(mod.display_name)
            item.setData(Qt.UserRole, mod.name in loaded_names)
            item.setData(Qt.UserRole + 1, mod)
            if mod.name in loaded_names:
                item.setForeground(Qt.gray)
            self._left_list.addItem(item)

        for name in self._registry.get_loaded_module_names():
            mod = self._registry.get(name)
            if mod is None:
                continue
            ri = QListWidgetItem(mod.display_name)
            ri.setData(Qt.UserRole, name)
            self._right_list.addItem(ri)

        self._left_list.blockSignals(False)
        self._right_list.blockSignals(False)
        self._update_buttons()
        self._show_module_info()

    def _show_module_info(self):
        item = self._left_list.currentItem()
        if item is None:
            self._info_label.setPlainText(self.tr("选中左侧的模块查看详情"))
            return
        mod = item.data(Qt.UserRole + 1)
        if mod is None:
            self._info_label.clear()
            return
        lines = []
        lines.append(self.tr("名称: %1", mod.name))
        lines.append(self.tr("显示名: %1", mod.display_name))
        lines.append(self.tr("版本: v%1", mod.version))
        if mod.author:
            lines.append(self.tr("作者: %1", mod.author))
        if mod.description:
            lines.append("")
            lines.append(mod.description)
        if mod.source == "user":
            lines.append("")
            lines.append(self.tr("★ 用户安装模块"))
            if mod.install_time:
                lines.append(self.tr("安装时间: %1", mod.install_time))
        self._info_label.setPlainText("\n".join(lines))
        self._info_label.moveCursor(QTextCursor.Start)

    # ---- 左右上下 ----
    def _on_move_right(self):
        item = self._left_list.currentItem()
        if item is None or item.data(Qt.UserRole):
            return
        mod = item.data(Qt.UserRole + 1)
        if mod is None:
            return
        ri = QListWidgetItem(mod.display_name)
        ri.setData(Qt.UserRole, mod.name)
        self._right_list.addItem(ri)
        item.setData(Qt.UserRole, True)
        item.setForeground(Qt.gray)
        self._right_list.setCurrentRow(self._right_list.count() - 1)
        self._update_buttons()

    def _on_move_left(self):
        item = self._right_list.currentItem()
        if item is None:
            return
        mod_name = item.data(Qt.UserRole)
        self._right_list.takeItem(self._right_list.row(item))
        for i in range(self._left_list.count()):
            li = self._left_list.item(i)
            mod = li.data(Qt.UserRole + 1)
            if mod and mod.name == mod_name:
                li.setData(Qt.UserRole, False)
                li.setForeground(Qt.white)
                break
        self._update_buttons()

    def _on_move_up(self):
        item = self._right_list.currentItem()
        if item is None:
            return
        row = self._right_list.row(item)
        if row <= 0:
            return
        self._right_list.takeItem(row)
        self._right_list.insertItem(row - 1, item)
        self._right_list.setCurrentRow(row - 1)
        self._update_buttons()

    def _on_move_down(self):
        item = self._right_list.currentItem()
        if item is None:
            return
        row = self._right_list.row(item)
        if row >= self._right_list.count() - 1:
            return
        self._right_list.takeItem(row)
        self._right_list.insertItem(row + 1, item)
        self._right_list.setCurrentRow(row + 1)
        self._update_buttons()

    def _collect_right_order(self) -> list[str]:
        result = []
        for i in range(self._right_list.count()):
            item = self._right_list.item(i)
            result.append(item.data(Qt.UserRole))
        return result

    # ---- 保存 ----
    def _save_edit(self):
        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("保存模块设置需要身份验证。")):
                return
        except Exception:
            pass

        new_order = self._collect_right_order()
        old_order = self._registry.get_loaded_module_names()

        if new_order == old_order:
            QMessageBox.information(self, self.tr("提示"), self.tr("模块设置未变更。"))
            return

        added = [n for n in new_order if n not in old_order]
        removed = [n for n in old_order if n not in new_order]

        active_tasks = self.task_controller.get_active_tasks()
        countdown_tasks = {
            tid: t
            for tid, t in self.task_controller.get_all_tasks().items()
            if t.status == TaskStatus.COUNTDOWN
        }
        if active_tasks or countdown_tasks:
            QMessageBox.critical(self, self.tr("无法保存"),
                                 self.tr("存在正在运行或倒计时中的任务，请先停止所有任务后再保存模块设置。"))
            return

        if removed:
            mod_names = []
            for n in removed:
                m = self._registry.get(n)
                mod_names.append(m.display_name if m else n)
            reply = QMessageBox.warning(
                self,
                self.tr("确认移除模块"),
                self.tr(
                    "以下模块将被移除：\n  %1\n\n"
                    "此操作将使得所有任务移除该模块的配置，重新加载也无法恢复。\n"
                    "是否继续？", "\n  ".join(mod_names)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return
            reply2 = QMessageBox.warning(
                self,
                self.tr("再次确认"),
                self.tr("移除后该模块的配置将永久丢失。\n"
                        "确定要继续吗？"),
                QMessageBox.Ok | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            if reply2 != QMessageBox.Ok:
                return

        self._registry.save_loaded_order(new_order)
        self._propagate_modules_to_tasks(added, removed)

        QMessageBox.information(self, self.tr("成功"),
                                self.tr("模块设置已保存，新的配置将在下次打开任务设置时生效。"))

        self.refresh_all()
        if hasattr(self, "_on_modules_changed"):
            self._on_modules_changed()

    def _propagate_modules_to_tasks(self, added: list[str],
                                    removed: list[str]):
        registry = ModuleRegistry()
        registry.discover()

        for task_id, task in self.task_controller.get_all_tasks().items():
            config = task.config
            changed = False

            for mod_name in removed:
                if mod_name in config.modules:
                    del config.modules[mod_name]
                    changed = True
                if mod_name in config.module_order:
                    config.module_order.remove(mod_name)
                    changed = True

            for mod_name in added:
                if mod_name not in config.modules:
                    mod_def = registry.get(mod_name)
                    if mod_def is not None:
                        config.modules[mod_name] = dict(mod_def.defaults)
                        config.modules[mod_name]["enabled"] = False
                        changed = True

            new_order = []
            for n in config.module_order:
                if n not in new_order and n not in removed:
                    new_order.append(n)
            for n in added:
                if n not in new_order:
                    new_order.append(n)
            config.module_order = new_order

            if changed:
                self.task_controller.save_task(task_id)

    # ---- 安装 / 卸载 ----
    def _translate_install_message(self, message: str) -> str:
        failure_prefix = "安装失败: "
        if message.startswith(failure_prefix):
            detail = self._translate_install_detail(
                message[len(failure_prefix):])
            return translate("ModuleEditPage", "安装失败: %1", detail)
        return self._translate_install_detail(message)

    def _translate_install_detail(self, detail: str) -> str:
        dynamic_messages = (
            ("不安全的压缩包路径: ", "不安全的压缩包路径: %1"),
            ("压缩包包含符号链接: ", "压缩包包含符号链接: %1"),
            ("压缩包路径超出目标目录: ", "压缩包路径超出目标目录: %1"),
            ("模块导入失败: ", "模块导入失败: %1"),
            ("依赖安装目录无效: ", "依赖安装目录无效: %1"),
            ("wheel 路径无效: ", "wheel 路径无效: %1"),
            ("wheel 安装路径无效: ", "wheel 安装路径无效: %1"),
        )
        for prefix, template in dynamic_messages:
            if detail.startswith(prefix):
                return translate("ModuleEditPage", template,
                                 detail[len(prefix):])
        return translate("ModuleEditPage", detail)

    def _on_install_module(self):
        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("安装模块需要身份验证。")):
                return
        except Exception:
            pass

        archive, _ = QFileDialog.getOpenFileName(
            self, self.tr("选择模块安装包"), "",
            self.tr("模块安装包 (*.ygtpkg);;所有文件 (*)"))
        if not archive:
            return

        reply = QMessageBox.warning(
            self,
            self.tr("信任插件代码"),
            self.
            tr("该模块包包含可执行代码。安装验证时会在本进程中执行，之后运行模块时也会以当前用户权限运行，可访问本机文件、网络和应用数据。\n\n请仅安装来自可信来源的模块。是否继续？"
               ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        ok, msg, mod_name = self._registry.install_module(archive,
                                                          trusted=True)
        if ok:
            if mod_name:
                display_name = self._registry.get(mod_name).display_name
                dependency_stats = msg.rsplit("已安装依赖：", 1)[-1]
                installed_count, separator, skipped_text = (
                    dependency_stats.partition(" 个，跳过："))
                skipped_suffix = " 个。"
                skipped_count = (skipped_text[:-len(skipped_suffix)] if
                                 skipped_text.endswith(skipped_suffix) else "")
                if (separator and installed_count.isdigit()
                        and skipped_count.isdigit()):
                    success_message = translate(
                        "ModuleEditPage", "模块 %1 安装成功。已安装依赖：%2 个，跳过：%3 个。",
                        display_name, installed_count, skipped_count)
                else:
                    success_message = translate("ModuleEditPage",
                                                "模块 %1 安装成功。", display_name)
            else:
                success_message = translate("ModuleEditPage", "安装成功。")
            QMessageBox.information(self, self.tr("安装成功"), success_message)
            ModuleRegistry.invalidate_cache()
            self._registry.discover()
            self.refresh_all()
            if hasattr(self, "_on_modules_changed"):
                self._on_modules_changed()
        else:
            QMessageBox.critical(self, self.tr("安装失败"),
                                 self._translate_install_message(msg))

    def _on_uninstall_module(self):
        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("卸载模块需要身份验证。")):
                return
        except Exception:
            pass

        item = self._left_list.currentItem()
        if item is None:
            return
        mod = item.data(Qt.UserRole + 1)
        if mod is None or getattr(mod, "source", "") != "user":
            QMessageBox.warning(self, self.tr("提示"), self.tr("内置模块无法卸载。"))
            return

        if self._registry.is_loaded(mod.name):
            QMessageBox.warning(self, self.tr("提示"),
                                self.tr("该模块当前已加载，请先移除以卸载。"))
            return

        reply = QMessageBox.warning(
            self,
            self.tr("确认卸载"),
            self.tr("确定要卸载模块「%1」吗？此操作不可恢复。", mod.display_name),
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        if self._registry.uninstall_module(mod.name):
            QMessageBox.information(self, self.tr("成功"), self.tr("模块已卸载。"))
            ModuleRegistry.invalidate_cache()
            self._registry.discover()
            self.refresh_all()
            if hasattr(self, "_on_modules_changed"):
                self._on_modules_changed()
        else:
            QMessageBox.critical(self, self.tr("失败"), self.tr("卸载失败。"))


# =====================================================================
#  页面三：默认配置（类似任务设置 Handle 格式）
# =====================================================================
class ModuleDefaultsPage(_ModulePageBase):
    """已加载模块的默认配置表单，保存到 configs/modules/{name}.json。"""

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(task_controller, parent)
        self._setup_ui()
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._apply_save_icon_theme)
        self._apply_save_icon_theme(theme_manager.current_theme)

    def _apply_save_icon_theme(self, theme):
        colors = palette_for(theme,
                             get_theme_manager().current_theme_color).colors
        from ...utils.icon_loader import get_icon_loader
        loader = get_icon_loader()
        icon = loader.get_colored_icon("content/modules_save.svg",
                                       colors["primary_button_text"], 20)
        disabled_icon = loader.get_colored_icon("content/modules_save.svg",
                                                colors["disabled_text"], 20)
        icon.addPixmap(disabled_icon.pixmap(QSize(20, 20)), QIcon.Disabled)
        self._save_btn.setIcon(icon)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(10)

        self._title = QLabel(self.tr("模块默认配置"))
        self._title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(self._title)

        self._hint = QLabel(self.tr("以下为已加载模块的默认配置，新建任务时会自动加载这些值。修改后点击保存生效。"))
        self._hint.setStyleSheet("color: #888;")
        self._hint.setWordWrap(True)
        layout.addWidget(self._hint)

        scroll = QScrollArea()
        scroll.setObjectName("module_defaults_scroll")
        # 视口单独命名，配合 qss 里的透明规则，避免它刷矩形底色盖掉卡片圆角
        scroll.viewport().setObjectName("module_defaults_scroll_viewport")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)

        self._container = QWidget()
        self._container.setObjectName("module_defaults_scroll_content")
        self._form_layout = QVBoxLayout(self._container)
        self._form_layout.setContentsMargins(12, 8, 12, 8)
        self._form_layout.setSpacing(8)
        scroll.setWidget(self._container)

        defaults_card = QFrame()
        defaults_card.setObjectName("defaults_card")
        card_layout = QVBoxLayout(defaults_card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)
        card_layout.addWidget(scroll)
        layout.addWidget(defaults_card, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._save_btn = QPushButton("  " + self.tr("保存默认配置"))
        self._save_btn.setMinimumHeight(36)
        self._save_btn.setIconSize(QSize(20, 20))
        self._save_btn.setStyleSheet(
            "QPushButton { padding: 6px 24px; font-weight: bold; }")
        self._save_btn.clicked.connect(self._save_defaults)
        btn_row.addWidget(self._save_btn)
        layout.addLayout(btn_row)

        self._refresh()

    def _refresh(self):
        while self._form_layout.count():
            item = self._form_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        loaded_mods = self._registry.modules_in_loaded_order()
        self._controls: dict[str, dict] = {}
        self._enabled_checks: dict[str, SVGCheckBox] = {}
        self._failure_combos: dict[str, NoWheelComboBox] = {}

        if not loaded_mods:
            empty = QLabel(self.tr("暂无已加载模块，请先在「编辑模块」页添加。"))
            empty.setStyleSheet("color: #888; padding: 20px;")
            empty.setAlignment(Qt.AlignCenter)
            self._form_layout.addWidget(empty)
            return

        for mod in loaded_mods:
            group = QGroupBox(self.tr("\U0001F4E6 %1", mod.display_name))
            group.setObjectName("module_group")
            layout = QVBoxLayout(group)
            layout.setSpacing(6)

            # ---- 头部：启用 + 失败后动作 ----
            header_row = QWidget()
            header_inner = QHBoxLayout(header_row)
            header_inner.setContentsMargins(0, 0, 8, 0)
            header_inner.setSpacing(15)

            enabled = SVGCheckBox(self.tr("启用模块"))
            header_inner.addWidget(enabled)

            header_inner.addStretch()

            fail_lbl = QLabel(self.tr("如果失败则："))
            fail_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            fail_combo = NoWheelComboBox()
            fail_combo.addItems([
                self.tr("继续下一个模块"),
                self.tr("跳过该文件剩余模块"),
            ])
            header_inner.addWidget(fail_lbl)
            header_inner.addWidget(fail_combo)
            layout.addWidget(header_row)

            # ---- 分隔线 ----
            precondition_sep = QFrame()
            precondition_sep.setFrameShape(QFrame.HLine)
            precondition_sep.setFrameShadow(QFrame.Sunken)
            precondition_sep.setObjectName("module_separator")
            layout.addWidget(precondition_sep)

            controls: dict[str, Any] = {}

            saved = self._registry.load_default_settings(mod.name)
            saved_settings = saved.get("settings", {}) if isinstance(
                saved, dict) else {}
            enabled.setChecked(
                saved.get("enabled", True) if isinstance(saved, dict) else True)
            on_failure = (saved.get("on_failure", "continue")
                          if isinstance(saved, dict) else "continue")
            fail_combo.setCurrentIndex(0 if on_failure == "continue" else 1)

            grouped_rows = group_settings_into_rows(mod.settings)
            max_cols = 1
            for row_settings in grouped_rows:
                if len(row_settings) > 1:
                    max_cols = max(max_cols,
                                   max(tc for _, tc, _, _ in row_settings))
            BASE_LABEL = 95
            LABEL_W = max(55, BASE_LABEL - (max_cols - 1) * 12)
            INNER_SPACING = max(6, 10 - (max_cols - 1))
            CONTROL_MIN_BASE = 80

            for row_settings in grouped_rows:
                if len(row_settings) == 1:
                    setting, _, _, _ = row_settings[0]
                    if setting.value_type == "separator":
                        sep_lbl = QLabel(f"\U000104cf {setting.label}")
                        sep_lbl.setStyleSheet(
                            "font-weight: bold; font-size: 13px; "
                            "padding: 6px 0 2px 0;")
                        layout.addWidget(sep_lbl)
                        continue
                    value = saved_settings.get(setting.key, setting.default)
                    ctrl = create_control(setting, value)
                    if isinstance(ctrl, SVGCheckBox):
                        ctrl.setText(setting.label)
                        row_widget = QWidget()
                        inner = QHBoxLayout(row_widget)
                        inner.setContentsMargins(0, 0, 0, 0)
                        inner.setSpacing(INNER_SPACING)
                        inner.addWidget(ctrl)
                        inner.addStretch()
                        layout.addWidget(row_widget)
                    else:
                        row_widget = QWidget()
                        inner = QHBoxLayout(row_widget)
                        inner.setContentsMargins(0, 0, 0, 0)
                        inner.setSpacing(INNER_SPACING)
                        lbl = QLabel(setting.label + " :")
                        lbl.setFixedWidth(LABEL_W)
                        lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                        if isinstance(ctrl, (QSpinBox, QDoubleSpinBox,
                                             QComboBox)):
                            ctrl.setFocusPolicy(Qt.StrongFocus)
                        inner.addWidget(lbl)
                        inner.addWidget(ctrl, 1)
                        layout.addWidget(row_widget)
                    controls[setting.key] = ctrl
                    if setting.description:
                        hint = QLabel(setting.description)
                        hint.setStyleSheet("color: #777; font-size: 11px;")
                        hint.setWordWrap(True)
                        layout.addWidget(hint)
                else:
                    row_widget = QWidget()
                    row_layout = QGridLayout(row_widget)
                    row_layout.setContentsMargins(0, 0, 0, 0)
                    row_layout.setHorizontalSpacing(15)
                    row_layout.setVerticalSpacing(0)
                    total_cols = max(tc for _, tc, _, _ in row_settings)
                    col_map = {}
                    for setting, tc, ci, sp in row_settings:
                        col_map[ci - 1] = (setting, tc, ci, sp)
                    control_min = max(30, CONTROL_MIN_BASE - total_cols * 10)
                    col_min_width = LABEL_W + INNER_SPACING + control_min
                    for c in range(total_cols):
                        entry = col_map.get(c)
                        if isinstance(entry, tuple):
                            setting, tc, ci, sp = entry
                            value = saved_settings.get(setting.key,
                                                       setting.default)
                            ctrl = create_control(setting, value)
                            if isinstance(ctrl, SVGCheckBox):
                                ctrl.setText(setting.label)
                                col_widget = QWidget()
                                inner = QHBoxLayout(col_widget)
                                inner.setContentsMargins(0, 0, 0, 0)
                                inner.setSpacing(INNER_SPACING)
                                inner.addWidget(ctrl)
                                inner.addStretch()
                                row_layout.addWidget(col_widget, 0, c, 1, sp)
                            else:
                                col_widget = QWidget()
                                inner = QHBoxLayout(col_widget)
                                inner.setContentsMargins(0, 0, 0, 0)
                                inner.setSpacing(INNER_SPACING)
                                lbl = QLabel(setting.label + " :")
                                lbl.setFixedWidth(LABEL_W)
                                lbl.setAlignment(Qt.AlignRight
                                                 | Qt.AlignVCenter)
                                if isinstance(
                                        ctrl,
                                    (QSpinBox, QDoubleSpinBox, QComboBox)):
                                    ctrl.setFocusPolicy(Qt.StrongFocus)
                                    ctrl.setMinimumWidth(control_min)
                                    ctrl.setSizePolicy(
                                        QSizePolicy.Ignored,
                                        ctrl.sizePolicy().verticalPolicy())
                                inner.addWidget(lbl)
                                inner.addWidget(ctrl, 1)
                                row_layout.addWidget(col_widget, 0, c, 1, sp)
                            controls[setting.key] = ctrl
                            for gap in range(1, sp):
                                col_map[ci - 1 + gap] = "FILLED"
                        elif c not in col_map:
                            ph = QWidget()
                            ph.setSizePolicy(QSizePolicy.Expanding,
                                             QSizePolicy.Preferred)
                            row_layout.addWidget(ph, 0, c)
                    for c in range(total_cols):
                        row_layout.setColumnMinimumWidth(c, col_min_width)
                        row_layout.setColumnStretch(c, 1)
                    layout.addWidget(row_widget)

            self._form_layout.addWidget(group)
            self._controls[mod.name] = controls
            self._enabled_checks[mod.name] = enabled
            self._failure_combos[mod.name] = fail_combo

        self._form_layout.addStretch()

    def _save_defaults(self):
        # ---- 密码管控验证 ----
        try:
            from ...gui.dialogs.password_dialog import check_password_if_needed
            if not check_password_if_needed(self, self.tr("保存模块默认配置需要身份验证。")):
                return
        except Exception:
            pass

        if not getattr(self, "_controls", None):
            return

        registry = ModuleRegistry()
        registry.discover()
        saved_count = 0
        for mod_name, controls in self._controls.items():
            mod = registry.get(mod_name)
            if mod is None:
                continue
            values = {}
            for setting in mod.settings:
                ctrl = controls.get(setting.key)
                if ctrl is not None:
                    values[setting.key] = read_control(ctrl)
            enabled = self._enabled_checks.get(mod_name)
            enabled_val = enabled.isChecked() if enabled is not None else True
            fail_combo = self._failure_combos.get(mod_name)
            on_failure = ("skip_file"
                          if fail_combo is not None
                          and fail_combo.currentIndex() == 1 else "continue")
            if registry.save_default_settings(mod_name, values,
                                              enabled=enabled_val,
                                              on_failure=on_failure):
                saved_count += 1

        QMessageBox.information(self, self.tr("成功"),
                                self.tr("已保存 %1 个模块的默认配置。", saved_count))


# =====================================================================
#  便捷容器（保留原 ModulesTab 名称供兼容引用）
# =====================================================================
class ModulesTab:
    """模块三页面的工厂/持有者。

    不再是 QWidget 子类，而是在 content_widget 中分别创建三个页面，
    通过此容器统一管理，方便主窗口调用 refresh_all()。
    """

    def __init__(self, task_controller: TaskController):
        self.home = ModuleHomePage(task_controller)
        self.edit = ModuleEditPage(task_controller)
        self.defaults = ModuleDefaultsPage(task_controller)
        self.edit._on_modules_changed = self.refresh_all

    def refresh_all(self):
        self.home.refresh_all()
        self.edit.refresh_all()
        self.defaults.refresh_all()
