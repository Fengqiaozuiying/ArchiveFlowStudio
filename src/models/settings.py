# src/models/settings.py
"""
全局设置数据模型
"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum

from ..version import APP_VERSION

_DEFAULT_MAX_PARALLEL_TASKS = 5


class ThemeMode(Enum):
    """主题模式"""
    SYSTEM = "system"  # 跟随系统
    LIGHT = "light"
    DARK = "dark"

    @property
    def is_dark(self) -> bool:
        return self == ThemeMode.DARK

    def display_name(self) -> str:
        """获取显示名称"""
        return {
            ThemeMode.SYSTEM: "跟随系统",
            ThemeMode.LIGHT: "浅色 (Light)",
            ThemeMode.DARK: "深色 (Dark)",
        }.get(self, self.value)


class ThemeColor(Enum):
    """可选的全局强调色"""
    NONE = "none"
    GARNET = "garnet"
    CORAL = "coral"
    AMBER = "amber"
    MOSS = "moss"
    YING = "ying"

    def display_name(self) -> str:
        return {
            ThemeColor.NONE: "无",
            ThemeColor.GARNET: "绛红",
            ThemeColor.CORAL: "珊瑚",
            ThemeColor.AMBER: "琥珀",
            ThemeColor.MOSS: "苔绿",
            ThemeColor.YING: "青岚",
        }[self]


class Language(Enum):
    """语言"""
    ZH_CN = "zh_cn"
    EN_US = "en_us"

    def display_name(self) -> str:
        """获取显示名称"""
        return {
            Language.ZH_CN: "中文 (zh_cn)",
            Language.EN_US: "English (en_us)"
        }.get(self, self.value)


class StartupPage(Enum):
    """启动时打开的页面"""
    LAST = "last"  # 上次打开的页面
    OVERVIEW = "overview"  # 主页总览
    STATISTICS = "statistics"  # 主页统计
    ABOUT = "about"  # 信息关于
    HELP = "help"  # 信息帮助
    TASKS = "tasks"  # 任务界面
    MODULES = "modules"  # 模组界面
    SETTINGS = "settings"  # 设置界面

    def display_name(self) -> str:
        return {
            StartupPage.LAST: "上次打开的页面",
            StartupPage.OVERVIEW: "主页 - 总览",
            StartupPage.STATISTICS: "主页 - 统计",
            StartupPage.ABOUT: "信息 - 关于",
            StartupPage.HELP: "信息 - 帮助",
            StartupPage.TASKS: "任务界面",
            StartupPage.MODULES: "模组界面",
            StartupPage.SETTINGS: "设置界面",
        }.get(self, self.value)


class OverviewSortMode(Enum):
    """总览页任务排序方式"""
    NAME = "name"  # 按任务名
    CREATED = "created"  # 按创建时间
    STATUS = "status"  # 按状态
    GROUP = "group"  # 按任务组

    def display_name(self) -> str:
        return {
            OverviewSortMode.NAME: "按任务名",
            OverviewSortMode.CREATED: "按创建时间",
            OverviewSortMode.STATUS: "按状态",
            OverviewSortMode.GROUP: "按任务组",
        }.get(self, self.value)


@dataclass
class GlobalSettings:
    """全局设置"""
    # 主题
    theme: ThemeMode = ThemeMode.LIGHT
    theme_color: ThemeColor = ThemeColor.NONE

    # 语言
    language: Language = Language.ZH_CN

    # 默认时间阈值
    default_cc_time: int = 10  # 默认清理时间(秒)
    default_zip_time: int = 100  # 默认压缩时间(秒)

    # 默认压缩设置
    default_zip_qty: int = 50  # 默认压缩数量
    default_zip_args: str = "t7z-mx5-mmt2"  # 默认压缩参数

    # 全局定时
    global_schedule_time: Optional[int] = None  # 全局定时时间(秒)
    enable_global_schedule: bool = False

    # 日志
    log_level: str = "info"  # 日志级别
    log_retention_days: int = 30  # 日志保留天数
    max_log_lines: int = 200  # 运行日志最大行数 (超过删除旧的)

    # 任务管理
    max_completed_records: int = 100  # 每个任务的完成记录行数上限
    max_parallel_tasks: int = _DEFAULT_MAX_PARALLEL_TASKS
    serialize_task_scans: bool = True  # 同时运行的任务按顺序扫描文件夹

    # 总览
    overview_sort: OverviewSortMode = OverviewSortMode.NAME

    # 启动页面
    startup_page: StartupPage = StartupPage.LAST
    last_page: str = "overview"  # 上次打开的页面标识

    # 启动行为
    startup_minimize_to_tray: bool = False  # 打开后最小化到托盘
    startup_auto_open_sticky: bool = False  # 打开后自动打开悬浮窗

    # 关闭行为
    minimize_to_tray: bool = False  # 关闭按钮是否最小化到托盘

    # 悬浮窗设置
    sticky_disk_paths: list = field(default_factory=list)
    sticky_net_interfaces: list = field(default_factory=list)
    sticky_drives_enabled: list = field(default_factory=list)
    sticky_completed_linger: int = 60  # 任务完成/终止后在悬浮窗保留秒数
    sticky_mini_opacity: float = 1.0  # mini模式离开时透明度 (0.2~1.0)
    sticky_disk_mode: str = "capacity"  # 硬盘显示模式: capacity(容量), speed(读写速度), busy(运行占用)

    # 侧边栏设置
    sidebar_show_logo: bool = True  # 侧边栏是否显示 GIF logo

    # 局域网数据共享
    web_data_sharing_enabled: bool = False
    web_data_sharing_port: int = 8765
    web_data_sharing_name: str = ""
    web_data_sharing_task_id: str = ""
    web_data_sharing_drive: str = "sticky"
    web_data_sharing_network_ip: str = ""
    web_data_sharing_secret: str = ""

    # Debug / 性能追踪
    debug_mode: bool = False  # 开启后记录程序操作及耗时至 Debug 日志

    # 开机自启
    auto_startup: bool = False  # 开机自动启动

    # 自定义日志保存目录（空 = 默认 Logs/ 目录）
    log_save_dir: str = ""

    # 全局快捷键
    shortcuts: dict = field(default_factory=lambda: {
        "toggle_sticky": "Ctrl+Shift+A",
        "run_selected": "Ctrl+Shift+R",
        "pause_all": "Ctrl+Shift+Q",
    })

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'config_version': APP_VERSION,
            'theme': self.theme.value,
            'theme_color': self.theme_color.value,
            'language': self.language.value,
            'default_cc_time': self.default_cc_time,
            'default_zip_time': self.default_zip_time,
            'default_zip_qty': self.default_zip_qty,
            'default_zip_args': self.default_zip_args,
            'global_schedule_time': self.global_schedule_time,
            'enable_global_schedule': self.enable_global_schedule,
            'log_level': self.log_level,
            'log_retention_days': self.log_retention_days,
            'max_log_lines': self.max_log_lines,
            'max_completed_records': self.max_completed_records,
            'max_parallel_tasks': self.max_parallel_tasks,
            'serialize_task_scans': self.serialize_task_scans,
            'overview_sort': self.overview_sort.value,
            'startup_page': self.startup_page.value,
            'last_page': self.last_page,
            'startup_minimize_to_tray': self.startup_minimize_to_tray,
            'startup_auto_open_sticky': self.startup_auto_open_sticky,
            'minimize_to_tray': self.minimize_to_tray,
            'sticky_disk_paths': self.sticky_disk_paths,
            'sticky_net_interfaces': self.sticky_net_interfaces,
            'sticky_drives_enabled': self.sticky_drives_enabled,
            'sticky_completed_linger': self.sticky_completed_linger,
            'sticky_mini_opacity': self.sticky_mini_opacity,
            'sticky_disk_mode': self.sticky_disk_mode,
            'sidebar_show_logo': self.sidebar_show_logo,
            'web_data_sharing_enabled': self.web_data_sharing_enabled,
            'web_data_sharing_port': self.web_data_sharing_port,
            'web_data_sharing_name': self.web_data_sharing_name,
            'web_data_sharing_task_id': self.web_data_sharing_task_id,
            'web_data_sharing_drive': self.web_data_sharing_drive,
            'web_data_sharing_network_ip': (
                self.web_data_sharing_network_ip),
            'web_data_sharing_secret': self.web_data_sharing_secret,
            'debug_mode': self.debug_mode,
            'auto_startup': self.auto_startup,
            'log_save_dir': self.log_save_dir,
            'shortcuts': dict(self.shortcuts),
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'GlobalSettings':
        """从字典创建"""
        legacy_themes = {
            "ying": (ThemeMode.DARK, ThemeColor.YING),
            "garnet": (ThemeMode.LIGHT, ThemeColor.GARNET),
            "coral": (ThemeMode.DARK, ThemeColor.CORAL),
            "amber": (ThemeMode.DARK, ThemeColor.AMBER),
            "moss": (ThemeMode.DARK, ThemeColor.MOSS),
        }
        saved_theme = data.get('theme', 'light')
        legacy_theme = legacy_themes.get(saved_theme)
        theme = legacy_theme[0] if legacy_theme else ThemeMode(saved_theme)
        default_theme_color = (legacy_theme[1].value
                               if legacy_theme else ThemeColor.NONE.value)
        default_shortcuts = {
            "toggle_sticky": "Ctrl+Shift+A",
            "run_selected": "Ctrl+Shift+R",
            "pause_all": "Ctrl+Shift+Q",
        }
        loaded_shortcuts = dict(default_shortcuts)
        raw_shortcuts = data.get('shortcuts')
        if isinstance(raw_shortcuts, dict):
            loaded_shortcuts.update(raw_shortcuts)

        return cls(
            theme=theme,
            theme_color=ThemeColor(data.get('theme_color',
                                            default_theme_color)),
            language=Language(data.get('language', 'zh_cn')),
            default_cc_time=data.get('default_cc_time', 10),
            default_zip_time=data.get('default_zip_time', 100),
            default_zip_qty=data.get('default_zip_qty', 50),
            default_zip_args=data.get('default_zip_args', 't7z-mx5-mmt2'),
            global_schedule_time=data.get('global_schedule_time'),
            enable_global_schedule=data.get('enable_global_schedule', False),
            log_level=data.get('log_level', 'info'),
            log_retention_days=data.get('log_retention_days', 30),
            max_log_lines=data.get('max_log_lines', 200),
            max_completed_records=min(
                200, max(0, int(data.get('max_completed_records', 100)))),
            max_parallel_tasks=data.get('max_parallel_tasks',
                                        _DEFAULT_MAX_PARALLEL_TASKS),
            serialize_task_scans=data.get('serialize_task_scans', True),
            overview_sort=OverviewSortMode(data.get('overview_sort', 'name')),
            startup_page=StartupPage(data.get('startup_page', 'last')),
            last_page=data.get('last_page', 'overview'),
            startup_minimize_to_tray=data.get('startup_minimize_to_tray',
                                              False),
            startup_auto_open_sticky=data.get('startup_auto_open_sticky',
                                              False),
            minimize_to_tray=data.get('minimize_to_tray', False),
            sticky_disk_paths=data.get('sticky_disk_paths')
            or ([data['sticky_disk_path']]
                if data.get('sticky_disk_path') else []),
            sticky_net_interfaces=data.get('sticky_net_interfaces')
            or ([data['sticky_net_interface']]
                if data.get('sticky_net_interface') else []),
            sticky_drives_enabled=data.get('sticky_drives_enabled', []),
            sticky_completed_linger=data.get('sticky_completed_linger', 60),
            sticky_mini_opacity=data.get('sticky_mini_opacity', 1.0),
            sticky_disk_mode=data.get('sticky_disk_mode', 'capacity'),
            sidebar_show_logo=data.get('sidebar_show_logo', True),
            web_data_sharing_enabled=data.get('web_data_sharing_enabled',
                                              False),
            web_data_sharing_port=data.get('web_data_sharing_port', 8765),
            web_data_sharing_name=data.get('web_data_sharing_name', ''),
            web_data_sharing_task_id=data.get('web_data_sharing_task_id', ''),
            web_data_sharing_drive=data.get('web_data_sharing_drive',
                                            'sticky'),
            web_data_sharing_network_ip=data.get(
                'web_data_sharing_network_ip', ''),
            web_data_sharing_secret=data.get('web_data_sharing_secret', ''),
            debug_mode=data.get('debug_mode', False),
            auto_startup=data.get('auto_startup', False),
            log_save_dir=data.get('log_save_dir', ''),
            shortcuts=loaded_shortcuts)

    def get_cc_time(self, custom: Optional[int] = None) -> int:
        """获取清理时间"""
        return custom if custom is not None else self.default_cc_time

    def get_zip_time(self, custom: Optional[int] = None) -> int:
        """获取压缩时间"""
        return custom if custom is not None else self.default_zip_time

    def get_zip_qty(self, custom: Optional[int] = None) -> int:
        """获取压缩数量"""
        return custom if custom is not None else self.default_zip_qty

    def get_zip_args(self, custom: Optional[str] = None) -> str:
        """获取压缩参数"""
        return custom if custom is not None else self.default_zip_args
