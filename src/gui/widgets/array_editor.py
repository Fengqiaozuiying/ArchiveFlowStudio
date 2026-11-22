"""通用数组编辑器组件。

- ArrayEditor: 简单数组 (list[str/int])，每行一个输入框 + 删除按钮
- StructArrayEditor: 结构体数组，每个元素一个 Tab 页，Tab 内是表单

层级背景黑白交替（见 theme.get_nested_colors）。
"""

from typing import Any, List, Optional

from PySide6.QtCore import QObject, QEvent, Signal, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                               QSpinBox, QDoubleSpinBox, QComboBox,
                               QPushButton, QTabWidget, QLabel, QFormLayout,
                               QFileDialog)

from ...core.core_Modules import SettingDefinition
from ..theme import get_nested_colors
from .spinbox import NoWheelSpinBox, NoWheelDoubleSpinBox, NoWheelComboBox
from .checkbox import SVGCheckBox


def _polish_combo(combo: QComboBox):
    combo.view().setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)


def _apply_container_style(widget: QWidget, level: int):
    """给容器 widget 应用层级背景色 + 边框。"""
    from ..theme import get_theme_manager
    from ...utils.theme_palette import palette_for
    theme_manager = get_theme_manager()
    theme = theme_manager.current_theme
    theme_color = theme_manager.current_theme_color
    colors = get_nested_colors(theme, level, theme_color)
    palette_colors = palette_for(theme, theme_color).colors
    dark = theme.is_dark
    hover_bg = "rgba(255, 255, 255, 0.08)" if dark else "rgba(0, 0, 0, 0.06)"
    accent = palette_colors["accent"]
    danger = palette_colors["status_error"]
    css = f"""
        QWidget#array_editor_container {{
            background-color: {colors['bg']};
            border: 1px solid {colors['border']};
            border-radius: 6px;
        }}
        QWidget#array_editor_container QLabel {{
            background-color: transparent;
            color: {colors['fg']};
        }}
        QWidget#array_editor_container QLineEdit,
        QWidget#array_editor_container QComboBox,
        QWidget#array_editor_container QSpinBox,
        QWidget#array_editor_container QDoubleSpinBox {{
            background-color: {colors['bg']};
            border: 1px solid {colors['border']};
            border-radius: 4px;
            padding: 4px 8px;
            color: {colors['fg']};
        }}
        QWidget#array_editor_container QLineEdit:focus,
        QWidget#array_editor_container QComboBox:focus,
        QWidget#array_editor_container QSpinBox:focus,
        QWidget#array_editor_container QDoubleSpinBox:focus {{
            border-color: {accent};
        }}
        QWidget#array_editor_container QPushButton {{
            background-color: transparent;
            border: 1px solid {colors['border']};
            border-radius: 4px;
            padding: 4px 10px;
            color: {colors['fg']};
        }}
        QWidget#array_editor_container QPushButton:hover {{
            background-color: {hover_bg};
            border-color: {accent};
            color: {accent};
        }}
        QWidget#array_editor_container QPushButton#del_btn {{
            border-color: {danger};
            color: {danger};
        }}
        QWidget#array_editor_container QPushButton#del_btn:hover {{
            background-color: {danger};
            color: {palette_colors['selection_text']};
        }}
        QWidget#array_editor_container QTabWidget::pane {{
            border: 1px solid {colors['border']};
            border-radius: 4px;
            background-color: {colors['bg']};
        }}
        QWidget#array_editor_container QTabBar::tab {{
            padding: 5px 12px;
            background-color: {colors['bg']};
            border: 1px solid {colors['border']};
            border-bottom: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
            margin-right: 2px;
            color: {colors['fg_subtle']};
        }}
        QWidget#array_editor_container QTabBar::tab:selected {{
            background-color: transparent;
            color: {accent};
            border-bottom: 2px solid {accent};
        }}
        QWidget#array_editor_container QTabBar::tab:hover:!selected {{
            color: {colors['fg']};
        }}
        QWidget#array_editor_container QFormLayout {{
            background-color: transparent;
        }}
    """
    widget.setStyleSheet(css)


