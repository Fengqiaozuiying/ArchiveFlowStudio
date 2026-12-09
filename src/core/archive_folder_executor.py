# src/core/archive_folder_executor.py
"""执行单个文件夹内的模块执行流程。"""

import time
from typing import Any, Optional, Protocol, Sequence, Tuple

from ..models.task import TaskConfig
from .archive_file_traversal import LogFolderDir
from .control_event import ControlEvent
from .core_Modules import ModuleDefinition
from .module_dependency_resolver import ModuleDependencyResolver
from .errors import ArchiveInterruptedError


class ModuleExecutionHost(Protocol):
    task_config: TaskConfig
    module_context: Any
    control: ControlEvent
    _debug: bool

    def _check_interrupted(self) -> bool:
        ...

    def _notify_aborted_remaining(self,
                                  enabled_modules: Sequence[ModuleDefinition]):
        ...

    def _notify_folder_status(self,
                              folder_index: int,
                              module_name: str,
                              display_name: str,
                              action: str,
                              extra: Optional[dict] = None):
        ...

    def _mark_finished(self,
                       folder_idx: int,
                       module_name: str,
                       report_progress: bool = True):
        ...

    def _flush_locker(self, updates: str):
        ...

    def _logInfo(self, msg: str, app: bool = False):
        ...

    def _logDebug(self, msg: str):
        ...

    def _logError(self, msg: str):
        ...

    def _reset_current_module_progress(self):
        ...

    def _mtr(self, key: str) -> str:
        ...


class ArchiveFolderExecutor:
    """执行一个文件夹的有序模块链并报告中断或失败状态。"""

    def __init__(self, host: ModuleExecutionHost,
                 dependency_resolver: ModuleDependencyResolver):
        self._host = host
        self._dependency_resolver = dependency_resolver

    def execute_folder(
            self, folder: LogFolderDir, folder_idx: int,
            enabled_modules: Sequence[ModuleDefinition]) -> Tuple[bool, bool]:
        """返回 (folder_fully_done, interrupted)。"""
        folder_fully_done = True
        host = self._host

        for module in enabled_modules:
            if host._check_interrupted():
                host._notify_aborted_remaining(enabled_modules)
                return False, True

            settings = host.task_config.module_settings(module.name) \
                or module.defaults
            skip, reason = self._dependency_resolver.should_skip(
                folder, module, settings, enabled_modules)
            if host._debug:
                host._logDebug(
                    f"Check Module [{module.name}] skip condition — "
                    f"skip={skip}, reason={reason!r}")
            if skip:
                host._logInfo(host._mtr('ModuleSkip') % (module.name, reason))
                host._notify_folder_status(folder_idx, module.name,
                                           module.display_name, "skip",
                                           {"reason": reason})
                folder.set_module_status(module.name,
                                         success=False,
                                         completion=0.0,
                                         all_done=False,
                                         error_message=reason,
                                         execution_finished=False)
                folder_fully_done = False
                host._mark_finished(folder_idx, module.name)
                continue

            host._flush_locker(f"{module.name}  ⋙  ")
            host.module_context._current_module = module.name
            host._reset_current_module_progress()
            if host._debug:
                host._logDebug(f"Start module [{module.name}] — "
                               f"folder={folder.orig_path}")

            host._notify_folder_status(folder_idx, module.name,
                                       module.display_name, "start")
            module_error: Optional[str] = None
            module_started_at = time.time()
            try:
                module.execute(folder, host, settings)
                host.module_context.tick_done()
                host.module_context.status(host._mtr('ModuleDone') %
                                           module.name,
                                           color="#27ae60")
            except ArchiveInterruptedError:
                host.module_context._current_module = None
                host._notify_folder_status(folder_idx, module.name,
                                           module.display_name, "aborted")
                host._mark_finished(folder_idx,
                                    module.name,
                                    report_progress=False)
                host._notify_aborted_remaining(enabled_modules)
                return False, True
            except Exception as exc:
                module_error = f"{type(exc).__name__}: {exc}"
                host._logError(
                    host._mtr('ModuleError') % (module.name, module_error))

            if host._debug:
                elapsed = time.time() - module_started_at
                host._logDebug(f"Module [{module.name}] completed — "
                               f"took {elapsed:.1f}s, error={module_error!r}")

            host.module_context._current_module = None
            if host._check_interrupted():
                host._notify_folder_status(folder_idx, module.name,
                                           module.display_name, "aborted")
                host._mark_finished(folder_idx,
                                    module.name,
                                    report_progress=False)
                host._notify_aborted_remaining(enabled_modules)
                return False, True

            if module_error:
                host._notify_folder_status(folder_idx, module.name,
                                           module.display_name, "fail",
                                           {"error_message": module_error})
                folder.set_module_status(module.name,
                                         success=False,
                                         completion=0.0,
                                         all_done=False,
                                         error_message=module_error)
                folder_fully_done = False
                if settings.get("on_failure", "continue") == "skip_file":
                    host._logInfo(host._mtr('ModuleErrorSkip') % module.name)
                    for remaining in enabled_modules[enabled_modules.
                                                     index(module) + 1:]:
                        host._notify_folder_status(
                            folder_idx, remaining.name, remaining.display_name,
                            "skip_on_failure", {
                                "reason":
                                host._mtr('ModuleSkipReason') % module.name
                            })
                        folder.set_module_status(
                            remaining.name,
                            success=False,
                            completion=0.0,
                            all_done=False,
                            error_message=host._mtr('ModuleSkipStatus'),
                            execution_finished=False)
                        host._mark_finished(folder_idx, remaining.name)
                    folder_fully_done = False
                    host._mark_finished(folder_idx, module.name)
                    break
            else:
                module_status = folder.module_status.get(module.name)
                if module_status and module_status.get(
                        "skipped_due_to_time", False):
                    host._notify_folder_status(
                        folder_idx, module.name, module.display_name,
                        "skip", {
                            "error_message":
                            module_status.get("error_message", "")
                        })
                    folder_fully_done = False
                elif module_status and not module_status.get(
                        "success", True):
                    host._notify_folder_status(
                        folder_idx, module.name, module.display_name, "fail", {
                            "error_message": module_status.get(
                                "error_message", "")
                        })
                    host._flush_locker("⚠︎")
                else:
                    host._notify_folder_status(folder_idx, module.name,
                                               module.display_name, "done")
                    if module.name not in folder.module_status:
                        folder.set_module_status(module.name,
                                                 success=True,
                                                 completion=100.0,
                                                 all_done=True)
                    elif module_status and not module_status.get(
                            "all_done", True):
                        folder_fully_done = False
                    host._flush_locker("✅")

            host._mark_finished(folder_idx, module.name)
            if host.control.should_break_for_pause:
                if not host.control.wait_resume():
                    host._notify_folder_status(folder_idx, module.name,
                                               module.display_name, "aborted")
                    host._notify_aborted_remaining(enabled_modules)
                    return False, True

        return folder_fully_done, False
