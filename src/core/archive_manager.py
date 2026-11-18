# src/core/archive_manager.py
"""
核心管理器 - 整合所有功能的主类

LogArchiveManager 接受唯一的运行时配置对象 TaskConfig。
模块级参数从 task_config.modules[模块名] 里取。
"""

import os
import sys
import time
import shutil
import psutil
import logging
import threading
from pathlib import Path
from typing import List, Optional, Dict, Any, Callable, TextIO

from ..utils.module_translator import module_translation as m_tr
from ..utils.logger import timed
from ..models.task import TaskConfig
from .core_Modules import ModuleRegistry
from ..utils.animate import animate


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


class ArchiveInterruptedError(Exception):
    """模块执行过程中被强制中断时抛出"""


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
    "This folder is being processed by Auto Archive Manager.\nPlease do not modify or delete files in this folder.\nIf you see this message and the program is not running,\nyou can safely delete this file.",
    "CleanEmpty": "开始清理空文件夹",
    "LockConflictErr": "锁文件冲突，另一行程进行中, 请在其完成后重试！",
    "NoFolder": "完成扫描：无待处理文件夹！",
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


class ModuleContext:
    """
    模块执行上下文 — 统一日志、动画 tick、进度、翻译接口。

    三种输出通道:
        log()        — 正式日志, 进文件 + GUI 日志 Tab
        tick()       — 轻量动画, 不进日志, 只在底部状态栏/任务视图闪烁
        store_log()  — 结构化存储日志, 只进文件, 不影响任何 GUI 组件
        status()     — 推送一条静态状态文本, 不启动动画线程, 直接显示在底部状态栏

    tick 架构 (CLI + GUI 统一):
        ModuleContext 内部起一个 0.15s 后台线程, 自己驱动 animate 循环。
        模块调用 tick() 只把元数据塞进 self._tick_meta (覆盖式, 永远最新一条)。
        动画线程每一帧拼出完整字符串 → callback 往上发。
        这样无论 tick() 被调用多快, 输出帧频率恒定 0.15s, 消息过快自然只发最新。

    输出格式:
        有进度: |██████████    <        |    (*' v')    | 20155/46292 [50%] <00:01:26> + ReadVPIChannels.csv
        无进度: |    (*' v')    | 20155M/46292 <00:01:26> + ReadVPIChannels.csv
    """

    def __init__(self,
                 logger: logging.Logger,
                 backend: str = 'cli',
                 tick_callback: Optional[Callable[[str, str], None]] = None,
                 debug: bool = False):
        import threading as _threading
        self.logger = logger
        self.backend = backend
        self._tick_cb = tick_callback
        self._current_module: Optional[str] = None
        self.debug = debug

        self._ani: Optional[animate] = None
        self._ani_stop = _threading.Event()
        self._ani_thread: Optional[_threading.Thread] = None
        self._ani_started = False

        self._tick_meta: Dict[str, Any] = {}
        self._tick_lock = _threading.Lock()

    def _cb(self, msg_type: str, text: str, color: str = ""):
        if self._tick_cb:
            try:
                self._tick_cb(msg_type, text, color)
            except Exception as exc:
                self.logger.warning(f"tick_callback 调用失败: {exc}",
                                    extra={'category': 'Manager'})

    def _ensure_ani_running(self):
        """第一次 tick 到来时惰性启动动画线程 (CLI+GUI 通用)"""
        if self._ani_started:
            return
        self._ani_started = True
        self._ani = animate(self.backend == 'gui', 25, 12)
        self._ani.reset()
        self._ani_stop.clear()
        self._ani_thread = threading.Thread(target=self._ani_loop, daemon=True)
        self._ani_thread.start()

    def _ani_loop(self):
        import threading as _threading
        ani = self._ani
        is_cli = self.backend == 'cli'

        flash = ""
        while not self._ani_stop.is_set():
            output = self._build_frame(ani)
            if output is None:
                self._ani_stop.wait(0.15)
                continue

            if is_cli:
                print(flash + output, end='')
                flash = "\r" + len(output) * " " + "\r"
            else:
                self._cb('tick', output)

            self._ani_stop.wait(0.15)

        if is_cli and flash:
            print()

    def _build_frame(self, ani: animate) -> Optional[str]:
        """拼一帧完整字符串。tick_meta 为空返回 None (不输出)"""
        with self._tick_lock:
            meta = dict(self._tick_meta)
        if not meta:
            return None

        sep = "&nbsp;" if ani.html_mode else " "
        parts = []
        progress = meta.get('progress')
        bar = ani.mergeBar_next(progress)

        parts.append(bar)

        extra = meta.get('data') or []
        if extra:
            parts.append(ani.esc("/".join(str(d) for d in extra)))
        parts.append(f"[{progress:.0f}%]" if progress is not None else "")
        parts.append(ani.timetake())

        action = meta.get('action') or ''
        filename = meta.get('filename') or ''

        tail = ""
        if action and filename:
            tail = f"{action} {filename}"
        elif filename:
            tail = filename
        elif action:
            tail = action

        if tail:
            parts.append(ani.esc(tail))

        return sep.join(parts)

    # ------------------------------------------------------------------
    # 翻译
    # ------------------------------------------------------------------

    # 供模块使用
    def tr(self, key: str) -> str:
        """
        翻译 key → 当前语言下的字符串。

        自动补全模块前缀:
            ctx.tr('Skip')              → 等价于 m_tr['File_Handler.Skip']
            ctx.tr('ArchiveManager.X')  → key 已含 '.' 时原样使用

        优先使用 ctx.tr('...') 而非直接 m_tr['ModuleName.xxx'],
        这样模块内部只需写短 key, 模块名由 _current_module 自动推断。
        """
        if '.' in key or not self._current_module:
            return m_tr[key]
        return m_tr[f"{self._current_module}.{key}"]

    # ------------------------------------------------------------------
    # 正式日志 — 进入日志文件和 GUI 日志 Tab
    # ------------------------------------------------------------------

    def log(self, msg: str, level: str = 'info'):
        cat = self._current_module
        kwargs = {'extra': {'category': cat}} if cat else {}
        getattr(self.logger, level)(msg, **kwargs)

    # ------------------------------------------------------------------
    # 结构化存储日志 — 只进文件, 不影响 GUI 任何组件
    # ------------------------------------------------------------------

    def store_log(self,
                  action: str,
                  msg: str,
                  result: Optional[str] = None,
                  level: str = 'info',
                  module: Optional[str] = None):
        """
        结构化存储日志。只写入日志文件 (RotatingFile + 额外保存文件),
        不传到 GUI 日志 Tab, 不显示在底部 tick 状态栏。

        自动格式: [模块名] [动作] [结果?] 消息内容
        (时间戳和日志级别由外层 handler 的 formatter 统一添加, 避免重复)

        Args:
            action: 动作标签, 如 COPY / DELETE / ZIP / SKIP / ERROR
            msg: 日志内容, 通常是文件路径或操作详情
            result: 可选, 结果标签, 如 SUCCESS / FAIL / SKIPPED
            level: 日志级别, info / warning / error / debug
            module: 可选, 模块名, 不传则使用 _current_module
        """
        module_tag = module or self._current_module or 'System'

        structured = f"[{action}]"
        if result:
            structured += f" [{result}]"
        structured += f" {msg}"

        getattr(self.logger, level)(structured,
                                    extra={
                                        'store_log': True,
                                        'category': module_tag
                                    })

    # ------------------------------------------------------------------
    # 轻量动画 tick — 不进日志, 只显示在底部
    # ------------------------------------------------------------------

    def tick(self,
             action: str = "",
             filename: str = "",
             progress: Optional[float] = None,
             data: Optional[list] = None):
        """
        推送一个 tick 元数据, 由内部 0.15s 动画线程统一渲染。

        参数:
            action:   动作符号/缩写, 如 "+" "zip" "COPY"
            filename: 当前文件名 (长于 25 字符自动截断)
            progress: 进度百分比 0~100, None 则不画进度条
            data:     额外数据数组, 如 ["20155/46292", "128M"]

        调用方式示例:
            ctx.tick(action="+", filename="xxx.csv")
            ctx.tick(action="zip", filename="a.zip", progress=75.0, data=["120/160"])
        """
        self._ensure_ani_running()

        if filename and len(filename) > 25:
            filename = ".." + filename[-25:]

        meta = {
            'action': action,
            'filename': filename,
            'progress': progress,
            'data': data,
        }
        with self._tick_lock:
            self._tick_meta.update(meta)

    def tick_action(self, action: str, msg: str):
        """薄包装 — 等价于 tick(action=action, filename=msg),而且会重置计时状态"""
        if len(msg) > 25:
            msg = ".." + msg[-25:]
        with self._tick_lock:
            self._tick_meta['action'] = action
            self._tick_meta['filename'] = msg
        self._ensure_ani_running()
        self._ani.reset()

    def tick_done(self):
        """停止动画线程, 清空 tick 元数据, 通知 GUI 动画结束"""
        if self._ani_started:
            self._ani_stop.set()
            if self._ani_thread and self._ani_thread.is_alive():
                self._ani_thread.join(timeout=1.0)
            self._ani_started = False
            self._ani_thread = None
        self._ani = None
        with self._tick_lock:
            self._tick_meta.clear()
        self._cb('stop', '')

    def status(self, text: str, color: str = ""):
        """推送一条静态状态文本 — 不启动动画线程, 直接显示"""
        if self.backend == 'cli':
            print(text)
        else:
            self._cb('static', text, color)


