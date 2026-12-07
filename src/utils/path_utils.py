# src/utils/path_utils.py
"""
路径工具 - 统一管理文件路径

支持开发环境和打包环境 (PyInstaller)
"""

import os
import logging
import shutil
import sys
import time
from pathlib import Path
from typing import Optional

_logger = logging.getLogger(__name__)


def get_project_root() -> Path:
    """
    获取项目根目录
    
    支持开发环境和打包环境
    """
    if getattr(sys, "frozen", False):
        # 打包环境：exe所在目录
        return Path(sys.executable).parent
    else:
        # 开发环境：向上查找包含 src 目录的父目录
        current = Path(__file__).resolve()
        for parent in current.parents:
            if (parent / "src").exists() and (parent / "src" /
                                              "__init__.py").exists():
                return parent
        # 如果找不到，使用当前工作目录
        return Path.cwd()


def get_program_dir() -> Path:
    """程序自身所在目录（开发环境为项目根目录，打包环境为 exe 所在目录）。"""
    return get_project_root().resolve()


def is_program_directory(path) -> bool:
    """判断路径是否指向程序自身所在目录。

    该目录里存放着程序、配置和运行日志，不能被当成任务源目录处理
    （否则运行期锁文件/中间文件会直接落在程序目录里）。
    """
    if not path:
        return False
    try:
        candidate = Path(str(path)).expanduser().resolve()
    except (OSError, RuntimeError):
        return False
    return os.path.normcase(str(candidate)) == os.path.normcase(
        str(get_program_dir()))


def get_resources_dir() -> Path:
    """获取资源目录"""
    if getattr(sys, "frozen", False):
        # 打包环境：exe同级目录下的 resources
        base = Path(sys.executable).parent

        # 尝试多个可能的路径
        possible_paths = [
            base / "resources",
            base / "_internal" / "resources",
            base / "src" / "resources",
        ]

        for path in possible_paths:
            if path.exists():
                return path

        # 如果都不存在，返回默认路径
        return base / "resources"
    else:
        return get_project_root() / "src" / "resources"


def get_configs_dir() -> Path:
    """获取配置文件目录。

    开发环境使用源码资源目录；冻结版本将可变配置放在 exe 旁，
    避免发布更新覆盖用户数据。
    """
    if getattr(sys, "frozen", False):
        config_dir = Path(sys.executable).parent / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        _migrate_legacy_configs(config_dir)
    else:
        config_dir = get_resources_dir() / "configs"
    config_dir.mkdir(parents=True, exist_ok=True)
    _migrate_legacy_config_layout(config_dir)
    return config_dir


