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
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any, Callable

from .archive_task import ArchiveTask
from ..utils.module_localization import module_local as local
from ..utils.logger import configure_logging, timed
from ..models.task import TaskConfig
from .core_Modules import ModuleRegistry
from ..utils.animate import animate

ARCHIVE_MANAGER_TRANSLATIONS = {
    "Lock_File": ".processinglock.By_Yingest.txt",
    "Lock_Content":
    "This folder is being processed by Auto Archive Manager.\nPlease do not modify or delete files in this folder.\nIf you see this message and the program is not running,\nyou can safely delete this file.",
    "LogA_ConflictErr": "另一个压缩进程进行中, 请在其完成后重试！",
    "LogA_Start": "--> Archive Tools:开始运行！",
    "LogA_SeldD": "路径选择为 ",
    "LogA_NoF": "完成扫描：无待处理文件夹！",
    "LogA_GOF": "完成扫描：一共%d个文件夹待处理",
    "LogA_Done": "--> Archive Tools:运行结束!",
    "LogA_Interrupt": "收到键盘终止信号，程序结束！",
    "LogA_DoneIssue": "清理压缩结束，但发生了一些错误！",
    "LogA_DoneWait": ">>> 窗口将在%s秒后关闭...",
    "LogF_tarExist": "重命名目标文件夹:'%s' 存在,\n 请重命名或将其删除后点击确认",
    "LogF_DelStart": "开始删除文件夹: '%s' 。。。",
    "LogF_DelErr": "压缩已完成, 但是无法删除:\n'%s'.",
}

local.register_module_translations('ArchiveManager',
                                   ARCHIVE_MANAGER_TRANSLATIONS)


class ModuleContext:
    """
    模块执行上下文 — 统一日志、动画 tick、进度、翻译接口。

    两种后端:
        'cli' — 命令行, 内部启动后台动画线程持续渲染
        'gui' — GUI 界面, tick() 通过外部注入的 callback 发到状态栏
    """

    def __init__(self,
                 logger: logging.Logger,
                 backend: str = 'cli',
                 tick_callback: Optional[Callable[[str], None]] = None):
        import threading as _threading
        self.logger = logger
        self.backend = backend
        self._tick_cb = tick_callback

        self._tick_msg = ""
        self._ani_stop = _threading.Event()
        self._ani_thread: Optional[_threading.Thread] = None
        self._ani: Optional[animate] = None

        if backend == 'cli':
            self._ani = animate(25, 12)
            self._start_cli_ani_thread()

    def _start_cli_ani_thread(self):
        import threading as _threading

        def _ani_loop():
            flash = ""
            ani = self._ani
            while not self._ani_stop.is_set():
                disp = f"{ani.next2()} {ani.timetake()} | {self._tick_msg}"
                print(flash + disp, end='')
                flash = "\r" + len(disp) * " " + "\r"
                self._ani_stop.wait(0.15)
            print()

        self._ani_thread = _threading.Thread(target=_ani_loop, daemon=True)
        self._ani_thread.start()

    # ------------------------------------------------------------------
    # 翻译
    # ------------------------------------------------------------------

    def tr(self, key: str) -> str:
        """翻译 key → 当前语言下的字符串"""
        return local[key]

    # ------------------------------------------------------------------
    # 正式日志 — 进入日志文件和 GUI 日志 Tab
    # ------------------------------------------------------------------

    def log(self, msg: str, level: str = 'info'):
        getattr(self.logger, level)(msg)

    # ------------------------------------------------------------------
    # 轻量动画 tick — 不进日志, 只显示在底部
    # ------------------------------------------------------------------

    def tick(self, text: str):
        """推送一个动画帧"""
        if self.backend == 'cli':
            self._tick_msg = text
        elif self.backend == 'gui':
            if self._tick_cb:
                self._tick_cb(text)

    def tick_action(self, action: str, msg: str):
        """带动作标签的 tick, 与原 FileHandler _msg_put 语义一致"""
        if len(msg) > 25:
            msg = ".." + msg[-25:]
        self.tick(f"[{action}] {msg}")

    def tick_done(self):
        """模块结束 — CLI 模式下停止后台动画线程"""
        if self.backend == 'cli':
            self._ani_stop.set()
            if self._ani_thread and self._ani_thread.is_alive():
                self._ani_thread.join(timeout=1.0)
            self._ani = None

    # ------------------------------------------------------------------
    # 进度 (可拓展)
    # ------------------------------------------------------------------

    def progress(self, current: int, total: int):
        pass