# ====================================================================== #
# ObjectFormWidget（object 类型设置的表单容器）                            #
# ====================================================================== #
class ObjectFormWidget(QWidget):
    """object 类型设置项的表单容器 —— 持有 level 并支持 apply_theme。"""

    def __init__(self, schema, level: int = 2, parent=None):
        super().__init__(parent)
        self.schema = schema
        self._level = level
        self.controls: dict = {}
        self.setObjectName("array_editor_container")

    def apply_theme(self):
        _apply_container_style(self, self._level)
        for ctrl in self.controls.values():
            if hasattr(ctrl, "apply_theme"):
                ctrl.apply_theme()


# ====================================================================== #
# Path Edit 组件（路径选择：文件 / 文件夹）                               #
# ====================================================================== #
class PathEdit(QWidget):
    """路径输入控件 — QLineEdit + 浏览按钮，支持选择文件或文件夹。"""

    path_changed = Signal(str)

    def __init__(self,
                 path_mode: str = "directory",
                 value: str = "",
                 placeholder: str = "",
                 parent=None):
        super().__init__(parent)
        self._path_mode = path_mode
        self._setup_ui(value, placeholder)

    def _setup_ui(self, value: str, placeholder: str):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._edit = QLineEdit()
        self._edit.setText(value or "")
        if placeholder:
            self._edit.setPlaceholderText(placeholder)
        self._edit.textChanged.connect(self.path_changed.emit)
        layout.addWidget(self._edit, 1)

        btn_text = "选择文件夹..." if self._path_mode == "directory" else "选择文件..."
        self._btn = QPushButton(btn_text)
        self._btn.setFixedWidth(100)
        self._btn.clicked.connect(self._browse)
        layout.addWidget(self._btn)

    def _browse(self):
        current = self._edit.text().strip() or ""
        if self._path_mode == "directory":
            path = QFileDialog.getExistingDirectory(self, "选择文件夹", current)
        else:
            path, _ = QFileDialog.getOpenFileName(self, "选择文件", current)
        if path:
            self._edit.setText(path)

    def text(self) -> str:
        return self._edit.text().strip()

    def setText(self, value: str):
        self._edit.setText(value or "")

    def setPlaceholderText(self, text: str):
        self._edit.setPlaceholderText(text)

    def apply_style(self,
                    bg: str,
                    border: str,
                    fg: str,
                    hover_bg: str,
                    accent: Optional[str] = None):
        if accent is None:
            from ..theme import get_theme_manager
            from ...utils.theme_palette import palette_for
            theme_manager = get_theme_manager()
            accent = palette_for(
                theme_manager.current_theme,
                theme_manager.current_theme_color).colors["accent"]
        self._edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px 8px;
                color: {fg};
            }}
            QLineEdit:focus {{
                border-color: {accent};
            }}
        """)
        self._btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px 10px;
                color: {fg};
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                border-color: {accent};
                color: {accent};
            }}
        """)


