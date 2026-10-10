# src/gui/title_bar.py
"""
标题栏 - 使用系统标准图标
"""

from PySide6.QtWidgets import (QWidget, QHBoxLayout, QLabel, QPushButton,
                               QStyle, QSizePolicy)
from PySide6.QtCore import Qt, Signal, QSize, QEvent
from PySide6.QtGui import QIcon, QFont, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

from ..utils.constants import APP_NAME, VERSION, AUTHOR
from ..utils.path_utils import get_icons_dir


class TitleBar(QWidget):
    """自定义标题栏 - 使用系统图标"""

    minimize_requested = Signal()
    maximize_requested = Signal()
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("title_bar")
        self.setFixedHeight(36)
        self._is_maximized = False

        self._setup_ui()
        self._setup_style()

    def _setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 6, 2)
        layout.setSpacing(0)

        # ===== 固定 SVG 图标 =====
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(24, 24)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self._load_icon()
        layout.addWidget(self.icon_label)

        # ===== 添加间距 (固定宽度) =====
        spacer = QWidget()
        spacer.setFixedWidth(8)  # 8 像素间距
        layout.addWidget(spacer)

        # 标题
        self.title_label = QLabel(f"{APP_NAME} - By {AUTHOR}")
        self.title_label.setStyleSheet("font-size: 13px; font-weight: bold;")
        layout.addWidget(self.title_label)

        layout.addStretch()

        # 获取标准图标
        style = self.style()

        # 最小化按钮
        self.min_btn = QPushButton()
        self.min_btn.setIcon(style.standardIcon(QStyle.SP_TitleBarMinButton))
        self.min_btn.setFixedSize(30, 30)
        self.min_btn.setFlat(True)
        self.min_btn.setToolTip(self.tr("最小化"))
        self.min_btn.clicked.connect(self.minimize_requested)
        layout.addWidget(self.min_btn)

        self.max_btn = QPushButton()
        self.max_btn.setIcon(style.standardIcon(QStyle.SP_TitleBarMaxButton))
        self.max_btn.setFixedSize(30, 30)
        self.max_btn.setFlat(True)
        self.max_btn.setToolTip(self.tr("最大化"))
        self.max_btn.clicked.connect(self.maximize_requested)
        layout.addWidget(self.max_btn)

        self.close_btn = QPushButton()
        self.close_btn.setIcon(
            style.standardIcon(QStyle.SP_TitleBarCloseButton))
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.setFlat(True)
        self.close_btn.setToolTip(self.tr("关闭"))
        self.close_btn.clicked.connect(self.close_requested)
        layout.addWidget(self.close_btn)

        # 关闭按钮特殊ID，用于悬停效果
        self.close_btn.setObjectName("close_btn")

        self.installEventFilter(self)
        self.title_label.installEventFilter(self)

    def _load_icon(self):
        """加载固定 SVG 图标 (不随主题变化)"""
        try:
            icons_dir = get_icons_dir()
            icon_path = icons_dir / "archive_Yingest.svg"

            if icon_path.exists():
                renderer = QSvgRenderer(str(icon_path))
                pixmap = QPixmap(24, 24)
                pixmap.fill(Qt.transparent)
                painter = QPainter(pixmap)
                renderer.render(painter)
                painter.end()
                self.icon_label.setPixmap(pixmap)
            else:
                # 如果 SVG 不存在，使用文字备用
                self.icon_label.setText("📦")
                self.icon_label.setStyleSheet("font-size: 18px;")
                print(f"[DEBUG] 图标文件不存在: {icon_path}")
        except Exception as e:
            print(f"[DEBUG] 加载图标失败: {e}")
            self.icon_label.setText("📦")
            self.icon_label.setStyleSheet("font-size: 18px;")

    def _setup_style(self):
        """设置样式"""
        self.setStyleSheet("""
            QWidget#title_bar {
                background-color: #2c2c2c;
                border-bottom: 1px solid #3c3c3c;
            }
            QWidget#title_bar QLabel {
                color: #ffffff;
                font-size: 13px;
                font-weight: bold;
            }
            QWidget#title_bar QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 0px;
                padding: 4px;
            }
            QWidget#title_bar QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
            QWidget#title_bar QPushButton#close_btn:hover {
                background-color: #e74c3c;
            }
            QWidget#title_bar QPushButton QIcon {
                color: #cccccc;
            }
        """)

    def update_maximize_icon(self, is_maximized: bool):
        """更新最大化按钮图标"""
        self._is_maximized = is_maximized
        style = self.style()
        icon = style.standardIcon(
            QStyle.SP_TitleBarNormalButton if is_maximized else QStyle.
            SP_TitleBarMaxButton)
        self.max_btn.setIcon(icon)
        self.max_btn.setToolTip(
            self.tr("还原") if is_maximized else self.tr("最大化"))

    def mouseDoubleClickEvent(self, event):
        """双击标题栏切换最大化状态"""
        if event.button() == Qt.LeftButton:
            self.maximize_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def eventFilter(self, watched, event):
        """支持双击标题文字切换最大化状态"""
        if (watched is self.title_label
                and event.type() == QEvent.Type.MouseButtonDblClick
                and event.button() == Qt.LeftButton):
            self.maximize_requested.emit()
            return True
        return False

    def set_window_title(self, title: str):
        """设置窗口标题"""
        self.title_label.setText(title)

    def _retranslate(self):
        self.min_btn.setToolTip(self.tr("最小化"))
        self.max_btn.setToolTip(
            self.tr("还原") if self._is_maximized else self.tr("最大化"))
        self.close_btn.setToolTip(self.tr("关闭"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
