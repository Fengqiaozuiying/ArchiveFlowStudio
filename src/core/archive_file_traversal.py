# src/core/archive_file_traversal.py
"""归档任务的文件夹扫描与空目录清理。"""

import os
import shutil
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ..models.task import TaskConfig


class LogFolderDir:
    """日志文件夹及其模块处理状态。"""

    def __init__(self, directory: Path, relative_path: List[str]):
        self.new_name = '_'.join(relative_path)
        self.directory = directory
        self.relative_path = relative_path
        self.orig_path = os.path.join(directory, *relative_path)
        self.m_time = os.stat(self.orig_path).st_mtime
        self.module_status: Dict[str, Dict[str, Any]] = {}

    def set_module_status(self,
                          module_name: str,
                          *,
                          success: bool = True,
                          completion: float = 100.0,
                          all_done: bool = True,
                          all_processed: Optional[bool] = None,
                          skipped_due_to_time: bool = False,
                          error_message: str = "",
                          execution_finished: bool = True):
        """记录某个模块对本文件夹的处理结果。"""
        self.module_status[module_name] = {
            "success": bool(success),
            "completion": float(completion),
            "all_done": bool(all_done),
            "all_processed": bool(all_done if all_processed is None else
                                  all_processed),
            "skipped_due_to_time": bool(skipped_due_to_time),
            "error_message": error_message,
            "completed_at": time.time() if execution_finished else None,
        }

    def get_module_status(self, module_name: str) -> Dict[str, Any]:
        """获取某模块的状态。未设置默认返回成功、100%、全部完成。"""
        return self.module_status.get(
            module_name, {
                "success": True,
                "completion": 100.0,
                "all_done": True,
                "all_processed": True,
                "skipped_due_to_time": False,
                "error_message": "",
                "completed_at": None,
            })

    def module_success(self, module_name: str) -> bool:
        return self.get_module_status(module_name)["success"]

    def module_completion(self, module_name: str) -> float:
        return self.get_module_status(module_name)["completion"]

    def module_all_done(self, module_name: str) -> bool:
        return self.get_module_status(module_name)["all_done"]

    def module_all_processed(self, module_name: str) -> bool:
        return self.get_module_status(module_name)["all_processed"]

    def module_completed_at(self, module_name: str) -> Optional[float]:
        return self.get_module_status(module_name).get("completed_at")


class ArchiveFileTraversal:
    """负责枚举待处理文件夹及清理空目录。"""

    def __init__(self, task_config: TaskConfig, check_started: Callable[[],
                                                                        None],
                 is_interrupted: Callable[[], bool], log_info: Callable[[str],
                                                                        None]):
        self._directory = Path(task_config.directory)
        self._list_depth = task_config.list_depth
        self._max_scan_folders = task_config.max_scan_folders
        self._exclude_empty_folders = task_config.exclude_empty_folders
        self._scan_blacklist = task_config.scan_blacklist
        if self._max_scan_folders < 1:
            raise ValueError("max_scan_folders 必须大于 0")
        self.scan_limit_reached = False
        self._cleanup_depth = task_config.cleanup_depth
        self._check_started = check_started
        self._is_interrupted = is_interrupted
        self._log_info = log_info

    def get_all_folders(self,
                        working_dir: str = "",
                        rel_path: Optional[List[str]] = None,
                        depth: int = 1) -> List[LogFolderDir]:
        if rel_path is None:
            rel_path = []
        folder_list = []

        def scan(base_dir: str, current_rel_path: List[str],
                 current_depth: int) -> bool:
            if current_depth > self._list_depth:
                return False

            folders = sorted(os.listdir(base_dir))
            for folder in folders:
                if folder in self._scan_blacklist:
                    continue
                relative_path = current_rel_path + [folder]
                folder_path = os.path.join(base_dir, folder)
                if os.path.isfile(folder_path):
                    continue
                if current_depth < self._list_depth:
                    if scan(folder_path, relative_path, current_depth + 1):
                        return True
                    continue

                if self._exclude_empty_folders and not os.listdir(folder_path):
                    continue
                if len(folder_list) >= self._max_scan_folders:
                    self.scan_limit_reached = True
                    return True
                folder_list.append(LogFolderDir(self._directory,
                                                relative_path))

            return False

        base_dir = working_dir if depth > 1 else str(self._directory)
        self.scan_limit_reached = False
        scan(base_dir, rel_path, depth)

        return folder_list

    def remove_empty(self,
                     working_dir: str = "",
                     rel_path: Optional[List[str]] = None,
                     depth: int = 1,
                     cleanup_depth: Optional[int] = None,
                     blacklist: Optional[List[str]] = None):
        self._check_started()
        if rel_path is None:
            rel_path = []
        if blacklist is None:
            blacklist = []
        if cleanup_depth is None:
            cleanup_depth = self._cleanup_depth

        if depth > self._list_depth:
            return

        base_dir = working_dir if depth > 1 else str(self._directory)
        try:
            folders = sorted(os.listdir(base_dir))
        except OSError:
            return

        for folder in folders:
            if self._is_interrupted():
                return
            if folder in blacklist:
                continue

            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(base_dir, folder)
            if os.path.isfile(root_add_folder):
                continue

            if depth <= self._list_depth:
                self.remove_empty(root_add_folder, re_path_add, depth + 1,
                                  cleanup_depth, blacklist)
                full_path = os.path.join(str(self._directory), *re_path_add)

                if depth > cleanup_depth and os.path.exists(full_path) \
                        and not os.listdir(full_path):
                    retry_count = 0
                    while retry_count < 3:
                        try:
                            shutil.rmtree(full_path)
                            self._log_info(f"[Remove] {full_path}")
                            break
                        except Exception:
                            retry_count += 1
                            time.sleep(1)
