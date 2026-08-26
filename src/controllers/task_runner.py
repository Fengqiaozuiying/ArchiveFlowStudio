# src/controllers/task_runner.py
"""
任务运行器 - 在独立线程中运行归档任务
"""

import threading
import queue
import logging
import sys
import os
import time
from typing import Callable, Optional, List
from datetime import datetime

from ..models.task import TaskStatus, TaskConfig
from ..core.config_loader import AppConfig
from ..core.archive_manager import LogArchiveManager
from ..utils.path_utils import MACHINES_CONFIG_PATH


class TaskRunner:
    """在独立线程中运行归档任务"""

    def __init__(self, config_path: str, task_config: TaskConfig, task_id: str,
                 status_callback: Callable, log_callback: Callable,
                 folder_callback: Callable, progress_callback: Callable):
        self.config_path = config_path
        self.task_config = task_config
        self.task_id = task_id
        self.status_callback = status_callback
        self.log_callback = log_callback
        self.folder_callback = folder_callback
        self.progress_callback = progress_callback
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._lam = None
        self._running = False
        self._log_queue: queue.Queue = queue.Queue()
        self._log_thread: Optional[threading.Thread] = None

    def stop(self):
        """请求停止任务"""
        self._stop_event.set()
        if self._lam:
            try:
                self._lam.interrupted = True
                if hasattr(self._lam, 'stop_event'):
                    self._lam.stop_event = self._stop_event
            except Exception:
                pass

    def pause(self):
        """请求在当前文件夹完成后暂停。"""
        if not self._running:
            return False
        self._pause_event.set()
        self.status_callback(self.task_id, TaskStatus.PAUSED, "任务将在当前文件夹完成后暂停")
        return True

    def resume(self):
        """继续执行暂停任务。"""
        if not self._running:
            return False
        self._pause_event.clear()
        self.status_callback(self.task_id, TaskStatus.RUNNING, "任务继续执行")
        return True

    def update_config(self, new_config: TaskConfig):
        """更新配置"""
        self.task_config = new_config

    def run(self):
        """运行任务的主方法"""
        self._running = True

        try:
            self.status_callback(self.task_id, TaskStatus.RUNNING, "任务启动中...")
            self.log_callback(self.task_id, "=" * 60)
            self.log_callback(self.task_id,
                              f"任务 [{self.task_config.task_name}] 开始执行")
            self.log_callback(self.task_id, "=" * 60)

            # 构建命令行参数
            argv = self._build_argv()
            self.log_callback(self.task_id, f"命令行参数: {' '.join(argv)}")

            # 启动日志处理线程
            self._start_log_processor()

            # 获取机器列表
            machines = self._load_machines()

            # 从TaskConfig创建AppConfig
            app_config = AppConfig.from_task_config(self.task_config, machines)

            # 执行任务
            with LogArchiveManager(
                    self.config_path,
                    argv,
                    config=app_config,
                    progress_callback=lambda current, total: self.
                    progress_callback(self.task_id, current, total)) as lam:
                self._lam = lam
                lam.stop_event = self._stop_event
                lam.pause_event = self._pause_event
                lam.logger.addHandler(self._create_queue_handler())

                # 发送文件夹信息
                if hasattr(lam, 'folder_list'):
                    folders = lam.folder_list
                    self.log_callback(self.task_id, f"找到 {len(folders)} 个文件夹")

                    for i, folder in enumerate(folders):
                        if self._stop_event.is_set():
                            break

                        folder_info = {
                            'index':
                            i + 1,
                            'name':
                            folder.new_name,
                            'path':
                            folder.orig_path,
                            'modified_time':
                            time.strftime('%Y-%m-%d %H:%M:%S',
                                          time.localtime(folder.m_time))
                        }
                        self.folder_callback(self.task_id, folder_info)

                    self.progress_callback(self.task_id, 0, len(folders))

                if self._stop_event.is_set():
                    self.status_callback(self.task_id, TaskStatus.INTERRUPTED,
                                         "任务被中断")
                    self.log_callback(self.task_id, "任务被用户中断")
                    return

                # 运行核心任务
                lam.run()

                if self._stop_event.is_set():
                    self.status_callback(self.task_id, TaskStatus.INTERRUPTED,
                                         "任务被中断")
                    self.log_callback(self.task_id, "任务被用户中断")
                else:
                    self.status_callback(self.task_id, TaskStatus.COMPLETED,
                                         "任务完成")
                    self.log_callback(self.task_id, "=" * 60)
                    self.log_callback(
                        self.task_id,
                        f"任务 [{self.task_config.task_name}] 执行完成")
                    self.log_callback(self.task_id, "=" * 60)

        except Exception as e:
            import traceback
            error_msg = f"任务执行失败: {str(e)}"
            self.log_callback(self.task_id, f"错误: {error_msg}")
            self.log_callback(self.task_id, traceback.format_exc())
            self.status_callback(self.task_id, TaskStatus.FAILED, error_msg)
        finally:
            self._stop_log_processor()
            self._running = False

    def _build_argv(self) -> List[str]:
        """构建命令行参数"""
        config = self.task_config
        argv = [
            f"-n{config.task_name}", f"-m{config.machine_index}",
            f"-d{config.directory}"
        ]

        if config.archive_dir:
            argv.append(f"-a{config.archive_dir}")
        if config.debug:
            argv.append("--debug")
        if config.ccdisable:
            argv.append("--ccdisable")
        if config.ardisable:
            argv.append("--ardisable")
        if config.zip_qty:
            argv.append(f"-q{config.zip_qty}")
        if config.zip_args:
            argv.append(f"-z{config.zip_args}")
        if config.language:
            argv.append(f"-l{config.language}")

        argv.append(
            f"-tc{config.cc_time}-z{config.zip_time}-w{config.wait_time}")

        return argv

    def _load_machines(self) -> List[dict]:
        """加载机器配置"""
        try:
            import yaml
            config_path = self.config_path
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f)
                    return data.get('machines', [])
        except Exception as e:
            print(f"加载机器配置失败: {e}")
        return []

    def _create_queue_handler(self) -> logging.Handler:
        """创建队列日志处理器"""

        class QueueHandler(logging.Handler):

            def __init__(self, queue):
                super().__init__()
                self.queue = queue
                self.setFormatter(logging.Formatter('%(message)s'))

            def emit(self, record):
                try:
                    msg = self.format(record)
                    if msg and not msg.isspace():
                        self.queue.put_nowait(msg)
                except Exception:
                    pass

        return QueueHandler(self._log_queue)

    def _start_log_processor(self):
        """启动日志处理线程"""
        self._log_thread = threading.Thread(target=self._process_log_queue,
                                            daemon=True)
        self._log_thread.start()

    def _stop_log_processor(self):
        """停止日志处理线程"""
        self._log_queue.put(None)
        if self._log_thread and self._log_thread.is_alive():
            self._log_thread.join(timeout=2.0)

    def _process_log_queue(self):
        """处理日志队列"""
        while self._running or not self._log_queue.empty():
            try:
                msg = self._log_queue.get(timeout=0.1)
                if msg is None:
                    break
                if msg:
                    self.log_callback(self.task_id, msg)
            except queue.Empty:
                continue
            except Exception:
                break
