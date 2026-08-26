# src/core/archive_manager.py
"""
核心管理器 - 整合所有功能的主类
"""

import os
import sys
import time
import shutil
import logging
import traceback
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime

# for GUI
from tkinter import filedialog, simpledialog, messagebox

from .config_loader import AppConfig, ConfigError
from .cc_tasks import CCTasks
from .archive_task import ArchiveTask
from ..utils.localization import local
from ..utils.logger import configure_logging, timed
from ..utils.helpers import safe_remove, safe_rename, ensure_directory
from ..models.task import TaskMode
from .core_Modules import ModuleRegistry


class LogFolderDir:
    """日志文件夹目录类"""

    def __init__(self, cfg: AppConfig, relative_path: List[str],
                 logger: logging.Logger):
        """
        初始化日志文件夹
        
        Args:
            cfg: 应用配置
            relative_path: 相对路径列表
            logger: 日志记录器
        """
        self.new_name = '_'.join(relative_path)
        self.orig_path = os.path.join(cfg.directory, *relative_path)

        if cfg.arc_directory is not None:
            self.target_path = os.path.join(cfg.arc_directory,
                                            *relative_path[:cfg.saveDepth])
        else:
            self.target_path = os.path.join(cfg.directory,
                                            *relative_path[:cfg.saveDepth])

        self.m_time = os.stat(self.orig_path).st_mtime
        self.logger = logger
        self.all_cld = True

        # 初始化任务
        self.cc = CCTasks(self.orig_path, relative_path, logger)
        self.ac = ArchiveTask(cfg.zipArgvs, '_'.join(relative_path),
                              self.orig_path, self.target_path, logger)


