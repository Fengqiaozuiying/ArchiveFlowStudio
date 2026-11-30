# src/core/archive_manager.py
"""
核心管理器 - 整合所有功能的主类

LogArchiveManager 接受唯一的运行时配置对象 TaskConfig。
模块级参数从 task_config.modules[模块名] 里取。
"""

import os
import sys
import time
import logging
import threading
from pathlib import Path
from typing import Optional, Dict, Any

from ..utils.module_translator import module_translation as m_tr
from ..utils.logger import timed
from ..utils.path_utils import is_program_directory
from ..models.task import TaskConfig
from .archive_lock import ArchiveDirectoryLock
from .archive_file_traversal import ArchiveFileTraversal
from .archive_folder_executor import ArchiveFolderExecutor
from .module_dependency_resolver import ModuleDependencyResolver
from .module_context import ModuleContext
from .core_Modules import ModuleRegistry


def _set_windows_console_title(title: str, logger: logging.Logger) -> None:
    import ctypes

    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        set_console_title = kernel32.SetConsoleTitleW
        set_console_title.argtypes = [ctypes.c_wchar_p]
        set_console_title.restype = ctypes.c_int
        if not set_console_title(title):
            logger.warning("设置控制台标题失败，Windows 错误码: %s",
                           ctypes.get_last_error())
    except OSError as exc:
        logger.warning("设置控制台标题失败: %s", exc)


def _show_blocking_notice(title: str, text: str) -> None:
    """非 GUI 模式下的阻塞提示。

    有 Qt 应用实例时用 QMessageBox 弹窗；纯命令行/无 Qt 环境下退化为
    stderr 输出。原先这里用的是 tkinter.messagebox，仅为两处提示就要把
    tcl/tk 一并打进安装包（约 7MB），故改为不依赖 tkinter 的实现。
    """
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is not None:
            QMessageBox.warning(None, title, text)
            return
    except Exception:
        pass

    try:
        if sys.stderr is not None:
            sys.stderr.write(f"[{title}] {text}\n")
    except Exception:
        pass


ARCHIVE_MANAGER_TRANSLATIONS = {
    "Start": "开始阶段",
    "Handler": "处理阶段",
    "End": "结束阶段",
    "HandleFolders": "待处理 %d 个文件夹",
    "EnabledModules": "启用模块",
    "DisabledModules": "禁用模块",
    "FolderList": "待处理文件夹列表",
    "Lock_File": ".processinglock.By_Yingest.txt",
    "Lock_Content":
    "This folder is being processed by ArchiveFlow Studio.\nPlease do not modify or delete files in this folder.\nIf you see this message and the program is not running,\nyou can safely delete this file.",
    "CleanEmpty": "开始清理空文件夹",
    "LockConflictErr": "锁文件冲突，另一行程进行中, 请在其完成后重试！",
    "SrcDirInvalid": "源目录无效，无法创建锁文件",
    "SrcDirIsProgramDir": "源目录不能是程序所在目录，请选择真实的日志目录",
    "NoFolder": "完成扫描：无待处理文件夹！",
    "ScanFolderLimit": "扫描文件夹数量超过上限 %d，已提前结束扫描",
    "ModuleDone": "模块[%s]执行完成",
    "ModuleSkip": "跳过模块[%s]: %s",
    "ModuleError": "模块[%s]执行错误: %s",
    "ModuleErrorSkip": "⏹️  模块 [%s]执行失败, 配置为跳过该文件,跳过剩余模块",
    "ModuleSkipReason": "前置模块[%s]执行失败",
    "ModuleSkipStatus": "前置模块执行失败",
    "MaxRuntime": "已达到单次运行时间上限 %ds，停止本次运行",
    "SLIDone": "--> Archive Tools:运行结束!",
    "LogA_Interrupt": "收到键盘终止信号，程序结束！",
    "LogA_DoneIssue": "清理压缩结束，但发生了一些错误！",
    "LogA_DoneWait": ">>> 窗口将在%s秒后关闭...",
    "LogF_tarExist": "重命名目标文件夹:'%s' 存在,\n 请重命名或将其删除后点击确认",
    "LogF_DelStart": "开始删除文件夹: '%s' 。。。",
    "LogF_DelErr": "压缩已完成, 但是无法删除:\n'%s'.",
}

