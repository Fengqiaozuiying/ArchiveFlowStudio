######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
#        Unified Launcher            #
#    命令行模式 + GUI模式            #
#                                    #
######################################

#! python3.13
import os
import sys
import time
import threading
import queue
import uuid
import json
import socket
import argparse
import logging
import subprocess
import re
import shutil
import contextlib
import io
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Callable, Any

# 导入原有模块
try:
    from Modules import LogArchiveManager
    from Modules.LogArchiveManager import AppConfig
except ImportError:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    try:
        from Modules import LogArchiveManager
        from Modules.LogArchiveManager import AppConfig
    except ImportError:
        print("警告: 无法导入LogArchiveManager模块，部分功能可能不可用")
        LogArchiveManager = None
        AppConfig = None

# 设置编码
if sys.platform == 'win32':
    import locale
    locale.setlocale(locale.LC_ALL, 'zh_CN.UTF-8')


# ==================== 数据类定义 ====================
@dataclass
class FolderInfo:
    """文件夹信息数据类"""
    index: int
    path: str
    name: str
    modified_time: str
    cc_status: str = '等待中'
    cc_files: int = 0
    archive_status: str = '等待中'
    archive_size: str = ''
    archive_path: str = ''


@dataclass
class TaskConfig:
    """任务配置数据类（用于保存/加载）"""
    config_name: str
    task_name: str
    machine_index: int
    directory: str
    archive_dir: str
    debug: bool
    ccdisable: bool
    ardisable: bool
    zip_qty: int
    zip_args: str
    language: str
    cc_time: int
    zip_time: int
    wait_time: int
    created_time: str
    description: str = ""


@dataclass
class TaskInfo:
    """任务信息数据类"""
    task_id: str
    task_name: str
    machine: str
    machine_index: int
    directory: str
    archive_dir: Optional[str] = None
    status: str = 'pending'
    start_time: float = 0
    end_time: Optional[float] = None
    total_folders: int = 0
    processed_folders: int = 0
    folders: List[FolderInfo] = None
    process: subprocess.Popen = None
    stdout_queue: queue.Queue = None
    stderr_queue: queue.Queue = None
    thread: threading.Thread = None
    error_message: Optional[str] = None
    debug: bool = False
    ccdisable: bool = False
    ardisable: bool = False
    zip_qty: int = 50
    zip_args: Optional[str] = None
    language: str = 'zh_cn'
    cc_time: int = 10
    zip_time: int = 100
    wait_time: int = 5
    current_archive_index: int = 0
    current_animation: str = ""
    current_progress: int = 0
    log_text: Any = None
    animation_text: Any = None
    tree: Any = None
    _labels: dict = None
    _progress: Any = None


# ==================== 日志处理器 ====================
class QueuedLogHandler(logging.Handler):
    """将日志发送到队列的处理器"""

    def __init__(self, log_queue: queue.Queue):
        super().__init__()
        self.log_queue = log_queue
        self.setFormatter(logging.Formatter('%(message)s'))

    def emit(self, record):
        try:
            msg = self.format(record)
            if msg and not msg.isspace():
                self.log_queue.put_nowait(msg)
        except:
            pass


class LogParser:
    """日志解析器，用于从输出中提取信息"""

    def __init__(self, task_info: TaskInfo, update_callback: Callable):
        self.task = task_info
        self.update_callback = update_callback
        self.current_folder_index = 0
        self.archive_processed = 0
        self.archive_total = 0

    def parse_line(self, line: str):
        """解析单行日志"""
        if not line:
            return

        # 解析文件夹总数
        if "Folder Scanning finished : total" in line:
            match = re.search(r'total (\d+) folders', line)
            if match:
                self.task.total_folders = int(match.group(1))
                self.update_callback('total_folders', self.task.total_folders)

        # 解析文件夹列表: -> [1/17] [2026-01-12 17:15:21] G:\...
        elif line.startswith('-> ['):
            match = re.search(r'-> \[(\d+)/(\d+)\] \[([\d\-: ]+)\] (.+)', line)
            if match:
                idx = int(match.group(1))
                total = int(match.group(2))
                mod_time = match.group(3)
                path = match.group(4)
                name = path.split('\\')[-1] if '\\' in path else path.split(
                    '/')[-1]

                folder = FolderInfo(index=idx,
                                    path=path,
                                    name=name,
                                    modified_time=mod_time)
                if self.task.folders is None:
                    self.task.folders = []
                self.task.folders.append(folder)
                self.update_callback('add_folder', folder)

        # 解析CC任务开始
        elif "[CC]  [>>>>]" in line:
            match = re.search(r'\[CC\]  \[>>>>\] (.+)', line)
            if match:
                path = match.group(1).strip()
                self._update_folder_status(path, 'cc_status', '处理中')

        # 解析CC任务处理文件数
        elif "Handled" in line and "files at" in line:
            match = re.search(r'Handled (\d+) files at \'(.+)\'', line)
            if match:
                files = int(match.group(1))
                path = match.group(2)
                self._update_folder_status(path, 'cc_files', files)
                self._update_folder_status(path, 'cc_status', f'已处理{files}个文件')

        # 解析CC任务完成
        elif "[CC]  [Done]" in line:
            match = re.search(r'\[CC\]  \[Done\] (\d+)/(\d+) \.\.\.(.+)', line)
            if match:
                idx = int(match.group(1))
                if self.task.folders:
                    for folder in self.task.folders:
                        if folder.index == idx:
                            folder.cc_status = '✓ 完成'
                            self.update_callback('update_folder', folder)
                            break

        # 解析压缩任务开始
        elif "[AR]  [>>>>]" in line:
            match = re.search(r'\[AR\]  \[>>>>\] (.+)', line)
            if match:
                path = match.group(1).strip()
                self._update_folder_status(path, 'archive_status', '压缩中')

        # 解析压缩创建完成
        elif "[AR]  [Created]" in line:
            match = re.search(r'\[AR\]  \[Created\] (.+)', line)
            if match:
                archive_path = match.group(1).strip()
                self.update_callback('archive_created', archive_path)

        # 解析压缩删除完成
        elif "[AR]  [Deleted]" in line:
            match = re.search(r'\[AR\]  \[Deleted\] (.+)', line)
            if match:
                path = match.group(1).strip().strip("'")
                self._update_folder_status(path, 'archive_status', '✓ 已完成')
                self.task.processed_folders += 1
                self.update_callback('processed_folders',
                                     self.task.processed_folders)

        # 解析压缩完成
        elif "[AR]  [Done]" in line:
            match = re.search(r'\[AR\]  \[Done\] (.+)', line)
            if match:
                archive_path = match.group(1).strip()
                self.update_callback('archive_done', archive_path)

        # 解析压缩跳过
        elif "[AR]  [Skip]" in line:
            match = re.search(r'\[AR\]  \[Skip\]\s+\[(.*?)\]\s+(.+)', line)
            if match:
                time_left = match.group(1)
                path = match.group(2)
                self._update_folder_status(path, 'archive_status',
                                           f'跳过({time_left})')

        # 解析压缩错误
        elif "[AR]  [Error]" in line:
            match = re.search(r'\[AR\]  \[Error\] (.+)', line)
            if match:
                path = match.group(1)
                self._update_folder_status(path, 'archive_status', '✗ 错误')

        # 解析ZipStart
        elif "-> ZipStart:" in line:
            match = re.search(r'-> ZipStart: (\d+)/(\d+) \| (\d+)/(\d+)', line)
            if match:
                processed = int(match.group(1))
                total_qty = int(match.group(2))
                current = int(match.group(3))
                total = int(match.group(4))
                self.archive_processed = processed
                self.archive_total = total
                self.update_callback('zip_progress',
                                     (processed, total_qty, current, total))

        # 解析压缩动画
        elif "|" in line and ("█" in line or "%" in line or ">" in line):
            match = re.search(r'(\d+)%', line)
            if match:
                progress = int(match.group(1))
                self.task.current_progress = progress
                self.update_callback('animation_progress', progress)

            match = re.search(r'\+ (.+?)(?:\s*$|\s+\[)', line)
            if match:
                filename = match.group(1).strip()
                if len(filename) > 40:
                    filename = ".." + filename[-38:]
                self.update_callback('current_file', filename)

            self.task.current_animation = line
            self.update_callback('animation', line)

    def _update_folder_status(self, path: str, attr: str, value):
        """更新文件夹状态"""
        if not self.task.folders:
            return
        for folder in self.task.folders:
            if folder.path == path or path.endswith(folder.name):
                if attr == 'cc_status':
                    folder.cc_status = value
                elif attr == 'cc_files':
                    folder.cc_files = value
                elif attr == 'archive_status':
                    folder.archive_status = value
                self.update_callback('update_folder', folder)
                break


