# src/models/task.py
"""
任务数据模型 - 任务配置和运行时信息
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime

from .enums import TaskStatus, TaskMode
from .folder import FolderInfo, FolderStats


@dataclass
class CCTaskConfig:
    """CC任务配置"""
    name: str
    action: str  # co, cl, cc, cv
    remaining: Optional[int] = None  # 文件存在时长阈值
    matchs: List[str] = field(default_factory=list)
    argv: str = ""
    enabled: bool = True

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'name': self.name,
            'action': self.action,
            'remaining': self.remaining,
            'matchs': self.matchs,
            'argv': self.argv,
            'enabled': self.enabled
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'CCTaskConfig':
        """从字典创建"""
        return cls(name=data.get('name', ''),
                   action=data.get('action', 'co'),
                   remaining=data.get('remaining'),
                   matchs=data.get('matchs', []),
                   argv=data.get('argv', ''),
                   enabled=data.get('enabled', True))


@dataclass
class TaskSettings:
    """任务设置"""
    # 通用设置
    mode: TaskMode = TaskMode.ONCE
    schedule_time: Optional[int] = None
    source_directory: str = ""
    target_directory: str = ""
    machine_name: str = ""
    machine_index: int = 0
    list_depth: int = 3
    clean_depth: int = 2
    save_depth: int = 1

    # CC任务设置
    cc_enabled: bool = True
    cc_time_threshold: int = 10
    cc_tasks: List[CCTaskConfig] = field(default_factory=list)
    mark_depth: int = 0

    # 压缩设置
    archive_enabled: bool = True
    zip_time_threshold: int = 100
    zip_qty: int = 50
    zip_args: str = "t7z-mx5-mmt2"

    # 高级设置
    disable_cc: bool = False
    disable_archive: bool = False
    debug: bool = False
    wait_time: int = 5

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'mode': self.mode.value,
            'schedule_time': self.schedule_time,
            'source_directory': self.source_directory,
            'target_directory': self.target_directory,
            'machine_name': self.machine_name,
            'machine_index': self.machine_index,
            'list_depth': self.list_depth,
            'clean_depth': self.clean_depth,
            'save_depth': self.save_depth,
            'cc_enabled': self.cc_enabled,
            'cc_time_threshold': self.cc_time_threshold,
            'cc_tasks': [t.to_dict() for t in self.cc_tasks],
            'mark_depth': self.mark_depth,
            'archive_enabled': self.archive_enabled,
            'zip_time_threshold': self.zip_time_threshold,
            'zip_qty': self.zip_qty,
            'zip_args': self.zip_args,
            'disable_cc': self.disable_cc,
            'disable_archive': self.disable_archive,
            'debug': self.debug,
            'wait_time': self.wait_time
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'TaskSettings':
        """从字典创建"""
        cc_tasks = []
        for task_data in data.get('cc_tasks', []):
            cc_tasks.append(CCTaskConfig.from_dict(task_data))

        return cls(mode=TaskMode(data.get('mode', 'once')),
                   schedule_time=data.get('schedule_time'),
                   source_directory=data.get('source_directory', ''),
                   target_directory=data.get('target_directory', ''),
                   machine_name=data.get('machine_name', ''),
                   machine_index=data.get('machine_index', 0),
                   list_depth=data.get('list_depth', 3),
                   clean_depth=data.get('clean_depth', 2),
                   save_depth=data.get('save_depth', 1),
                   cc_enabled=data.get('cc_enabled', True),
                   cc_time_threshold=data.get('cc_time_threshold', 10),
                   cc_tasks=cc_tasks,
                   mark_depth=data.get('mark_depth', 0),
                   archive_enabled=data.get('archive_enabled', True),
                   zip_time_threshold=data.get('zip_time_threshold', 100),
                   zip_qty=data.get('zip_qty', 50),
                   zip_args=data.get('zip_args', 't7z-mx5-mmt2'),
                   disable_cc=data.get('disable_cc', False),
                   disable_archive=data.get('disable_archive', False),
                   debug=data.get('debug', False),
                   wait_time=data.get('wait_time', 5))


@dataclass
class TaskConfig:
    """
    任务配置数据类
    
    包含执行任务所需的所有配置参数
    """
    task_name: str
    machine_index: int
    directory: str
    archive_dir: str = ""
    debug: bool = False
    ccdisable: bool = False
    ardisable: bool = False
    zip_qty: int = 50
    zip_args: str = "t7z-mx5-mmt2"
    language: str = "zh_cn"
    cc_time: int = 10
    zip_time: int = 100
    wait_time: int = 5

    # 扩展字段 (新UI支持)
    settings: Optional[TaskSettings] = None
    task_mode: TaskMode = TaskMode.ONCE
    schedule_time: Optional[int] = None
    list_depth: int = 3
    clean_depth: int = 2
    save_depth: int = 1
    cc_tasks: List[Dict[str, Any]] = field(default_factory=list)
    mark_depth: int = 0
    module_settings: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    module_order: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """转换为字典"""
        result = {
            'task_name': self.task_name,
            'machine_index': self.machine_index,
            'directory': self.directory,
            'archive_dir': self.archive_dir,
            'debug': self.debug,
            'ccdisable': self.ccdisable,
            'ardisable': self.ardisable,
            'zip_qty': self.zip_qty,
            'zip_args': self.zip_args,
            'language': self.language,
            'cc_time': self.cc_time,
            'zip_time': self.zip_time,
            'wait_time': self.wait_time,
            'task_mode': self.task_mode.value if self.task_mode else 'once',
            'schedule_time': self.schedule_time,
            'list_depth': self.list_depth,
            'clean_depth': self.clean_depth,
            'save_depth': self.save_depth,
            'cc_tasks': self.cc_tasks,
            'mark_depth': self.mark_depth,
            'module_settings': self.module_settings,
            'module_order': self.module_order
        }

        if self.settings:
            result['settings'] = self.settings.to_dict()

        return result

    @classmethod
    def from_dict(cls, data: dict) -> 'TaskConfig':
        """从字典创建"""
        settings = None
        if 'settings' in data:
            settings = TaskSettings.from_dict(data['settings'])

        return cls(task_name=data.get('task_name', ''),
                   machine_index=data.get('machine_index', 0),
                   directory=data.get('directory', ''),
                   archive_dir=data.get('archive_dir', ''),
                   debug=data.get('debug', False),
                   ccdisable=data.get('ccdisable', False),
                   ardisable=data.get('ardisable', False),
                   zip_qty=data.get('zip_qty', 50),
                   zip_args=data.get('zip_args', 't7z-mx5-mmt2'),
                   language=data.get('language', 'zh_cn'),
                   cc_time=data.get('cc_time', 10),
                   zip_time=data.get('zip_time', 100),
                   wait_time=data.get('wait_time', 5),
                   settings=settings,
                   task_mode=TaskMode(data.get('task_mode', 'once')),
                   schedule_time=data.get('schedule_time'),
                   list_depth=data.get('list_depth', 3),
                   clean_depth=data.get('clean_depth', 2),
                   save_depth=data.get('save_depth', 1),
                   cc_tasks=data.get('cc_tasks', []),
                   mark_depth=data.get('mark_depth', 0),
                   module_settings=data.get('module_settings', {}),
                   module_order=data.get('module_order', []))

    def to_argv(self) -> List[str]:
        """转换为命令行参数列表"""
        argv = [
            f"-n{self.task_name}", f"-m{self.machine_index}",
            f"-d{self.directory}"
        ]

        if self.archive_dir:
            argv.append(f"-a{self.archive_dir}")
        if self.debug:
            argv.append("--debug")
        if self.ccdisable:
            argv.append("--ccdisable")
        if self.ardisable:
            argv.append("--ardisable")
        if self.zip_qty:
            argv.append(f"-q{self.zip_qty}")
        if self.zip_args:
            argv.append(f"-z{self.zip_args}")
        if self.language:
            argv.append(f"-l{self.language}")

        argv.append(f"-tc{self.cc_time}-z{self.zip_time}-w{self.wait_time}")

        return argv

    def get_zip_type(self) -> str:
        """获取压缩类型"""
        if "-t" in self.zip_args:
            import re
            match = re.search(r'-t(\S+)', self.zip_args)
            return match.group(1) if match else "7z"
        return "7z"


@dataclass
class TaskInfo:
    """
    任务运行时信息数据类
    """
    task_id: str
    config: TaskConfig
    machine_name: str = ""

    # 状态信息 - 默认为 IDLE
    status: TaskStatus = TaskStatus.IDLE
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    finished_at: Optional[datetime] = None

    # 进度信息
    total_folders: int = 0
    processed_folders: int = 0
    progress_total: int = 0
    current_progress: int = 0
    current_file: str = ""

    # 文件夹列表
    folders: List[FolderInfo] = field(default_factory=list)

    # 统计信息
    stats: FolderStats = field(default_factory=FolderStats)

    # 错误信息
    error_message: str = ""

    # UI相关（不持久化）
    log_text: Any = None
    animation_text: Any = None
    tree_view: Any = None
    progress_bar: Any = None
    labels: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """初始化后处理"""
        if self.start_time is None:
            self.start_time = datetime.now()
        self.stats.total = self.total_folders

    @property
    def duration(self) -> Optional[float]:
        """获取运行时长（秒）"""
        if self.start_time is None:
            return None
        end = self.end_time or datetime.now()
        return (end - self.start_time).total_seconds()

    @property
    def duration_str(self) -> str:
        """获取运行时长的字符串表示"""
        duration = self.duration
        if duration is None:
            return "00:00:00"

        hours = int(duration // 3600)
        minutes = int((duration % 3600) // 60)
        seconds = int(duration % 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    @property
    def progress_percent(self) -> float:
        """获取进度百分比"""
        total = self.progress_total or self.total_folders
        if total == 0:
            return 0.0
        return min(100.0, (self.processed_folders / total) * 100)

    @property
    def is_active(self) -> bool:
        """是否活动状态"""
        return self.status.is_active()

    @property
    def is_finished(self) -> bool:
        """是否已结束"""
        return self.status.is_finished()

    @property
    def status_display(self) -> str:
        """获取状态显示名称"""
        return self.status.display_name()

    @property
    def status_icon(self) -> str:
        """获取状态图标"""
        return self.status.icon()

    @property
    def status_color(self) -> str:
        """获取状态颜色"""
        return self.status.color()

    def add_folder(self, folder: FolderInfo):
        """添加文件夹"""
        self.folders.append(folder)
        self.total_folders = len(self.folders)
        self.stats.total = self.total_folders

    def update_folder(self, index: int, **kwargs):
        """更新文件夹信息"""
        for folder in self.folders:
            if folder.index == index:
                for key, value in kwargs.items():
                    if hasattr(folder, key):
                        setattr(folder, key, value)
                self.stats.update(folder)
                break

    def update_progress(self, current: int, total: int):
        """更新进度"""
        self.processed_folders = current
        self.total_folders = total
        self.stats.total = total
        self.stats.processed = current
        self.current_progress = int(
            (current / total) * 100) if total > 0 else 0

    def update_status(self, status: TaskStatus, message: str = ""):
        """更新状态"""
        self.status = status
        if status == TaskStatus.RUNNING and self.start_time is None:
            self.start_time = datetime.now()
        elif status.is_finished():
            self.end_time = datetime.now()
            self.finished_at = self.end_time
        if message:
            self.error_message = message

    def get_folder_by_index(self, index: int) -> Optional[FolderInfo]:
        """根据索引获取文件夹"""
        for folder in self.folders:
            if folder.index == index:
                return folder
        return None

    def get_folder_by_path(self, path: str) -> Optional[FolderInfo]:
        """根据路径获取文件夹"""
        for folder in self.folders:
            if folder.path == path or path.endswith(folder.name):
                return folder
        return None

    def to_dict(self) -> dict:
        """转换为字典（用于序列化）"""
        return {
            'task_id': self.task_id,
            'task_name': self.config.task_name,
            'machine_name': self.machine_name,
            'status': self.status.value,
            'start_time':
            self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'total_folders': self.total_folders,
            'processed_folders': self.processed_folders,
            'progress': self.progress_percent,
            'duration': self.duration,
            'error_message': self.error_message,
            'folders': [f.to_dict() for f in self.folders],
            'stats': self.stats.to_dict()
        }

    def get_summary(self) -> str:
        """获取任务摘要"""
        return (f"[{self.task_id}] {self.config.task_name} "
                f"- {self.status_display} "
                f"- {self.processed_folders}/{self.total_folders} "
                f"- {self.duration_str}")

    def can_start(self) -> bool:
        """是否可以启动"""
        return self.status.can_start()

    def can_stop(self) -> bool:
        """是否可以停止"""
        return self.status.can_stop()


@dataclass
class TaskFilter:
    """
    任务过滤器
    """
    status: Optional[List[TaskStatus]] = None
    task_name: Optional[str] = None
    machine_name: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None

    def matches(self, task: TaskInfo) -> bool:
        """检查任务是否匹配过滤器"""
        if self.status and task.status not in self.status:
            return False

        if self.task_name and self.task_name.lower(
        ) not in task.config.task_name.lower():
            return False

        if self.machine_name and self.machine_name.lower(
        ) not in task.machine_name.lower():
            return False

        if self.date_from and task.created_at < self.date_from:
            return False

        if self.date_to and task.created_at > self.date_to:
            return False

        return True

    @classmethod
    def active_tasks(cls) -> 'TaskFilter':
        """活动任务过滤器"""
        return cls(
            status=[TaskStatus.PENDING, TaskStatus.RUNNING, TaskStatus.PAUSED])

    @classmethod
    def completed_tasks(cls) -> 'TaskFilter':
        """已完成任务过滤器"""
        return cls(status=[TaskStatus.COMPLETED])

    @classmethod
    def failed_tasks(cls) -> 'TaskFilter':
        """失败任务过滤器"""
        return cls(status=[TaskStatus.FAILED, TaskStatus.INTERRUPTED])
