# src/gui/content/help_tab.py
"""
帮助页 - 详细操作文档（支持深浅主题）
"""

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QTextBrowser,
                               QFrame)
from PySide6.QtCore import Qt, QEvent, QRectF
from PySide6.QtGui import QPainter
from PySide6.QtSvg import QSvgRenderer

from ...utils.constants import APP_NAME, VERSION
from ...utils.path_utils import get_icons_dir
from ...gui.theme import get_theme_manager
from ...models.settings import ThemeMode

_LOGO_SCALE = 0.75
_LOGO_OPACITY = 0.10


def _is_dark() -> bool:
    return get_theme_manager().current_theme == ThemeMode.DARK


_COLOR_SCHEME = {
    False: {
        'h1': '#2c3e50',
        'h2': '#2980b9',
        'h3': '#34495e',
        'body': '#34495e',
        'header': '#2c3e50',
        'table_bg_alt': '#f5f5f5',
        'table_border': '#ddd',
        'hr': '#eee',
        'footer': '#999',
        'divider_line': '#3498db',
        'info_bg': '#eaf4ff',
        'info_border': '#3498db',
        'ok_bg': '#eafaf1',
        'ok_border': '#27ae60',
        'warn_bg': '#fff8e1',
        'warn_border': '#f39c12',
        'danger_bg': '#fef0f0',
        'danger_border': '#e74c3c',
        'browser_text': '#34495e',
        'scrollbar_handle': 'rgba(0,0,0,0.18)',
    },
    True: {
        'h1': '#e0e8f0',
        'h2': '#5aa9e6',
        'h3': '#d0d8e0',
        'body': '#c8ccd0',
        'header': '#e0e8f0',
        'table_bg_alt': '#2a2a30',
        'table_border': '#3a3a40',
        'hr': '#3a3a40',
        'footer': '#666666',
        'divider_line': '#5aa9e6',
        'info_bg': '#1e2a38',
        'info_border': '#3a7bd5',
        'ok_bg': '#1a2e22',
        'ok_border': '#27ae60',
        'warn_bg': '#302a18',
        'warn_border': '#f39c12',
        'danger_bg': '#3a1f1f',
        'danger_border': '#e74c3c',
        'browser_text': '#c8ccd0',
        'scrollbar_handle': 'rgba(255,255,255,0.22)',
    },
}