class TaskRunner:
    """在独立线程中运行Archive任务"""

    def __init__(self, config_path: str, task_config: dict, task_id: str,
                 log_queue: queue.Queue, status_callback: Callable):
        self.config_path = config_path
        self.task_config = task_config
        self.task_id = task_id
        self.log_queue = log_queue
        self.status_callback = status_callback
        self.lam = None
        self._stop_event = threading.Event()

    def _build_argv(self) -> list:
        """从任务配置构建命令行参数"""
        argv = [
            f"-n{self.task_config['task_name']}",
            f"-m{self.task_config['machine_index']}",
            f"-d{self.task_config['directory']}"
        ]

        if self.task_config.get('archive_dir'):
            argv.append(f"-a{self.task_config['archive_dir']}")

        if self.task_config.get('debug'):
            argv.append("--debug")

        if self.task_config.get('ccdisable'):
            argv.append("--ccdisable")

        if self.task_config.get('ardisable'):
            argv.append("--ardisable")

        if self.task_config.get('zip_qty'):
            argv.append(f"-q{self.task_config['zip_qty']}")

        if self.task_config.get('zip_args'):
            argv.append(f"-z{self.task_config['zip_args']}")

        if self.task_config.get('language'):
            argv.append(f"-l{self.task_config['language']}")

        cc_time = self.task_config.get('cc_time', 10)
        zip_time = self.task_config.get('zip_time', 100)
        wait_time = self.task_config.get('wait_time', 5)
        argv.append(f"-tc{cc_time}-z{zip_time}-w{wait_time}")

        return argv

    def stop(self):
        """请求停止任务"""
        self._stop_event.set()
        if self.lam:
            try:
                if hasattr(self.lam, 'interrupted'):
                    self.lam.interrupted = True
            except:
                pass

    def run(self):
        """运行任务的主方法"""
        try:
            self.status_callback(self.task_id, 'running', '任务启动中...')

            print(f"[TaskRunner] 开始运行任务 {self.task_id}")

            # 创建缓冲区
            stdout_buffer = io.StringIO()
            stderr_buffer = io.StringIO()

            # 配置日志处理器
            handler = QueuedLogHandler(self.log_queue)
            root_logger = logging.getLogger()
            old_handlers = root_logger.handlers.copy()
            root_logger.handlers.clear()
            root_logger.addHandler(handler)
            root_logger.setLevel(logging.DEBUG)

            argv = self._build_argv()
            # print(f"[TaskRunner] 命令行参数: {argv}")

            if LogArchiveManager is None:
                self.log_queue.put("错误: 无法加载LogArchiveManager模块")
                self.status_callback(self.task_id, 'failed', '模块加载失败')
                return

            # 使用 contextlib 重定向 stdout/stderr
            with contextlib.redirect_stdout(
                    stdout_buffer), contextlib.redirect_stderr(stderr_buffer):
                # 启动一个线程来实时读取缓冲区
                def read_stdout():
                    while True:
                        content = stdout_buffer.getvalue()
                        if content:
                            lines = content.split('\n')
                            for line in lines[:-1]:
                                if line.strip():
                                    self.log_queue.put(line)
                            stdout_buffer.truncate(0)
                            stdout_buffer.seek(0)
                        time.sleep(0.05)
                        if self._stop_event.is_set():
                            break

                def read_stderr():
                    while True:
                        content = stderr_buffer.getvalue()
                        if content:
                            lines = content.split('\n')
                            for line in lines[:-1]:
                                if line.strip():
                                    self.log_queue.put(f"[STDERR] {line}")
                            stderr_buffer.truncate(0)
                            stderr_buffer.seek(0)
                        time.sleep(0.05)
                        if self._stop_event.is_set():
                            break

                stdout_reader = threading.Thread(target=read_stdout)
                stderr_reader = threading.Thread(target=read_stderr)
                stdout_reader.daemon = True
                stderr_reader.daemon = True
                stdout_reader.start()
                stderr_reader.start()

                with LogArchiveManager(self.config_path, argv) as lam:
                    self.lam = lam
                    lam.stop_event = self._stop_event

                    print(f"[TaskRunner] LogArchiveManager 已创建")

                    if hasattr(lam, 'folder_list'):
                        folders = lam.folder_list
                        print(f"[TaskRunner] 找到 {len(folders)} 个文件夹")
                        self.status_callback(self.task_id,
                                             'running',
                                             f'找到 {len(folders)} 个文件夹',
                                             folders_count=len(folders))

                        for folder in folders:
                            try:
                                mtime = datetime.fromtimestamp(folder.m_time)
                                folder_info = {
                                    'name': folder.new_name,
                                    'date': mtime.strftime('%Y-%m-%d'),
                                    'time': mtime.strftime('%H:%M:%S'),
                                    'path': folder.orig_path
                                }
                                self.log_queue.put(
                                    f"FOLDER:{json.dumps(folder_info)}")
                            except Exception as e:
                                print(f"[TaskRunner] 发送文件夹失败: {e}")

                    if self._stop_event.is_set():
                        self.status_callback(self.task_id, 'interrupted',
                                             '任务被中断')
                        return

                    print(f"[TaskRunner] 开始执行 lam.run()")
                    lam.run()
                    print(f"[TaskRunner] lam.run() 执行完成")

                    if self._stop_event.is_set():
                        self.status_callback(self.task_id, 'interrupted',
                                             '任务被中断')
                    else:
                        self.status_callback(self.task_id, 'completed', '任务完成')

        except Exception as e:
            error_msg = f"任务执行失败: {str(e)}"
            import traceback
            traceback.print_exc()
            self.log_queue.put(f"错误: {error_msg}")
            self.status_callback(self.task_id,
                                 'failed',
                                 error_msg,
                                 error=error_msg)
        finally:
            root_logger.handlers.clear()
            for handler in old_handlers:
                root_logger.addHandler(handler)
            print(f"[TaskRunner] 任务结束")


