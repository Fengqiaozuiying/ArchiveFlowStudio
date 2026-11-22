# src/gui/dialogs/message_dialog.py
"""
消息对话框 - 统一的提示、确认、错误对话框
"""

from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QTextEdit, QWidget)
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QFont, QPixmap, QIcon
from ..theme import get_theme_manager
from ...utils.theme_palette import palette_for


class MessageDialog(QDialog):
    """
    消息对话框
    
    支持类型:
    - information: 信息提示
    - warning: 警告
    - error: 错误
    - question: 询问
    - success: 成功
    """

    # 信号
    accepted = Signal()
    rejected = Signal()

    # 预设类型
    TYPE_INFO = "information"
    TYPE_WARNING = "warning"
    TYPE_ERROR = "error"
    TYPE_QUESTION = "question"
    TYPE_SUCCESS = "success"

    def __init__(self,
                 title: str = "",
                 message: str = "",
                 dialog_type: str = TYPE_INFO,
                 parent=None):
        super().__init__(parent)

        self.title = title
        self.message = message
        self.dialog_type = dialog_type
        self._result = False

        self._setup_ui()
        self._setup_style()
        self._update_content()

        self.setModal(True)

    def _setup_ui(self):
        """设置UI"""
        self.setMinimumWidth(400)
        self.setMaximumWidth(550)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 16)

        # 内容区域
        content_layout = QHBoxLayout()
        content_layout.setSpacing(15)

        # 图标
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(40, 40)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 32px;")
        content_layout.addWidget(self.icon_label)

        # 文本区域
        text_layout = QVBoxLayout()
        text_layout.setSpacing(6)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("""
            QLabel {
                font-size: 15px;
                font-weight: bold;
                color: #1e1e1e;
            }
        """)
        text_layout.addWidget(self.title_label)

        self.message_label = QLabel()
        self.message_label.setStyleSheet("""
            QLabel {
                font-size: 13px;
                color: #4a4a4a;
                line-height: 1.5;
            }
        """)
        self.message_label.setWordWrap(True)
        text_layout.addWidget(self.message_label)

        # 详细消息 (折叠)
        self.detail_widget = QWidget()
        self.detail_widget.setVisible(False)
        detail_layout = QVBoxLayout(self.detail_widget)
        detail_layout.setContentsMargins(0, 8, 0, 0)

        self.detail_label = QLabel(self.tr("详细信息:"))
        self.detail_label.setStyleSheet("font-size: 12px; color: #888888;")
        detail_layout.addWidget(self.detail_label)

        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMaximumHeight(120)
        self.detail_text.setStyleSheet("""
            QTextEdit {
                background-color: #f5f5f5;
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                font-family: Consolas, monospace;
                font-size: 11px;
                padding: 4px;
            }
        """)
        detail_layout.addWidget(self.detail_text)

        text_layout.addWidget(self.detail_widget)
        content_layout.addLayout(text_layout)

        layout.addLayout(content_layout)

        # 分隔线
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: #e0e0e0;")
        layout.addWidget(line)

        # 按钮区域
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        btn_layout.addStretch()

        self.btn_ok = QPushButton(self.tr("确定"))
        self.btn_ok.clicked.connect(self._on_ok)
        self.btn_ok.setMinimumWidth(80)
        btn_layout.addWidget(self.btn_ok)

        self.btn_cancel = QPushButton(self.tr("取消"))
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.btn_cancel.setMinimumWidth(80)
        self.btn_cancel.setVisible(False)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_yes = QPushButton(self.tr("是"))
        self.btn_yes.clicked.connect(self._on_yes)
        self.btn_yes.setMinimumWidth(80)
        self.btn_yes.setVisible(False)
        btn_layout.addWidget(self.btn_yes)

        self.btn_no = QPushButton(self.tr("否"))
        self.btn_no.clicked.connect(self._on_no)
        self.btn_no.setMinimumWidth(80)
        self.btn_no.setVisible(False)
        btn_layout.addWidget(self.btn_no)

        layout.addLayout(btn_layout)

        # 设置默认按钮
        self.btn_ok.setDefault(True)

    def _setup_style(self):
        """设置样式"""
        theme_manager = get_theme_manager()
        colors = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors
        style = """
            QDialog {
                background-color: #ffffff;
                border-radius: 8px;
            }
            QPushButton {
                padding: 6px 16px;
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                background-color: #f5f5f5;
                color: #1e1e1e;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #e8e8e8;
            }
            QPushButton:pressed {
                background-color: #d8d8d8;
            }
            QPushButton#primary {
                background-color: @accent@;
                border-color: @accent@;
                color: @button_text@;
            }
            QPushButton#primary:hover {
                background-color: @accent_hover@;
            }
            QPushButton#danger {
                background-color: #e74c3c;
                border-color: #e74c3c;
                color: #ffffff;
            }
            QPushButton#danger:hover {
                background-color: #c0392b;
            }
        """
        style = style.replace("@accent@", colors["accent"])
        style = style.replace("@accent_hover@", colors["accent_hover"])
        style = style.replace("@button_text@", colors["primary_button_text"])
        self.setStyleSheet(style)

    def _update_content(self):
        """更新内容"""
        icons = {
            self.TYPE_INFO: "ℹ️",
            self.TYPE_WARNING: "⚠️",
            self.TYPE_ERROR: "❌",
            self.TYPE_QUESTION: "❓",
            self.TYPE_SUCCESS: "✅"
        }

        theme_manager = get_theme_manager()
        accent = palette_for(theme_manager.current_theme,
                             theme_manager.current_theme_color).colors[
                                 "accent"]
        colors = {
            self.TYPE_INFO: accent,
            self.TYPE_WARNING: "#f39c12",
            self.TYPE_ERROR: "#e74c3c",
            self.TYPE_QUESTION: "#9b59b6",
            self.TYPE_SUCCESS: "#27ae60"
        }

        self.icon_label.setText(icons.get(self.dialog_type, "ℹ️"))
        self.icon_label.setStyleSheet(
            f"font-size: 32px; color: {colors.get(self.dialog_type, accent)};")

        # 标题
        if self.title:
            self.title_label.setText(self.title)
        else:
            title_map = {
                self.TYPE_INFO: self.tr("提示"),
                self.TYPE_WARNING: self.tr("警告"),
                self.TYPE_ERROR: self.tr("错误"),
                self.TYPE_QUESTION: self.tr("询问"),
                self.TYPE_SUCCESS: self.tr("成功")
            }
            self.title_label.setText(
                title_map.get(self.dialog_type, self.tr("提示")))

        # 消息
        self.message_label.setText(self.message)

        # 按钮配置
        if self.dialog_type == self.TYPE_QUESTION:
            self.btn_ok.setVisible(False)
            self.btn_cancel.setVisible(True)
            self.btn_yes.setVisible(True)
            self.btn_no.setVisible(True)
            self.btn_yes.setObjectName("primary")
            self.btn_yes.setFocus()
        elif self.dialog_type in [self.TYPE_ERROR, self.TYPE_WARNING]:
            self.btn_ok.setObjectName("danger" if self.dialog_type ==
                                      self.TYPE_ERROR else "primary")
        else:
            self.btn_ok.setObjectName("primary")

    def set_detail(self, detail: str):
        """设置详细信息"""
        if detail:
            self.detail_widget.setVisible(True)
            self.detail_text.setText(detail)

    def _on_ok(self):
        """确定按钮"""
        self._result = True
        self.accepted.emit()
        self.accept()

    def _on_cancel(self):
        """取消按钮"""
        self._result = False
        self.rejected.emit()
        self.reject()

    def _on_yes(self):
        """是按钮"""
        self._result = True
        self.accepted.emit()
        self.accept()

    def _on_no(self):
        """否按钮"""
        self._result = False
        self.rejected.emit()
        self.reject()

    def result(self) -> bool:
        """获取结果"""
        return self._result

    def keyPressEvent(self, event):
        """键盘事件"""
        if event.key() == Qt.Key_Escape:
            self._on_cancel()
        super().keyPressEvent(event)

    def _retranslate(self):
        self.btn_ok.setText(self.tr("确定"))
        self.btn_cancel.setText(self.tr("取消"))
        self.btn_yes.setText(self.tr("是"))
        self.btn_no.setText(self.tr("否"))
        self.detail_label.setText(self.tr("详细信息:"))
        self._update_content()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()