class LogFolderDir:
    """日志文件夹目录类 — 构造参数来自 archive 模块 settings"""

    def __init__(self, directory: Path, relative_path: List[str],
                 zip_argvs: List[str], save_depth: int,
                 arc_directory: Optional[Path], logger: logging.Logger):
        self.new_name = '_'.join(relative_path)
        self.orig_path = os.path.join(directory, *relative_path)

        if arc_directory is not None:
            self.target_path = os.path.join(arc_directory,
                                            *relative_path[:save_depth])
        else:
            self.target_path = os.path.join(directory,
                                            *relative_path[:save_depth])

        self.m_time = os.stat(self.orig_path).st_mtime
        self.logger = logger
        self.all_cld = True
        self.relative_path = relative_path
        self.ac = ArchiveTask(zip_argvs, '_'.join(relative_path),
                              self.orig_path, self.target_path, logger)


def _parse_zip_argvs(arg_str: str) -> List[str]:
    """把 't7z-mx5-mmt2' 形式的字符串解析成 ['-t7z', '-mx5', '-mmt2']"""
    if not arg_str:
        return ['-t7z', '-mx5', '-mmt2']
    if isinstance(arg_str, list):
        return arg_str
    parts = arg_str.replace(' ', '').split('-')
    return [f'-{p}' for p in parts if p]


