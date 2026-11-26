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

from ...gui.theme import get_theme_manager
from ...utils.constants import APP_NAME, VERSION, AUTHOR
from ...utils.path_utils import get_icons_dir
from ...utils.theme_palette import current_colors


class WelcomeTab(QWidget):
    """欢迎页 - 软件功能说明 + 巨大LOGO背景"""

    def __init__(self, parent=None, bg_logo_path: Optional[Path] = None):
        super().__init__(parent)

        self._bg_logo_renderer = None
        self._bg_logo_path = bg_logo_path
        self._setup_ui()
        self._load_bg_logo()
        get_theme_manager().theme_changed.connect(self._apply_theme_style)

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 40, 48, 40)
        layout.setSpacing(16)

        self._title = QLabel(f"{APP_NAME}")
        self._title.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(self._title)

        self._version = QLabel(self.tr("版本 %1  |  作者: %2", VERSION, AUTHOR))
        self._version.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(self._version)

        self._info = QTextEdit()
        self._info.setReadOnly(True)
        self._info.setFrameShape(QTextEdit.NoFrame)
        self._info.viewport().setAutoFillBackground(False)
        # 滚动条样式交给主题 qss 的 QTextEdit#about_view 段，和帮助页的把手同一套
        # 尺寸（原来这里写死 6px 半透明滑条，比帮助页细一半，看着像一根发丝）
        self._info.setObjectName("about_view")
        self._apply_theme_style()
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
        colors = current_colors()
        flow_box_style = (
            f"background-color:{colors['surface']}; color:{colors['text']}; "
            f"border-left:4px solid {colors['accent']}; padding:9px 12px;")
        flow_arrow_style = f"color:{colors['muted']}; padding:0;"

        self._info.setHtml(f"""
        <h2 style="font-size:18px; color:{colors['text']}; margin-bottom:12px;">
            {self.tr('软件简介')}
        </h2>
        <p style="line-height:1.8; margin-bottom:16px;">
            {self.tr(APP_NAME + ' 是一款日志与文件自动归档管理工具。它可以定时扫描指定目录，通过内置模块流水线完成<b>文件处理</b>、<b>归档压缩</b>和<b>运行日志记录</b>。')}
        </p>

        <h3 style="font-size:15px; color:{colors['accent']}; margin-top:20px; margin-bottom:8px;">
            {self.tr('核心功能')}
        </h3>
        <ul style="line-height:2; padding-left:20px; margin-bottom:12px;">
            <li><b>{self.tr('📂 自动扫描')}</b> — {self.tr('递归扫描指定目录，按文件夹进行批量处理')}</li>
            <li><b>{self.tr('🧼 文件清理')}</b> — {self.tr('根据时间阈值自动清理过期文件 / 空文件')}</li>
            <li><b>{self.tr('📦 归档压缩')}</b> — {self.tr('支持 7z / zip 格式，可配置保存深度、时间阈值和归档名称')}</li>
            <li><b>{self.tr('⏰ 定时循环')}</b> — {self.tr('设置任务循环周期，全天候无人值守运行')}</li>
            <li><b>{self.tr('⏸️ 暂停 / 恢复 / 停止')}</b> — {self.tr('灵活控制任务运行状态')}</li>
            <li><b>{self.tr('📋 多任务管理')}</b> — {self.tr('支持任务分组、批量操作，互不干扰')}</li>
            <li><b>{self.tr('🧩 内置模块')}</b> — {self.tr('内置文件处理和文件压缩模块，可按需启用、配置和排序')}</li>
            <li><b>{self.tr('🎨 主题切换')}</b> — {self.tr('主题模式与强调色可独立选择，支持五种强调色。')}</li>
            <li><b>{self.tr('🌐 多语言')}</b> — {self.tr('支持中文 / 英文界面')}</li>
        </ul>

        <h3 style="font-size:15px; color:{colors['accent']}; margin-top:20px; margin-bottom:8px;">
            {self.tr('快速上手')}
        </h3>
        <ol style="line-height:2; padding-left:20px; margin-bottom:12px;">
            <li>{self.tr('点击左侧 <b>「主页」</b> 图标，选择侧边栏的 <b>「总览」</b> 查看当前运行状态')}</li>
            <li>{self.tr('点击左侧 <b>「任务」</b> 图标，在侧边栏顶部点击 <b>「＋」</b> 创建新任务')}</li>
            <li>{self.tr('在任务设置页配置扫描目录、定时周期、启用所需模块')}</li>
            <li>{self.tr('保存后，点击侧边栏任务的 ▶ 按钮即可开始运行')}</li>
        </ol>

        <h3 style="font-size:15px; color:{colors['accent']}; margin-top:20px; margin-bottom:8px;">
            {self.tr('程序运行原理')}
        </h3>
        <table style="width:100%; border-collapse:separate; border-spacing:0 5px;">
            <tr><td style="{flow_box_style}">
                <b>{self.tr('1. 配置任务')}</b><br>
                {self.tr('选择源目录，设置运行周期，并启用需要的模块。')}
            </td></tr>
            <tr><td align="center" style="{flow_arrow_style}">↓</td></tr>
            <tr><td style="{flow_box_style}">
                <b>{self.tr('2. 启动任务')}</b><br>
                {self.tr('手动运行一次，或启动循环计划等待自动触发。')}
            </td></tr>
            <tr><td align="center" style="{flow_arrow_style}">↓</td></tr>
            <tr><td style="{flow_box_style}">
                <b>{self.tr('3. 调度并发')}</b><br>
                {self.tr('检查最大并行数；有空位立即运行，达到上限则进入队列。')}
            </td></tr>
            <tr><td align="center" style="{flow_arrow_style}">↓</td></tr>
            <tr><td style="{flow_box_style}">
                <b>{self.tr('4. 扫描与处理')}</b><br>
                {self.tr('扫描源目录，按模块顺序逐个处理目标文件夹。')}
            </td></tr>
            <tr><td align="center" style="{flow_arrow_style}">↓</td></tr>
            <tr><td style="{flow_box_style}">
                <b>{self.tr('5. 查看运行结果')}</b><br>
                {self.tr('界面持续显示进度和模块状态，并汇总任务统计与运行日志。')}
            </td></tr>
        </table>
        <p style="line-height:1.8; margin-top:8px; color:{colors['muted']};">
            {self.tr('循环任务会在本轮完成后等待下一次计划触发。')}
        </p>
        """)

    def _apply_theme_style(self):
        colors = current_colors()
        self._title.setStyleSheet(f"""
            QLabel {{
                font-size: 32px;
                font-weight: bold;
                color: {colors['text']};
                background: transparent;
            }}
        """)
        self._version.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {colors['muted']};
                background: transparent;
            }}
        """)
        self._info.setStyleSheet(f"""
            QTextEdit {{
                border: none;
                background-color: transparent;
                font-size: 14px;
                color: {colors['text']};
                padding: 0px;
            }}
        """)
        self._retranslate_info()

    def _retranslate(self):
        self._version.setText(self.tr("版本 %1  |  作者: %2", VERSION, AUTHOR))
        self._retranslate_info()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