def show_message(title: str,
                 message: str,
                 dialog_type: str = MessageDialog.TYPE_INFO,
                 detail: str = None,
                 parent=None) -> bool:
    """
    显示消息对话框的便捷函数
    
    Args:
        title: 标题
        message: 消息
        dialog_type: 类型
        detail: 详细信息
        parent: 父窗口
        
    Returns:
        bool: 用户的选择 (仅对询问类型有效)
    """
    dialog = MessageDialog(title, message, dialog_type, parent)
    if detail:
        dialog.set_detail(detail)
    return dialog.exec() == QDialog.Accepted


def show_info(title: str, message: str, parent=None) -> bool:
    """显示信息对话框"""
    return show_message(title, message, MessageDialog.TYPE_INFO, parent=parent)


def show_warning(title: str, message: str, parent=None) -> bool:
    """显示警告对话框"""
    return show_message(title,
                        message,
                        MessageDialog.TYPE_WARNING,
                        parent=parent)


def show_error(title: str,
               message: str,
               detail: str = None,
               parent=None) -> bool:
    """显示错误对话框"""
    return show_message(title, message, MessageDialog.TYPE_ERROR, detail,
                        parent)


def show_question(title: str, message: str, parent=None) -> bool:
    """显示询问对话框"""
    return show_message(title,
                        message,
                        MessageDialog.TYPE_QUESTION,
                        parent=parent)


def show_success(title: str, message: str, parent=None) -> bool:
    """显示成功对话框"""
    return show_message(title,
                        message,
                        MessageDialog.TYPE_SUCCESS,
                        parent=parent)