# ====================================================================== #
# 公共工厂函数                                                            #
# ====================================================================== #
def create_control(setting: SettingDefinition, value=None, level: int = 2):
    """根据 SettingDefinition 创建对应控件，支持递归嵌套。

    level 规则：传入的 level 就是该控件自身所在的层级。
    - 简单控件（QLineEdit/QSpinBox/QCheckBox/QComboBox）：不产生新层级，直接返回
    - ArrayEditor / StructArrayEditor：容器层级 = level，内部 form/子控件 = level+1
    - object (QWidget with QFormLayout)：容器层级 = level，内部控件 = level
    """
    vt = setting.value_type

    if vt == "list":
        if setting.schema:
            ctrl = StructArrayEditor(
                schema=setting.schema,
                item_label=setting.item_label or "项",
                add_label=setting.add_label or "+ 添加",
                default=setting.default
                if isinstance(setting.default, dict) else None,
                items=value if isinstance(value, list) else None,
                level=level,
            )
            return ctrl
        items = value if isinstance(value, list) else (
            setting.default if isinstance(setting.default, list) else [])
        return ArrayEditor(
            items=items,
            placeholder=setting.description or "待添加",
            add_label=setting.add_label or "+ 添加",
            level=level,
        )

    if vt == "object" and setting.schema:
        sub = ObjectFormWidget(setting.schema, level=level)
        sub_layout = QFormLayout(sub)
        sub_layout.setContentsMargins(10, 10, 10, 10)
        sub_layout.setSpacing(6)
        data = value if isinstance(value, dict) else (
            setting.default if isinstance(setting.default, dict) else {})
        for sub_def in setting.schema:
            ctrl = create_control(sub_def, data.get(sub_def.key), level)
            ctrl.setProperty("_field_key", sub_def.key)
            sub.controls[sub_def.key] = ctrl
            lbl = QLabel(sub_def.label)
            hint = sub_def.description or sub_def.label
            lbl.setToolTip(hint)
            ctrl.setToolTip(hint)
            sub_layout.addRow(lbl, ctrl)
        sub.apply_theme()
        return sub

    if vt in ("boolean", "bool"):
        w = SVGCheckBox()
        w.setChecked(bool(value if value is not None else setting.default))
        return w
    if vt in ("integer", "int"):
        w = NoWheelSpinBox()
        w.setRange(-1000000, 1000000)
        w.setValue(int(value if value is not None else setting.default or 0))
        return w
    if vt in ("float", "number"):
        w = NoWheelDoubleSpinBox()
        w.setRange(-1000000.0, 1000000.0)
        w.setDecimals(2)
        w.setSingleStep(0.01)
        raw_val = value if value is not None else setting.default
        try:
            w.setValue(float(raw_val) if raw_val is not None else 0.0)
        except (TypeError, ValueError):
            w.setValue(0.0)
        return w
    if vt == "choice":
        w = NoWheelComboBox()
        w.addItems(setting.choices)
        v = str(value if value is not None else setting.default or "")
        if v:
            idx = w.findText(v)
            if idx >= 0:
                w.setCurrentIndex(idx)
        _polish_combo(w)
        return w
    if vt == "password":
        w = QLineEdit()
        w.setEchoMode(QLineEdit.Password)
        if value is not None:
            w.setText(str(value))
        elif setting.default is not None:
            w.setText(str(setting.default))
        if setting.description:
            w.setPlaceholderText(setting.description)
        return w
    if vt == "path":
        path_val = str(value if value is not None else (setting.default or ""))
        placeholder = setting.description or ""
        w = PathEdit(
            path_mode=getattr(setting, 'path_mode', 'directory'),
            value=path_val,
            placeholder=placeholder,
        )
        return w
    w = QLineEdit()
    if value is not None:
        if isinstance(value, list):
            w.setText(", ".join(str(x) for x in value))
        else:
            w.setText(str(value))
    elif setting.default is not None:
        if isinstance(setting.default, list):
            w.setText(", ".join(str(x) for x in setting.default))
        else:
            w.setText(str(setting.default))
    if setting.description:
        w.setPlaceholderText(setting.description)
    return w


def read_control(w) -> Any:
    if isinstance(w, StructArrayEditor):
        return w.value()
    if isinstance(w, ArrayEditor):
        return w.value()
    if isinstance(w, PathEdit):
        return w.text()
    if isinstance(w, SVGCheckBox):
        return w.isChecked()
    if isinstance(w, QSpinBox):
        return w.value()
    if isinstance(w, QDoubleSpinBox):
        return w.value()
    if isinstance(w, QComboBox):
        return w.currentText()
    if isinstance(w, QLineEdit) and w.echoMode() == QLineEdit.Password:
        return w.text()
    if (isinstance(w, QWidget) and w.property("_field_key") is None
            and isinstance(w.layout(), QFormLayout)):
        result = {}
        layout = w.layout()
        for i in range(layout.rowCount()):
            field_item = layout.itemAt(i, QFormLayout.FieldRole)
            if field_item:
                field = field_item.widget()
                key = field.property("_field_key") if field else None
                if field and key is not None:
                    result[key] = read_control(field)
        return result
    t = w.text().strip() if hasattr(w, 'text') else ""
    if not t:
        return ""
    if "," in t:
        return [s.strip() for s in t.split(",") if s.strip()]
    return t


