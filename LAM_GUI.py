######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
#        GUI Launcher v4.0           #
#    完整日志解析和动画显示版本        #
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
import subprocess
import re
import shutil
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Callable, Any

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


# ==================== 日志解析器 ====================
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

                # 提取文件夹名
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
                total = int(match.group(2))
                path_suffix = match.group(3).strip()

                # 查找对应的文件夹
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

        # 解析压缩动画 (进度条)
        elif "|" in line and ("█" in line or "%" in line or ">" in line):
            # 提取进度百分比
            match = re.search(r'(\d+)%', line)
            if match:
                progress = int(match.group(1))
                self.task.current_progress = progress
                self.update_callback('animation_progress', progress)

            # 提取文件名
            match = re.search(r'\+ (.+?)(?:\s*$|\s+\[)', line)
            if match:
                filename = match.group(1).strip()
                if len(filename) > 40:
                    filename = ".." + filename[-38:]
                self.update_callback('current_file', filename)

            # 更新动画显示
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


# ==================== 任务运行器 ====================
class TaskRunner:
    """在独立线程中运行LAM_Launcher.exe"""

    def __init__(self, launcher_path: str, task_config: dict, task_id: str,
                 stdout_queue: queue.Queue, stderr_queue: queue.Queue,
                 status_callback: Callable, log_callback: Callable,
                 config_dir: str):
        self.launcher_path = launcher_path
        self.task_config = task_config
        self.task_id = task_id
        self.stdout_queue = stdout_queue
        self.stderr_queue = stderr_queue
        self.status_callback = status_callback
        self.log_callback = log_callback
        self.config_dir = config_dir
        self.process = None
        self._stop_event = threading.Event()
        self.buffer = ""

    def _build_args(self) -> list:
        """构建命令行参数"""
        args = []

        if self.task_config.get('task_name'):
            args.append(f"-n{self.task_config['task_name']}")

        if self.task_config.get('machine_index') is not None:
            args.append(f"-m{self.task_config['machine_index']}")

        if self.task_config.get('directory'):
            args.append(f"-d{self.task_config['directory']}")

        if self.task_config.get('archive_dir'):
            args.append(f"-a{self.task_config['archive_dir']}")

        cc_time = self.task_config.get('cc_time', 10)
        zip_time = self.task_config.get('zip_time', 100)
        wait_time = self.task_config.get('wait_time', 5)
        args.append(f"-tc{cc_time}-z{zip_time}-w{wait_time}")

        if self.task_config.get('zip_qty'):
            args.append(f"-q{self.task_config['zip_qty']}")

        if self.task_config.get('zip_args'):
            args.append(f"-z{self.task_config['zip_args']}")
        else:
            args.append("-zt7z-mx5-mmt2")

        if self.task_config.get('language'):
            args.append(f"-l{self.task_config['language']}")

        if self.task_config.get('ccdisable', False):
            args.append("--ccdisable")

        if self.task_config.get('ardisable', False):
            args.append("--ardisable")

        if self.task_config.get('debug', False):
            args.append("--debug")

        return args

    def stop(self):
        """停止任务"""
        self._stop_event.set()
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
                time.sleep(1)
                if self.process.poll() is None:
                    self.process.kill()
            except:
                pass

    def _read_output(self, pipe, queue):
        """读取进程输出，实时处理每一行"""
        try:
            while True:
                char = pipe.read(1)
                if not char:
                    break

                self.buffer += char

                # 当遇到换行符时，输出完整的一行
                if char == '\n':
                    if self.buffer.strip():
                        queue.put(self.buffer.rstrip('\n'))
                    self.buffer = ""

        except Exception as e:
            queue.put(f"读取输出错误: {e}")
        finally:
            pipe.close()

    def run(self):
        """运行任务"""
        try:
            self.status_callback(self.task_id, 'running', '任务启动中...')

            args = self._build_args()
            cmd = [self.launcher_path] + args

            # 设置环境变量以支持中文
            env = os.environ.copy()
            if sys.platform == 'win32':
                env['PYTHONIOENCODING'] = 'utf-8'
                env['PYTHONUTF8'] = '1'

            # 添加启动日志
            self.stdout_queue.put(f"启动命令: {' '.join(cmd)}")
            self.stdout_queue.put(f"工作目录: {self.config_dir}")
            self.stdout_queue.put("")

            # 启动进程，设置工作目录为配置文件所在目录
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
                encoding='utf-8',
                errors='replace',
                cwd=self.config_dir,  # 设置工作目录
                env=env)

            # 创建线程读取输出
            stdout_thread = threading.Thread(target=self._read_output,
                                             args=(self.process.stdout,
                                                   self.stdout_queue))
            stderr_thread = threading.Thread(target=self._read_output,
                                             args=(self.process.stderr,
                                                   self.stderr_queue))
            stdout_thread.daemon = True
            stderr_thread.daemon = True
            stdout_thread.start()
            stderr_thread.start()

            return_code = self.process.wait()

            if self._stop_event.is_set():
                self.status_callback(self.task_id, 'interrupted', '任务被中断')
            elif return_code == 0:
                self.status_callback(self.task_id, 'completed', '任务完成')
            else:
                self.status_callback(self.task_id, 'failed',
                                     f'错误码: {return_code}')

        except FileNotFoundError:
            self.stdout_queue.put(f"错误: 找不到可执行文件 {self.launcher_path}")
            self.status_callback(self.task_id, 'failed', '找不到可执行文件')
        except Exception as e:
            self.stdout_queue.put(f"错误: {str(e)}")
            self.status_callback(self.task_id, 'failed', str(e))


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
        """启动外部接口服务器"""
        if self.server_thread and self.server_thread.is_alive():
            return

        self.running = True
        self.server_thread = threading.Thread(target=self._server_loop)
        self.server_thread.daemon = True
        self.server_thread.start()
        print(f"外部接口已启动，监听 {self.host}:{self.port}")

    def stop(self):
        """停止外部接口服务器"""
        self.running = False
        if self.server:
            try:
                self.server.close()
            except:
                pass

    def _server_loop(self):
        """服务器主循环"""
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
        """处理客户端请求"""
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