def _migrate_legacy_config_layout(config_dir: Path) -> None:
    """Move known legacy config files into the flat configuration directory."""
    migrations = (
        (config_dir / "_tasks.json", config_dir / "tasks.json"),
        (config_dir / "_tasks.json.bak", config_dir / "tasks.json.bak"),
        (config_dir / "_modules.json", config_dir / "modules.json"),
        (config_dir / "_modules.json.bak", config_dir / "modules.json.bak"),
        (config_dir / "tasks" / "_groups.json", config_dir / "groups.json"),
        (config_dir / "tasks" / "_groups.json.bak",
         config_dir / "groups.json.bak"),
        (config_dir / "tasks" / "_loop_state.json",
         config_dir / "loop_state.json"),
        (config_dir / "tasks" / "_loop_state.json.bak",
         config_dir / "loop_state.json.bak"),
        (config_dir / "tasks" / "_loop_states.json",
         config_dir / "loop_state.json"),
        (config_dir / "tasks" / "_loop_states.json.bak",
         config_dir / "loop_state.json.bak"),
        (config_dir / "_loop_states.json", config_dir / "loop_state.json"),
        (config_dir / "_loop_states.json.bak",
         config_dir / "loop_state.json.bak"),
        (config_dir / "_groups.json", config_dir / "groups.json"),
        (config_dir / "_groups.json.bak", config_dir / "groups.json.bak"),
        (config_dir / "_loop_state.json", config_dir / "loop_state.json"),
        (config_dir / "_loop_state.json.bak",
         config_dir / "loop_state.json.bak"),
        (config_dir / "modules" / "_statistics.json",
         config_dir / "statistics.json"),
        (config_dir / "modules" / "_statistics.json.bak",
         config_dir / "statistics.json.bak"),
        (config_dir / "modules" / "_statustics.json",
         config_dir / "statistics.json"),
        (config_dir / "modules" / "_statustics.json.bak",
         config_dir / "statistics.json.bak"),
        (config_dir / "_statistics.json", config_dir / "statistics.json"),
        (config_dir / "_statistics.json.bak",
         config_dir / "statistics.json.bak"),
        (config_dir / "_statustics.json", config_dir / "statistics.json"),
        (config_dir / "_statustics.json.bak",
         config_dir / "statistics.json.bak"),
    )
    for source, target in migrations:
        if source.exists() and not target.exists():
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), str(target))
            except OSError:
                _logger.warning("旧配置迁移失败 %s -> %s", source, target,
                                exc_info=True)

    old_versions = config_dir / "tasks" / "OldVersion"
    if old_versions.exists() and not (config_dir / "OldVersion").exists():
        try:
            shutil.move(str(old_versions), str(config_dir / "OldVersion"))
        except OSError:
            _logger.warning("旧任务配置备份目录迁移失败: %s", old_versions,
                            exc_info=True)

    for legacy_dir in (config_dir / "tasks", config_dir / "modules"):
        try:
            legacy_dir.rmdir()
        except OSError:
            pass


def _migrate_legacy_configs(config_dir: Path) -> None:
    """Copy configs from the packaged resource locations once."""
    migration_marker = config_dir / ".legacy-config-migrated"
    if migration_marker.exists():
        return

    executable_dir = Path(sys.executable).parent
    legacy_dirs = (
        executable_dir / "resources" / "configs",
        executable_dir / "_internal" / "resources" / "configs",
        executable_dir / "src" / "resources" / "configs",
    )
    for legacy_dir in legacy_dirs:
        if legacy_dir.is_dir():
            shutil.copytree(legacy_dir, config_dir, dirs_exist_ok=True)
            break

    migration_marker.touch()


def get_config_path(filename: str) -> Path:
    """
    获取配置文件路径
    
    Args:
        filename: 配置文件名 (如 "machines.yaml")
        
    Returns:
        Path: 完整路径
    """
    config_dir = get_configs_dir()
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / filename


def get_tasks_dir() -> Path:
    """获取配置根目录；任务集合保存为 config/tasks.json。"""
    return get_configs_dir()


def get_legacy_tasks_dir() -> Path:
    """Return the former config/tasks directory without creating it."""
    return get_configs_dir() / "tasks"


def get_icons_dir() -> Path:
    """获取图标目录"""
    icons_dir = get_resources_dir() / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    return icons_dir


def get_locales_dir() -> Path:
    """获取语言文件目录"""
    locales_dir = get_resources_dir() / "locales"
    locales_dir.mkdir(parents=True, exist_ok=True)
    return locales_dir


def get_logs_dir() -> Path:
    """获取日志根目录 (Logs/)"""
    custom_dir = _read_log_save_dir_from_settings()
    if custom_dir:
        logs_dir = Path(custom_dir)
    else:
        logs_dir = get_project_root() / "Logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def _read_log_save_dir_from_settings() -> str:
    """从 settings.json 读取自定义日志目录（为空表示默认）。"""
    try:
        import json
        settings_path = get_config_path("settings.json")
        if settings_path.exists():
            data = json.loads(settings_path.read_text(encoding="utf-8"))
            val = (data.get('log_save_dir') or '').strip()
            return val
    except Exception:
        pass
    return ""