# ====================================================================== #
# Simple array editor                                                    #
# ====================================================================== #
class ArrayEditor(QWidget):
    """简单数组编辑器 — 每行一个输入框 + 删除按钮，底部 [+添加]。"""

    items_changed = Signal()

    def __init__(self,
                 parent=None,
                 items: Optional[List[str]] = None,
                 placeholder: str = "",
                 add_label: str = "+ 添加",
                 level: int = 2):
        super().__init__(parent)
        self._rows: List[QWidget] = []
        self._placeholder_text = placeholder
        self._add_label = add_label
        self._level = level

        self.setObjectName("array_editor_container")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(6)

        self._inner = QWidget()
        self._inner_layout = QVBoxLayout(self._inner)
        self._inner_layout.setContentsMargins(0, 0, 0, 0)
        self._inner_layout.setSpacing(4)
        outer.addWidget(self._inner)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._add_btn = QPushButton(self._add_label)
        self._add_btn.clicked.connect(lambda: self._add_row(""))
        btn_row.addWidget(self._add_btn)
        outer.addLayout(btn_row)

        if items:
            for v in items:
                self._add_row(str(v))

        if not self._rows:
            self._show_placeholder()

        self.apply_theme()

    # ---- placeholder / row management ----
    def _show_placeholder(self):
        ph = QLineEdit()
        ph.setPlaceholderText(self._placeholder_text or "待添加")
        ph.setEnabled(False)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(ph, 1)
        self._ph_widget = QWidget()
        self._ph_widget.setLayout(row)
        self._inner_layout.insertWidget(0, self._ph_widget)

    def _hide_placeholder(self):
        if hasattr(self, "_ph_widget") and self._ph_widget is not None:
            self._inner_layout.removeWidget(self._ph_widget)
            self._ph_widget.deleteLater()
            self._ph_widget = None

    def _add_row(self, value: str = ""):
        self._hide_placeholder()
        edit = QLineEdit()
        edit.setPlaceholderText(self._placeholder_text or "")
        edit.setText(value)
        edit.editingFinished.connect(self.items_changed.emit)

        btn = QPushButton("删除")
        btn.setObjectName("del_btn")
        btn.setFixedWidth(60)
        btn.clicked.connect(lambda _, e=edit: self._remove_row(e))

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(edit, 1)
        row.addWidget(btn)

        row_widget = QWidget()
        row_widget.setLayout(row)
        self._inner_layout.insertWidget(len(self._rows), row_widget)
        self._rows.append(row_widget)
        self.items_changed.emit()

    def _remove_row(self, edit: QLineEdit):
        for w in list(self._rows):
            row = w.layout()
            if row.count() >= 2 and row.itemAt(0).widget() is edit:
                self._inner_layout.removeWidget(w)
                w.deleteLater()
                self._rows.remove(w)
                break
        if not self._rows:
            self._show_placeholder()
        self.items_changed.emit()

    # ---- public API ----
    def value(self) -> List[str]:
        result = []
        for w in self._rows:
            row = w.layout()
            if row.count() >= 1:
                edit = row.itemAt(0).widget()
                if isinstance(edit, QLineEdit):
                    result.append(edit.text().strip())
        return result

    def set_value(self, items: Optional[List[str]]):
        if getattr(self, "_last_value", None) == items:
            return
        self._last_value = list(items) if items else None
        self.setUpdatesEnabled(False)
        self.blockSignals(True)
        try:
            for w in list(self._rows):
                self._inner_layout.removeWidget(w)
                w.deleteLater()
            self._rows.clear()
            self._ph_widget = None

            if items:
                for v in items:
                    self._add_row(str(v))
            else:
                self._show_placeholder()
        finally:
            self.blockSignals(False)
            self.setUpdatesEnabled(True)

    def row_count(self) -> int:
        return len(self._rows)

    def get_row_edit(self, index: int) -> Optional[QLineEdit]:
        if 0 <= index < len(self._rows):
            row = self._rows[index].layout()
            if row is not None and row.count() >= 1:
                w = row.itemAt(0).widget()
                if isinstance(w, QLineEdit):
                    return w
        return None

    def apply_theme(self):
        _apply_container_style(self, self._level)


