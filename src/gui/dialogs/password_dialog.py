# src/gui/dialogs/password_dialog.py
"""
密码验证对话框 —— 当 settings.password_protection=True 时，
所有保存操作前弹出验证。
"""

from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QLineEdit,
                               QPushButton, QHBoxLayout, QMessageBox, QFrame)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from ..styles import apply_style
from ...utils.icon_loader import get_icon_loader
from ...utils.theme_palette import current_colors

HARDCODED_PASSWORD = "Athlone0216"


class PasswordDialog(QDialog):
    """密码输入对话框。"""

    def __init__(self, parent=None, purpose_text: str = ""):
        super().__init__(parent)
        self.setWindowTitle(self.tr("身份验证"))
        self.setModal(True)
        self.setFixedWidth(520)
        self.setWindowFlags(self.windowFlags()
                            & ~Qt.WindowContextHelpButtonHint)

        self._confirmed = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        self.header_layout = QHBoxLayout()
        self.header_layout.setSpacing(15)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(6)

        self.title_label = QLabel(self.tr("密码管控已启用"))
        apply_style(self.title_label, """
            QLabel {
                font-size: 15px;
                font-weight: bold;
                color: @accent@;
            }
        """)
        text_layout.addWidget(self.title_label)

        tip = QLabel(self.tr("启用密码管控，密码请询问管理员。"))
        tip.setStyleSheet("font-size: 12px;")
        tip.setWordWrap(True)
        text_layout.addWidget(tip)

        if purpose_text:
            purpose = QLabel(purpose_text)
            purpose.setWordWrap(True)
            text_layout.addWidget(purpose)

        self.lock_icon_label = QLabel()
        self.lock_icon_label.setFixedSize(104, 104)
        self.lock_icon_label.setAlignment(Qt.AlignCenter)
        lock_icon = get_icon_loader().get_colored_icon(
            "dialogs/lock.svg", current_colors()["accent"], 96)
        self.lock_icon_label.setPixmap(lock_icon.pixmap(96, 96))
        self.header_layout.addWidget(self.lock_icon_label, 0, Qt.AlignVCenter)

        self.lock_icon_divider = QFrame()
        self.lock_icon_divider.setFixedSize(1, 96)
        apply_style(self.lock_icon_divider, """
            QFrame {
                background-color: @accent@;
                border: none;
            }
        """)
        self.header_layout.addWidget(self.lock_icon_divider, 0, Qt.AlignVCenter)

        self.header_layout.addLayout(text_layout, 1)

        layout.addLayout(self.header_layout)

        self.pwd_edit = QLineEdit()
        self.pwd_edit.setEchoMode(QLineEdit.Password)
        self.pwd_edit.setPlaceholderText(self.tr("请输入密码"))
        self.pwd_edit.setMinimumHeight(36)
        self.pwd_edit.returnPressed.connect(self._on_confirm)
        layout.addWidget(self.pwd_edit)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.cancel_btn = QPushButton(self.tr("取消"))
        self.cancel_btn.setMinimumHeight(32)
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn)

        self.ok_btn = QPushButton(self.tr("确认"))
        self.ok_btn.setMinimumHeight(32)
        self.ok_btn.setStyleSheet(
            "QPushButton { font-weight: bold; border-radius: 4px; padding: 0 20px; }"
        )
        self.ok_btn.clicked.connect(self._on_confirm)
        btn_row.addWidget(self.ok_btn)

        layout.addLayout(btn_row)

    def _on_confirm(self):
        pwd = self.pwd_edit.text()
        if pwd == HARDCODED_PASSWORD:
            self._confirmed = True
            self.accept()
        else:
            QMessageBox.warning(self, self.tr("密码错误"), self.tr("密码不正确，请重新输入。"))
            self.pwd_edit.selectAll()
            self.pwd_edit.setFocus()

    def is_confirmed(self) -> bool:
        return self._confirmed


def verify_password(parent=None, purpose_text: str = "") -> bool:
    """
    弹出密码验证对话框。密码正确返回 True，否则返回 False。
    """
    dlg = PasswordDialog(parent, purpose_text)
    dlg.exec()
    return dlg.is_confirmed()


def check_password_if_needed(parent=None, purpose_text: str = "") -> bool:
    """
    只查注册表：HKCU\\Software\\Yingest\\AutoArchiveManager\\Security\\PasswordToken
    有合法 token → 启用密码管控；没有或格式不对 → 未启用。
    settings.json 里即便有 password_protection 字段也完全忽略。
    """
    try:
        import re
        from ...utils.startup_manager import get_registry_password_token
        token = get_registry_password_token()
        if token and re.match(r'^pwd_[a-f0-9]{32}$', token):
            return verify_password(parent, purpose_text)
    except Exception:
        pass
    return True