# ==================== 主GUI类 ====================
class ArchiveManagerGUI:
    """主GUI应用程序"""

    CONFIG_DIR = os.path.join(os.path.expanduser('~'), '.autoarchive')
    CONFIG_FILE = os.path.join(CONFIG_DIR, 'saved_configs.json')

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Auto Archive Manager - 可视化启动器 v4.0")
        self.root.geometry("1400x900")
        self.root.minsize(1200, 800)

        try:
            self.root.iconbitmap(default="icon.ico")
        except:
            pass

        os.makedirs(self.CONFIG_DIR, exist_ok=True)

        self.launcher_path = self._find_launcher_path()
        self.config_path = self._find_config_path()
        self.config_dir = os.path.dirname(self.config_path) if os.path.exists(
            self.config_path) else os.getcwd()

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

        if len(sys.argv) > 1:
            self.root.after(100,
                            lambda: self.start_task_from_args(sys.argv[1:]))

    def _find_launcher_path(self) -> str:
        """查找LAM_Launcher.exe的路径"""
        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))

        possible_paths = [
            os.path.join(base_dir, "LAM_Launcher.exe"),
            os.path.join(os.path.dirname(base_dir), "LAM_Launcher.exe"),
            os.path.join(os.getcwd(), "LAM_Launcher.exe"),
            os.path.join(base_dir, "dist", "LAM_Launcher", "LAM_Launcher.exe"),
            os.path.join(os.path.dirname(base_dir), "dist", "LAM_Launcher",
                         "LAM_Launcher.exe"),
            os.path.join(base_dir, "..", "LAM_Launcher", "LAM_Launcher.exe"),
            r"C:\MyCodeSpace\90.Self Develop\Python\LogFiles_Auto_CleanZip\dist\LAM_Launcher\LAM_Launcher.exe",
            r"C:\MyCodeSpace\90.Self Develop\Python\LogFiles_Auto_CleanZip\LAM_Launcher.exe",
        ]

        for path in possible_paths:
            if os.path.exists(path):
                print(f"找到LAM_Launcher: {path}")
                return path

        print(f"警告: 未找到LAM_Launcher.exe")
        return "LAM_Launcher.exe"

    def _find_config_path(self) -> str:
        """查找machines.yaml配置文件路径"""
        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))

        possible_paths = [
            os.path.join(base_dir, "machines.yaml"),
            os.path.join(os.path.dirname(base_dir), "machines.yaml"),
            os.path.join(os.getcwd(), "machines.yaml"),
            os.path.join(base_dir, "dist", "LAM_Launcher", "machines.yaml"),
            os.path.join(os.path.dirname(base_dir), "dist", "LAM_Launcher",
                         "machines.yaml"),
            os.path.join(base_dir, "..", "LAM_Launcher", "machines.yaml"),
            r"C:\MyCodeSpace\90.Self Develop\Python\LogFiles_Auto_CleanZip\machines.yaml",
            r"C:\MyCodeSpace\90.Self Develop\Python\LogFiles_Auto_CleanZip\dist\LAM_Launcher\machines.yaml",
        ]

        for path in possible_paths:
            if os.path.exists(path):
                print(f"找到配置文件: {path}")
                return path

        print(f"警告: 未找到machines.yaml配置文件")
        return os.path.join(os.getcwd(), "machines.yaml")

    def _center_window(self, window, width: int = None, height: int = None):
        """将窗口居中显示"""
        window.update_idletasks()

        if width is None:
            width = window.winfo_width()
        if height is None:
            height = window.winfo_height()

        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()

        x = (screen_width - width) // 2
        y = (screen_height - height) // 2

        window.geometry(f"{width}x{height}+{x}+{y}")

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

        launcher_status = "✓ 已找到" if os.path.exists(
            self.launcher_path) else "✗ 未找到"
        config_status = "✓ 已找到" if os.path.exists(
            self.config_path) else "✗ 未找到"

        welcome_text = f"""Auto Archive Manager v4.0

欢迎使用可视化启动器

系统状态:
• LAM_Launcher.exe: {launcher_status}
  路径: {self.launcher_path}
• machines.yaml: {config_status}
  路径: {self.config_path}
• 工作目录: {self.config_dir}

功能特点：
• 实时日志显示 - 完整显示所有输出
• 文件夹列表监控 - 显示每个文件夹的处理状态
• 压缩动画显示 - 实时显示压缩进度
• 多任务并行处理 - 每个任务独立标签页
• 配置管理 - 保存/加载常用配置

快速开始：
1. 点击"新建任务"
2. 配置任务参数
3. 点击"启动任务"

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

        # 创建PanedWindow
        paned = ttk.PanedWindow(tab_frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 左侧面板 - 文件夹列表
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=1)

        # 任务信息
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

        # 进度条
        self._create_task_progress(left_frame, task_id)

        # 动画显示区域
        animation_frame = ttk.LabelFrame(left_frame, text="实时状态", padding="5")
        animation_frame.pack(fill=tk.X, pady=5)

        animation_text = tk.Text(animation_frame,
                                 height=6,
                                 font=('Consolas', 9),
                                 wrap=tk.NONE)
        animation_text.pack(fill=tk.BOTH, expand=True)
        animation_text.config(state=tk.DISABLED)
        task_info.animation_text = animation_text

        # 文件夹列表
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

        # 右侧面板 - 日志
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

            if hasattr(task, 'log_text') and task.stderr_queue:
                try:
                    while True:
                        msg = task.stderr_queue.get_nowait()
                        if msg:
                            task.log_text.insert(tk.END, msg + '\n')
                            task.log_text.see(tk.END)
                except queue.Empty:
                    pass

            # 更新耗时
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
        dialog.geometry("620x750")
        dialog.transient(self.root)
        dialog.grab_set()

        # 居中显示
        self._center_window(dialog, 620, 750)

        # 主框架
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 创建可滚动画布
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

        # 显示当前使用的配置文件路径
        config_frame = ttk.Frame(scrollable_frame)
        config_frame.pack(fill=tk.X, pady=5)

        ttk.Label(config_frame, text="配置文件:",
                  foreground="gray").pack(side=tk.LEFT)
        config_label = ttk.Label(config_frame,
                                 text=self.config_path,
                                 foreground="blue",
                                 cursor="hand2")
        config_label.pack(side=tk.LEFT, padx=5)

        # 如果配置文件不存在，显示警告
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

        machine_var = tk.StringVar()
        machine_combo = ttk.Combobox(machine_frame,
                                     textvariable=machine_var,
                                     values=[m['name'] for m in machines],
                                     state='readonly',
                                     width=50)
        machine_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

        if config_to_load and 0 <= config_to_load.machine_index < len(
                machines):
            machine_combo.current(config_to_load.machine_index)
        elif machines:
            machine_combo.current(0)

        # 工作目录
        ttk.Label(scrollable_frame, text="工作目录 *:",
                  font=('Arial', 10, 'bold')).pack(anchor=tk.W, pady=(10, 0))
        dir_frame = ttk.Frame(scrollable_frame)
        dir_frame.pack(fill=tk.X, pady=5)

        dir_var = tk.StringVar(
            value=config_to_load.directory if config_to_load else (
                machines[0]['directory'] if machines else ""))
        dir_entry = ttk.Entry(dir_frame, textvariable=dir_var)
        dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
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

        # 高级选项折叠框
        advanced_frame = ttk.LabelFrame(scrollable_frame,
                                        text="高级选项",
                                        padding="5")
        advanced_frame.pack(fill=tk.X, pady=10)

        # 第一行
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

        # 第二行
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

        # 第三行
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

        # 第四行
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

        ttk.Button(btn_frame,
                   text="启动任务",
                   command=lambda: self._start_task_from_dialog(
                       dialog, task_name_var.get(),
                       machine_combo.current()
                       if machine_combo.current() >= 0 else 0, dir_var.get(),
                       arc_var.get(), debug_var.get(), ccdisable_var.get(),
                       ardisable_var.get(), zip_qty_var.get(),
                       zip_args_var.get(), language_var.get(), cc_time_var.get(
                       ), zip_time_var.get(), wait_time_var.get()),
                   width=15).pack(side=tk.RIGHT, padx=5)

        ttk.Button(btn_frame, text="取消", command=dialog.destroy,
                   width=10).pack(side=tk.RIGHT, padx=5)

    def _start_task_from_dialog(self, dialog, task_name, machine_idx,
                                directory, archive_dir, debug, ccdisable,
                                ardisable, zip_qty, zip_args, language,
                                cc_time, zip_time, wait_time):
        """从对话框启动任务"""
        if not task_name:
            messagebox.showerror("错误", "请输入任务名称")
            return
        if not directory:
            messagebox.showerror("错误", "请选择工作目录")
            return
        if machine_idx < 0:
            messagebox.showerror("错误", "请选择机器配置")
            return

        dialog.destroy()

        task_config = {
            'task_name': task_name,
            'machine_index': machine_idx,
            'directory': directory,
            'archive_dir': archive_dir,
            'debug': debug,
            'ccdisable': ccdisable,
            'ardisable': ardisable,
            'zip_qty': zip_qty,
            'zip_args': zip_args,
            'language': language,
            'cc_time': cc_time,
            'zip_time': zip_time,
            'wait_time': wait_time,
            'config_path': self.config_path  # 传递配置文件路径
        }

        self.add_task_from_config(task_config)

    def add_task_from_config(self, task_config: dict) -> str:
        """添加任务"""
        task_id = str(uuid.uuid4())[:8]

        machines = self._get_machines_from_config()
        machine_name = machines[task_config['machine_index']][
            'name'] if task_config['machine_index'] < len(machines) else "未知"

        stdout_queue = queue.Queue()
        stderr_queue = queue.Queue()

        task_info = TaskInfo(task_id=task_id,
                             task_name=task_config['task_name'],
                             machine=machine_name,
                             machine_index=task_config['machine_index'],
                             directory=task_config['directory'],
                             archive_dir=task_config.get('archive_dir', ''),
                             status='pending',
                             start_time=time.time(),
                             stdout_queue=stdout_queue,
                             stderr_queue=stderr_queue,
                             debug=task_config.get('debug', False),
                             ccdisable=task_config.get('ccdisable', False),
                             ardisable=task_config.get('ardisable', False),
                             zip_qty=task_config.get('zip_qty', 50),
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
        self._create_task_tab(task_id, task_info)

        # 创建日志解析器
        parser = LogParser(task_info,
                           lambda a, d: self._update_task_ui(task_id, a, d))

        # 创建输出读取线程
        def read_output():
            while True:
                try:
                    msg = stdout_queue.get(timeout=0.1)
                    if msg is None:
                        break
                    # 解析日志
                    parser.parse_line(msg)
                    # 同时显示在日志区域
                    if hasattr(task_info, 'log_text') and task_info.log_text:
                        task_info.log_text.insert(tk.END, msg + '\n')
                        task_info.log_text.see(tk.END)
                except queue.Empty:
                    continue
                except Exception as e:
                    break

        output_thread = threading.Thread(target=read_output)
        output_thread.daemon = True

        runner = TaskRunner(
            launcher_path=self.launcher_path,
            task_config=task_config,
            task_id=task_id,
            stdout_queue=stdout_queue,
            stderr_queue=stderr_queue,
            status_callback=self._update_task_status,
            log_callback=lambda msg: stdout_queue.put(msg),
            config_dir=self.config_dir  # 传递配置文件所在目录作为工作目录
        )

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
        """更新任务状态"""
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

                tab_text = f"{task.task_name[:20]}{status_icon}"
                self.notebook.tab(frame, text=tab_text)

        self.root.update_idletasks()

    def stop_current_task(self):
        """停止当前任务"""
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
        """关闭当前标签页"""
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
        """清除已完成任务"""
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
        """保存配置"""
        if not self.current_task_id:
            messagebox.showinfo("提示", "请先选择一个任务")
            return

        task = self.tasks.get(self.current_task_id)
        if not task:
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("保存配置")
        dialog.geometry("420x380")
        dialog.transient(self.root)
        dialog.grab_set()

        # 居中显示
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
        """加载配置"""
        if not self.saved_configs:
            messagebox.showinfo("提示", "没有保存的配置")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("加载配置")
        dialog.geometry("550x500")
        dialog.transient(self.root)
        dialog.grab_set()

        # 居中显示
        self._center_window(dialog, 550, 500)

        # 配置列表
        list_frame = ttk.Frame(dialog, padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(list_frame, text="选择配置:").pack(anchor=tk.W)

        # 创建列表框
        listbox = tk.Listbox(list_frame, height=10)
        listbox.pack(fill=tk.BOTH, expand=True, pady=5)

        scrollbar = ttk.Scrollbar(listbox)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=listbox.yview)

        # 填充配置列表
        for config_name in self.saved_configs.keys():
            listbox.insert(tk.END, config_name)

        # 配置详情显示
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
                "1.0", f"任务名称: {config.task_name}\n"
                f"机器索引: {config.machine_index}\n"
                f"工作目录: {config.directory}\n"
                f"归档目录: {config.archive_dir}\n"
                f"调试模式: {'是' if config.debug else '否'}\n"
                f"禁用清理: {'是' if config.ccdisable else '否'}\n"
                f"禁用压缩: {'是' if config.ardisable else '否'}\n"
                f"压缩数量: {config.zip_qty}\n"
                f"7-Zip参数: {config.zip_args}\n"
                f"语言: {config.language}\n"
                f"清理时间: {config.cc_time}秒\n"
                f"压缩时间: {config.zip_time}秒\n"
                f"等待时间: {config.wait_time}秒\n"
                f"创建时间: {config.created_time}\n"
                f"描述: {config.description}")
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

    def start_task_from_args(self, argv):
        try:
            parser = argparse.ArgumentParser()
            parser.add_argument('-n',
                                '--name',
                                dest='task_name',
                                default='命令行任务')
            parser.add_argument('-m',
                                '--machine',
                                dest='machine_index',
                                type=int,
                                default=0)
            parser.add_argument('-d',
                                '--directory',
                                dest='directory',
                                required=True)
            parser.add_argument('-a',
                                '--archiveDir',
                                dest='archive_dir',
                                default='')
            parser.add_argument('--debug', action='store_true')
            parser.add_argument('--ccdisable', action='store_true')
            parser.add_argument('--ardisable', action='store_true')
            parser.add_argument('-q', dest='zip_qty', type=int, default=50)
            parser.add_argument('-z', dest='zip_args', default='t7z-mx5-mmt2')
            parser.add_argument('-l', dest='language', default='zh_cn')

            args, unknown = parser.parse_known_args(argv)

            task_config = {
                'task_name': args.task_name,
                'machine_index': args.machine_index,
                'directory': args.directory,
                'archive_dir': args.archive_dir,
                'debug': args.debug,
                'ccdisable': args.ccdisable,
                'ardisable': args.ardisable,
                'zip_qty': args.zip_qty,
                'zip_args': args.zip_args,
                'language': args.language,
                'cc_time': 10,
                'zip_time': 100,
                'wait_time': 5,
                'config_path': self.config_path
            }

            self.add_task_from_config(task_config)

        except Exception as e:
            messagebox.showerror("错误", f"启动任务失败: {e}")

    def show_help(self):
        help_text = f"""Auto Archive Manager 可视化启动器 v4.0

使用方法：
1. 点击"新建任务"创建新的归档任务
2. 在对话框中选择机器配置和工作目录
3. 点击"启动任务"开始
4. 程序会自动调用 LAM_Launcher.exe 执行任务
5. 可以同时运行多个任务，通过标签页切换

文件路径：
• LAM_Launcher.exe: {self.launcher_path}
• machines.yaml: {self.config_path}
• 工作目录: {self.config_dir}

快捷键：
  Ctrl+N - 新建任务
  Ctrl+W - 关闭当前标签
  Ctrl+Q - 退出程序
"""
        messagebox.showinfo("使用说明", help_text)

    def show_about(self):
        about_text = """AutoArchiveManager

版本: 4.0.0
作者: Yingest

可视化启动器 - 调用LAM_Launcher.exe执行任务
支持完整日志解析、文件夹状态监控、动画显示
"""
        messagebox.showinfo("关于", about_text)

    def __del__(self):
        if hasattr(self, 'api'):
            self.api.stop()


def main():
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