class LogArchiveManager:
    """核心归档管理器"""

    def __init__(self,
                 task_config: TaskConfig,
                 progress_callback=None,
                 module_context: Optional[ModuleContext] = None):
        """
        Args:
            task_config: 已构建好的任务配置
            progress_callback: 进度回调 (current, total)
            module_context: 模块执行上下文。传 None 时自动创建 CLI 版。
        """
        self.started = False
        self.interrupted = False
        self.stop_event = None
        self.pause_event = None
        self.progress_callback = progress_callback
        self._progress_current = 0
        self._progress_total = 0

        self.task_config = task_config

        self._list_depth = task_config.list_depth
        self._directory = Path(task_config.directory)
        self._debug = task_config.debug
        self._wait_t = task_config.wait_time

        # ---- 日志 ----
        configure_logging(
            Path(os.getcwd()) / 'Logs' / task_config.task_name,
            task_config.debug)
        self.logger = logging.getLogger('ArchiveManager')
        self.logger.propagate = False

        # ---- 模块上下文 (tick / log / tr / progress) ----
        self.module_context = module_context or ModuleContext(self.logger,
                                                              backend='cli')
        if self.module_context.logger is None:
            self.module_context.logger = self.logger

        # 控制台标题
        title = f"Auto Archive Tool - {task_config.task_name} - {task_config.directory}"
        if sys.platform == 'win32':
            os.system(f"title {title}")

        # 锁文件
        self.lockTXT = os.path.join(task_config.directory, local['ArchiveManager.Lock_File'])

    # ==================================================================
    # context manager
    # ==================================================================

    def __enter__(self):
        if os.path.exists(self.lockTXT):
            try:
                os.remove(self.lockTXT)
            except OSError:
                try:
                    from tkinter import messagebox
                    messagebox.showwarning("⚠︎", local['ArchiveManager.LogA_ConflictErr'])
                except Exception:
                    pass
                self.logger.warning(local['ArchiveManager.LogA_ConflictErr'])
                sys.exit(2)

        self.logger.info("""
    -<-<-<-<                                >->->->-  
  ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)

        if self._debug:
            registry = ModuleRegistry()
            registry.discover()
            mod_lines = []
            for mod in registry.modules():
                enabled = self.task_config.is_module_enabled(mod.name)
                mod_lines.append(
                    f"  [{('ON' if enabled else 'OFF')}] {mod.display_name}")
            self.logger.debug(
                f"调试模式已启用\n任务: {self.task_config.task_name}\n"
                f"目录: {self._directory}\n列表深度: {self._list_depth}\n"
                f"已加载模块:\n" + "\n".join(mod_lines))

        self.logger.info(local['ArchiveManager.LogA_Start'])
        self.logger.info(f"{local['ArchiveManager.LogA_SeldD']} {self._directory}")

        with open(self.lockTXT, 'w', encoding='utf-8') as fs:
            fs.write(local['ArchiveManager.Lock_Content'])
        self.locker = open(self.lockTXT, 'a+', encoding='utf-8')

        self.folder_list = self._get_all_folders()
        self.folder_len = len(self.folder_list)

        if self.folder_len == 0:
            self.logger.info(local['ArchiveManager.LogA_NoF'])
            self.locker.close()
            os.remove(self.lockTXT)
        else:
            self.logger.info(local['ArchiveManager.LogA_GOF'] % self.folder_len)
            for i, fo in enumerate(self.folder_list):
                m_time_str = time.strftime('%Y-%m-%d %H:%M:%S',
                                           time.localtime(fo.m_time))
                self.logger.info(
                    f" · [{i+1}/{self.folder_len}] [{m_time_str}] {fo.orig_path}"
                )
            self.logger.info("")
            self.started = True

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if hasattr(self, 'module_context') and self.module_context:
                self.module_context.tick_done()
        except Exception:
            pass

        if self.started:
            self.locker.close()
            if os.path.exists(self.lockTXT):
                os.remove(self.lockTXT)

        if exc_type is None:
            self.logger.info(local['ArchiveManager.LogA_Done'])
        elif exc_type == KeyboardInterrupt or self.interrupted:
            print("")
            self.logger.info(local['ArchiveManager.LogA_Interrupt'])
        else:
            self.logger.error(f"错误: {exc_type.__name__} - {exc_val}")
            self.logger.info(local['ArchiveManager.LogA_DoneIssue'])

        if self._wait_t > 0:
            print(local['ArchiveManager.LogA_DoneWait'] % self._wait_t)
            time.sleep(self._wait_t)

        self.logger.info('')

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

        archive_mod = self.task_config.module_settings("archive")
        zip_argvs = _parse_zip_argvs(
            archive_mod.get("arguments", "t7z-mx5-mmt2"))
        save_depth = int(archive_mod.get("save_depth", 1))
        arc_dir_str = archive_mod.get("target_directory")
        arc_directory = Path(arc_dir_str) if arc_dir_str else None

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
                folder_list.append(
                    LogFolderDir(self._directory, re_path_add, zip_argvs,
                                 save_depth, arc_directory, self.logger))

        return folder_list

    def _check_interrupted(self) -> bool:
        if self.stop_event and self.stop_event.is_set():
            self.interrupted = True
            return True
        if self.pause_event:
            while self.pause_event.is_set():
                if self.stop_event and self.stop_event.is_set():
                    self.interrupted = True
                    return True
                self.pause_event.wait(0.2)
        return self.interrupted

    def _report_progress(self):
        self._progress_current += 1
        if self.progress_callback:
            self.progress_callback(self._progress_current,
                                   self._progress_total)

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
                            self.logger.info(f"[RE]  [DEL]: {full_path}")
                            break
                        except Exception:
                            retry_count += 1
                            time.sleep(1)

    # ==================================================================
    # main entry
    # ==================================================================

    def run(self):
        if not self.started:
            return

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

        self._progress_total = self.folder_len * len(enabled_modules)

        self.logger.info(f"📂 待处理 {self.folder_len} 个文件夹")
        self.logger.info(
            f"🟢 启用模块: {', '.join(m.display_name for m in enabled_modules) or '(无)'}"
        )
        if disabled_modules:
            self.logger.info(
                f"⚪ 禁用模块: {', '.join(m.display_name for m in disabled_modules)}"
            )

        count = 0
        for folder in self.folder_list:
            count += 1
            self._flush_locker(
                f"[{count}/{self.folder_len}] {folder.orig_path}.........")
            self.logger.info(f"[Handling]  [>>>>] {folder.orig_path}")
            for module in enabled_modules:
                if self._check_interrupted():
                    return
                self._flush_locker(f"{module.name}  ⋙  ")
                settings = self.task_config.module_settings(module.name) \
                    or module.defaults
                module.execute(folder, self, settings)
                self._flush_locker("✅")
                self._report_progress()

        if self.task_config.cleanup_enabled and not self._check_interrupted():
            import time as _time
            self.logger.info("-- 结束阶段: 清理空文件夹 --")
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
            'interrupted': self.interrupted,
            'folder_count': self.get_folder_count(),
            'task_name': self.task_config.task_name,
            'directory': str(self._directory),
        }