class LogArchiveManager:
    """核心归档管理器"""

    def __init__(self,
                 config_path: str,
                 argv: List[str],
                 config: Optional[AppConfig] = None,
                 progress_callback=None):
        """
        初始化归档管理器
        
        Args:
            config_path: 配置文件路径
            argv: 命令行参数
        """
        self.started = False
        self.interrupted = False
        self.stop_event = None
        self.pause_event = None
        self.progress_callback = progress_callback
        self._progress_current = 0
        self._progress_total = 0

        try:
            self.cfg = config or AppConfig.loading(Path(config_path), argv)
        except Exception as e:
            configure_logging(Path(os.getcwd()) / 'Logs' / 'Loading', False)
            self.logger = logging.getLogger('ArchiveManager')
            self.logger.error(f"错误: {e}")
            time.sleep(5)
            sys.exit(1)

        if self.cfg.help:
            configure_logging(Path(os.getcwd()) / 'Logs' / 'Loading', False)
            self.logger = logging.getLogger('ArchiveManager')
            self.logger.info(self.cfg.help)
            sys.exit(0)

        # 配置日志
        configure_logging(
            Path(os.getcwd()) / 'Logs' / self.cfg.task_name, self.cfg.debug)
        self.logger = logging.getLogger('ArchiveManager')

        # 设置控制台标题
        new_title = f"Auto Archive Tool - {self.cfg.machine} - {self.cfg.directory}"
        os.system(f"title {new_title}")

        # 锁文件路径
        self.lockTXT = os.path.join(self.cfg.directory,
                                    f"{local['Lock_File']}")

    def __enter__(self):
        """上下文管理器入口"""
        # 检查锁文件
        if os.path.exists(self.lockTXT):
            try:
                os.remove(self.lockTXT)
            except OSError:
                messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                self.logger.warning(local['LogA_ConflictErr'])
                sys.exit(2)

        # 打印启动信息
        self.logger.info("""
    -<-<-<-<                                >->->->-  
  ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)

        if self.cfg.debug:
            self.logger.debug(f"""调试模式已启用
机器信息:
    机器: {self.cfg.machine}
    目录: {self.cfg.directory}
    列表深度: {self.cfg.listDepth}
    清理深度: {self.cfg.cleanDepth}
    保存深度: {self.cfg.saveDepth}
    压缩时间: {self.cfg.zip_t}
    压缩数量: {self.cfg.zip_qty}
    清理时间: {self.cfg.cc_t}
    清理任务: {self.cfg.ccTasks}""")

        self.logger.info(
            "->->->->    Auto Archive Tool is RUNNING -By Yingest    <-<-<-<-",
            extra={"file_only": True})
        self.logger.info(local['LogA_Start'])
        self.logger.info(f"{local['LogA_SeldM']} {self.cfg.machine}")
        self.logger.info(f"{local['LogA_SeldD']} {self.cfg.directory}")

        # 创建锁文件
        with open(self.lockTXT, 'w', encoding='utf-8') as fs:
            fs.write(local['Lock_Content'])
        self.locker = open(self.lockTXT, 'a+', encoding='utf-8')

        # 处理CC任务配置
        self._setup_cc_tasks()

        # 获取文件夹列表
        self.folder_list = self._get_all_folders()
        self.folder_len = len(self.folder_list)

        if self.folder_len == 0:
            self.logger.info(local['LogA_NoF'])
            self.locker.close()
            os.remove(self.lockTXT)
        else:
            self.logger.info(local['LogA_GOF'] % self.folder_len)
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
        """上下文管理器退出"""
        if self.started:
            self.locker.close()
            if os.path.exists(self.lockTXT):
                os.remove(self.lockTXT)

        if exc_type is None:
            self.logger.info(local['LogA_Done'])
        elif exc_type == KeyboardInterrupt or self.interrupted:
            print("")
            self.logger.info(local['LogA_Interrupt'])
        else:
            self.logger.error(f"错误: {exc_type.__name__} - {exc_val}")
            self.logger.info(local['LogA_DoneIssue'])

        if self.cfg.wait_t > 0:
            print(local['LogA_DoneWait'] % self.cfg.wait_t)
            time.sleep(self.cfg.wait_t)

        self.logger.info('')

    def _setup_cc_tasks(self):
        """设置CC任务"""
        self.cc_tasks = []

        if self.cfg.ccdisable:
            self.logger.info(local['CC_Disabled'])
            return

        if not self.cfg.ccTasks.get('Tasks'):
            return

        for task in self.cfg.ccTasks['Tasks']:
            if task['name'].startswith('-'):
                self.logger.info(local['CC_Config_Disabled'] %
                                 task['name'][1:])
            else:
                self.cc_tasks.append([
                    task['name'], task['action'],
                    self.cfg.cc_t if self.cfg.cc_t > 0 else task.get(
                        'remaining', 0), task['matchs'], task['argv']
                ])

        if len(self.cc_tasks) == 0:
            self.logger.info(local['CC_Config_Empty'])

        self.markDepth = int(self.cfg.ccTasks.get('markDepth', 0))

    def _check_started(self):
        """检查是否已启动"""
        if not self.started:
            raise ValueError("LogArchiveManager 尚未启动")

    def _flush_locker(self, updates: str):
        """刷新锁文件"""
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
        """
        遍历所有文件夹
        
        Args:
            working_dir: 工作目录
            rel_path: 相对路径
            depth: 当前深度
            
        Returns:
            List[LogFolderDir]: 文件夹列表
        """
        if rel_path is None:
            rel_path = []

        if depth > self.cfg.listDepth:
            return []

        base_dir = working_dir if depth > 1 else self.cfg.directory
        folders = sorted(os.listdir(base_dir))
        folder_list = []

        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(base_dir, folder)

            if os.path.isfile(root_add_folder):
                continue

            if depth < self.cfg.listDepth:
                folder_list.extend(
                    self._get_all_folders(root_add_folder, re_path_add,
                                          depth + 1))
            else:
                folder_list.append(
                    LogFolderDir(self.cfg, re_path_add, self.logger))

        return folder_list

    def _check_interrupted(self) -> bool:
        """检查是否被中断"""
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
        """报告一个模块处理单元完成。"""
        self._progress_current += 1
        if self.progress_callback:
            self.progress_callback(self._progress_current,
                                   self._progress_total)

    @timed
    def cc_tasks(self) -> None:
        """执行CC清理任务"""
        self._check_started()
        self._flush_locker("CC Tasks Ongoing.........")

        if self.cfg.cc_t < 0:
            self.logger.info(local['CC_Disabled_Time'])
            return

        self.logger.info(local['CC_Start'])
        cced, skipped, all_cced, count = 0, 0, True, 0

        for fo in self.folder_list:
            if self._check_interrupted():
                self.logger.info("CC任务被中断")
                return

            count += 1
            self._flush_locker(
                f"[{count}/{self.folder_len}] {fo.orig_path}  ⋙  ")
            self.logger.info(f"[CC]  [>>>>] {fo.orig_path}")

            fo.cc.run(self.cc_tasks, self.markDepth)

            if fo.cc.all_ccd and (fo.cc.ccd > 0 or fo.cc.skd > 0):
                fo.all_cld = all(fo.cc.all_ccd.values())
                self.logger.info(local['CC_Done'] % (fo.cc.ccd, fo.orig_path))
                cced += fo.cc.ccd
                skipped += fo.cc.skd
                all_cced = all_cced and fo.all_cld

            if fo.all_cld:
                change_T = os.path.getmtime(fo.orig_path)
                mark_path = os.path.join(fo.orig_path, 'CC TimeStamp.txt')
                try:
                    with open(mark_path, 'w') as f:
                        f.write(str(change_T))
                except Exception as e:
                    self.logger.error(f"写入时间戳失败: {str(e)}")

            self.logger.info(
                f"[CC]  [Done] {count}/{self.folder_len} ...{fo.orig_path[-30:]}"
            )
            self._flush_locker("✅")
            self._report_progress()

        self.logger.info(local['CC_Succ'] % (cced, self.cfg.cc_t / 60))

        if skipped > 0:
            self.logger.warning(local['CC_Skip'] % skipped)

        if skipped > 0 or not all_cced:
            self.logger.warning(local['CC_NotAllDone'])
        else:
            self.logger.info(local['CC_AllDone'] if cced >
                             0 else local['CC_Zero'])

    @timed
    def archive(self) -> int:
        """执行压缩任务"""
        self._check_started()

        zipmsg = "7-Zip (a) 24.09 (x86) : Copyright (c) 1999-2024 Igor Pavlov : 2024-11-29"

        if self.cfg.ardisable:
            self.logger.info(local['AR_Disabled'])
            self._flush_locker(local['AR_Disabled'])
            return 0

        if self.cfg.zip_qty <= 0 or self.cfg.zip_t <= 0:
            self.logger.info(local['AR_Disabled_Time'])
            self._flush_locker(local['AR_Disabled_Time'])
            return 0

        self._flush_locker("Archive Ongoing.........")
        self.logger.info(local['AR_Start'])

        count, i = 0, 0
        if self.folder_list:
            print(zipmsg)

        for fo in self.folder_list:
            if self._check_interrupted():
                self.logger.info("压缩任务被中断")
                break

            if count >= self.cfg.zip_qty:
                break

            self.logger.info(
                local['AR_Count'] %
                (count + 1, self.cfg.zip_qty, i + 1, self.folder_len))
            self.logger.info(f"[AR]  [>>>>] {fo.orig_path}")

            # 检查时间条件
            if (time.time() - fo.m_time) <= self.cfg.zip_t:
                time_left = (self.cfg.zip_t - (time.time() - fo.m_time)) / 60
                self.logger.info(local['Zip_TimeCheck'] %
                                 (fo.orig_path, time_left))
                i += 1
                self._flush_locker(local['Zip_TimeCheck'] %
                                   (fo.orig_path, time_left))
                self.logger.info(
                    f"[AR]  [Skip] [{time_left:.1f}mins] {fo.orig_path}")
                self._report_progress()
                continue

            # 检查CC状态
            if self.cc_tasks:
                if fo.all_cld:
                    mark_path = os.path.join(fo.orig_path, 'CC TimeStamp.txt')
                    try:
                        change_T = os.path.getmtime(fo.orig_path)
                        with open(mark_path, 'r') as f:
                            mark_time = float(f.read())
                        if abs(mark_time - change_T) > 5:
                            self.logger.info(local['CC_Recheck'] %
                                             fo.orig_path)
                            i += 1
                            self._flush_locker(local['CC_Recheck'] %
                                               fo.orig_path)
                            self._report_progress()
                            continue
                        else:
                            os.remove(mark_path)
                    except Exception as e:
                        self.logger.error(f"读取时间戳失败: {str(e)}")
                else:
                    self.logger.info(local['CC_Check'] % fo.orig_path)
                    i += 1
                    self._flush_locker(local['CC_Check'] % fo.orig_path)
                    self._report_progress()
                    continue

            # 执行压缩
            fo.ac.create_zip_name()
            self._flush_locker(
                f"[{count + 1}/{min(self.cfg.zip_qty, self.folder_len)}] "
                f"{fo.ac.path} ==> {fo.ac.new_path_name_type}  ⋙  ")

            result = fo.ac.run()

            if result == 0:
                self._flush_locker("✅")
                self.logger.info(f"[AR]  [Done]  {fo.ac.new_path_name_type}")
                count += 1
                i += 1
                self._report_progress()
            else:
                if result == -88:
                    self.logger.warning(local['LogA_ConflictErr'])
                else:
                    self.logger.error(
                        f"[AR]  [Error]  {fo.ac.new_path_name_type}")
                    self.logger.error(f"压缩错误: {result}")
                    self._flush_locker(f"⚠︎{result}")
                self.logger.error(local['AR_Stop'])
                self._report_progress()
                continue

        self.logger.info(local['AR_Zero'] if count == 0 else local['AR_Succ'] %
                         count)
        return count

    @timed
    def remove_empty(self,
                     working_dir: str = "",
                     rel_path: List[str] = None,
                     depth: int = 1):
        """删除空文件夹"""
        self._check_started()

        if rel_path is None:
            rel_path = []

        if depth > self.cfg.listDepth:
            return

        base_dir = working_dir if depth > 1 else self.cfg.directory
        folders = sorted(os.listdir(base_dir))

        for folder in folders:
            if self._check_interrupted():
                return

            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(base_dir, folder)

            if os.path.isfile(root_add_folder):
                continue

            if depth <= self.cfg.listDepth:
                self.remove_empty(root_add_folder, re_path_add, depth + 1)
                full_path = os.path.join(self.cfg.directory, *re_path_add)

                if depth > self.cfg.cleanDepth and os.path.exists(
                        full_path) and not os.listdir(full_path):
                    retry_count = 0
                    while retry_count < 3:
                        try:
                            shutil.rmtree(full_path)
                            self.logger.info(f"[RE]  [DEL]: {full_path}")
                            break
                        except Exception as e:
                            retry_count += 1
                            time.sleep(1)
                            continue

    def run(self):
        """运行完整流程"""
        if self.started:
            registry = ModuleRegistry()
            registry.discover()
            module_order = getattr(self.cfg, "module_order", None) or None
            module_settings = getattr(self.cfg, "module_settings", {}) or {}
            modules = registry.modules(module_order)
            reportable = {
                module.name
                for module in modules if module.name in {"cc", "archive"}
                and module_settings.get(module.name, {}).get("enabled", True)
            }
            self._progress_total = self.folder_len * len(reportable)
            for module in modules:
                if self._check_interrupted():
                    return
                settings = module_settings.get(module.name, {})
                if settings.get("enabled", True) is False:
                    self.logger.info(f"模块已禁用: {module.display_name}")
                    continue
                module.execute(self, settings or module.defaults)

    def get_folder_count(self) -> int:
        """获取文件夹数量"""
        return self.folder_len if self.started else 0

    def get_status(self) -> Dict[str, Any]:
        """获取任务状态"""
        return {
            'started': self.started,
            'interrupted': self.interrupted,
            'folder_count': self.get_folder_count(),
            'task_name': self.cfg.task_name,
            'machine': self.cfg.machine,
            'directory': str(self.cfg.directory)
        }
