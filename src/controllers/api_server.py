# src/services/api_service.py
"""
外部API服务 - 用于从其他程序添加和管理任务

支持通过Socket接收JSON命令，实现远程任务控制
"""

import socket
import threading
import json
import logging
from typing import Dict, Optional, Callable, Any
from datetime import datetime

from PySide6.QtCore import QObject, Signal

from ..models.task import TaskConfig, TaskInfo, TaskStatus


class APIService(QObject):
    """
    外部API服务
    
    通过本地Socket提供任务管理接口，支持：
    - 添加任务 (add_task)
    - 列出任务 (list_tasks)
    - 停止任务 (stop_task)
    - 获取状态 (get_status)
    """

    # 信号
    request_received = Signal(str, dict)  # command, data
    response_sent = Signal(str, dict)  # command, response
    client_connected = Signal(str)  # client_address
    client_disconnected = Signal(str)  # client_address
    error_occurred = Signal(str)  # error_message

    def __init__(
            self,
            task_manager: Any,  # TaskController or TaskService
            host: str = 'localhost',
            port: int = 9876,
            auto_start: bool = True):
        """
        初始化API服务
        
        Args:
            task_manager: 任务管理器实例
            host: 监听地址
            port: 监听端口
            auto_start: 是否自动启动服务
        """
        super().__init__()
        self.task_manager = task_manager
        self.host = host
        self.port = port
        self._running = False
        self._server: Optional[socket.socket] = None
        self._server_thread: Optional[threading.Thread] = None
        self._clients: Dict[str, socket.socket] = {}
        self._lock = threading.Lock()
        self._logger = logging.getLogger("APIService")

        if auto_start:
            self.start()

    def start(self) -> bool:
        """
        启动API服务
        
        Returns:
            bool: 是否成功启动
        """
        if self._running:
            self._logger.warning("API服务已在运行中")
            return True

        try:
            self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._server.bind((self.host, self.port))
            self._server.listen(5)
            self._server.settimeout(1.0)

            self._running = True
            self._server_thread = threading.Thread(target=self._server_loop,
                                                   daemon=True)
            self._server_thread.start()

            self._logger.info(f"API服务已启动，监听 {self.host}:{self.port}")
            return True

        except socket.error as e:
            self._logger.error(f"启动API服务失败: {e}")
            self.error_occurred.emit(f"启动失败: {str(e)}")
            return False

    def stop(self) -> bool:
        """
        停止API服务
        
        Returns:
            bool: 是否成功停止
        """
        self._running = False

        # 关闭服务器
        if self._server:
            try:
                self._server.close()
            except Exception as e:
                self._logger.warning(f"关闭服务器时出错: {e}")
            self._server = None

        # 关闭所有客户端连接
        with self._lock:
            for addr, client in self._clients.items():
                try:
                    client.close()
                except Exception:
                    pass
            self._clients.clear()

        # 等待服务器线程结束
        if self._server_thread and self._server_thread.is_alive():
            self._server_thread.join(timeout=2.0)

        self._logger.info("API服务已停止")
        return True

    def is_running(self) -> bool:
        """检查服务是否正在运行"""
        return self._running

    def _server_loop(self):
        """服务器主循环"""
        self._logger.debug("服务器线程已启动")

        while self._running:
            try:
                client, addr = self._server.accept()
                client.settimeout(5.0)
                client_addr = f"{addr[0]}:{addr[1]}"

                self._logger.debug(f"客户端连接: {client_addr}")
                self.client_connected.emit(client_addr)

                # 启动客户端处理线程
                thread = threading.Thread(target=self._handle_client,
                                          args=(client, addr),
                                          daemon=True)
                thread.start()

            except socket.timeout:
                continue
            except socket.error as e:
                if self._running:
                    self._logger.error(f"接受连接时出错: {e}")
                break
            except Exception as e:
                self._logger.error(f"服务器循环异常: {e}")
                break

        self._logger.debug("服务器线程已退出")

    def _handle_client(self, client: socket.socket, addr: tuple):
        """
        处理客户端连接
        
        Args:
            client: 客户端socket
            addr: 客户端地址
        """
        client_addr = f"{addr[0]}:{addr[1]}"

        try:
            # 接收数据
            data = client.recv(8192).decode('utf-8')
            if not data:
                return

            self._logger.debug(f"收到请求: {data[:200]}...")

            # 解析JSON
            try:
                request = json.loads(data)
            except json.JSONDecodeError as e:
                self._send_response(client, {
                    'status': 'error',
                    'message': f'无效的JSON格式: {str(e)}'
                })
                return

            # 处理命令
            command = request.get('command', '')
            response = self._process_command(command, request)

            # 发送响应
            self._send_response(client, response)
            self.response_sent.emit(command, response)

        except socket.timeout:
            self._logger.warning(f"客户端超时: {client_addr}")
        except socket.error as e:
            self._logger.error(f"客户端通信错误: {e}")
        except Exception as e:
            self._logger.error(f"处理客户端时出错: {e}")
        finally:
            try:
                client.close()
            except Exception:
                pass
            self.client_disconnected.emit(client_addr)
            self._logger.debug(f"客户端断开: {client_addr}")

    def _send_response(self, client: socket.socket, response: dict):
        """
        发送响应给客户端
        
        Args:
            client: 客户端socket
            response: 响应数据
        """
        try:
            response_str = json.dumps(response,
                                      ensure_ascii=False,
                                      default=str)
            client.send(response_str.encode('utf-8'))
        except Exception as e:
            self._logger.error(f"发送响应失败: {e}")

    def _process_command(self, command: str, request: dict) -> dict:
        """
        处理命令
        
        Args:
            command: 命令名称
            request: 请求数据
            
        Returns:
            dict: 响应数据
        """
        handlers = {
            'add_task': self._handle_add_task,
            'list_tasks': self._handle_list_tasks,
            'stop_task': self._handle_stop_task,
            'get_status': self._handle_get_status,
            'ping': self._handle_ping,
            'get_machines': self._handle_get_machines,
        }

        handler = handlers.get(command)
        if handler:
            try:
                return handler(request)
            except Exception as e:
                self._logger.error(f"处理命令 {command} 时出错: {e}")
                return {'status': 'error', 'message': f'处理命令时出错: {str(e)}'}
        else:
            return {
                'status': 'error',
                'message': f'未知命令: {command}',
                'available_commands': list(handlers.keys())
            }

    def _handle_add_task(self, request: dict) -> dict:
        """
        处理添加任务命令

        Expected request:
        {
            "command": "add_task",
            "config": {
                "task_name": "任务名称",
                "directory": "C:\\Work",
                "list_depth": 3,
                "debug": false,
                "wait_time": 5,
                "cleanup_enabled": false,
                "cleanup_depth": 2,
                "max_folders_per_run": 0,
                "modules": {
                    "<模块名称>": {"enabled": true, "...": "..."}
                }
            }
        }

        modules 中只需传入需要覆盖的模块设置，所有已注册模块的默认值
        会自动从模块注册表（各模块 JSON 配置）加载并合并，新增/删除模块
        时此处无需修改。
        """
        from ..core.core_Modules import ModuleRegistry

        config_data = request.get('config', {})

        required = ['task_name', 'directory']
        for req in required:
            if req not in config_data:
                return {'status': 'error', 'message': f'缺少必要参数: {req}'}

        try:
            registry = ModuleRegistry()
            registry.discover()
            default_modules = {}
            default_order = []
            for mod_def in registry.modules():
                default_modules[mod_def.name] = mod_def.defaults
                default_order.append(mod_def.name)

            user_modules = config_data.get('modules', {}) or {}
            merged_modules = {}
            for mod_name, defaults in default_modules.items():
                user_vals = user_modules.get(mod_name, {}) or {}
                merged = dict(defaults)
                merged.update(user_vals)
                merged_modules[mod_name] = merged

            merged_order = config_data.get('module_order') or default_order

            config_data = dict(config_data)
            config_data['modules'] = merged_modules
            config_data['module_order'] = merged_order

            config = TaskConfig.from_dict(config_data)
            task_id = self.task_manager.add_task(config)

            return {
                'status': 'success',
                'message': '任务已添加',
                'task_id': task_id
            }

        except Exception as e:
            return {'status': 'error', 'message': f'创建任务失败: {str(e)}'}

    def _handle_list_tasks(self, request: dict) -> dict:
        """
        处理列出任务命令
        
        Returns:
            dict: 任务列表
        """
        tasks = []
        for task_id, task in self.task_manager.get_all_tasks().items():
            tasks.append({
                'task_id':
                task_id,
                'task_name':
                task.config.task_name,
                'machine_name':
                task.machine_name,
                'status':
                task.status.value,
                'start_time':
                task.start_time.isoformat() if task.start_time else None,
                'end_time':
                task.end_time.isoformat() if task.end_time else None,
                'total_folders':
                task.total_folders,
                'processed_folders':
                task.processed_folders,
                'error_message':
                task.error_message
            })

        return {'status': 'success', 'tasks': tasks, 'count': len(tasks)}

    def _handle_stop_task(self, request: dict) -> dict:
        """
        处理停止任务命令
        
        Expected request:
        {
            "command": "stop_task",
            "task_id": "xxxxxxxx"
        }
        """
        task_id = request.get('task_id')
        if not task_id:
            return {'status': 'error', 'message': '缺少task_id参数'}

        task = self.task_manager.get_task(task_id)
        if not task:
            return {'status': 'error', 'message': f'任务不存在: {task_id}'}

        if task.status not in [
                TaskStatus.PENDING, TaskStatus.RUNNING, TaskStatus.QUEUED
        ]:
            return {
                'status': 'error',
                'message': f'任务已结束，当前状态: {task.status.value}'
            }

        if self.task_manager.stop_task(task_id):
            return {
                'status': 'success',
                'message': '正在停止任务',
                'task_id': task_id
            }
        else:
            return {'status': 'error', 'message': '停止任务失败'}

    def _handle_get_status(self, request: dict) -> dict:
        """
        处理获取状态命令
        
        Expected request:
        {
            "command": "get_status",
            "task_id": "xxxxxxxx"  # 可选，不提供则返回所有任务状态
        }
        """
        task_id = request.get('task_id')

        if task_id:
            # 获取单个任务状态
            task = self.task_manager.get_task(task_id)
            if not task:
                return {'status': 'error', 'message': f'任务不存在: {task_id}'}

            return {
                'status': 'success',
                'task_info': {
                    'task_id':
                    task.task_id,
                    'task_name':
                    task.config.task_name,
                    'machine_name':
                    task.machine_name,
                    'status':
                    task.status.value,
                    'start_time':
                    task.start_time.isoformat() if task.start_time else None,
                    'end_time':
                    task.end_time.isoformat() if task.end_time else None,
                    'total_folders':
                    task.total_folders,
                    'processed_folders':
                    task.processed_folders,
                    'error_message':
                    task.error_message,
                    'current_progress':
                    task.current_progress,
                    'current_file':
                    task.current_file
                }
            }
        else:
            # 返回所有任务状态
            tasks = []
            for task_id, task in self.task_manager.get_all_tasks().items():
                tasks.append({
                    'task_id':
                    task_id,
                    'task_name':
                    task.config.task_name,
                    'status':
                    task.status.value,
                    'start_time':
                    task.start_time.isoformat() if task.start_time else None,
                    'end_time':
                    task.end_time.isoformat() if task.end_time else None,
                })

            return {'status': 'success', 'tasks': tasks, 'count': len(tasks)}

    def _handle_ping(self, request: dict) -> dict:
        """
        处理Ping命令 - 测试服务是否可用
        
        Returns:
            dict: 服务状态信息
        """
        return {
            'status': 'success',
            'message': 'pong',
            'timestamp': datetime.now().isoformat(),
            'server_info': {
                'host': self.host,
                'port': self.port,
                'running': self._running,
                'clients': len(self._clients)
            }
        }

    def _handle_get_machines(self, request: dict) -> dict:
        """
        获取机器列表
        
        Returns:
            dict: 机器列表
        """
        try:
            machines = self.task_manager.get_machines()
            return {
                'status': 'success',
                'machines': machines,
                'count': len(machines)
            }
        except Exception as e:
            return {'status': 'error', 'message': f'获取机器列表失败: {str(e)}'}

    def get_connection_count(self) -> int:
        """获取当前连接数"""
        with self._lock:
            return len(self._clients)

    def get_status_info(self) -> dict:
        """
        获取服务状态信息
        
        Returns:
            dict: 服务状态
        """
        return {
            'running': self._running,
            'host': self.host,
            'port': self.port,
            'connections': self.get_connection_count(),
            'uptime': None  # 可以记录启动时间
        }


