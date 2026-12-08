# src/models/task.py
"""
任务数据模型 - 任务配置和运行时信息

TaskConfig 是 LogArchiveManager 接受的唯一运行时配置对象。
模块级参数统一放入 modules 字典，各模块自行解析。
"""

from dataclasses import dataclass, field, replace
from typing import Optional, List, Dict, Any, Tuple, ClassVar
from datetime import datetime
import copy

from .enums import TaskStatus
from .folder import FolderInfo, FolderStats
from ..version import TASK_CONFIG_VERSION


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
        通用     task_name / debug ...
        开始     directory / list_depth / max_scan_folders / exclude_empty_folders / scan_blacklist
        模块     modules / module_order  （各模块自行解析）
        结束     cleanup_* / log_save_*

    JSON 序列化包含 schema_version；不带版本的旧配置按版本 0 迁移。
    """

    CURRENT_SCHEMA_VERSION: ClassVar[int] = 1

    # ========== 通用 ==========
    task_name: str = "General"
    schedule_time: Optional[int] = 3600
    use_global_schedule: bool = False
    debug: bool = False
    max_runtime_seconds: int = 0
    machine_name: str = ""

    # ========== 开始 ==========
    directory: str = ""
    list_depth: int = 3
    max_scan_folders: int = 50

    # ========== 模块 ==========
    modules: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    module_order: List[str] = field(default_factory=list)

    # ========== 结束 ==========
    cleanup_enabled: bool = False
    cleanup_depth: int = 2
    cleanup_blacklist: List[str] = field(default_factory=list)
    log_save_enabled: bool = False
    log_save_path: str = ""

    # ========== 分组 ==========
    group_id: str = "default"

    # ========== 元信息 ==========
    task_id: str = ""
    exclude_empty_folders: bool = False
    scan_blacklist: List[str] = field(default_factory=list)

    def __post_init__(self):
        self.max_scan_folders = min(99, max(10, int(self.max_scan_folders)))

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
        return self.is_module_enabled("archive")

    @property
    def file_cdc_enabled(self) -> bool:
        return self.is_module_enabled("file_CDC")

    # ------------------------------------------------------------------
    # 序列化
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            'schema_version': self.CURRENT_SCHEMA_VERSION,
            'config_version': TASK_CONFIG_VERSION,
            'task_id': self.task_id,
            'task_name': self.task_name,
            'schedule_time': self.schedule_time,
            'use_global_schedule': self.use_global_schedule,
            'debug': self.debug,
            'max_runtime_seconds': self.max_runtime_seconds,
            'machine_name': self.machine_name,
            'directory': self.directory,
            'list_depth': self.list_depth,
            'max_scan_folders': self.max_scan_folders,
            'scan_blacklist': self.scan_blacklist,
            'exclude_empty_folders': self.exclude_empty_folders,
            'modules': self.modules,
            'module_order': self.module_order,
            'cleanup_enabled': self.cleanup_enabled,
            'cleanup_depth': self.cleanup_depth,
            'cleanup_blacklist': self.cleanup_blacklist,
            'log_save_enabled': self.log_save_enabled,
            'log_save_path': self.log_save_path,
            'group_id': self.group_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'TaskConfig':
        data = cls._migrate_schema(data)
        modules = data.get('modules', {}) or {}
        module_order = data.get('module_order', []) or []

        return cls(
            task_id=data.get('task_id', ''),
            task_name=data.get('task_name', 'General'),
            schedule_time=data.get('schedule_time', 3600),
            use_global_schedule=data.get('use_global_schedule', False),
            debug=data.get('debug', False),
            max_runtime_seconds=data.get('max_runtime_seconds', 0),
            machine_name=data.get('machine_name', ''),
            directory=data.get('directory', ''),
            list_depth=data.get('list_depth', 3),
            max_scan_folders=data.get('max_scan_folders', 50),
            scan_blacklist=data.get('scan_blacklist', []),
            exclude_empty_folders=data.get('exclude_empty_folders', False),
            modules=modules,
            module_order=module_order,
            cleanup_enabled=data.get('cleanup_enabled', False),
            cleanup_depth=data.get('cleanup_depth', 2),
            cleanup_blacklist=data.get('cleanup_blacklist', []),
            log_save_enabled=data.get('log_save_enabled', False),
            log_save_path=data.get('log_save_path', ''),
            group_id=data.get('group_id', 'default'),
        )

    @classmethod
    def _migrate_schema(cls, data: dict) -> dict:
        if not isinstance(data, dict):
            raise TypeError("任务配置必须是 JSON 对象")

        data = dict(data)
        version = data.get('schema_version', 0)
        if isinstance(version, bool) or not isinstance(version, int):
            raise ValueError(f"无效的任务配置版本: {version!r}")
        if version < 0:
            raise ValueError(f"无效的任务配置版本: {version}")
        if version > cls.CURRENT_SCHEMA_VERSION:
            raise ValueError(f"任务配置版本 {version} 高于当前支持版本 "
                             f"{cls.CURRENT_SCHEMA_VERSION}")

        while version < cls.CURRENT_SCHEMA_VERSION:
            if version == 0:
                data['schema_version'] = 1
                version = 1
            else:
                raise ValueError(f"没有从任务配置版本 {version} 迁移的规则")
        return data

    def clone(self) -> 'TaskConfig':
        """深拷贝，用于记录运行时配置快照"""
        return replace(
            self,
            modules=copy.deepcopy(self.modules),
            module_order=copy.deepcopy(self.module_order),
            scan_blacklist=copy.deepcopy(self.scan_blacklist),
            cleanup_blacklist=copy.deepcopy(self.cleanup_blacklist),
        )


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
    current_module: str = ""
    folders: List[FolderInfo] = field(default_factory=list)
    stats: FolderStats = field(default_factory=FolderStats)
    error_message: str = ""
    log_text: Any = None
    animation_text: Any = None
    tree_view: Any = None
    progress_bar: Any = None
    labels: Dict[str, Any] = field(default_factory=dict)

    running_config: Optional[TaskConfig] = None

    # === 循环/倒计时运行时字段 (不序列化) ===
    loop_enabled: bool = False  # 是否处于循环倒计时模式
    countdown_remaining: int = 0  # 倒计时剩余秒数
    current_run_modules_done: float = 0.0
    current_run_total_modules: int = 0  # 当前这一轮应执行的总模块数
    forced_interrupted_modules: set = field(default_factory=set)  # 被强制停止的模块名集合

    # ------------------------------------------------------------------
    # 模块生效状态对比
    # ------------------------------------------------------------------

    def _enabled_in(self, cfg: Optional[TaskConfig], mod_name: str) -> bool:
        if cfg is None:
            return False
        return cfg.is_module_enabled(mod_name)

    def get_module_effective_state(self, mod_name: str) -> str:
        """
        返回某个模块当前的生效状态标签:

        - "active"         — 运行中生效 (任务空闲或配置没变)
        - "pending_add"    — 下次运行才会启用
        - "pending_remove" — 下次运行才会禁用
        - "inactive"       — 两边都没启用 (空闲态)
        """
        is_active_run = self.status.is_active()

        cur_settings = self.config.modules.get(mod_name)
        cur_enabled = self.config.is_module_enabled(mod_name)

        if not is_active_run or self.running_config is None:
            return "active" if cur_enabled else "inactive"

        run_settings = self.running_config.modules.get(mod_name)
        run_enabled = self.running_config.is_module_enabled(mod_name)

        if cur_enabled == run_enabled:
            return "active" if cur_enabled else "inactive"

        if cur_enabled and not run_enabled:
            return "pending_add"
        return "pending_remove"

    def has_pending_changes(self) -> bool:
        """是否存在"下次运行才生效"的模块变化"""
        if self.running_config is None or not self.status.is_active():
            return False

        all_names = set(self.config.modules.keys()) | set(
            self.running_config.modules.keys())

        for mod_name in all_names:
            cur = self.config.is_module_enabled(mod_name)
            run = self.running_config.is_module_enabled(mod_name)
            if cur != run:
                return True
        return False

    def __post_init__(self):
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
        if self.current_run_total_modules > 0:
            return min(100.0, (self.current_run_modules_done /
                               self.current_run_total_modules) * 100)
        return 0.0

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


@dataclass
class ImportResult:
    """任务与分组导入结果"""
    success: bool = True
    imported_task_ids: List[str] = field(default_factory=list)
    imported_group_ids: List[str] = field(default_factory=list)
    renamed_tasks: Dict[str, str] = field(default_factory=dict)
    overwritten_tasks: List[str] = field(default_factory=list)
    skipped_tasks: List[str] = field(default_factory=list)
    invalid_path_warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

