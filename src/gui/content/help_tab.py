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
from ...utils.theme_palette import current_colors
from .page_title import (PAGE_TITLE_HINT_SPACING, PAGE_TITLE_MARGINS,
                         PageHeader, apply_page_title)

_LOGO_SCALE = 0.75
_LOGO_OPACITY = 0.10


def _is_dark() -> bool:
    return get_theme_manager().current_theme.is_dark


def _current_color_scheme() -> dict:
    scheme = dict(_COLOR_SCHEME[_is_dark()])
    theme_manager = get_theme_manager()
    colors = current_colors()
    scheme["h2"] = colors["accent"]
    scheme["divider_line"] = colors["accent"]
    scheme["info_border"] = colors["accent"]
    scheme["info_bg"] = colors["selection_soft"]
    scheme["countdown"] = colors["status_countdown"]
    scheme["paused"] = colors["status_pausing"]
    return scheme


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
        layout.setContentsMargins(*PAGE_TITLE_MARGINS)
        layout.setSpacing(PAGE_TITLE_HINT_SPACING)

        self._page_header = PageHeader(self.tr("操作文档"))
        self._header = self._page_header.title_label
        layout.addWidget(self._page_header)

        self._browser = QTextBrowser()
        self._browser.setObjectName("help_browser")
        self._browser.setOpenExternalLinks(True)
        layout.addWidget(self._browser, 1)

        self._apply_theme_style()

    def _apply_theme_style(self):
        s = _current_color_scheme()
        apply_page_title(self._header, s["header"])
        self._browser.setStyleSheet(f"""
            QTextBrowser {{
                border: none;
                background: transparent;
                font-size: 14px;
                color: {s['browser_text']};
                padding: 0px 0px 48px 0px;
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
        s = _current_color_scheme()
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
    <li>{self.tr('在 <b>「源文件夹」</b> 中选择需要处理的根目录')}</li>
    <li>{self.tr('勾选需要启用的内置模块（文件处理 / 文件压缩）')}</li>
    <li>{self.tr('点击右下角的 <b>「保存」</b> 按钮完成创建')}</li>
</ol>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('1.2 运行任务')}
</h3>
<ul style="padding-left:22px;">
    <li><b>{self.tr('单次执行')}</b> — {self.tr('点击任务左侧的 ▶ 按钮，任务立即执行一次')}</li>
    <li><b>{self.tr('循环运行')}</b> — {self.tr('点击任务右侧的 ⟳ 按钮，任务进入循环倒计时，每隔指定时间自动运行一次')}</li>
    <li><b>{self.tr('无缝切换')}</b> — {self.tr('单次运行中的任务也可以随时点击 ⟳ 按钮，任务将在本次运行结束后自动转为循环模式，无需手动停止。')}</li>
</ul>

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:14px 0; border-radius:4px;">
    <b>{self.tr('💡 停止任务时的精细控制')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('为了防止误操作，停止任务时会根据场景弹出不同的确认框：')}</p>
    <ul style="padding-left:18px; margin:6px 0 0 0;">
        <li>{self.tr('<b>单次运行：</b>简单二次确认是否强制停止。')}</li>
        <li>{self.tr('<b>循环任务：</b>提供四个选项：① 仅停止本次（循环保留）；② 停止本次并暂停循环；③ 停止本次并取消循环；④ 取消操作。')}</li>
        <li>{self.tr('<b>倒计时中：</b>静默取消倒计时，无弹窗打扰。')}</li>
    </ul>
</div>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.4 全局快捷键指南')}
</h3>
<p>{self.tr('为了提高操作效率，我们预设了全局快捷键，无论窗口是否激活都能响应：')}</p>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('功能')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('默认快捷键')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('使用场景')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('切换悬浮监控窗')}</td><td style="border:1px solid {tbr}; padding:8px;">Ctrl+Shift+A</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('随时显示或隐藏置顶的悬浮监控窗口')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('运行当前选中项')}</td><td style="border:1px solid {tbr}; padding:8px;">Ctrl+Shift+R</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('在主窗口的任务列表或总览页，快速启动选中的任务')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('一键暂停所有任务')}</td><td style="border:1px solid {tbr}; padding:8px;">Ctrl+Shift+Q</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('紧急情况下，立即暂停所有正在运行和等待中的任务')}</td></tr>
</table>
<p>{self.tr('所有快捷键均可在 <b>「⚙️ 设置」</b> → <b>「快捷键设置」</b> 中自由修改。')}</p>

<div style="background:{ob}; border-left:4px solid {obd}; padding:12px 16px; margin:14px 0; border-radius:4px;">
    <b>{self.tr('💡 小提示')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('你可以在任务侧边栏的右键菜单中进行批量操作，例如对整个组的所有任务同时启动循环或停止。')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('二、界面结构')}
</h2>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.1 左侧总导航栏')}
</h3>
<p>{self.tr('最左侧一列是<b>总导航栏</b>，包含四个入口：')}</p>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('图标')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('功能')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('说明')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">🏠</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('主页')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('包含欢迎 / 总览 / 统计 / 帮助四个子页面')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">📋</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('管理所有任务，创建/运行/停止/分组/删除')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">🧩</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('模块')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('查看和管理已加载模块')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">⚙️</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('设置')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('全局主题/语言/定时/启动页/高级配置')}</td></tr>
</table>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.2 侧边栏')}
</h3>
<p>{self.tr('左侧导航栏右侧是<b>侧边栏</b>，内容随总导航的选择而变化：')}</p>
<ul style="padding-left:22px;">
    <li>{self.tr('主页模式下显示「欢迎 / 总览 / 统计 / 帮助」菜单项')}</li>
    <li>{self.tr('任务模式下显示任务树（分组 + 任务列表）')}</li>
    <li>{self.tr('设置模式下显示「主题 / 语言 / 定时 / 任务管理 / 性能 / 高级设置」快捷入口')}</li>
    <li>{self.tr('模块模式下显示内置模块及已加载模块信息')}</li>
</ul>
<p>{self.tr('再次点击当前选中的导航图标可以<b>折叠</b>侧边栏。')}</p>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('2.3 主内容区与悬浮窗')}
</h3>
<p>{self.tr('最右侧是<b>主内容区</b>，显示当前所选的页面内容。此外还有一个独立的<b>悬浮窗口</b>，可通过系统托盘或快捷键打开，实时显示任务进度、系统性能曲线、硬盘容量等信息。')}</p>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('三、任务详解')}
</h2>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('3.1 任务状态')}
</h3>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('状态')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('颜色')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('含义')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('就绪 / 空闲')}</td><td style="border:1px solid {tbr}; padding:8px; color:#95a5a6;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务未运行，可以执行或配置')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('倒计时中')}</td><td style="border:1px solid {tbr}; padding:8px; color:{s['countdown']};">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('循环模式下等待下一次触发')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('运行中')}</td><td style="border:1px solid {tbr}; padding:8px; color:#27ae60;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务正在执行模块流水线')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('已暂停')}</td><td style="border:1px solid {tbr}; padding:8px; color:{s['paused']};">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('任务等待恢复')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('队列等待中')}</td><td style="border:1px solid {tbr}; padding:8px; color:#f39c12;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('因并行任务数限制，排队等待前序任务完成')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('已完成')}</td><td style="border:1px solid {tbr}; padding:8px; color:#27ae60;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('本次执行正常结束')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('失败')}</td><td style="border:1px solid {tbr}; padding:8px; color:#e74c3c;">●</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('执行过程中遇到错误')}</td></tr>
</table>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('3.2 任务设置页签')}
</h3>
<ul style="padding-left:22px;">
    <li><b>{self.tr('📊 总览')}</b> — {self.tr('显示任务的运行状态、进度、当前处理文件')}</li>
    <li><b>{self.tr('📁 文件列表')}</b> — {self.tr('显示最近一次运行处理的所有文件夹及其状态')}</li>
    <li><b>{self.tr('⚙️ 设置')}</b> — {self.tr('配置扫描目录、模块参数、定时周期、高级设置等')}</li>
    <li><b>{self.tr('📜 运行日志')}</b> — {self.tr('实时显示任务的标准输出日志')}</li>
</ul>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('3.3 任务设置详解')}
</h3>
<p>{self.tr('每个任务的设置分为 <b>通用</b>、<b>开始</b>、<b>处理</b>、<b>结束</b> 四个分组，左侧列表可以快速跳转。')}</p>

<p><b>{self.tr('通用 —— 名称、模式与高级设置')}</b></p>
<ul style="padding-left:22px;">
    <li>{self.tr('模式：选择「单次」或「循环」，循环模式下需指定间隔时间')}</li>
    <li>{self.tr('单次最多处理文件夹数：0 表示不限制，达到上限后停止本次运行')}</li>
    <li>{self.tr('单次运行时间上限：0 表示不限制，超过后安全退出')}</li>
    <li>{self.tr('调试模式：开启后输出更详细的运行日志')}</li>
</ul>

<p><b>{self.tr('开始 —— 源文件夹与索引深度')}</b></p>
<ul style="padding-left:22px;">
    <li>{self.tr('源文件夹：所有处理的根目录')}</li>
    <li>{self.tr('文件索引深度：递归扫描子目录的层数，范围 1 ~ 10')}</li>
</ul>

<p><b>{self.tr('处理 —— 模块流水线')}</b></p>
<ul style="padding-left:22px;">
    <li>{self.tr('勾选需要启用的模块，拖拽调整执行顺序')}</li>
    <li>{self.tr('点击模块卡片展开详细配置，每个模块可独立设置')}</li>
    <li>{self.tr('模块执行前置条件：可配置当前模块对前置模块的依赖关系')}</li>
</ul>

<p><b>{self.tr('结束 —— 清理与日志')}</b></p>
<ul style="padding-left:22px;">
    <li>{self.tr('清理空文件夹：所有模块完成后自动清理遗留的空目录')}</li>
    <li>{self.tr('保存日志到文件：每次运行的完整日志可保存到指定路径')}</li>
</ul>

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:14px 0; border-radius:4px;">
    <b>{self.tr('💡 关于模块前置条件')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('前置条件可分别要求前置模块无错误、所有匹配且达到时间阈值的文件均已尝试处理（处理结果不影响此条件），或检查模块结束后文件夹是否有新增或变更。多个条件同时勾选时必须全部满足。')}</p>
</div>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('3.5 任务配置独立 JSON 导入导出')}
</h3>
<p>{self.tr('为了方便备份和迁移，每个任务或任务组的配置都可以独立导出为 .json 文件，并在任何一台装有本软件的电脑上导入。')}</p>
<ul style="padding-left:22px;">
    <li><b>{self.tr('导出')}</b>: {self.tr('在任务侧边栏右键点击单个任务或任务组，选择「导出任务配置」，即可将完整的配置（包含所有模块参数）保存为 JSON 文件。')}</li>
    <li><b>{self.tr('导入')}</b>: {self.tr('在任务侧边栏空白处右键，选择「导入任务配置」，选择之前导出的 .json 文件。')}</li>
</ul>
<div style="background:{wb}; border-left:4px solid {wbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('⚠️ 导入冲突处理')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('如果导入的任务/组名称已存在，程序会提供三种解决策略：')}</p>
    <ol style="padding-left:18px; margin:6px 0 0 0;">
        <li><b>{self.tr('覆盖')}</b>: {self.tr('用导入的配置完全替换现有任务。如果现有任务正在运行，会弹出警告并默认保护，需手动确认才能覆盖。')}</li>
        <li><b>{self.tr('重命名副本')}</b>: {self.tr('保留现有任务，并创建一个名称后加 "(副本)" 的新任务。')}</li>
        <li><b>{self.tr('跳过')}</b>: {self.tr('不导入该冲突任务，继续处理下一个。')}</li>
    </ol>
    <p style="margin:6px 0 0 0;">{self.tr('此外，导入时会自动校验文件路径在当前机器是否有效，无效路径会提示用户重新设置。')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('四、内置模块')}
</h2>
<p>{self.tr('软件内置以下核心模块，可以在任务设置中按需启用/禁用：')}</p>
<table style="border-collapse:collapse; width:100%; margin:10px 0;">
<tr style="background:{tba};"><th style="border:1px solid {tb}; padding:8px;">{self.tr('模块')}</th><th style="border:1px solid {tb}; padding:8px;">{self.tr('功能')}</th></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('文件处理')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('按规则清理文件：复制 / 移动 / 删除，支持多种匹配条件')}</td></tr>
<tr><td style="border:1px solid {tbr}; padding:8px;">{self.tr('文件压缩')}</td><td style="border:1px solid {tbr}; padding:8px;">{self.tr('按时间阈值压缩源文件夹，支持 7z/zip 格式，可配置保存深度、目标目录和归档名称')}</td></tr>
</table>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('4.2 压缩与清理安全门禁')}
</h3>
<div style="background:{db}; border-left:4px solid {dbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('🚨 安全红线：先测试，后删除')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('为确保数据万无一失，当压缩模块和文件处理模块的删除功能同时启用时，我们强制执行以下安全策略：')}</p>
    <p style="margin:6px 0 0 0;">{self.tr('在压缩完成后，程序会自动调用 7-Zip 的 <code>t</code> (Test) 命令对生成的压缩包进行完整的完整性校验。<b>只有当校验 100% 通过后</b>，后续的删除源文件操作才会被允许执行。任何校验失败都会立即中断任务并报错，确保源文件安然无恙。')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('五、全局设置详解')}
</h2>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('5.1 启动设置')}
</h3>
<ul style="padding-left:22px;">
    <li>{self.tr('启动页：决定软件打开时默认显示哪个页面')}</li>
    <li>{self.tr('关闭按钮最小化到系统托盘：关闭窗口后软件在后台继续运行')}</li>
    <li>{self.tr('开机自动启动软件：Windows 启动时自动以最小化方式运行')}</li>
</ul>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('5.2 任务管理')}
</h3>
<ul style="padding-left:22px;">
    <li>{self.tr('同时运行的任务数量：默认 1（单任务串行），可设为更高值实现并行')}</li>
    <li>{self.tr('文件列表留存上限：超过上限时自动清理最早的已完成任务记录')}</li>
    <li>{self.tr('运行日志最大行数：防止日志文件无限增长，超出后自动删除最早内容')}</li>
    <li>{self.tr('日志保存目录：全局日志的统一保存位置，留空使用默认 Logs/ 目录')}</li>
</ul>

<h3 style="font-size:15px; color:{h3}; margin-top:18px; margin-bottom:8px;">
    {self.tr('5.3 高级设置')}
</h3>
<ul style="padding-left:22px;">
    <li>{self.tr('启用密码管控：开启后所有保存操作（全局设置、任务配置、模块参数等）都需要密码验证')}</li>
    <li>{self.tr('Debug 操作日志：记录你的关键操作到主日志文件，用于排查问题')}</li>
</ul>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('六、局域网数据共享')}
</h2>
<p>{self.tr('启用后，本机每秒通过局域网发送 CPU、内存和所选硬盘数据。关闭发送时仍会继续接收其他电脑的数据。')}</p>

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('📋 开启步骤')}</b>
    <ol style="padding-left:18px; margin:6px 0 0 0;">
        <li>{self.tr('在悬浮窗「设置」页的「数据共享」中，为所有设备设置相同端口和至少 12 个字符的共享口令，并选择用于广播的本机 IPv4 地址。')}</li>
        <li>{self.tr('启用数据共享后，本机数据会发送给使用相同口令的设备；可在悬浮窗的「信息共享」页面查看。')}</li>
        <li>{self.tr('设置保存后立即生效。请确认系统防火墙允许该端口的 UDP 广播与接收。')}</li>
    </ol>
</div>

<div style="background:{wb}; border-left:4px solid {wbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('⚠️ 注意事项')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('共享口令用于加密和认证，明文保存在本机设置文件中，请勿分享该文件。')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('七、实用小贴士 & 常见问题 FAQ')}
</h2>

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 快捷键自定义')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('所有全局快捷键都可以在「⚙️ 设置」→「快捷键设置」中修改。如果快捷键与其他软件冲突，或者你希望使用更顺手的组合，可以随时在这里调整。')}</p>
</div>

<div style="background:{ob}; border-left:4px solid {obd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 配置文件迁移')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('软件的所有配置（包括任务、模块、全局设置）都保存在纯文本的 .json 文件中。你可以直接备份整个 Config 目录，或者使用任务的导入导出功能，轻松地在不同电脑间迁移和同步你的工作环境。')}</p>
</div>

<div style="background:{db}; border-left:4px solid {dbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('⚠️ 安全门禁的重要性')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('文件压缩后的完整性校验是保障数据安全的关键一环。即使在磁盘空间紧张的情况下，也强烈建议不要跳过此步骤。它能有效防止因压缩过程中的意外错误（如磁盘坏道、内存问题）导致的数据损坏。')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('八、常见问题')}

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 任务分组')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('在任务侧边栏可以创建多个组（如"日志服务器A"、"日志服务器B"），将任务归类管理。双击组可以折叠/展开。右键组可进行全组批量操作。')}</p>
</div>

<div style="background:{ob}; border-left:4px solid {obd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 全局定时设置')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('在全局设置中配置"全局定时时间"，然后在任务设置中勾选"使用全局设置"即可快速复用，适合多任务统一调度。')}</p>
</div>

<div style="background:{ob}; border-left:4px solid {obd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 机器模板')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('配置好一个任务后，可以将所有设置保存为"机器模板"，在其他任务中一键载入复用。适合多台相同配置的机器快速部署。')}</p>
</div>

<div style="background:{wb}; border-left:4px solid {wbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 暂停机制')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('暂停请求会在<b>当前模块完成后</b>才真正暂停，不会中断正在执行的模块。可以点击「取消暂停」继续执行，或等待暂停后再操作。')}</p>
</div>

<div style="background:{db}; border-left:4px solid {dbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('⚠️ 停止任务')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('停止任务是强制操作，会立即终止当前执行的模块。请谨慎使用！如需优雅停止，请先暂停再等待当前模块完成。')}</p>
</div>

<div style="background:{wb}; border-left:4px solid {wbd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 日志保存目录自定义')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('在「⚙️ 设置」→「任务管理」中可以自定义全局日志保存目录。所有任务的运行日志都会自动保存到该目录下。留空则使用默认的 Logs/ 目录。')}</p>
</div>

<div style="background:{ib}; border-left:4px solid {ibd}; padding:12px 16px; margin:10px 0; border-radius:4px;">
    <b>{self.tr('💡 密码管控')}</b>
    <p style="margin:6px 0 0 0;">{self.tr('管理员可开启密码管控，开启后涉及设置保存、任务配置或模块参数保存等数据写入操作都需要密码验证。')}</p>
</div>

<h2 style="font-size:17px; color:{h2}; margin-top:28px; margin-bottom:12px;">
    {self.tr('八、常见问题')}
</h2>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('如何修改任务配置？')}
</h3>
<p>A: {self.tr('在任务侧边栏点击目标任务进入详情页，切换到「⚙️ 设置」页签即可修改。保存后下次运行生效。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('循环运行的任务如何停止？')}
</h3>
<p>A: {self.tr('点击任务的 ■ 停止按钮，或者在侧边栏右键菜单选择「停止」。倒计时中的任务停止后会回到就绪状态。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('关闭软件后，循环任务还会继续运行吗？')}
</h3>
<p>A: {self.tr('不会。关闭软件会停止所有正在运行的任务进程。下次打开软件需要手动重新启动循环。如果希望开机自动运行，请在全局设置中开启「开机自动启动软件」。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('日志文件保存在哪里？')}
</h3>
<p>A: {self.tr('运行日志默认保存在软件同目录下的 <code>Logs/</code> 文件夹中，可在「⚙️ 设置」→「任务管理」中自定义全局日志目录，也可在每个任务的「结束」分组中单独指定保存路径。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('如何同时运行多个任务？')}
</h3>
<p>A: {self.tr('在「⚙️ 设置」→「任务管理」中调整「同时运行的任务数量」。默认是 1（单任务串行执行），设置更大的值即可实现并行。超过并行上限的任务会进入队列等待。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('密码管控开启后密码忘了怎么办？')}
</h3>
<p>A: {self.tr('密码管控通过注册表启用。如果你是管理员，请联系部署此软件的上级获取密码。如果需要紧急恢复，可以在注册表中删除 <code>HKCU\\\\Software\\\\Yingest\\\\AutoArchiveManager\\\\Security\\\\PasswordToken</code> 项。')}</p>

<h3 style="font-size:14px; color:{h3}; margin-top:14px;">
    Q: {self.tr('悬浮窗口有什么用？')}
</h3>
<p>A: {self.tr('悬浮窗口独立于主窗口，始终置顶显示，让你在进行其他工作时也能随时查看任务进度、CPU/内存/网络实时曲线、硬盘容量等关键信息。可通过系统托盘随时开关。')}</p>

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