# ==================== 外部接口 ====================
class ExternalAPI:
    """外部接口 - 用于从其他程序添加任务"""

    def __init__(self, app):
        self.app = app
        self.server_thread = None
        self.running = False
        self.host = 'localhost'
        self.port = 9876
        self.server = None

    def start(self):
        if self.server_thread and self.server_thread.is_alive():
            return
        self.running = True
        self.server_thread = threading.Thread(target=self._server_loop)
        self.server_thread.daemon = True
        self.server_thread.start()
        print(f"外部接口已启动，监听 {self.host}:{self.port}")

    def stop(self):
        self.running = False
        if self.server:
            try:
                self.server.close()
            except:
                pass

    def _server_loop(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.server.bind((self.host, self.port))
            self.server.listen(5)
            self.server.settimeout(1.0)
            while self.running:
                try:
                    client, addr = self.server.accept()
                    client.settimeout(5.0)
                    threading.Thread(target=self._handle_client,
                                     args=(client, addr)).start()
                except socket.timeout:
                    continue
                except Exception as e:
                    if self.running:
                        print(f"外部接口接受连接错误: {e}")
        except Exception as e:
            print(f"外部接口启动失败: {e}")
        finally:
            try:
                self.server.close()
            except:
                pass

    def _handle_client(self, client, addr):
        try:
            data = client.recv(8192).decode('utf-8')
            if not data:
                return
            try:
                request = json.loads(data)
            except:
                self._send_response(client, {
                    'status': 'error',
                    'message': '无效的JSON格式'
                })
                return
            command = request.get('command', '')
            if command == 'add_task':
                response = self._handle_add_task(request)
            elif command == 'list_tasks':
                response = self._handle_list_tasks()
            elif command == 'stop_task':
                response = self._handle_stop_task(request)
            elif command == 'get_status':
                response = self._handle_get_status(request)
            else:
                response = {'status': 'error', 'message': f'未知命令: {command}'}
            self._send_response(client, response)
        except Exception as e:
            self._send_response(client, {'status': 'error', 'message': str(e)})
        finally:
            client.close()

    def _send_response(self, client, response):
        try:
            response_str = json.dumps(response, ensure_ascii=False)
            client.send(response_str.encode('utf-8'))
        except:
            pass

    def _handle_add_task(self, request):
        config = request.get('config', {})
        required = ['task_name', 'directory']
        for req in required:
            if req not in config:
                return {'status': 'error', 'message': f'缺少必要参数: {req}'}
        task_config = {
            'task_name': config.get('task_name'),
            'machine_index': config.get('machine_index', 0),
            'directory': config.get('directory'),
            'archive_dir': config.get('archive_dir', ''),
            'debug': config.get('debug', False),
            'ccdisable': config.get('ccdisable', False),
            'ardisable': config.get('ardisable', False),
            'zip_qty': config.get('zip_qty', 50),
            'zip_args': config.get('zip_args', 't7z-mx5-mmt2'),
            'language': config.get('language', 'zh_cn'),
            'cc_time': config.get('cc_time', 10),
            'zip_time': config.get('zip_time', 100),
            'wait_time': config.get('wait_time', 5)
        }
        task_id = self.app.add_task_from_config(task_config)
        return {'status': 'success', 'message': '任务已添加', 'task_id': task_id}

    def _handle_list_tasks(self):
        tasks = []
        for task_id, task in self.app.tasks.items():
            tasks.append({
                'task_id':
                task_id,
                'task_name':
                task.task_name,
                'status':
                task.status,
                'start_time':
                task.start_time,
                'folders_count':
                len(task.folders) if task.folders else 0
            })
        return {'status': 'success', 'tasks': tasks}

    def _handle_stop_task(self, request):
        task_id = request.get('task_id')
        if not task_id:
            return {'status': 'error', 'message': '缺少task_id参数'}
        if task_id not in self.app.tasks:
            return {'status': 'error', 'message': f'任务不存在: {task_id}'}
        task = self.app.tasks[task_id]
        if task.status not in ['running', 'pending']:
            return {'status': 'error', 'message': '任务已结束'}
        if hasattr(task, 'runner'):
            task.runner.stop()
        return {'status': 'success', 'message': '正在停止任务'}

    def _handle_get_status(self, request):
        task_id = request.get('task_id')
        if not task_id:
            return {'status': 'error', 'message': '缺少task_id参数'}
        if task_id not in self.app.tasks:
            return {'status': 'error', 'message': f'任务不存在: {task_id}'}
        task = self.app.tasks[task_id]
        return {
            'status': 'success',
            'task_info': {
                'task_id': task_id,
                'task_name': task.task_name,
                'status': task.status,
                'start_time': task.start_time,
                'end_time': task.end_time,
                'folders_count': len(task.folders) if task.folders else 0,
                'error_message': task.error_message
            }
        }


# ==================== GUI类 ====================
class ArchiveManagerGUI:
    """主GUI应用程序"""

    CONFIG_DIR = os.path.join(os.path.expanduser('~'), '.autoarchive')
    CONFIG_FILE = os.path.join(CONFIG_DIR, 'saved_configs.json')

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Auto Archive Manager - v0.9")
        self.root.geometry("1400x900")
        self.root.minsize(1200, 800)

        try:
            self.root.iconbitmap(default="LogArchiveManager.ico")
        except:
            pass

        os.makedirs(self.CONFIG_DIR, exist_ok=True)

        self.config_path = self._find_config_path()
        self.tasks: Dict[str, TaskInfo] = {}
        self.current_task_id: Optional[str] = None
        self.notebook_tabs: Dict[str, ttk.Frame] = {}
        self.saved_configs: Dict[str, TaskConfig] = {}

        self._load_configs()
        self._create_menu()
        self._create_main_layout()
        self._create_status_bar()
        self._update_logs()

        self.api = ExternalAPI(self)
        self.api.start()

    def _find_config_path(self) -> str:
        """查找machines.yaml配置文件路径"""
        if getattr(sys, "frozen", False):
            # 打包后的exe，配置文件在exe同目录
            cfg = os.path.join(os.path.dirname(sys.executable),
                               "machines.yaml")
        else:
            # 开发环境，配置文件在当前工作目录
            cfg = os.path.abspath("machines.yaml")

        # 检查配置文件是否存在
        if os.path.exists(cfg):
            return cfg

        # 配置文件不存在，弹窗报错并退出
        error_msg = f"""配置文件未找到！

    程序需要在以下位置找到 machines.yaml 配置文件：
    • {cfg}

    请确保配置文件存在，然后重新运行程序。

    如果配置文件在其他位置，请将其复制到上述路径。"""

        # 使用 messagebox 显示错误（如果 tkinter 可用）
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()  # 隐藏主窗口
            messagebox.showerror("错误 - 配置文件未找到", error_msg)
            root.destroy()
        except:
            # 如果 tkinter 不可用，打印到控制台
            print(error_msg)

        # 退出程序
        sys.exit(1)

    def _center_window(self, window, width: int = None, height: int = None):
        """将窗口居中显示"""
        window.withdraw()
        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()
        if width is None:
            width = 600
        if height is None:
            height = 400
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.deiconify()

    def _create_menu(self):
        """创建菜单"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="新建任务",
                              command=self.new_task_dialog,
                              accelerator="Ctrl+N")
        file_menu.add_separator()
        file_menu.add_command(label="导入配置", command=self.import_config)
        file_menu.add_command(label="导出配置", command=self.export_config)
        file_menu.add_separator()
        file_menu.add_command(label="退出",
                              command=self.root.quit,
                              accelerator="Ctrl+Q")

        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="视图", menu=view_menu)
        view_menu.add_command(label="关闭当前标签",
                              command=self.close_current_tab,
                              accelerator="Ctrl+W")
        view_menu.add_separator()
        view_menu.add_command(label="清除已完成任务",
                              command=self.clear_completed_tasks)

        config_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="配置", menu=config_menu)
        config_menu.add_command(label="保存当前配置",
                                command=self.save_current_config)
        config_menu.add_command(label="加载配置", command=self.load_config_dialog)

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="关于", command=self.show_about)

        self.root.bind('<Control-n>', lambda e: self.new_task_dialog())
        self.root.bind('<Control-q>', lambda e: self.root.quit())
        self.root.bind('<Control-w>', lambda e: self.close_current_tab())

    def _create_main_layout(self):
        """创建主布局"""
        main_frame = ttk.Frame(self.root, padding="3")
        main_frame.pack(fill=tk.BOTH, expand=True)

        toolbar = ttk.Frame(main_frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(toolbar, text="新建任务",
                   command=self.new_task_dialog).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="停止任务",
                   command=self.stop_current_task).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="清除已完成",
                   command=self.clear_completed_tasks).pack(side=tk.LEFT,
                                                            padx=2)

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT,
                                                        fill=tk.Y,
                                                        padx=10)

        ttk.Button(toolbar, text="保存配置",
                   command=self.save_current_config).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="加载配置",
                   command=self.load_config_dialog).pack(side=tk.LEFT, padx=2)

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT,
                                                        fill=tk.Y,
                                                        padx=10)

        self.task_indicator = ttk.Label(toolbar, text="就绪", foreground="green")
        self.task_indicator.pack(side=tk.LEFT, padx=5)

        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._create_welcome_tab()
        self.notebook.bind('<<NotebookTabChanged>>', self._on_tab_changed)

    def _create_welcome_tab(self):
        """欢迎页"""
        welcome_frame = ttk.Frame(self.notebook)
        self.notebook.add(welcome_frame, text="欢迎")

        config_status = "✓ 已找到" if os.path.exists(
            self.config_path) else "✗ 未找到"

        welcome_text = f"""Auto Archive Manager v5.0 - 统一启动器

欢迎使用可视化启动器

系统状态:
• machines.yaml: {config_status}
  路径: {self.config_path}

功能特点：
• 命令行模式 - 带参数运行时使用原LAM_Launcher功能
• GUI模式 - 双击运行时启动可视化界面
• 实时日志显示 - 完整显示所有输出
• 文件夹列表监控 - 显示每个文件夹的处理状态
• 压缩动画显示 - 实时显示压缩进度
• 多任务并行处理 - 每个任务独立标签页
• 配置管理 - 保存/加载常用配置
• 外部接口 - 可从其他程序添加任务

使用方法：
• 命令行: AutoArchiveManager.exe -n"任务名" -m0 -d"C:\\Work"
• GUI模式: 直接双击运行程序

快捷键：
  Ctrl+N - 新建任务
  Ctrl+W - 关闭当前标签
  Ctrl+Q - 退出程序
"""

        label = ttk.Label(welcome_frame,
                          text=welcome_text,
                          font=('Arial', 11),
                          justify=tk.LEFT)
        label.pack(expand=True, padx=50, pady=50)

    def _create_status_bar(self):
        """状态栏"""
        status_frame = ttk.Frame(self.root, relief=tk.SUNKEN, padding=(2, 1))
        status_frame.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_label = ttk.Label(status_frame, text="就绪", anchor=tk.W)
        self.status_label.pack(side=tk.LEFT)

        self.task_count_label = ttk.Label(status_frame,
                                          text="活动任务: 0",
                                          anchor=tk.E)
        self.task_count_label.pack(side=tk.RIGHT, padx=10)

        self.api_status_label = ttk.Label(status_frame,
                                          text="外部接口: 运行中",
                                          foreground="green",
                                          anchor=tk.E)
        self.api_status_label.pack(side=tk.RIGHT, padx=10)

    def _create_task_tab(self, task_id: str, task_info: TaskInfo):
        """创建任务标签页"""
        tab_frame = ttk.Frame(self.notebook)

        status_icon = ""
        if task_info.status == 'running':
            status_icon = " ▶"
        elif task_info.status == 'completed':
            status_icon = " ✓"
        elif task_info.status == 'failed':
            status_icon = " ✗"
        elif task_info.status == 'interrupted':
            status_icon = " ⏸"

        tab_text = f"{task_info.task_name[:20]}{status_icon}"
        self.notebook.add(tab_frame, text=tab_text)
        self.notebook.select(tab_frame)
        self.notebook_tabs[task_id] = tab_frame

        paned = ttk.PanedWindow(tab_frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=1)

        info_frame = ttk.LabelFrame(left_frame, text="任务信息", padding="5")
        info_frame.pack(fill=tk.X, pady=(0, 5))

        info_grid = ttk.Frame(info_frame)
        info_grid.pack(fill=tk.X)

        ttk.Label(info_grid, text="任务名称:").grid(row=0,
                                                column=0,
                                                sticky=tk.W,
                                                padx=5)
        self._create_task_label(info_grid,
                                task_id,
                                "task_name",
                                task_info.task_name,
                                row=0,
                                col=1)

        ttk.Label(info_grid, text="机器:").grid(row=0,
                                              column=2,
                                              sticky=tk.W,
                                              padx=(20, 5))
        self._create_task_label(info_grid,
                                task_id,
                                "machine",
                                task_info.machine,
                                row=0,
                                col=3)

        ttk.Label(info_grid, text="状态:").grid(row=0,
                                              column=4,
                                              sticky=tk.W,
                                              padx=(20, 5))
        self._create_task_label(info_grid,
                                task_id,
                                "status",
                                task_info.status,
                                row=0,
                                col=5)

        ttk.Label(info_grid, text="工作目录:").grid(row=1,
                                                column=0,
                                                sticky=tk.W,
                                                padx=5,
                                                pady=5)
        dir_label = ttk.Label(info_grid,
                              text=task_info.directory[:60],
                              foreground="blue",
                              cursor="hand2")
        dir_label.grid(row=1, column=1, columnspan=5, sticky=tk.W)
        dir_label.bind("<Button-1>",
                       lambda e, d=task_info.directory: self._open_folder(d))

        progress_frame = ttk.Frame(info_grid)
        progress_frame.grid(row=2,
                            column=0,
                            columnspan=6,
                            sticky=tk.W + tk.E,
                            pady=5)

        ttk.Label(progress_frame, text="进度:").pack(side=tk.LEFT)
        self._create_task_label(progress_frame,
                                task_id,
                                "progress",
                                "0/0",
                                as_pack=True)
        ttk.Label(progress_frame, text="  耗时:").pack(side=tk.LEFT)
        self._create_task_label(progress_frame,
                                task_id,
                                "duration",
                                "00:00:00",
                                as_pack=True)

        self._create_task_progress(left_frame, task_id)

        animation_frame = ttk.LabelFrame(left_frame, text="实时状态", padding="5")
        animation_frame.pack(fill=tk.X, pady=5)
        animation_text = tk.Text(animation_frame,
                                 height=6,
                                 font=('Consolas', 9),
                                 wrap=tk.NONE)
        animation_text.pack(fill=tk.BOTH, expand=True)
        animation_text.config(state=tk.DISABLED)
        task_info.animation_text = animation_text

        list_frame = ttk.LabelFrame(left_frame, text="文件夹列表", padding="5")
        list_frame.pack(fill=tk.BOTH, expand=True)

        columns = ('index', 'name', 'modified_time', 'cc_status',
                   'archive_status')
        tree = ttk.Treeview(list_frame,
                            columns=columns,
                            show='headings',
                            height=12)
        tree.heading('index', text='序号')
        tree.heading('name', text='文件夹名')
        tree.heading('modified_time', text='修改时间')
        tree.heading('cc_status', text='CC状态')
        tree.heading('archive_status', text='压缩状态')
        tree.column('index', width=50)
        tree.column('name', width=250)
        tree.column('modified_time', width=140)
        tree.column('cc_status', width=120)
        tree.column('archive_status', width=120)

        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        task_info.tree = tree

        right_frame = ttk.Frame(paned)
        paned.add(right_frame, weight=1)

        log_frame = ttk.LabelFrame(right_frame, text="运行日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True)
        log_text = scrolledtext.ScrolledText(log_frame,
                                             wrap=tk.WORD,
                                             font=('Consolas', 9))
        log_text.pack(fill=tk.BOTH, expand=True)
        log_text.tag_config('info', foreground='black')
        log_text.tag_config('warning', foreground='orange')
        log_text.tag_config('error', foreground='red')
        log_text.tag_config('success', foreground='green')
        task_info.log_text = log_text

    def _create_task_label(self,
                           parent,
                           task_id,
                           attr,
                           text,
                           row=None,
                           col=None,
                           as_pack=False):
        label = ttk.Label(parent, text=str(text))
        if as_pack:
            label.pack(side=tk.LEFT, padx=2)
        else:
            label.grid(row=row, column=col, sticky=tk.W)
        if not hasattr(self.tasks[task_id], '_labels'):
            self.tasks[task_id]._labels = {}
        self.tasks[task_id]._labels[attr] = label
        return label

    def _create_task_progress(self, parent, task_id):
        progress_frame = ttk.Frame(parent)
        progress_frame.pack(fill=tk.X, padx=5, pady=2)
        progress = ttk.Progressbar(
            progress_frame,
            mode='indeterminate'
            if self.tasks[task_id].status == 'running' else 'determinate')
        progress.pack(fill=tk.X)
        if self.tasks[task_id].status == 'running':
            progress.start(10)
        self.tasks[task_id]._progress = progress

    def _open_folder(self, path):
        try:
            os.startfile(path)
        except:
            messagebox.showerror("错误", f"无法打开文件夹: {path}")

    def _on_tab_changed(self, event):
        selected = self.notebook.select()
        if selected:
            for task_id, frame in self.notebook_tabs.items():
                if str(frame) == selected:
                    self.current_task_id = task_id
                    break

    def _update_logs(self):
        """更新日志显示"""
        for task_id, task in self.tasks.items():
            if hasattr(task, 'log_text') and task.stdout_queue:
                try:
                    while True:
                        msg = task.stdout_queue.get_nowait()
                        if msg:
                            task.log_text.insert(tk.END, msg + '\n')
                            task.log_text.see(tk.END)
                except queue.Empty:
                    pass

            if hasattr(task, '_labels') and 'duration' in task._labels:
                if task.status == 'running':
                    duration = time.time() - task.start_time
                    hours = int(duration // 3600)
                    minutes = int((duration % 3600) // 60)
                    seconds = int(duration % 60)
                    task._labels['duration'].config(
                        text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")
                elif task.end_time:
                    duration = task.end_time - task.start_time
                    hours = int(duration // 3600)
                    minutes = int((duration % 3600) // 60)
                    seconds = int(duration % 60)
                    task._labels['duration'].config(
                        text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")

        active_count = sum(1 for t in self.tasks.values()
                           if t.status in ['pending', 'running'])
        self.task_count_label.config(text=f"活动任务: {active_count}")
        self.root.after(50, self._update_logs)

    def _update_task_ui(self, task_id: str, action: str, data=None):
        """更新任务UI的回调"""
        if task_id not in self.tasks:
            return
        task = self.tasks[task_id]

        if action == 'total_folders':
            task.total_folders = data
            if hasattr(task, '_labels') and 'progress' in task._labels:
                task._labels['progress'].config(text=f"0/{data}")
        elif action == 'add_folder' and isinstance(data, FolderInfo):
            if hasattr(task, 'tree'):
                task.tree.insert('',
                                 'end',
                                 values=(data.index, data.name,
                                         data.modified_time, data.cc_status,
                                         data.archive_status))
        elif action == 'update_folder' and isinstance(data, FolderInfo):
            if hasattr(task, 'tree'):
                for item in task.tree.get_children():
                    values = task.tree.item(item, 'values')
                    if values and values[0] == str(data.index):
                        task.tree.item(
                            item,
                            values=(data.index, data.name, data.modified_time,
                                    data.cc_status, data.archive_status))
                        break
        elif action == 'processed_folders':
            task.processed_folders = data
            if hasattr(task, '_labels') and 'progress' in task._labels:
                task._labels['progress'].config(
                    text=f"{data}/{task.total_folders}")
        elif action == 'animation' and hasattr(task, 'animation_text'):
            task.animation_text.config(state=tk.NORMAL)
            task.animation_text.delete('1.0', tk.END)
            task.animation_text.insert('1.0', data)
            task.animation_text.see(tk.END)
            task.animation_text.config(state=tk.DISABLED)
        elif action == 'animation_progress' and hasattr(task, '_progress'):
            if task._progress['mode'] == 'indeterminate':
                task._progress.stop()
                task._progress['mode'] = 'determinate'
            task._progress['value'] = data

    def _get_machines_from_config(self):
        """获取机器列表"""
        machines = []
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    import yaml
                    config = yaml.safe_load(f)
                    if config and 'machines' in config:
                        for i, m in enumerate(config['machines']):
                            machines.append({
                                'name': m.get('machine', f'机器{i}'),
                                'directory': m.get('directory', ''),
                                'index': i
                            })
        except Exception as e:
            print(f"读取配置文件失败: {e}")
        if not machines:
            machines.append({
                'name': '默认',
                'directory': os.getcwd(),
                'index': 0
            })
        return machines

    def new_task_dialog(self, config_to_load: Optional[TaskConfig] = None):
        """新建任务对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("新建任务")
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_window(dialog, 620, 620)

        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(main_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame,
                                  orient="vertical",
                                  command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 显示配置文件路径
        config_frame = ttk.Frame(scrollable_frame)
        config_frame.pack(fill=tk.X, pady=5)
        ttk.Label(config_frame, text="配置文件:",
                  foreground="gray").pack(side=tk.LEFT)
        config_label = ttk.Label(config_frame,
                                 text=self.config_path,
                                 foreground="blue",
                                 cursor="hand2")
        config_label.pack(side=tk.LEFT, padx=5)

        if not os.path.exists(self.config_path):
            warning_label = ttk.Label(scrollable_frame,
                                      text="⚠ 警告: 配置文件不存在，将使用默认配置",
                                      foreground="orange")
            warning_label.pack(anchor=tk.W, pady=5)

        ttk.Separator(scrollable_frame, orient=tk.HORIZONTAL).pack(fill=tk.X,
                                                                   pady=10)

        # 任务名称
        ttk.Label(scrollable_frame, text="任务名称 *:",
                  font=('Arial', 10, 'bold')).pack(anchor=tk.W)
        task_name_var = tk.StringVar(
            value=config_to_load.task_name
            if config_to_load else f"任务_{time.strftime('%Y%m%d_%H%M%S')}")
        ttk.Entry(scrollable_frame, textvariable=task_name_var,
                  width=55).pack(fill=tk.X, pady=5)

        # 机器选择
        ttk.Label(scrollable_frame, text="机器配置 *:",
                  font=('Arial', 10, 'bold')).pack(anchor=tk.W, pady=(10, 0))
        machines = self._get_machines_from_config()

        machine_frame = ttk.Frame(scrollable_frame)
        machine_frame.pack(fill=tk.X, pady=5)

        # 创建机器选择 Combobox
        machine_combo = ttk.Combobox(machine_frame,
                                     textvariable=tk.StringVar(),
                                     values=[m['name'] for m in machines],
                                     state='readonly',
                                     width=50)
        machine_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 设置提示文字
        machine_combo.set('--- 请选择机器配置 ---')

        # 存储选中的机器索引
        machine_index_var = tk.IntVar(value=-1)

        def on_machine_select(event):
            if machine_combo.current() >= 0:
                machine_index_var.set(machine_combo.current())

        machine_combo.bind('<<ComboboxSelected>>', on_machine_select)

        # 如果有加载的配置，设置对应的值
        if config_to_load and 0 <= config_to_load.machine_index < len(
                machines):
            machine_combo.current(config_to_load.machine_index)
            machine_index_var.set(config_to_load.machine_index)

        # 工作目录
        ttk.Label(scrollable_frame, text="工作目录 *:",
                  font=('Arial', 10, 'bold')).pack(anchor=tk.W, pady=(10, 0))
        dir_frame = ttk.Frame(scrollable_frame)
        dir_frame.pack(fill=tk.X, pady=5)
        dir_var = tk.StringVar(
            value=config_to_load.directory if config_to_load else (
                machines[0]['directory'] if machines else ""))
        ttk.Entry(dir_frame, textvariable=dir_var).pack(side=tk.LEFT,
                                                        fill=tk.X,
                                                        expand=True)
        ttk.Button(
            dir_frame,
            text="浏览...",
            command=lambda: dir_var.set(filedialog.askdirectory())).pack(
                side=tk.RIGHT, padx=5)

        # 归档目录
        ttk.Label(scrollable_frame, text="归档目录 (可选):").pack(anchor=tk.W,
                                                            pady=(10, 0))
        arc_frame = ttk.Frame(scrollable_frame)
        arc_frame.pack(fill=tk.X, pady=5)
        arc_var = tk.StringVar(
            value=config_to_load.archive_dir if config_to_load else "")
        ttk.Entry(arc_frame, textvariable=arc_var).pack(side=tk.LEFT,
                                                        fill=tk.X,
                                                        expand=True)
        ttk.Button(
            arc_frame,
            text="浏览...",
            command=lambda: arc_var.set(filedialog.askdirectory())).pack(
                side=tk.RIGHT, padx=5)

        # 高级选项
        advanced_frame = ttk.LabelFrame(scrollable_frame,
                                        text="高级选项",
                                        padding="5")
        advanced_frame.pack(fill=tk.X, pady=10)

        opt_frame1 = ttk.Frame(advanced_frame)
        opt_frame1.pack(fill=tk.X, pady=3)
        debug_var = tk.BooleanVar(
            value=config_to_load.debug if config_to_load else False)
        ttk.Checkbutton(opt_frame1, text="调试模式",
                        variable=debug_var).pack(side=tk.LEFT, padx=5)
        ccdisable_var = tk.BooleanVar(
            value=config_to_load.ccdisable if config_to_load else False)
        ttk.Checkbutton(opt_frame1, text="禁用清理任务",
                        variable=ccdisable_var).pack(side=tk.LEFT, padx=5)
        ardisable_var = tk.BooleanVar(
            value=config_to_load.ardisable if config_to_load else False)
        ttk.Checkbutton(opt_frame1, text="禁用压缩任务",
                        variable=ardisable_var).pack(side=tk.LEFT, padx=5)

        opt_frame2 = ttk.Frame(advanced_frame)
        opt_frame2.pack(fill=tk.X, pady=3)
        ttk.Label(opt_frame2, text="单次压缩数量:").pack(side=tk.LEFT, padx=5)
        zip_qty_var = tk.IntVar(
            value=config_to_load.zip_qty if config_to_load else 50)
        ttk.Spinbox(opt_frame2,
                    from_=1,
                    to=500,
                    textvariable=zip_qty_var,
                    width=10).pack(side=tk.LEFT)

        opt_frame3 = ttk.Frame(advanced_frame)
        opt_frame3.pack(fill=tk.X, pady=3)
        ttk.Label(opt_frame3, text="7-Zip参数:").pack(side=tk.LEFT, padx=5)
        zip_args_var = tk.StringVar(value=config_to_load.zip_args
                                    if config_to_load else "t7z-mx5-mmt2")
        ttk.Entry(opt_frame3, textvariable=zip_args_var,
                  width=30).pack(side=tk.LEFT, padx=5)
        ttk.Label(opt_frame3, text="语言:").pack(side=tk.LEFT, padx=(15, 5))
        language_var = tk.StringVar(
            value=config_to_load.language if config_to_load else "zh_cn")
        ttk.Combobox(opt_frame3,
                     textvariable=language_var,
                     values=["zh_cn", "en_us"],
                     state='readonly',
                     width=8).pack(side=tk.LEFT)

        opt_frame4 = ttk.Frame(advanced_frame)
        opt_frame4.pack(fill=tk.X, pady=3)
        ttk.Label(opt_frame4, text="清理时间(秒):").pack(side=tk.LEFT, padx=5)
        cc_time_var = tk.IntVar(
            value=config_to_load.cc_time if config_to_load else 10)
        ttk.Spinbox(opt_frame4,
                    from_=0,
                    to=3600,
                    textvariable=cc_time_var,
                    width=8).pack(side=tk.LEFT)
        ttk.Label(opt_frame4, text="压缩时间(秒):").pack(side=tk.LEFT, padx=(15, 5))
        zip_time_var = tk.IntVar(
            value=config_to_load.zip_time if config_to_load else 100)
        ttk.Spinbox(opt_frame4,
                    from_=0,
                    to=3600,
                    textvariable=zip_time_var,
                    width=8).pack(side=tk.LEFT)
        ttk.Label(opt_frame4, text="等待时间(秒):").pack(side=tk.LEFT, padx=(15, 5))
        wait_time_var = tk.IntVar(
            value=config_to_load.wait_time if config_to_load else 5)
        ttk.Spinbox(opt_frame4,
                    from_=0,
                    to=60,
                    textvariable=wait_time_var,
                    width=8).pack(side=tk.LEFT)

        ttk.Separator(scrollable_frame, orient=tk.HORIZONTAL).pack(fill=tk.X,
                                                                   pady=10)
        ttk.Label(scrollable_frame, text="* 为必填项",
                  foreground="gray").pack(anchor=tk.W)

        # 按钮
        btn_frame = ttk.Frame(scrollable_frame)
        btn_frame.pack(fill=tk.X, pady=15)

        def on_start():
            """启动任务"""
            # 验证任务名称
            task_name = task_name_var.get().strip()
            if not task_name:
                messagebox.showerror("错误", "请输入任务名称")
                return

            # 验证工作目录
            directory = dir_var.get().strip()
            if not directory:
                messagebox.showerror("错误", "请选择工作目录")
                return
            if not os.path.exists(directory):
                messagebox.showerror("错误", f"工作目录不存在: {directory}")
                return

            # 验证机器选择
            selected_idx = machine_index_var.get()
            if selected_idx < 0:
                messagebox.showerror("错误", "请选择机器配置")
                return

            # 再次确认combobox的值不是提示文字
            current_value = machine_combo.get()
            if current_value == '--- 请选择机器配置 ---' or not current_value:
                messagebox.showerror("错误", "请选择机器配置")
                return

            actual_machine_idx = selected_idx

            dialog.destroy()

            task_config = {
                'task_name': task_name,
                'machine_index': actual_machine_idx,
                'directory': directory,
                'archive_dir': arc_var.get().strip(),
                'debug': debug_var.get(),
                'ccdisable': ccdisable_var.get(),
                'ardisable': ardisable_var.get(),
                'zip_qty': zip_qty_var.get(),
                'zip_args': zip_args_var.get(),
                'language': language_var.get(),
                'cc_time': cc_time_var.get(),
                'zip_time': zip_time_var.get(),
                'wait_time': wait_time_var.get()
            }

            self.add_task_from_config(task_config)

        ttk.Button(btn_frame, text="启动任务", command=on_start,
                   width=15).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy,
                   width=10).pack(side=tk.RIGHT, padx=5)

    def add_task_from_config(self, task_config: dict) -> str:
        """添加任务"""
        task_id = str(uuid.uuid4())[:8]

        machines = self._get_machines_from_config()
        machine_name = machines[task_config['machine_index']][
            'name'] if task_config['machine_index'] < len(machines) else "未知"

        stdout_queue = queue.Queue()

        task_info = TaskInfo(task_id=task_id,
                             task_name=task_config['task_name'],
                             machine=machine_name,
                             machine_index=task_config['machine_index'],
                             directory=task_config['directory'],
                             archive_dir=task_config.get('archive_dir', ''),
                             status='pending',
                             start_time=time.time(),
                             stdout_queue=stdout_queue,
                             debug=task_config.get('debug', False),
                             ccdisable=task_config.get('ccdisable', False),
                             ardisable=task_config.get('ardisable', False),
                             zip_qty=task_config.get('zip_qty', 5),
                             zip_args=task_config.get('zip_args',
                                                      't7z-mx5-mmt2'),
                             language=task_config.get('language', 'zh_cn'),
                             cc_time=task_config.get('cc_time', 10),
                             zip_time=task_config.get('zip_time', 100),
                             wait_time=task_config.get('wait_time', 5),
                             folders=[],
                             _labels={},
                             log_text=None,
                             animation_text=None,
                             tree=None,
                             _progress=None)

        self.tasks[task_id] = task_info

        # 创建标签页
        self._create_task_tab(task_id, task_info)

        # 创建日志解析器
        parser = LogParser(task_info,
                           lambda a, d: self._update_task_ui(task_id, a, d))

        # 统一日志处理线程
        def process_output():
            while True:
                if task_info.status in ['completed', 'failed', 'interrupted']:
                    try:
                        msg = stdout_queue.get(timeout=0.5)
                        if msg:
                            parser.parse_line(msg)
                            if task_info.log_text:
                                task_info.log_text.insert(tk.END, msg + '\n')
                                task_info.log_text.see(tk.END)
                        continue
                    except queue.Empty:
                        break

                try:
                    # 检查队列大小
                    qsize = stdout_queue.qsize()
                    if qsize > 0:
                        print(f"[DEBUG] 队列中有 {qsize} 条消息")

                    msg = stdout_queue.get(timeout=0.1)
                    if msg:
                        parser.parse_line(msg)
                        if hasattr(task_info,
                                   'log_text') and task_info.log_text:
                            task_info.log_text.insert(tk.END, msg + '\n')
                            task_info.log_text.see(tk.END)
                        else:
                            print(f"[DEBUG] log_text 为空，无法显示")
                    continue
                except queue.Empty:
                    # 每10次循环打印一次等待信息
                    if not hasattr(process_output, 'counter'):
                        process_output.counter = 0
                    process_output.counter += 1
                    if process_output.counter % 50 == 0:
                        print(
                            f"[DEBUG] 等待消息中... (循环次数: {process_output.counter})"
                        )
                    pass
                except Exception as e:
                    print(f"处理输出错误: {e}")
                    break

        output_thread = threading.Thread(target=process_output)
        output_thread.daemon = True

        runner = TaskRunner(config_path=self.config_path,
                            task_config=task_config,
                            task_id=task_id,
                            log_queue=stdout_queue,
                            status_callback=self._update_task_status)

        task_info.thread = threading.Thread(target=runner.run)
        task_info.thread.daemon = True
        task_info.runner = runner

        task_info.thread.start()
        output_thread.start()

        self.status_label.config(text=f"任务 {task_config['task_name']} 已启动")

        return task_id

    def _update_task_status(self,
                            task_id: str,
                            status: str,
                            message: str,
                            folders_count: int = 0,
                            error: str = None):
        if task_id not in self.tasks:
            return
        task = self.tasks[task_id]
        task.status = status
        if status in ['completed', 'failed', 'interrupted']:
            task.end_time = time.time()
            if error:
                task.error_message = error
            if hasattr(task, '_progress'):
                task._progress.stop()
                task._progress['mode'] = 'determinate'
                task._progress['value'] = 100 if status == 'completed' else 0
        if hasattr(task, '_labels') and 'status' in task._labels:
            task._labels['status'].config(text=status)
        for tid, frame in self.notebook_tabs.items():
            if tid == task_id:
                status_icon = ""
                if status == 'running':
                    status_icon = " ▶"
                elif status == 'completed':
                    status_icon = " ✓"
                elif status == 'failed':
                    status_icon = " ✗"
                elif status == 'interrupted':
                    status_icon = " ⏸"
                self.notebook.tab(frame,
                                  text=f"{task.task_name[:20]}{status_icon}")
        self.root.update_idletasks()

    def stop_current_task(self):
        if not self.current_task_id:
            messagebox.showinfo("提示", "没有选中的任务")
            return
        task = self.tasks.get(self.current_task_id)
        if not task:
            return
        if task.status not in ['running', 'pending']:
            messagebox.showinfo("提示", "任务已经结束")
            return
        result = messagebox.askyesno("确认", f"确定要停止任务 '{task.task_name}' 吗？")
        if result:
            if hasattr(task, 'runner'):
                task.runner.stop()
            self.status_label.config(text=f"正在停止任务 {task.task_name}...")

    def close_current_tab(self):
        if not self.current_task_id:
            return
        task = self.tasks.get(self.current_task_id)
        if task and task.status in ['running', 'pending']:
            result = messagebox.askyesno("确认",
                                         "任务仍在运行，关闭标签页不会停止任务。\n\n确定要关闭吗？")
            if not result:
                return
        if self.current_task_id in self.notebook_tabs:
            frame = self.notebook_tabs[self.current_task_id]
            self.notebook.forget(frame)
            del self.notebook_tabs[self.current_task_id]
        if task and task.status in ['completed', 'failed', 'interrupted']:
            del self.tasks[self.current_task_id]
        self.current_task_id = None

    def clear_completed_tasks(self):
        to_remove = []
        for task_id, task in self.tasks.items():
            if task.status in ['completed', 'failed', 'interrupted']:
                if task_id in self.notebook_tabs:
                    frame = self.notebook_tabs[task_id]
                    self.notebook.forget(frame)
                to_remove.append(task_id)
        for task_id in to_remove:
            del self.tasks[task_id]
            if task_id in self.notebook_tabs:
                del self.notebook_tabs[task_id]
        self.status_label.config(text=f"已清除 {len(to_remove)} 个已完成任务")

    def save_current_config(self):
        if not self.current_task_id:
            messagebox.showinfo("提示", "请先选择一个任务")
            return
        task = self.tasks.get(self.current_task_id)
        if not task:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("保存配置")
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_window(dialog, 420, 380)

        ttk.Label(dialog, text="配置名称:", padding=10).pack(anchor=tk.W)
        name_var = tk.StringVar(value=f"{task.task_name}_配置")
        ttk.Entry(dialog, textvariable=name_var, width=45).pack(fill=tk.X,
                                                                padx=10)
        ttk.Label(dialog, text="描述 (可选):", padding=10).pack(anchor=tk.W)
        desc_text = tk.Text(dialog, height=6, width=45)
        desc_text.pack(fill=tk.BOTH, padx=10, pady=5)

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, pady=10)

        def do_save():
            config_name = name_var.get().strip()
            if not config_name:
                messagebox.showerror("错误", "请输入配置名称")
                return
            config = TaskConfig(
                config_name=config_name,
                task_name=task.task_name,
                machine_index=task.machine_index,
                directory=task.directory,
                archive_dir=task.archive_dir or "",
                debug=task.debug,
                ccdisable=task.ccdisable,
                ardisable=task.ardisable,
                zip_qty=task.zip_qty,
                zip_args=task.zip_args or "t7z-mx5-mmt2",
                language=task.language or "zh_cn",
                cc_time=task.cc_time,
                zip_time=task.zip_time,
                wait_time=task.wait_time,
                created_time=time.strftime('%Y-%m-%d %H:%M:%S'),
                description=desc_text.get("1.0", tk.END).strip())
            self.saved_configs[config_name] = config
            self._save_configs()
            dialog.destroy()
            messagebox.showinfo("成功", f"配置 '{config_name}' 已保存")

        ttk.Button(btn_frame, text="保存", command=do_save,
                   width=10).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy,
                   width=10).pack(side=tk.RIGHT, padx=5)

    def load_config_dialog(self):
        if not self.saved_configs:
            messagebox.showinfo("提示", "没有保存的配置")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("加载配置")
        dialog.transient(self.root)
        dialog.grab_set()
        self._center_window(dialog, 550, 500)

        list_frame = ttk.Frame(dialog, padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(list_frame, text="选择配置:").pack(anchor=tk.W)

        listbox = tk.Listbox(list_frame, height=10)
        listbox.pack(fill=tk.BOTH, expand=True, pady=5)
        scrollbar = ttk.Scrollbar(listbox)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=listbox.yview)
        for config_name in self.saved_configs.keys():
            listbox.insert(tk.END, config_name)

        detail_frame = ttk.LabelFrame(list_frame, text="配置详情", padding=5)
        detail_frame.pack(fill=tk.X, pady=10)
        detail_text = tk.Text(detail_frame, height=8, state=tk.DISABLED)
        detail_text.pack(fill=tk.X)

        def on_select(event):
            if not listbox.curselection():
                return
            index = listbox.curselection()[0]
            config_name = listbox.get(index)
            config = self.saved_configs[config_name]
            detail_text.config(state=tk.NORMAL)
            detail_text.delete("1.0", tk.END)
            detail_text.insert(
                "1.0",
                f"任务名称: {config.task_name}\n机器索引: {config.machine_index}\n"
                f"工作目录: {config.directory}\n归档目录: {config.archive_dir}\n"
                f"调试模式: {'是' if config.debug else '否'}\n"
                f"禁用清理: {'是' if config.ccdisable else '否'}\n"
                f"禁用压缩: {'是' if config.ardisable else '否'}\n"
                f"压缩数量: {config.zip_qty}\n7-Zip参数: {config.zip_args}\n"
                f"语言: {config.language}\n清理时间: {config.cc_time}秒\n"
                f"压缩时间: {config.zip_time}秒\n等待时间: {config.wait_time}秒\n"
                f"创建时间: {config.created_time}\n描述: {config.description}")
            detail_text.config(state=tk.DISABLED)

        listbox.bind('<<ListboxSelect>>', on_select)
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, pady=10)

        def do_load():
            if not listbox.curselection():
                messagebox.showwarning("警告", "请选择一个配置")
                return
            index = listbox.curselection()[0]
            config_name = listbox.get(index)
            config = self.saved_configs[config_name]
            dialog.destroy()
            self.new_task_dialog(config)

        ttk.Button(btn_frame, text="加载", command=do_load,
                   width=10).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame,
                   text="删除",
                   command=lambda: self._delete_config(listbox, dialog),
                   width=10).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy,
                   width=10).pack(side=tk.RIGHT, padx=5)

    def _delete_config(self, listbox, dialog):
        if not listbox.curselection():
            return
        index = listbox.curselection()[0]
        config_name = listbox.get(index)
        result = messagebox.askyesno("确认", f"确定要删除配置 '{config_name}' 吗？")
        if result:
            del self.saved_configs[config_name]
            self._save_configs()
            listbox.delete(index)
            if not self.saved_configs:
                dialog.destroy()

    def import_config(self):
        filename = filedialog.askopenfilename(title="导入配置",
                                              filetypes=[("JSON文件", "*.json"),
                                                         ("所有文件", "*.*")])
        if not filename:
            return
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
            imported = 0
            for config_data in data.get('configs', []):
                try:
                    config = TaskConfig(**config_data)
                    self.saved_configs[config.config_name] = config
                    imported += 1
                except:
                    pass
            self._save_configs()
            messagebox.showinfo("成功", f"已导入 {imported} 个配置")
        except Exception as e:
            messagebox.showerror("错误", f"导入失败: {e}")

    def export_config(self):
        if not self.saved_configs:
            messagebox.showinfo("提示", "没有配置可导出")
            return
        filename = filedialog.asksaveasfilename(title="导出配置",
                                                defaultextension=".json",
                                                filetypes=[("JSON文件",
                                                            "*.json"),
                                                           ("所有文件", "*.*")])
        if not filename:
            return
        try:
            configs_data = []
            for config in self.saved_configs.values():
                configs_data.append(asdict(config))
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump({'configs': configs_data},
                          f,
                          ensure_ascii=False,
                          indent=2)
            messagebox.showinfo("成功", f"配置已导出到 {filename}")
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {e}")

    def _save_configs(self):
        try:
            configs_data = {}
            for name, config in self.saved_configs.items():
                configs_data[name] = asdict(config)
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(configs_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

    def _load_configs(self):
        if not os.path.exists(self.CONFIG_FILE):
            return
        try:
            with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                configs_data = json.load(f)
            for name, data in configs_data.items():
                try:
                    config = TaskConfig(**data)
                    self.saved_configs[name] = config
                except Exception as e:
                    print(f"加载配置 {name} 失败: {e}")
        except Exception as e:
            print(f"加载配置文件失败: {e}")

    def show_help(self):
        help_text = f"""Auto Archive Manager 统一启动器 v0.9

使用方法：
• 命令行模式（带参数运行时）:
  AutoArchiveManager.exe -n"任务名称" -m0 -d"C:\\Work" [选项]
  
  选项:
    -n, --name     任务名称
    -m, --machine  机器索引
    -d, --directory 工作目录
    -a, --archiveDir 归档目录
    --debug        调试模式
    --ccdisable    禁用清理任务
    --ardisable    禁用压缩任务
    -q             单次压缩数量
    -z             7-Zip参数
    -l             语言 (zh_cn/en_us)

• GUI模式（直接双击运行）:
  点击"新建任务"创建归档任务
  支持多任务并行处理、实时日志显示、文件夹监控

文件路径：
• machines.yaml: {self.config_path}

快捷键：
  Ctrl+N - 新建任务
  Ctrl+W - 关闭当前标签
  Ctrl+Q - 退出程序
"""
        messagebox.showinfo("使用说明", help_text)

    def show_about(self):
        about_text = """AutoArchiveManager

版本: 2.0.0
作者: Yingest

统一启动器 - 支持命令行模式和GUI模式
命令行模式: 带参数运行时使用原LAM_Launcher功能
GUI模式: 双击运行时启动可视化界面
"""
        messagebox.showinfo("关于", about_text)

    def __del__(self):
        if hasattr(self, 'api'):
            self.api.stop()


# ==================== 命令行模式入口 ====================
def run_command_line_mode(argv):
    """命令行模式 - 直接运行Archive任务"""
    #     print("""
    #     -<-<-<-<                                >->->->-
    #   ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    #     -<-<-<-<                  -- by Yingest >->->->-
    #     """)

    # 获取配置文件路径
    if getattr(sys, "frozen", False):
        cfg = os.path.join(os.path.dirname(sys.executable), "machines.yaml")
    else:
        cfg = os.path.abspath("machines.yaml")

    try:
        with LogArchiveManager(cfg, argv) as lam:
            lam.run()
    except Exception as e:
        print(f"Error: {e}")
        time.sleep(5)
        sys.exit(1)


# ==================== 主入口 ====================
def main():
    """主入口函数 - 根据是否有命令行参数决定运行模式"""
    # 检查是否有命令行参数（除了程序名本身）
    if len(sys.argv) > 1:
        # 有参数，运行命令行模式
        run_command_line_mode(sys.argv[1:])
    else:
        # 无参数，运行GUI模式
        root = tk.Tk()
        app = ArchiveManagerGUI(root)

        def on_closing():
            running_tasks = [
                t for t in app.tasks.values()
                if t.status in ['running', 'pending']
            ]
            if running_tasks:
                result = messagebox.askyesno(
                    "确认", f"还有 {len(running_tasks)} 个任务正在运行，\n"
                    "关闭窗口不会停止这些任务。\n\n确定要退出吗？")
                if not result:
                    return
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", on_closing)
        root.mainloop()


if __name__ == "__main__":
    main()
