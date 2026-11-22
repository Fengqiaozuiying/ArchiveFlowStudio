# src/gui/content/welcome_tab.py
"""
欢迎页 - 软件功能说明 + 巨大LOGO背景
"""

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QTextEdit,
                               QGraphicsDropShadowEffect)
from PySide6.QtCore import Qt, QEvent, QSize, QRectF
from PySide6.QtGui import QFont, QPainter
from PySide6.QtSvg import QSvgRenderer

from ...utils.constants import APP_NAME, VERSION, AUTHOR
from ...utils.path_utils import get_icons_dir


class WelcomeTab(QWidget):
    """欢迎页 - 软件功能说明 + 巨大LOGO背景"""

    def __init__(self, parent=None, bg_logo_path: Optional[Path] = None):
        super().__init__(parent)

        self._bg_logo_renderer = None
        self._bg_logo_path = bg_logo_path
        self._setup_ui()
        self._load_bg_logo()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(16)

        self._title = QLabel(f"{APP_NAME}")
        self._title.setStyleSheet("""
            QLabel {
                font-size: 32px;
                font-weight: bold;
                color: #2c3e50;
                background: transparent;
            }
        """)
        self._title.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(self._title)

        self._version = QLabel(self.tr("版本 %1  |  作者: %2", VERSION, AUTHOR))
        self._version.setStyleSheet("""
            QLabel {
                font-size: 13px;
                color: #7f8c8d;
                background: transparent;
            }
        """)
        self._version.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(self._version)

        self._info = QTextEdit()
        self._info.setReadOnly(True)
        self._info.setFrameShape(QTextEdit.NoFrame)
        self._info.viewport().setAutoFillBackground(False)
        self._info.setStyleSheet("""
            QTextEdit {
                border: none;
                background-color: transparent;
                font-size: 14px;
                color: #34495e;
                padding: 0px;
            }
            QTextEdit QScrollBar:vertical {
                width: 6px;
                background: transparent;
            }
            QTextEdit QScrollBar::handle:vertical {
                background: rgba(0,0,0,0.15);
                border-radius: 3px;
            }
        """)
        self._retranslate_info()
        layout.addWidget(self._info, 1)

    def _load_bg_logo(self):
        """加载背景LOGO (SVG矢量)"""
        try:
            svg_path = self._bg_logo_path
            if svg_path and svg_path.exists():
                r = QSvgRenderer(str(svg_path))
                if r.isValid():
                    self._bg_logo_renderer = r
        except Exception:
            pass

    def paintEvent(self, event):
        """绘制背景LOGO (右下, 统一缩放到 48%)"""
        super().paintEvent(event)
        if self._bg_logo_renderer and self._bg_logo_renderer.isValid():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.setRenderHint(QPainter.Antialiasing)

            scale = 0.75
            default = self._bg_logo_renderer.defaultSize()
            target_w = default.width() * scale
            target_h = default.height() * scale

            margin = 20
            x = self.width() - target_w - margin
            y = self.height() - target_h - margin
            target_rect = QRectF(max(x, 0), max(y, 0), target_w, target_h)

            painter.setOpacity(0.15)
            self._bg_logo_renderer.render(painter, target_rect)
            painter.end()

    def _retranslate_info(self):
        self._info.setHtml(f"""
        <h2 style="font-size:18px; color:#2c3e50; margin-bottom:12px;">
            {self.tr('软件简介')}
        </h2>
        <p style="line-height:1.8; margin-bottom:16px;">
            {self.tr(APP_NAME + ' 是一款专业的日志与文件自动归档管理工具。它可以定时扫描指定目录下的文件夹，自动完成<b>清理</b>、<b>归档压缩</b>、<b>图片处理</b>、<b>日志记录</b>等一系列流水线操作，帮助你实现文件管理的全自动化。')}
        </p>

        <h3 style="font-size:15px; color:#2980b9; margin-top:20px; margin-bottom:8px;">
            {self.tr('核心功能')}
        </h3>
        <ul style="line-height:2; padding-left:20px; margin-bottom:12px;">
            <li><b>{self.tr('📂 自动扫描')}</b> — {self.tr('递归扫描指定目录，按文件夹进行批量处理')}</li>
            <li><b>{self.tr('🧼 文件清理')}</b> — {self.tr('根据时间阈值自动清理过期文件 / 空文件')}</li>
            <li><b>{self.tr('📦 归档压缩')}</b> — {self.tr('支持 7z / zip / tar / gz 等多种格式，可配置压缩等级')}</li>
            <li><b>{self.tr('🖼️ 图片处理')}</b> — {self.tr('支持图片压缩 / 格式转换')}</li>
            <li><b>{self.tr('⏰ 定时循环')}</b> — {self.tr('设置任务循环周期，全天候无人值守运行')}</li>
            <li><b>{self.tr('⏸️ 暂停 / 恢复 / 停止')}</b> — {self.tr('灵活控制任务运行状态')}</li>
            <li><b>{self.tr('📋 多任务管理')}</b> — {self.tr('支持任务分组、批量操作，互不干扰')}</li>
            <li><b>{self.tr('🧩 模块化架构')}</b> — {self.tr('内置文件清理 / 归档 / 图片处理 等模块，可按需组合')}</li>
            <li><b>{self.tr('🎨 主题切换')}</b> — {self.tr('主题模式与强调色可独立选择，支持五种强调色。')}</li>
            <li><b>{self.tr('🌐 多语言')}</b> — {self.tr('支持中文 / 英文界面')}</li>
        </ul>

        <h3 style="font-size:15px; color:#27ae60; margin-top:20px; margin-bottom:8px;">
            {self.tr('快速上手')}
        </h3>
        <ol style="line-height:2; padding-left:20px; margin-bottom:12px;">
            <li>{self.tr('点击左侧 <b>「主页」</b> 图标，选择侧边栏的 <b>「总览」</b> 查看当前运行状态')}</li>
            <li>{self.tr('点击左侧 <b>「任务」</b> 图标，在侧边栏顶部点击 <b>「＋」</b> 创建新任务')}</li>
            <li>{self.tr('在任务设置页配置扫描目录、定时周期、启用所需模块')}</li>
            <li>{self.tr('保存后，点击侧边栏任务的 ▶ 按钮即可开始运行')}</li>
        </ol>

        <h3 style="font-size:15px; color:#8e44ad; margin-top:20px; margin-bottom:8px;">
            {self.tr('快捷键')}
        </h3>
        <ul style="line-height:2; padding-left:20px;">
            <li><b>Ctrl + N</b> — {self.tr('新建任务')}</li>
            <li><b>Ctrl + S</b> — {self.tr('保存当前任务设置')}</li>
            <li><b>Ctrl + Q</b> — {self.tr('退出程序')}</li>
            <li><b>F5</b> — {self.tr('刷新视图')}</li>
        </ul>
        """)

    def _retranslate(self):
        self._version.setText(self.tr("版本 %1  |  作者: %2", VERSION, AUTHOR))
        self._retranslate_info()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