# ====================================================================== #
# Struct array editor                                                    #
# ====================================================================== #
class _StructForm(QWidget):
    """单个结构体元素的表单容器。"""

    def __init__(self,
                 schema: List[SettingDefinition],
                 data: Optional[dict] = None,
                 level: int = 0,
                 parent=None):
        super().__init__(parent)
        self.schema = schema
        self.level = level
        self.controls: dict = {}
        self._labels: dict = {}
        data = data or {}

        self.setObjectName("array_editor_container")
        layout = QFormLayout(self)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(6)
        layout.setContentsMargins(12, 12, 12, 12)

        for sdef in schema:
            ctrl = create_control(sdef, data.get(sdef.key), level)
            ctrl.setProperty("_field_key", sdef.key)
            lbl = QLabel(sdef.label)
            hint = sdef.description or sdef.label
            lbl.setToolTip(hint)
            ctrl.setToolTip(hint)
            layout.addRow(lbl, ctrl)
            self.controls[sdef.key] = ctrl
            self._labels[sdef.key] = lbl

        for sdef in schema:
            if not sdef.visible_when:
                continue
            dependency_key = sdef.visible_when[0]
            dependency = self.controls.get(dependency_key)
            if not isinstance(dependency, QComboBox):
                continue

            def update_visibility(_value=None,
                                 definition=sdef,
                                 source=dependency):
                current = source.currentText()
                visible_values = definition.visible_when[1]
                if isinstance(visible_values, (list, tuple, set)):
                    visible = current in visible_values
                else:
                    visible = current == visible_values
                self.controls[definition.key].setVisible(visible)
                self._labels[definition.key].setVisible(visible)

            dependency.currentTextChanged.connect(update_visibility)
            update_visibility()

        _apply_container_style(self, level)

    def apply_theme(self):
        _apply_container_style(self, self.level)
        for ctrl in self.controls.values():
            if hasattr(ctrl, "apply_theme"):
                ctrl.apply_theme()