class HelpTab(QWidget):
    """帮助页 - 详细操作文档"""

    def __init__(self, parent=None, bg_logo_path: Optional[Path] = None):
        super().__init__(parent)
        self._bg_logo_renderer = None
        self._bg_logo_path = bg_logo_path
        self._header = None
        self._browser = None
        self._setup_ui()
        self._load_bg_logo()

        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._header = QLabel(self.tr("操作文档"))
        layout.addWidget(self._header)

        self._browser = QTextBrowser()
        self._browser.setOpenExternalLinks(True)
        layout.addWidget(self._browser, 1)

        self._apply_theme_style()

    def _apply_theme_style(self):
        s = _COLOR_SCHEME[_is_dark()]
        self._header.setStyleSheet(f"""
            QLabel {{
                font-size: 24px;
                font-weight: bold;
                color: {s['header']};
                background: transparent;
                padding: 32px 48px 16px 48px;
            }}
        """)
        self._browser.setStyleSheet(f"""
            QTextBrowser {{
                border: none;
                background: transparent;
                font-size: 14px;
                color: {s['browser_text']};
                padding: 0px 48px 48px 48px;
            }}
            QTextBrowser QScrollBar:vertical {{
                width: 8px;
                background: transparent;
            }}
            QTextBrowser QScrollBar::handle:vertical {{
                background: {s['scrollbar_handle']};
                border-radius: 4px;
            }}
        """)
        self._retranslate_content()

    def _on_theme_changed(self, theme):
        self._apply_theme_style()

    def _load_bg_logo(self):
        try:
            svg_path = self._bg_logo_path
            if svg_path and svg_path.exists():
                r = QSvgRenderer(str(svg_path))
                if r.isValid():
                    self._bg_logo_renderer = r
        except Exception:
            pass

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._bg_logo_renderer and self._bg_logo_renderer.isValid():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.setRenderHint(QPainter.Antialiasing)

            default = self._bg_logo_renderer.defaultSize()
            target_w = default.width() * _LOGO_SCALE
            target_h = default.height() * _LOGO_SCALE

            margin = 20
            x = self.width() - target_w - margin
            y = self.height() - target_h - margin
            target_rect = QRectF(max(x, 0), max(y, 0), target_w, target_h)

            painter.setOpacity(_LOGO_OPACITY)
            self._bg_logo_renderer.render(painter, target_rect)
            painter.end()

    def _retranslate_content(self):
        s = _COLOR_SCHEME[_is_dark()]
        h1, h2, h3, body = s['h1'], s['h2'], s['h3'], s['body']
        tb, tba, tbr = s['table_border'], s['table_bg_alt'], s['table_border']
        hr, footer = s['hr'], s['footer']
        dl = s['divider_line']
        ib, ibd = s['info_bg'], s['info_border']
        ob, obd = s['ok_bg'], s['ok_border']
        wb, wbd = s['warn_bg'], s['warn_border']
        db, dbd = s['danger_bg'], s['danger_border']

        self._browser.setHtml(f"""
<div style="line-height:1.9; font-size:14px; color:{body};">

<h1 style="font-size:22px; color:{h1}; border-bottom:2px solid {dl}; padding-bottom:8px; margin-bottom:20px;">
    {self.tr('📖 操作文档')}
</h1>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('一、快速入门')}
</h2>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('1.1 创建你的第一个任务')}
</h3>
<ol style="padding-left:22px;">
    <li>{self.tr('点击左侧导航栏的 <b>「任务」</b> 图标')}</li>
    <li>{self.tr('在侧边栏顶部点击蓝色的 <b>「＋」</b> 按钮')}</li>
    <li>{self.tr('任务创建后会自动进入设置页，给任务起一个名字（例如"服务器日志清理"）')}</li>
    <li>{self.tr('在 <b>「扫描目录」</b> 中选择需要处理的根目录')}</li>
    <li>{self.tr('勾选需要启用的模块（文件清理 / 归档压缩 / 图片处理等）')}</li>
    <li>{self.tr('点击右下角的 <b>「保存」</b> 按钮完成创建')}</li>
</ol>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('1.2 运行任务')}
</h3>
<ul style="padding-left:22px;">
    <li><b>{self.tr('单次执行')}</b> — {self.tr('点击任务左侧的 ▶ 按钮，任务立即执行一次')}</li>
    <li><b>{self.tr('循环运行')}</b> — {self.tr('点击任务右侧的 ⟳ 按钮，任务进入循环倒计时，每隔指定时间自动运行一次')}</li>
</ul>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('二、界面结构')}
</h2>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.1 左侧总导航栏')}
</h3>
<p>{self.tr('最左侧一列是<b>总导航栏</b>，包含四个入口：')}</p>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('图标')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('功能')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('说明')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">🏠</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('主页')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('包含欢迎 / 总览 / 帮助三个子页面')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">📋</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('管理所有任务，创建/运行/停止/删除')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">🧩</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('模块')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('查看和调试所有可用模块')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">⚙️</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('设置')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('全局主题/语言/定时/启动页等配置')}</td></tr>
</table>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.2 侧边栏')}
</h3>
<p>{self.tr('左侧导航栏右侧是<b>侧边栏</b>，内容随总导航的选择而变化：')}</p>
<ul style="padding-left:22px;">
    <li>{self.tr('主页模式下显示「欢迎 / 总览 / 帮助」三个菜单项')}</li>
    <li>{self.tr('任务模式下显示任务树（分组 + 任务列表）')}</li>
    <li>{self.tr('设置模式下显示「主题 / 语言 / 定时」快捷入口')}</li>
    <li>{self.tr('模块模式下显示所有已注册模块')}</li>
</ul>
<p>{self.tr('再次点击当前选中的导航图标可以<b>折叠</b>侧边栏。')}</p>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.3 主内容区')}
</h3>
<p>{self.tr('最右侧是<b>主内容区</b>，显示当前所选的页面内容。')}</p>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('三、任务详解')}
</h2>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('3.1 任务状态')}
</h3>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('状态')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('颜色')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('含义')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('就绪 / 空闲')}</td><td style="border:1px solid {tbr}; padding:8px; color:#95a5a6;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务未运行，可以执行或配置')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('倒计时中')}</td><td style="border:1px solid {tbr}; padding:8px; color:#3498db;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('循环模式下等待下一次触发')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('运行中')}</td><td style="border:1px solid {tbr}; padding:8px; color:#27ae60;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务正在执行模块流水线')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('已暂停')}</td><td style="border:1px solid {tbr}; padding:8px; color:#3498db;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务等待恢复')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('已完成')}</td><td style="border:1px solid {tbr}; padding:8px; color:#27ae60;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('本次执行正常结束')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('失败')}</td><td style="border:1px solid {tbr}; padding:8px; color:#e74c3c;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('执行过程中遇到错误')}</td></tr>
</table>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('3.2 任务设置页签')}
</h3>
<ul style="padding-left:22px;">
    <li><b>{self.tr('📊 总览')}</b> — {self.tr('显示任务的运行状态、进度、当前处理文件')}</li>
    <li><b>{self.tr('📁 文件列表')}</b> — {self.tr('显示最近一次运行处理的所有文件夹及其状态')}</li>
    <li><b>{self.tr('⚙️ 设置')}</b> — {self.tr('配置扫描目录、模块参数、定时周期等')}</li>
    <li><b>{self.tr('📜 运行日志')}</b> — {self.tr('实时显示任务的标准输出日志')}</li>
</ul>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('四、内置模块')}
</h2>
<p>{self.tr('软件内置以下核心模块，可以在任务设置中按需启用/禁用：')}</p>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('模块')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('功能')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('file_CDC')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('按时间阈值清理文件：复制(C)、移动(O)、删除(D)、压缩前清理(C)')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('archive')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('将文件夹压缩归档，支持 7z/zip/tar 等格式，可配置压缩等级和密码')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('image_compressor')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('图片批量压缩，支持 JPG/PNG 等格式，可调节质量')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('image_converter')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('图片格式批量转换（如 PNG → JPG）')}</td></tr>
</table>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('五、实用小贴士')}
</h2>

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 任务分组')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('在任务侧边栏可以创建多个组（如"日志服务器A"、"日志服务器B"），将任务归类管理。双击组可以折叠/展开。')}</p>
</div>

<div style="background:{ob}; border-left:4px solid {obd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 全局定时设置')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('在全局设置中配置"全局定时时间"，然后在任务设置中勾选"使用全局定时"即可快速复用。')}</p>
</div>

<div style="background:{wb}; border-left:4px solid {wbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 暂停机制')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('暂停请求会在<b>当前模块完成后</b>才真正暂停，不会中断正在执行的模块。可以点击"取消暂停"继续执行。')}</p>
</div>

<div style="background:{db}; border-left:4px solid {dbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('⚠️ 停止任务')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('停止任务是强制操作，会立即终止当前执行的模块。请谨慎使用！')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('六、常见问题')}
</h2>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('如何修改任务配置？')}
</h3>
<p>A: {self.tr('在任务侧边栏点击目标任务进入详情页，切换到「⚙️ 设置」页签即可修改。保存后下次运行生效。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('循环运行的任务如何停止？')}
</h3>
<p>A: {self.tr('点击任务的 ■ 停止按钮，或者在侧边栏右键菜单选择"停止"。倒计时中的任务停止后会回到就绪状态。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('关闭软件后，循环任务还会继续运行吗？')}
</h3>
<p>A: {self.tr('不会。关闭软件会停止所有正在运行的任务进程。下次打开软件需要手动重新启动循环。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('日志文件保存在哪里？')}
</h3>
<p>A: {self.tr('运行日志默认保存在软件安装目录下的 <code>logs/</code> 文件夹中，可在任务设置里配置日志保存路径。')}</p>

<hr style="border:none; border-top:1px solid {hr}; margin:30px 0;">
<p style="color:{footer}; font-size:12px; text-align:center;">
    {self.tr('当前版本: %s') % VERSION}<br>
    © {self.tr('2026 Yingest. All rights reserved.')}
</p>

</div>
""")

    def _retranslate(self):
        self._header.setText(self.tr("操作文档"))
        self._retranslate_content()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