# ==================== 客户端工具类 ====================


class APIClient:
    """
    API客户端 - 用于从其他程序连接API服务
    """

    def __init__(self, host: str = 'localhost', port: int = 9876):
        """
        初始化API客户端
        
        Args:
            host: 服务地址
            port: 服务端口
        """
        self.host = host
        self.port = port
        self._timeout = 10.0

    def send_command(self, command: str, data: dict = None) -> dict:
        """
        发送命令到API服务
        
        Args:
            command: 命令名称
            data: 命令数据
            
        Returns:
            dict: 响应数据
        """
        if data is None:
            data = {}

        request = {'command': command, **data}

        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(self._timeout)

        try:
            client.connect((self.host, self.port))
            client.send(
                json.dumps(request, ensure_ascii=False).encode('utf-8'))

            response_data = client.recv(8192).decode('utf-8')
            return json.loads(response_data)

        except socket.timeout:
            return {'status': 'error', 'message': '连接超时'}
        except socket.error as e:
            return {'status': 'error', 'message': f'连接失败: {str(e)}'}
        except Exception as e:
            return {'status': 'error', 'message': f'请求失败: {str(e)}'}
        finally:
            try:
                client.close()
            except Exception:
                pass

    def add_task(self, config: dict) -> dict:
        """添加任务"""
        return self.send_command('add_task', {'config': config})

    def list_tasks(self) -> dict:
        """列出所有任务"""
        return self.send_command('list_tasks')

    def stop_task(self, task_id: str) -> dict:
        """停止任务"""
        return self.send_command('stop_task', {'task_id': task_id})

    def get_status(self, task_id: str = None) -> dict:
        """获取任务状态"""
        data = {}
        if task_id:
            data['task_id'] = task_id
        return self.send_command('get_status', data)

    def ping(self) -> dict:
        """测试连接"""
        return self.send_command('ping')

    def get_machines(self) -> dict:
        """获取机器列表"""
        return self.send_command('get_machines')


# ==================== 使用示例 ====================

if __name__ == "__main__":
    """
    使用示例
    
    启动API服务后，可以使用APIClient发送命令
    """

    # 示例：在GUI应用中集成
    # from src.services.task_service import TaskService
    #
    # task_service = TaskService("machines.yaml")
    # api_service = APIService(task_service)
    #
    # # 服务自动在后台运行
    # # 可以通过 api_service.stop() 停止

    # 示例：客户端使用
    client = APIClient()

    # 测试连接
    result = client.ping()
    print("Ping:", result)

    # 添加任务
    result = client.add_task({'task_name': '测试任务', 'directory': 'C:\\Work'})
    print("Add Task:", result)

    # 列出任务
    result = client.list_tasks()
    print("List Tasks:", result)