class StructArrayEditor(QWidget):
    """结构体数组编辑器 — 每个元素一个 Tab，Tab 内是表单。"""

    items_changed = Signal()

    def __init__(self,
                 schema: List[SettingDefinition],
                 parent=None,
                 items: Optional[List[dict]] = None,
                 item_label: str = "项",
                 add_label: str = "+ 添加",
                 default: Optional[dict] = None,
                 level: int = 2):
        super().__init__(parent)
        self.schema = schema
        self.item_label = item_label or "项"
        self.add_label = add_label or "+ 添加"
        self.default = default or {}
        self._level = level

        self.setObjectName("array_editor_container")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        self._tabs = QTabWidget()
        self._tabs.setObjectName("struct_array_tabs")
        outer.addWidget(self._tabs, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._add_btn = QPushButton(self.add_label)
        self._add_btn.clicked.connect(self._add_item)
        btn_row.addWidget(self._add_btn)
        outer.addLayout(btn_row)

        if items:
            for item in items:
                self._add_tab(item)
        else:
            self._show_empty_tab()

        self.apply_theme()

    # ---- empty state ----
    def _show_empty_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        ph = QLabel("待添加")
        ph.setAlignment(Qt.AlignCenter)
        ph.setStyleSheet("color: gray; font-size: 14px;")
        ph.setDisabled(True)
        layout.addWidget(ph)
        layout.addStretch()
        self._tabs.addTab(widget, "待添加")
        self._tabs.setTabEnabled(0, False)
        self._empty_widget = widget

    def _clear_empty_tab(self):
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            self._tabs.removeTab(0)
            self._empty_widget.deleteLater()
            self._empty_widget = None

    # ---- add / remove ----
    def _next_label(self) -> str:
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            return f"{self.item_label} 1"
        return f"{self.item_label} {self._tabs.count() + 1}"

    def _add_tab(self, data: dict):
        self._clear_empty_tab()
        form = _StructForm(self.schema, data, level=self._level + 1)

        del_btn = QPushButton("✕ 删除")
        del_btn.setObjectName("del_btn")
        del_btn.clicked.connect(lambda _, f=form: self._remove_form(f))

        form_main = QVBoxLayout()
        form_main.setContentsMargins(0, 0, 0, 0)
        form_main.addWidget(form, 1)

        del_wrap = QHBoxLayout()
        del_wrap.addStretch()
        del_wrap.addWidget(del_btn)
        form_main.addLayout(del_wrap)

        wrapper = QWidget()
        wrapper.setLayout(form_main)

        idx = self._tabs.addTab(wrapper, self._next_label())
        self._tabs.setCurrentIndex(idx)
        self._reorder_labels()
        self.items_changed.emit()

    def _add_item(self):
        new_data = dict(self.default) if self.default else {}
        for sdef in self.schema:
            if sdef.key not in new_data and sdef.default is not None:
                if sdef.value_type == "list":
                    new_data[sdef.key] = list(sdef.default)
                else:
                    new_data[sdef.key] = sdef.default
        self._add_tab(new_data)

    def _remove_form(self, form: _StructForm):
        for i in range(self._tabs.count()):
            w = self._tabs.widget(i)
            if w is not None and form in w.findChildren(_StructForm):
                self._tabs.removeTab(i)
                w.deleteLater()
                break
        self._reorder_labels()
        if self._tabs.count() == 0:
            self._show_empty_tab()
        self.items_changed.emit()

    def _reorder_labels(self):
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            return
        for i in range(self._tabs.count()):
            self._tabs.setTabText(i, f"{self.item_label} {i + 1}")

    # ---- data I/O ----
    def value(self) -> List[dict]:
        result = []
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            return result
        for i in range(self._tabs.count()):
            wrapper = self._tabs.widget(i)
            if wrapper is None:
                continue
            forms = wrapper.findChildren(_StructForm)
            if not forms:
                continue
            form = forms[0]
            row = {}
            for key, ctrl in form.controls.items():
                row[key] = read_control(ctrl)
            result.append(row)
        return result

    def set_value(self, items: Optional[List[dict]]):
        if getattr(self, "_last_value", None) == items:
            return
        self._last_value = [dict(it) for it in items] if items else None
        self.setUpdatesEnabled(False)
        self.blockSignals(True)
        try:
            while self._tabs.count() > 0:
                w = self._tabs.widget(0)
                self._tabs.removeTab(0)
                if w is not None:
                    w.deleteLater()
            self._empty_widget = None

            if items:
                for idx, item in enumerate(items):
                    self._build_tab(item, idx + 1)
            else:
                self._show_empty_tab()
        finally:
            self.blockSignals(False)
            self.setUpdatesEnabled(True)

    def _build_tab(self, data: dict, label_index: int):
        form = _StructForm(self.schema, data, level=self._level + 1)

        del_btn = QPushButton("✕ 删除")
        del_btn.setObjectName("del_btn")
        del_btn.clicked.connect(lambda _, f=form: self._remove_form(f))

        form_main = QVBoxLayout()
        form_main.setContentsMargins(0, 0, 0, 0)
        form_main.addWidget(form, 1)

        del_wrap = QHBoxLayout()
        del_wrap.addStretch()
        del_wrap.addWidget(del_btn)
        form_main.addLayout(del_wrap)

        wrapper = QWidget()
        wrapper.setLayout(form_main)

        self._tabs.addTab(wrapper, f"{self.item_label} {label_index}")

    def tab_count(self) -> int:
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            return 0
        return self._tabs.count()

    def get_form_controls(self, tab_index: int) -> Optional[dict]:
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            return None
        wrapper = self._tabs.widget(tab_index)
        if wrapper is None:
            return None
        forms = wrapper.findChildren(_StructForm)
        if not forms:
            return None
        return forms[0].controls

    def select_tab(self, tab_index: int):
        if 0 <= tab_index < self._tabs.count():
            self._tabs.setCurrentIndex(tab_index)

    def apply_theme(self):
        _apply_container_style(self, self._level)
        if hasattr(self, "_empty_widget") and self._empty_widget is not None:
            return
        for i in range(self._tabs.count()):
            wrapper = self._tabs.widget(i)
            if wrapper:
                for form in wrapper.findChildren(_StructForm):
                    form.apply_theme()
