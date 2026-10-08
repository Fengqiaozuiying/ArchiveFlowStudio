# src/models/task.py
"""
任务数据模型 - 任务配置和运行时信息

TaskConfig 是 LogArchiveManager 接受的唯一运行时配置对象。
模块级参数统一放入 modules 字典，各模块自行解析。
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime

from .enums import TaskStatus, TaskMode
from .folder import FolderInfo, FolderStats


@dataclass
class CCTaskConfig:
    """CC 单条动作配置（file_CDC 模块内部使用）"""
    name: str
    action: str  # co | cl | cc | cv
    remaining: Optional[int] = None
    matchs: List[str] = field(default_factory=list)
    argv: str = ""
    enabled: bool = True

    def to_dict(self) -> dict:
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
        return cls(name=data.get('name', ''),
                   action=data.get('action', 'co'),
                   remaining=data.get('remaining'),
                   matchs=data.get('matchs', []),
                   argv=data.get('argv', ''),
                   enabled=data.get('enabled', True))


@dataclass
class TaskConfig:
    """
    任务配置 — LogArchiveManager 的唯一输入。

    结构分四段：
        通用     task_name / task_mode / wait_time / debug ...
        开始     directory / list_depth
        模块     modules / module_order  （各模块自行解析）
        结束     cleanup_* / log_save_*
    """

    # ========== 通用 ==========
    task_name: str = "General"
    task_mode: TaskMode = TaskMode.ONCE
    schedule_time: Optional[int] = None
    debug: bool = False
    wait_time: int = 5
    max_folders_per_run: int = 0

    # ========== 开始 ==========
    directory: str = ""
    list_depth: int = 3

    # ========== 高级开关（模块级） ==========
    disable_cc: bool = False
    disable_archive: bool = False

    # ========== 模块 ==========
    modules: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    module_order: List[str] = field(default_factory=list)

    # ========== 结束 ==========
    cleanup_enabled: bool = False
    cleanup_depth: int = 2
    cleanup_blacklist: List[str] = field(default_factory=list)
    log_save_enabled: bool = False
    log_save_path: str = ""

    # ========== 旧格式兼容 ==========
    machine_index: int = 0
    machine_name: str = ""

    # ------------------------------------------------------------------
    # 便捷访问 —— 让 LogArchiveManager 和各模块不用到处 .get
    # ------------------------------------------------------------------

    def module_settings(self, module_name: str) -> Dict[str, Any]:
        """返回指定模块的 settings dict，若不存在返回 {}。"""
        return self.modules.get(module_name, {}) or {}

    def is_module_enabled(self,
                          module_name: str,
                          default: bool = True) -> bool:
        settings = self.module_settings(module_name)
        return bool(settings.get("enabled", default))

    @property
    def cc_tasks_def(self) -> Dict[str, Any]:
        """file_CDC 模块的 cc_tasks 定义 {Tasks:[...], markDepth:int}。"""
        mod = self.module_settings("file_CDC")
        return mod.get("cc_tasks") or {"Tasks": [], "markDepth": 0}

    @property
    def cc_time_threshold(self) -> int:
        return int(self.module_settings("file_CDC").get("time_threshold", 10))

    @property
    def archive_enabled(self) -> bool:
        return not self.disable_archive and self.is_module_enabled("archive")

    @property
    def file_cdc_enabled(self) -> bool:
        return not self.disable_cc and self.is_module_enabled("file_CDC")

    # ------------------------------------------------------------------
    # 序列化
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            'task_name': self.task_name,
            'task_mode': self.task_mode.value if self.task_mode else 'once',
            'schedule_time': self.schedule_time,
            'debug': self.debug,
            'wait_time': self.wait_time,
            'max_folders_per_run': self.max_folders_per_run,
            'directory': self.directory,
            'list_depth': self.list_depth,
            'disable_cc': self.disable_cc,
            'disable_archive': self.disable_archive,
            'modules': self.modules,
            'module_order': self.module_order,
            'cleanup_enabled': self.cleanup_enabled,
            'cleanup_depth': self.cleanup_depth,
            'cleanup_blacklist': self.cleanup_blacklist,
            'log_save_enabled': self.log_save_enabled,
            'log_save_path': self.log_save_path,
            'machine_index': self.machine_index,
            'machine_name': self.machine_name,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'TaskConfig':
        """从 dict 创建，同时兼容旧格式（有 archive_dir / cc_tasks 顶层字段）。"""
        # ---- 新格式：modules 顶层 ----
        modules = data.get('modules', {}) or {}
        module_order = data.get('module_order', []) or []

        # ---- 旧格式兼容：把 archive_dir / cc_tasks / cc_time / zip_* 搬到 modules ----
        if "archive_dir" in data and "archive" not in modules:
            zip_args = data.get('zip_args', 't7z-mx5-mmt2')
            modules["archive"] = {
                "enabled": not data.get("ardisable", False),
                "target_directory": data.get("archive_dir", "") or "",
                "save_depth": data.get("save_depth", 1),
                "time_threshold": data.get("zip_time", 100),
                "quantity": data.get("zip_qty", 50),
                "arguments": zip_args,
            }

        if "cc_tasks" in data and "file_CDC" not in modules:
            cc_tasks_raw = data.get("cc_tasks", {})
            if isinstance(cc_tasks_raw, list):
                cc_tasks = {
                    "Tasks": cc_tasks_raw,
                    "markDepth": data.get("mark_depth", 0)
                }
            else:
                cc_tasks = cc_tasks_raw
            modules["file_CDC"] = {
                "enabled": not data.get("ccdisable", False),
                "time_threshold": data.get("cc_time", 10),
                "cc_tasks": cc_tasks,
            }

        # image_conversion 兜底
        if "image_conversion" not in modules:
            old_img = data.get("module_settings",
                               {}).get("image_conversion", {})
            modules["image_conversion"] = old_img or {
                "enabled": False,
                "patterns": [],
                "format": "png",
            }

        # 旧 module_order 兼容
        if not module_order and "module_order" in data:
            module_order = data["module_order"]
        if not module_order and "module_settings" in data:
            module_order = list(data["module_settings"].keys())

        return cls(
            task_name=data.get('task_name', 'General'),
            task_mode=TaskMode(data.get('task_mode', 'once')),
            schedule_time=data.get('schedule_time'),
            debug=data.get('debug', False),
            wait_time=data.get('wait_time', 5),
            max_folders_per_run=data.get('max_folders_per_run', 0),
            directory=data.get('directory', ''),
            list_depth=data.get('list_depth', 3),
            disable_cc=data.get('ccdisable', data.get('disable_cc', False)),
            disable_archive=data.get('ardisable',
                                     data.get('disable_archive', False)),
            modules=modules,
            module_order=module_order,
            cleanup_enabled=data.get('cleanup_enabled', False),
            cleanup_depth=data.get('cleanup_depth', 2),
            cleanup_blacklist=data.get('cleanup_blacklist', []),
            log_save_enabled=data.get('log_save_enabled', False),
            log_save_path=data.get('log_save_path', ''),
            machine_index=data.get('machine_index', 0),
            machine_name=data.get('machine_name', ''),
        )

    # ------------------------------------------------------------------
    # 旧接口保留（to_argv 等，避免外部一下子崩）
    # ------------------------------------------------------------------

    def to_argv(self) -> List[str]:
        argv = [f"-n{self.task_name}", f"-d{self.directory}"]
        if self.debug:
            argv.append("--debug")
        if self.disable_cc:
            argv.append("--ccdisable")
        if self.disable_archive:
            argv.append("--ardisable")
        return argv


@dataclass
class TaskInfo:
    """任务运行时信息（GUI用）"""
    task_id: str
    config: TaskConfig
    machine_name: str = ""
    status: TaskStatus = TaskStatus.IDLE
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    finished_at: Optional[datetime] = None
    total_folders: int = 0
    processed_folders: int = 0
    progress_total: int = 0
    current_progress: int = 0
    current_file: str = ""
    folders: List[FolderInfo] = field(default_factory=list)
    stats: FolderStats = field(default_factory=FolderStats)
    error_message: str = ""
    log_text: Any = None
    animation_text: Any = None
    tree_view: Any = None
    progress_bar: Any = None
    labels: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.start_time is None:
            self.start_time = datetime.now()
        self.stats.total = self.total_folders

    @property
    def duration(self) -> Optional[float]:
        if self.start_time is None:
            return None
        end = self.end_time or datetime.now()
        return (end - self.start_time).total_seconds()

    @property
    def duration_str(self) -> str:
        duration = self.duration
        if duration is None:
            return "00:00:00"
        hours = int(duration // 3600)
        minutes = int((duration % 3600) // 60)
        seconds = int(duration % 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    @property
    def progress_percent(self) -> float:
        total = self.progress_total or self.total_folders
        if total == 0:
            return 0.0
        return min(100.0, (self.processed_folders / total) * 100)

    @property
    def is_active(self) -> bool:
        return self.status.is_active()

    @property
    def is_finished(self) -> bool:
        return self.status.is_finished()

    @property
    def status_display(self) -> str:
        return self.status.display_name()

    def add_folder(self, folder: FolderInfo):
        self.folders.append(folder)
        self.total_folders = len(self.folders)
        self.stats.total = self.total_folders

    def update_progress(self, current: int, total: int):
        self.processed_folders = current
        self.total_folders = total
        self.stats.total = total
        self.stats.processed = current
        self.current_progress = int(
            (current / total) * 100) if total > 0 else 0

    def update_status(self, status: TaskStatus, message: str = ""):
        self.status = status
        if status == TaskStatus.RUNNING and self.start_time is None:
            self.start_time = datetime.now()
        elif status.is_finished():
            self.end_time = datetime.now()
            self.finished_at = self.end_time
        if message:
            self.error_message = message

    def to_dict(self) -> dict:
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


@dataclass
class TaskFilter:
    status: Optional[List[TaskStatus]] = None
    task_name: Optional[str] = None
    machine_name: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None

    def matches(self, task: TaskInfo) -> bool:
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