class LogFolderDir:
    """日志文件夹目录类 — 构造参数来自 archive 模块 settings"""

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
                          skipped_due_to_time: bool = False,
                          error_message: str = ""):
        """记录某个模块对本文件夹的处理结果。"""
        self.module_status[module_name] = {
            "success": bool(success),
            "completion": float(completion),
            "all_done": bool(all_done),
            "skipped_due_to_time": bool(skipped_due_to_time),
            "error_message": error_message,
            "completed_at": time.time() if (success and all_done) else None,
        }

    def get_module_status(self, module_name: str) -> Dict[str, Any]:
        """获取某模块的状态。未设置默认返回成功、100%、全部完成。"""
        return self.module_status.get(
            module_name, {
                "success": True,
                "completion": 100.0,
                "all_done": True,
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

    def module_completed_at(self, module_name: str) -> Optional[float]:
        return self.get_module_status(module_name).get("completed_at")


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
        from .control import ControlEvent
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
        self.logger = logging.getLogger('ArchiveManager')
        self.logger.propagate = False

        # ---- 模块上下文 (tick / log / tr / progress) ----
        self.module_context = module_context or ModuleContext(
            self.logger, backend='cli', debug=self._debug)
        if self.module_context.logger is None:
            self.module_context.logger = self.logger
        self.module_context.debug = self._debug

        # 控制台标题
        title = f"Auto Archive Tool - {task_config.task_name} - {task_config.directory}"
        if sys.platform == 'win32' and self.module_context.backend == 'cli':
            _set_windows_console_title(title, self.logger)

        # 锁文件
        self.lockTXT = os.path.join(task_config.directory,
                                    self._mtr('Lock_File'))

    # ==================================================================
    # context manager
    # ==================================================================

    def _acquire_lock(self) -> Optional[TextIO]:
        """原子创建锁文件，返回已打开的文件对象。失败返回 None (另一实例正在运行)。

        用 O_CREAT | O_EXCL 保证原子性；若遇到僵尸锁（上次崩溃残留），
        读取里面记录的 PID 并检测是否存活，确认死亡后自动清理重试。
        """
        lock_content = f"PID={os.getpid()}\n{self._mtr('Lock_Content')}"
        for attempt in range(3):
            try:
                fd = os.open(self.lockTXT, os.O_CREAT | os.O_EXCL | os.O_RDWR,
                             0o644)
            except FileExistsError:
                try:
                    with open(self.lockTXT, 'r', encoding='utf-8') as f:
                        first_line = f.readline().strip()
                    pid_str = first_line.split(
                        '=', 1)[1] if first_line.startswith('PID=') else None
                    if pid_str is not None and pid_str.isdigit():
                        pid = int(pid_str)
                        if psutil.pid_exists(pid):
                            return None
                except OSError:
                    return None
                try:
                    os.remove(self.lockTXT)
                except FileNotFoundError:
                    continue
                except OSError:
                    return None
                continue
            except OSError:
                return None
            os.write(fd, lock_content.encode('utf-8'))
            os.lseek(fd, 0, os.SEEK_SET)
            return os.fdopen(fd, 'a+', encoding='utf-8')
        return None

    def _release_lock(self):
        try:
            if hasattr(self, 'locker') and self.locker:
                self.locker.close()
        except Exception:
            pass
        try:
            if os.path.exists(self.lockTXT):
                os.remove(self.lockTXT)
        except Exception:
            pass

    def __enter__(self):
        is_gui = (hasattr(self, 'module_context') and self.module_context
                  and getattr(self.module_context, 'backend', None) == 'gui')
        self.category = 'Manager'

        fd = self._acquire_lock()
        if fd is None:
            if not is_gui:
                try:
                    from tkinter import messagebox
                    messagebox.showwarning("⚠︎", self._mtr('LockConflictErr'))
                except Exception:
                    pass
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

        self.folder_list = self._get_all_folders()
        self.folder_len = len(self.folder_list)
        if self.folder_len == 0:
            self._logInfo(self._mtr('NoFolder'), True)
            self._release_lock()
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
            self._release_lock()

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
            ctx.tr('Skip')              → 等价于 m_tr['File_Handler.Skip']
            ctx.tr('ArchiveManager.X')  → key 已含 '.' 时原样使用

        优先使用 ctx.tr('...') 而非直接 m_tr['ModuleName.xxx'],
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

    def _get_all_folders(self,
                         working_dir: str = "",
                         rel_path: List[str] = None,
                         depth: int = 1) -> List[LogFolderDir]:
        if rel_path is None:
            rel_path = []
        if depth > self._list_depth:
            return []

        base_dir = working_dir if depth > 1 else str(self._directory)
        folders = sorted(os.listdir(base_dir))
        folder_list = []

        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(base_dir, folder)
            if os.path.isfile(root_add_folder):
                continue
            if depth < self._list_depth:
                folder_list.extend(
                    self._get_all_folders(root_add_folder, re_path_add,
                                          depth + 1))
            else:
                folder_list.append(LogFolderDir(self._directory, re_path_add))

        return folder_list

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
        with self._state_lock:
            self._finished_pairs.add((folder_idx, module_name))
            if report_progress:
                self._progress_current += 1
                current = self._progress_current
                total = self._progress_total
        if report_progress and self.progress_callback:
            self.progress_callback(current, total)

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
    # cleanup
    # ==================================================================

    def remove_empty(self,
                     working_dir: str = "",
                     rel_path: List[str] = None,
                     depth: int = 1,
                     cleanup_depth: int = None,
                     blacklist: List[str] = None):
        self._check_started()
        if rel_path is None:
            rel_path = []
        if blacklist is None:
            blacklist = []
        if cleanup_depth is None:
            cleanup_depth = self.task_config.cleanup_depth

        if depth > self._list_depth:
            return

        base_dir = working_dir if depth > 1 else str(self._directory)
        try:
            folders = sorted(os.listdir(base_dir))
        except OSError:
            return

        for folder in folders:
            if self._check_interrupted():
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
                            self._logInfo(f"[Remove] {full_path}")
                            break
                        except Exception:
                            retry_count += 1
                            time.sleep(1)

    # ==================================================================
    # main entry
    # ==================================================================

    def _should_skip_module(self, folder: LogFolderDir, module, settings: dict,
                            enabled_modules: list) -> tuple:
        """根据前置模块依赖关系判断是否跳过当前模块。

        Returns: (skip: bool, reason: str)
        """
        require_success = settings.get("require_success_from") or []
        require_completion = settings.get("require_completion_from") or []
        require_freshness = settings.get("require_freshness_from") or []

        idx = enabled_modules.index(
            module) if module in enabled_modules else -1
        prev_modules = enabled_modules[:idx] if idx > 0 else []

        for dep_name in require_success:
            for pm in prev_modules:
                if pm.name == dep_name:
                    if not folder.module_success(dep_name):
                        return True, (f"前置模块 [{dep_name}] 执行失败，"
                                      f"已配置为必须成功，跳过当前模块")
                    break

        for dep_name in require_completion:
            for pm in prev_modules:
                if pm.name == dep_name:
                    if not folder.module_all_done(dep_name):
                        return True, (f"前置模块 [{dep_name}] 未全部完成，"
                                      f"已配置为必须全部完成，跳过当前模块")
                    break

        for dep_name in require_freshness:
            for pm in prev_modules:
                if pm.name == dep_name:
                    completed_at = folder.module_completed_at(dep_name)
                    if completed_at is None:
                        return True, (f"前置模块 [{dep_name}] 未记录完成时间，"
                                      f"无法确认文件新鲜度，跳过当前模块")
                    try:
                        current_mtime = os.stat(folder.orig_path).st_mtime
                    except OSError:
                        current_mtime = 0
                    if current_mtime - completed_at > 5:
                        return True, (f"前置模块 [{dep_name}] 完成后文件夹有更新，"
                                      f"检测到新文件变更，跳过当前模块")
                    break

        return False, ""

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
            for folder_idx, folder in enumerate(self.folder_list, start=1):
                count += 1
                self._flush_locker(
                    f"[{count}/{self.folder_len}] {folder.orig_path} ⋙")
                self._logInfo(
                    f">>>>>> [{count}/{self.folder_len}] {folder.orig_path}",
                    True)
                folder_fully_done = True
                for module in enabled_modules:
                    if self._check_interrupted():
                        self._notify_aborted_remaining(enabled_modules)
                        return
                    settings = self.task_config.module_settings(module.name) \
                        or module.defaults

                    skip, reason = self._should_skip_module(
                        folder, module, settings, enabled_modules)
                    if self._debug:
                        self._logDebug(
                            f"Check Module [{module.name}] skip condition — "
                            f"skip={skip}, reason={reason!r}")
                    if skip:
                        self._logInfo(
                            self._mtr('ModuleSkip') % (module.name, reason))
                        self._notify_folder_status(folder_idx, module.name,
                                                   module.display_name, "skip",
                                                   {"reason": reason})
                        folder.set_module_status(module.name,
                                                 success=False,
                                                 completion=0.0,
                                                 all_done=False,
                                                 error_message=reason)
                        folder_fully_done = False
                        self._mark_finished(folder_idx, module.name)
                        continue

                    self._flush_locker(f"{module.name}  ⋙  ")
                    self.module_context._current_module = module.name
                    with self._state_lock:
                        self._current_module_progress = 0.0

                    if self._debug:
                        self._logDebug(f"Start module [{module.name}] — "
                                       f"folder={folder.orig_path}")

                    self._notify_folder_status(folder_idx, module.name,
                                               module.display_name, "start")
                    module_error = None
                    t0_module = time.time()
                    try:
                        module.execute(folder, self, settings)
                        self.module_context.tick_done()
                        self.module_context.status(self._mtr('ModuleDone') %
                                                   module.name,
                                                   color="#27ae60")
                    except ArchiveInterruptedError:
                        self.module_context._current_module = None
                        self._notify_folder_status(folder_idx, module.name,
                                                   module.display_name,
                                                   "aborted")
                        self._mark_finished(folder_idx,
                                            module.name,
                                            report_progress=False)
                        self._notify_aborted_remaining(enabled_modules)
                        return
                    except Exception as exc:
                        module_error = f"{type(exc).__name__}: {exc}"
                        self._logError(
                            self._mtr('ModuleError') %
                            (module.name, module_error))

                    if self._debug:
                        elapsed_m = time.time() - t0_module
                        self._logDebug(f"Module [{module.name}] completed — "
                                       f"took {elapsed_m:.1f}s, "
                                       f"error={module_error!r}")

                    self.module_context._current_module = None

                    if self._check_interrupted():
                        self._notify_folder_status(folder_idx, module.name,
                                                   module.display_name,
                                                   "aborted")
                        self._mark_finished(folder_idx,
                                            module.name,
                                            report_progress=False)
                        self._notify_aborted_remaining(enabled_modules)
                        return

                    if module_error:
                        self._notify_folder_status(
                            folder_idx, module.name, module.display_name,
                            "fail", {"error_message": module_error})
                        folder.set_module_status(module.name,
                                                 success=False,
                                                 completion=0.0,
                                                 all_done=False,
                                                 error_message=module_error)
                        folder_fully_done = False
                        on_failure = settings.get("on_failure", "continue")
                        if on_failure == "skip_file":
                            self._logInfo(
                                self._mtr('ModuleErrorSkip') % module.name)
                            for rest in enabled_modules[enabled_modules.
                                                        index(module) + 1:]:
                                self._notify_folder_status(
                                    folder_idx, rest.name, rest.display_name,
                                    "skip_on_failure", {
                                        "reason":
                                        self._mtr('ModuleSkipReason') %
                                        module.name
                                    })
                                folder.set_module_status(
                                    rest.name,
                                    success=False,
                                    completion=0.0,
                                    all_done=False,
                                    error_message=self._mtr(
                                        'ModuleSkipStatus'))
                                self._mark_finished(folder_idx, rest.name)
                            folder_fully_done = False
                            break
                    else:
                        module_own = folder.module_status.get(module.name)
                        if module_own and not module_own.get("success", True):
                            self._notify_folder_status(
                                folder_idx, module.name, module.display_name,
                                "fail", {
                                    "error_message":
                                    module_own.get("error_message", "")
                                })
                            self._flush_locker("⚠︎")
                        else:
                            self._notify_folder_status(folder_idx, module.name,
                                                       module.display_name,
                                                       "done")
                            if module.name not in folder.module_status:
                                folder.set_module_status(module.name,
                                                         success=True,
                                                         completion=100.0,
                                                         all_done=True)
                            else:
                                if module_own and not module_own.get(
                                        "all_done", True):
                                    folder_fully_done = False
                            self._flush_locker("✅")

                    self._mark_finished(folder_idx, module.name)
                    if self.control.should_break_for_pause:
                        if not self.control.wait_resume():
                            self._notify_folder_status(folder_idx, module.name,
                                                       module.display_name,
                                                       "aborted")
                            self._notify_aborted_remaining(enabled_modules)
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
            self.remove_empty(cleanup_depth=self.task_config.cleanup_depth,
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