def get_app_log_file() -> Path:
    """获取按年月日归档并带启动时间戳的应用日志文件路径。"""
    from .constants import DATE_FORMAT, LOG_DIR_APP, LOG_FILE_APP
    timestamp_ns = time.time_ns()
    now = time.localtime(timestamp_ns / 1_000_000_000)
    date_stamp = time.strftime(DATE_FORMAT, now)
    time_stamp = time.strftime("%H%M%S", now)
    log_dir = get_log_date_dir(LOG_DIR_APP, timestamp_ns)
    return log_dir / f"{LOG_FILE_APP}_{date_stamp}_{time_stamp}.log"


def get_log_date_dir(log_type: str,
                     timestamp_ns: Optional[int] = None) -> Path:
    """获取指定日志类别的年月日归档目录。"""
    if timestamp_ns is None:
        timestamp_ns = time.time_ns()
    now = time.localtime(timestamp_ns / 1_000_000_000)
    day_dir = (get_logs_dir() / log_type / time.strftime("%Y", now) /
               time.strftime("%m", now) / time.strftime("%d", now))
    day_dir.mkdir(parents=True, exist_ok=True)
    return day_dir


def get_tasks_log_dir() -> Path:
    """获取任务日志目录 (Logs/Tasks/)"""
    from .constants import LOG_DIR_TASKS
    tasks_dir = get_logs_dir() / LOG_DIR_TASKS
    tasks_dir.mkdir(parents=True, exist_ok=True)
    return tasks_dir


def get_task_log_dir(task_name: str) -> Path:
    """获取指定任务的日志目录 (Logs/Tasks/任务名/)"""
    safe_name = task_name.replace('/', '_').replace('\\',
                                                    '_').replace(':', '_')
    task_dir = get_tasks_log_dir() / safe_name
    task_dir.mkdir(parents=True, exist_ok=True)
    return task_dir


def get_task_log_file(task_name: str, log_dir: Optional[str] = None) -> Path:
    """获取指定任务的日志文件路径，按年月日分目录并追加时间戳。"""
    from .constants import DATE_FORMAT
    safe_name = task_name.replace('/', '_').replace('\\',
                                                    '_').replace(':', '_')
    timestamp_ns = time.time_ns()
    now = time.localtime(timestamp_ns / 1_000_000_000)
    year = time.strftime("%Y", now)
    month = time.strftime("%m", now)
    day = time.strftime("%d", now)
    date_stamp = time.strftime(DATE_FORMAT, now)
    time_stamp = time.strftime("%H-%M-%S", now)
    microseconds = (timestamp_ns % 1_000_000_000) // 1_000
    fname = (f"{safe_name}_{date_stamp}_{time_stamp}-"
             f"{microseconds:06d}.log")
    task_dir = Path(log_dir) if log_dir else get_task_log_dir(task_name)
    day_dir = task_dir / year / month / day
    day_dir.mkdir(parents=True, exist_ok=True)
    return day_dir / fname


def get_temp_dir() -> Path:
    """获取临时目录"""
    temp_dir = get_project_root() / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


def ensure_dir(path: Path) -> Path:
    """确保目录存在"""
    path.mkdir(parents=True, exist_ok=True)
    return path


def find_file(filename: str,
              search_dirs: list | None = None) -> Optional[Path]:
    """
    在多个目录中查找文件
    
    Args:
        filename: 文件名
        search_dirs: 搜索目录列表
        
    Returns:
        Optional[Path]: 文件路径，未找到返回 None
    """
    if search_dirs is None:
        search_dirs = [
            get_configs_dir(),
            get_resources_dir(),
            get_project_root(),
            Path.cwd(),
        ]

    for directory in search_dirs:
        file_path = directory / filename
        if file_path.exists():
            return file_path

    return None


# 常用配置文件路径
MACHINES_CONFIG_PATH = get_config_path("machines.yaml")
TASKS_CONFIG_PATH = get_config_path("tasks.yaml")
SETTINGS_CONFIG_PATH = get_config_path("settings.json")

# Task state files are stored in the config root.
TASKS_DIR = get_tasks_dir()
LOOP_STATE_PATH = get_config_path("loop_state.json")
GROUPS_PATH = get_config_path("groups.json")
