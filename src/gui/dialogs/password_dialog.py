# src/gui/dialogs/password_dialog.py
"""
密码验证对话框 —— 当 settings.password_protection=True 时，
所有保存操作前弹出验证。
"""

from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QLineEdit,
                               QPushButton, QHBoxLayout, QMessageBox)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

HARDCODED_PASSWORD = "Athlone0216"


class PasswordDialog(QDialog):
    """密码输入对话框。"""

    def __init__(self, parent=None, purpose_text: str = ""):
        super().__init__(parent)
        self.setWindowTitle(self.tr("身份验证"))
        self.setModal(True)
        self.setMinimumWidth(360)
        self.setWindowFlags(self.windowFlags()
                            & ~Qt.WindowContextHelpButtonHint)

        self._confirmed = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel(self.tr("🔒 密码管控已启用"))
        title.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(title)

        tip = QLabel(self.tr("启用密码管控，密码请询问管理员。"))
        tip.setStyleSheet("font-size: 12px;")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        if purpose_text:
            purpose = QLabel(purpose_text)
            purpose.setWordWrap(True)
            layout.addWidget(purpose)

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