m_tr.register_module_translations('ArchiveManager',
                                  ARCHIVE_MANAGER_TRANSLATIONS)


class LogArchiveManager:
    """核心归档管理器"""

    def __init__(self,
                 task_config: TaskConfig,
                 progress_callback=None,
                 module_context: Optional[ModuleContext] = None,
                 folder_status_callback=None,
                 control=None):
        """
        Args:
            task_config: 已构建好的任务配置
            progress_callback: 进度回调 (current, total)
            module_context: 模块执行上下文。传 None 时自动创建 CLI 版。
            folder_status_callback: 文件夹模块状态回调 (folder_index, module_name, display_name, action, extra)
                action: "start" / "done" / "fail" / "skip"
                extra: dict, 可选的附加信息 (error_message 等)
            control: ControlEvent 统一控制对象 (推荐)。传 None 时内部创建空壳。
        """
        self.started = False
        from .control_event import ControlEvent
        self.control = control if control is not None else ControlEvent()
        self.progress_callback = progress_callback
        self.folder_status_callback = folder_status_callback
        self._progress_current = 0
        self._progress_total = 0
        self._current_module_progress = 0.0
        self._finished_pairs: set = set()
        self._state_lock = threading.RLock()

        self.task_config = task_config

        self._list_depth = task_config.list_depth
        self._directory = Path(task_config.directory)
        self._debug = task_config.debug

        # ---- 日志 ----
        logger_name = (f"ArchiveManager.{task_config.task_id}"
                       if task_config.task_id else "ArchiveManager")
        self.logger = logging.getLogger(logger_name)
        self.logger.propagate = False

        # ---- 模块上下文 (tick / log / tr / progress) ----
        self.module_context = module_context or ModuleContext(
            self.logger, backend='cli', debug=self._debug)
        if self.module_context.logger is None:
            self.module_context.logger = self.logger
        self.module_context.debug = self._debug

        # 控制台标题
        if sys.platform == 'win32' and self.module_context.backend == 'cli':
            title = f"ArchiveFlow Studio - {task_config.task_name} - {task_config.directory}"
            _set_windows_console_title(title, self.logger)

        self.lockTXT = ""
        self._source_dir_error = ""
        self._resolved_source_dir: Optional[Path] = None
        raw_directory = str(task_config.directory or "").strip()
        if raw_directory:
            candidate = Path(os.path.abspath(
                os.path.expanduser(raw_directory)))
            if is_program_directory(candidate):
                self._source_dir_error = self._mtr('SrcDirIsProgramDir')
            elif candidate.is_dir():
                self._resolved_source_dir = candidate
                self.lockTXT = str(candidate / self._mtr('Lock_File'))
            else:
                self._source_dir_error = f"目录不存在: {candidate}"
        else:
            self._source_dir_error = "任务未配置源目录"
        self._directory_lock = ArchiveDirectoryLock(
            self.lockTXT, lambda: self._mtr('Lock_Content'))
        self._file_traversal = ArchiveFileTraversal(
            task_config,
            check_started=self._check_started,
            is_interrupted=self._check_interrupted,
            log_info=lambda message: self._logInfo(message),
        )
        self._folder_executor = ArchiveFolderExecutor(
            self, ModuleDependencyResolver())

    # ==================================================================
    # context manager
    # ==================================================================

    def __enter__(self):
        is_gui = (hasattr(self, 'module_context') and self.module_context
                  and getattr(self.module_context, 'backend', None) == 'gui')
        self.category = 'Manager'

        if not self.lockTXT:
            # 源目录无效时不创建锁文件, 也不遍历目录
            detail = f"{self._mtr('SrcDirInvalid')}: {self._source_dir_error}"
            self._logError(detail, app=True)
            if not is_gui:
                _show_blocking_notice("⚠︎", detail)
                sys.exit(2)
            self.started = False
            self.folder_list = []
            self.folder_len = 0
            return self

        fd = self._directory_lock.acquire()
        if fd is None:
            if not is_gui:
                _show_blocking_notice("⚠︎", self._mtr('LockConflictErr'))
            self._logWarn(self._mtr('LockConflictErr'))
            self._logAppError(
                f"{self._mtr('LockConflictErr')}: {self._directory}")
            if not is_gui:
                sys.exit(2)
            else:
                self.started = False
                self.folder_list = []
                self.folder_len = 0
                return self

        self._logAppInfo(self._mtr('CLStart'))
        self.locker = fd

        self.folder_list = self._file_traversal.get_all_folders()
        self.folder_len = len(self.folder_list)
        if self._file_traversal.scan_limit_reached:
            message = (self._mtr('ScanFolderLimit') %
                       self.task_config.max_scan_folders)
            self._logWarn(message, True)
        if self.folder_len == 0:
            self._logInfo(self._mtr('NoFolder'), True)
            self._directory_lock.release(self.locker)
        else:
            self.started = True

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.category = 'Manager'
        try:
            if hasattr(self, 'module_context') and self.module_context:
                self.module_context.tick_done()
        except Exception:
            pass

        if self.started:
            self._directory_lock.release(self.locker)

        if exc_type is None:
            self._logAppInfo(self._mtr('CLDone'))
        elif exc_type == KeyboardInterrupt or self.control.is_stopped:
            self._logAppWarn(self._mtr('CLInterrupt'))
        else:
            self._logAppInfo(self._mtr('CLDoneIssue'))

    # ==================================================================
    # Translate
    # ==================================================================
    def _mtr(self, key: str) -> str:
        """
        翻译 key → 当前语言下的字符串。

        自动补全模块前缀:
            self._mtr('Skip')              → 等价于 m_tr['File_Handler.Skip']
            self._mtr('ArchiveManager.X')  → key 已含 '.' 时原样使用

        优先使用 self._mtr('...') 而非直接 m_tr['ModuleName.xxx'],
        这样模块内部只需写短 key, 模块名由 _current_module 自动推断。
        """
        if '.' in key:
            return m_tr[key]
        return m_tr[f"ArchiveManager.{key}"]

    # ==================================================================
    # logger
    # ==================================================================

    # archive Manager 本身log
    def _logInfo(self, msg: str, app: bool = False):
        self.logger.info(msg, extra={'category': self.category})
        if app:
            self._logAppInfo(msg)

    def _logWarn(self, msg: str, app: bool = False):
        self.logger.warning(msg, extra={'category': self.category})
        if app:
            self._logAppWarn(msg)

    def _logDebug(self, msg: str, app: bool = False):
        self.logger.debug(msg, extra={'category': self.category})
        if app:
            self._logAppDebug(msg)

    def _logError(self, msg: str, app: bool = False):
        self.logger.error(msg, extra={'category': self.category})
        if app:
            self._logAppError(msg)

    # app logger
    def _logAppInfo(self, msg: str):
        logging.getLogger().info(
            f"[Tasks] [{self.task_config.task_name}] {msg}")

    def _logAppWarn(self, msg: str):
        logging.getLogger().warning(
            f"[Tasks] [{self.task_config.task_name}] {msg}")

    def _logAppDebug(self, msg: str):
        logging.getLogger().debug(
            f"[Tasks] [{self.task_config.task_name}] {msg}")

    def _logAppError(self, msg: str):
        logging.getLogger().error(
            f"[Tasks] [{self.task_config.task_name}] {msg}")

    # ==================================================================
    # helpers
    # ==================================================================

    def _check_started(self):
        if not self.started:
            raise ValueError("LogArchiveManager 尚未启动")

    def _flush_locker(self, updates: str):
        self._check_started()
        if updates == "✅":
            self.locker.write(updates)
        elif "Ongoing........." in updates or "Done." in updates:
            self.locker.write("\n" + updates)
        else:
            updates = f"\n{time.strftime('[%H:%M:%S]', time.localtime())} {updates}"
            self.locker.write(updates)
        self.locker.flush()

    def _check_interrupted(self) -> bool:
        return self.control.is_stopped

    def _notify_aborted_remaining(self, enabled_modules):
        if not self.folder_status_callback:
            return
        with self._state_lock:
            finished = set(self._finished_pairs)
        module_list = list(enabled_modules)
        for f_idx in range(1, self.folder_len + 1):
            for m in module_list:
                if (f_idx, m.name) in finished:
                    continue
                self._notify_folder_status(f_idx, m.name, m.display_name,
                                           "skip_after_interrupt")

    def report_module_progress(self, pct: float):
        """模块内部进度汇报 — pct 为该模块自身完成度 0~100。"""
        pct = max(0.0, min(100.0, float(pct)))
        with self._state_lock:
            self._current_module_progress = pct
            current = self._progress_current + pct / 100.0
            total = self._progress_total
        if self.progress_callback and total > 0:
            self.progress_callback(current, total)

    def _mark_finished(self,
                       folder_idx: int,
                       module_name: str,
                       report_progress: bool = True):
        current: int = 0
        total: int = 0
        with self._state_lock:
            self._finished_pairs.add((folder_idx, module_name))
            if report_progress:
                self._progress_current += 1
                current = self._progress_current
                total = self._progress_total
        if report_progress and self.progress_callback:
            self.progress_callback(current, total)

    def _reset_current_module_progress(self):
        with self._state_lock:
            self._current_module_progress = 0.0

    def _notify_folder_status(self,
                              folder_index: int,
                              module_name: str,
                              display_name: str,
                              action: str,
                              extra: Optional[Dict[str, Any]] = None):
        """安全地调用 folder_status_callback, 异常只打 warning"""
        if self.folder_status_callback is None:
            return
        try:
            self.folder_status_callback(folder_index, module_name,
                                        display_name, action, extra or {})
        except Exception as exc:
            self._logWarn(f"folder_status_callback 调用失败: {exc}")

    # ==================================================================
    # main entry
    # ==================================================================

    def run(self):
        self.category = "Starting"
        pre_fix = "=" * 20
        banner = pre_fix + " " + self._mtr('Start') + " " + pre_fix
        self.logger.info(banner)
        self._logAppInfo(banner)
        if not self.started:
            return
        # log分隔符
        registry = ModuleRegistry()
        registry.discover()
        module_order = self.task_config.module_order or None
        modules = registry.modules(module_order)

        enabled_modules = [
            m for m in modules if self.task_config.is_module_enabled(m.name)
        ]
        disabled_modules = [
            m for m in modules
            if not self.task_config.is_module_enabled(m.name)
        ]

        max_runtime = getattr(self.task_config, 'max_runtime_seconds', 0)

        with self._state_lock:
            self._progress_current = 0
            self._progress_total = self.folder_len * len(enabled_modules)
            self._current_module_progress = 0.0
            self._finished_pairs.clear()
        self._folders_done = 0
        self._folders_fully_done = 0
        _run_start = time.time()

        self._logInfo(f"📂 {self._mtr('HandleFolders') % self.folder_len}",
                      True)
        if enabled_modules:
            self._logInfo(
                f"🟢 {self._mtr('EnabledModules')} {', '.join(m.display_name for m in enabled_modules)}"
            )
        if disabled_modules:
            self._logInfo(
                f"⚪ {self._mtr('DisabledModules')} {', '.join(m.display_name for m in disabled_modules)}"
            )
        if enabled_modules:
            if self.folder_list:
                self._logInfo(f"{self._mtr('FolderList')}:", True)
                for i, folder in enumerate(self.folder_list):
                    line = f"     [{i + 1}/{len(self.folder_list)}] {folder.orig_path}"
                    self.logger.info(line)
                    self._logAppInfo(line)

            self.category = "Handling"
            hdr = f"{pre_fix} {self._mtr('Handler')} {pre_fix}"
            self.logger.info(hdr)
            self._logAppInfo(hdr)
            count = 0
            processed = set()
            next_seq = 1
            while count < self.folder_len:
                if self._check_interrupted():
                    break

                # 1) 优先处理队列优先于顺序游标
                folder_idx = None
                while True:
                    pidx = self.control.pop_next_priority()
                    if pidx is None:
                        break
                    if 1 <= pidx <= self.folder_len and pidx not in processed:
                        folder_idx = pidx
                        break

                # 2) 没有可优先处理的文件夹时, 按顺序取下一个未处理的
                if folder_idx is None:
                    while next_seq <= self.folder_len and next_seq in processed:
                        next_seq += 1
                    if next_seq > self.folder_len:
                        break
                    folder_idx = next_seq
                    next_seq += 1

                processed.add(folder_idx)
                folder = self.folder_list[folder_idx - 1]
                count += 1

                # 处理前暂停：运行到该文件夹后程序暂停
                if self.control.is_folder_pause_before(folder_idx):
                    self.control.cancel_folder_pause_before(folder_idx)
                    self._logInfo(
                        f"⏸️  处理前暂停: [{folder_idx}/{self.folder_len}] {folder.orig_path}",
                        True)
                    self.control.request_pause()
                    self._notify_folder_status(folder_idx, "", "",
                                               "folder_pause_before", {})
                    if not self.control.wait_resume():
                        self._notify_aborted_remaining(enabled_modules)
                        return

                # 此次跳过：该文件夹直接跳过, 不执行任何模块
                if self.control.is_folder_skipped(folder_idx):
                    self.control.cancel_folder_skip(folder_idx)
                    self._flush_locker(
                        f"[{count}/{self.folder_len}] {folder.orig_path} ⏭️ 此次跳过"
                    )
                    self._logInfo(
                        f"⏭️  此次跳过: [{folder_idx}/{self.folder_len}] {folder.orig_path}",
                        True)
                    self._folders_done += 1
                    if self.folder_status_callback:
                        self.folder_status_callback(
                            -1, "", "", "folder_done", {
                                "folders_done": self._folders_done,
                                "folders_total": self.folder_len,
                            })
                    self._flush_locker("-" * 50)
                    if count < self.folder_len:
                        self._logInfo("-" * 40)
                        self._logAppInfo("-" * 40)
                    continue

                self._flush_locker(
                    f"[{count}/{self.folder_len}] {folder.orig_path} ⋙")
                self._logInfo(
                    f">>>>>> [{count}/{self.folder_len}] {folder.orig_path}",
                    True)
                folder_fully_done, interrupted = (
                    self._folder_executor.execute_folder(
                        folder, folder_idx, enabled_modules))
                if interrupted:
                    return
                self._folders_done += 1
                if folder_fully_done:
                    self._folders_fully_done += 1
                if self.folder_status_callback:
                    self.folder_status_callback(
                        -1, "", "", "folder_done", {
                            "folders_done": self._folders_done,
                            "folders_total": self.folder_len,
                        })
                self._logInfo(f"✅ {folder.orig_path}", True)
                self._flush_locker("-" * 50)
                if count < self.folder_len:
                    self._logInfo("-" * 40)
                    self._logAppInfo("-" * 40)

                if max_runtime > 0 and (time.time() -
                                        _run_start) >= max_runtime:
                    self._logInfo(self._mtr("MaxRuntime") % max_runtime)
                    break

        self.category = "Ending"
        end_banner = f"{pre_fix} {self._mtr('End')} {pre_fix}"
        self.logger.info(end_banner)
        self._logAppInfo(end_banner)
        if self.task_config.cleanup_enabled and not self._check_interrupted():
            self._logInfo(self._mtr("CleanEmpty"))
            self._file_traversal.remove_empty(
                cleanup_depth=self.task_config.cleanup_depth,
                blacklist=self.task_config.cleanup_blacklist)

    # ==================================================================
    # status query
    # ==================================================================

    def get_folder_count(self) -> int:
        return self.folder_len if self.started else 0

    def get_status(self) -> Dict[str, Any]:
        return {
            'started': self.started,
            'interrupted': self._check_interrupted(),
            'folder_count': self.get_folder_count(),
            'task_name': self.task_config.task_name,
            'directory': str(self._directory),
        }
