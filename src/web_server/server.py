# src/web_server/server.py
"""
Web 监控服务 - 通过 HTTP 提供悬浮窗口数据的网页展示

复用 StickyWindow 中的 TaskController 和 PerfMonitor 数据
在后台线程运行 Flask，不阻塞 Qt 主线程
"""

import sys
import threading
import json
import time
import logging
import os
from collections import deque
from datetime import datetime, timedelta

try:
    from flask import Flask, jsonify, render_template, send_from_directory, abort, request
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    from flask_cors import CORS
    HAS_CORS = True
except ImportError:
    HAS_CORS = False

import psutil


def _find_packaged_dir(relative_parts):
    """
    在打包环境下查找一个目录，尝试多个候选路径。
    relative_parts: 相对于项目根的路径分段，如 ('src', 'web_server', 'templates')
    """
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    exe_parent = os.path.dirname(sys.executable)
    if meipass:
        candidates.append(os.path.join(meipass, *relative_parts))
    candidates.append(os.path.join(exe_parent, "_internal", *relative_parts))
    candidates.append(os.path.join(exe_parent, *relative_parts))
    for c in candidates:
        if os.path.isdir(c):
            return c
    return candidates[0] if candidates else os.path.join(*relative_parts)


if getattr(sys, "frozen", False):
    _TEMPLATES_DIR = _find_packaged_dir(("src", "web_server", "templates"))
    _LOGO_DIR = _find_packaged_dir(("resources", "icons", "Yingest"))
else:
    _HERE = os.path.dirname(os.path.abspath(__file__))
    _TEMPLATES_DIR = os.path.join(_HERE, "templates")
    _LOGO_DIR = os.path.normpath(
        os.path.join(_HERE, "..", "resources", "icons", "Yingest"))


class WebMonitorServer:
    """Web 监控服务"""

    def __init__(self,
                 task_controller=None,
                 sticky_window=None,
                 global_settings=None,
                 host="0.0.0.0",
                 port=8765):
        if not HAS_FLASK:
            raise ImportError(
                "Flask is required. Please run: pip install flask flask-cors")

        self._task_controller = task_controller
        self._sticky_window = sticky_window
        self._global_settings = global_settings
        self._host = host
        self._port = port
        self._running = False
        self._thread = None

        self._perf_data = {}
        self._perf_lock = threading.Lock()
        self._drives_cache = []
        self._drives_lock = threading.Lock()

        self._cpu_history = deque(maxlen=60)
        self._mem_history = deque(maxlen=60)
        self._disk_mbps_history = deque(maxlen=60)
        self._net_up_history = deque(maxlen=60)
        self._net_down_history = deque(maxlen=60)
        self._prev_net_io = None
        self._prev_disk_io = None
        self._prev_time = None

        self._active_clients = {}
        self._clients_lock = threading.Lock()

        self._app = Flask(__name__,
                          template_folder=_TEMPLATES_DIR,
                          static_folder=None)
        if HAS_CORS:
            CORS(self._app)
        self._install_conn_hooks()
        self._register_routes()

    # ==================================================================
    # 活跃客户端追踪
    # ==================================================================

    def _install_conn_hooks(self):
        app = self._app

        @app.before_request
        def _on_request():
            ip = request.remote_addr or "unknown"
            with self._clients_lock:
                self._active_clients[ip] = time.time()

    def get_connection_count(self, window: float = 5.0) -> int:
        """最近 window 秒内有请求的不同 IP 数量"""
        cutoff = time.time() - window
        with self._clients_lock:
            self._active_clients = {
                ip: ts
                for ip, ts in self._active_clients.items() if ts > cutoff
            }
            return len(self._active_clients)

    # ==================================================================
    # 路由注册
    # ==================================================================

    def _register_routes(self):
        app = self._app

        @app.route('/')
        def index():
            return render_template('index.html')

        @app.route('/logo/<path:filename>')
        def serve_logo(filename):
            logo_dir = os.path.normpath(_LOGO_DIR)
            safe_path = os.path.normpath(os.path.join(logo_dir, filename))
            if not safe_path.startswith(logo_dir):
                abort(404)
            if not os.path.exists(safe_path):
                abort(404)
            return send_from_directory(logo_dir, filename)

        @app.route('/api/status')
        def api_status():
            return jsonify({
                'running': self._running,
                'timestamp': datetime.now().isoformat(),
                'title': self._get_title(),
            })

        @app.route('/api/tasks')
        def api_tasks():
            return jsonify(self._collect_tasks())

        @app.route('/api/performance')
        def api_performance():
            return jsonify(self._collect_performance())

        @app.route('/api/drives')
        def api_drives():
            return jsonify(self._collect_drives())

        @app.route('/api/all')
        def api_all():
            return jsonify({
                'timestamp': datetime.now().isoformat(),
                'title': self._get_title(),
                'tasks': self._collect_tasks(),
                'performance': self._collect_performance(),
                'drives': self._collect_drives(),
            })

    # ==================================================================
    # 数据收集
    # ==================================================================

    def _get_title(self):
        if self._global_settings and hasattr(self._global_settings,
                                             'sticky_title'):
            return self._global_settings.sticky_title or "系统仪表盘"
        return "系统仪表盘"

    def _collect_tasks(self):
        if not self._task_controller:
            return {'tasks': [], 'groups': [], 'count': 0}

        try:
            tasks = self._task_controller.get_all_tasks()
            groups = self._task_controller.get_all_groups()

            task_list = []
            for tid, task in tasks.items():
                task_list.append({
                    'task_id':
                    tid,
                    'task_name':
                    task.config.task_name,
                    'group_id':
                    task.config.group_id or 'default',
                    'status':
                    task.status.value,
                    'dot_color':
                    task.status.dot_color(),
                    'start_time':
                    task.start_time.isoformat() if task.start_time else None,
                    'end_time':
                    task.end_time.isoformat() if task.end_time else None,
                    'total_folders':
                    task.total_folders,
                    'processed_folders':
                    task.processed_folders,
                    'current_run_total_modules':
                    getattr(task, 'current_run_total_modules', 0) or 0,
                    'current_run_modules_done':
                    getattr(task, 'current_run_modules_done', 0) or 0,
                    'countdown_remaining':
                    getattr(task, 'countdown_remaining', 0) or 0,
                    'error_message':
                    task.error_message,
                })

            group_list = []
            for gid, g in groups.items():
                group_list.append({
                    'group_id': gid,
                    'name': g.name,
                })

            return {
                'tasks': task_list,
                'groups': group_list,
                'count': len(task_list),
            }
        except Exception as e:
            return {'tasks': [], 'groups': [], 'count': 0, 'error': str(e)}

    def _collect_performance(self):
        try:
            with self._perf_lock:
                data = dict(self._perf_data)

            return {
                'cpu': data.get('cpu', 0),
                'memory': data.get('memory', 0),
                'disk_mbps': data.get('disk_mbps', 0),
                'net_upload': data.get('net_upload', 0),
                'net_download': data.get('net_download', 0),
                'net_total': data.get('net_total', 0),
                'cpu_history': list(self._cpu_history),
                'mem_history': list(self._mem_history),
                'disk_mbps_history': list(self._disk_mbps_history),
                'net_up_history': list(self._net_up_history),
                'net_down_history': list(self._net_down_history),
            }
        except Exception as e:
            return {'error': str(e)}

    def _tick_perf(self):
        now = time.time()
        if self._prev_time is None:
            self._prev_time = now
            self._prev_net_io = psutil.net_io_counters()
            self._prev_disk_io = psutil.disk_io_counters()
            return

        interval = max(now - self._prev_time, 0.1)

        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent

        try:
            cur_disk = psutil.disk_io_counters()
            if cur_disk and self._prev_disk_io:
                disk_read = cur_disk.read_bytes - self._prev_disk_io.read_bytes
                disk_write = cur_disk.write_bytes - self._prev_disk_io.write_bytes
                disk_mbps = (
                    (disk_read + disk_write) / interval) / (1024 * 1024)
            else:
                disk_mbps = 0.0
        except Exception:
            disk_mbps = 0.0

        try:
            cur_net = psutil.net_io_counters()
            if cur_net and self._prev_net_io:
                net_upload = (
                    (cur_net.bytes_sent - self._prev_net_io.bytes_sent) /
                    interval) / (1024 * 1024)
                net_download = (
                    (cur_net.bytes_recv - self._prev_net_io.bytes_recv) /
                    interval) / (1024 * 1024)
            else:
                net_upload = 0.0
                net_download = 0.0
        except Exception:
            net_upload = 0.0
            net_download = 0.0
            cur_net = self._prev_net_io

        self._prev_net_io = cur_net
        self._prev_disk_io = psutil.disk_io_counters()
        self._prev_time = now

        self._cpu_history.append(cpu)
        self._mem_history.append(mem)
        self._disk_mbps_history.append(disk_mbps)
        self._net_up_history.append(net_upload)
        self._net_down_history.append(net_download)

        with self._perf_lock:
            self._perf_data = {
                'cpu': cpu,
                'memory': mem,
                'disk_mbps': disk_mbps,
                'net_upload': net_upload,
                'net_download': net_download,
                'net_total': net_upload + net_download,
            }

    def _collect_drives(self):
        with self._drives_lock:
            if self._drives_cache:
                return {'drives': list(self._drives_cache)}

        self._refresh_drives()
        with self._drives_lock:
            return {'drives': list(self._drives_cache)}

    def _refresh_drives(self):
        drives = []
        try:
            enabled_set = None
            if self._global_settings and hasattr(self._global_settings,
                                                 'sticky_drives_enabled'):
                enabled = self._global_settings.sticky_drives_enabled
                if enabled:
                    enabled_set = set(enabled)

            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    mount = part.mountpoint.rstrip('\\/')
                    if enabled_set is not None and mount not in enabled_set:
                        continue
                    label = part.device
                    if len(label) > 3:
                        label = label.rstrip('\\/')
                        if len(label) > 3:
                            label = mount if mount else part.mountpoint
                    drives.append({
                        'label': label,
                        'mountpoint': mount,
                        'total': usage.total,
                        'used': usage.used,
                        'free': usage.total - usage.used,
                        'percent': usage.percent,
                    })
                except (PermissionError, OSError):
                    continue
        except Exception:
            pass

        with self._drives_lock:
            self._drives_cache = drives

    # ==================================================================
    # 后台刷新
    # ==================================================================

    def _refresh_loop(self):
        while self._running:
            try:
                self._tick_perf()
                self._refresh_drives()
            except Exception:
                pass
            time.sleep(1)

    # ==================================================================
    # 启停
    # ==================================================================

    def start(self):
        if self._running:
            return True

        self._prev_net_io = psutil.net_io_counters()
        self._prev_disk_io = psutil.disk_io_counters()
        self._prev_time = time.time()
        self._running = True

        self._thread = threading.Thread(target=self._run_server, daemon=True)
        self._thread.start()

        self._refresh_loop_thread = threading.Thread(target=self._refresh_loop,
                                                     daemon=True)
        self._refresh_loop_thread.start()

        logger = logging.getLogger("WebMonitor")
        logger.info(f"[Web] Monitor started: http://{self._host}:{self._port}")
        print(f"[WebMonitor] 监控服务已启动: http://{self._host}:{self._port}")
        return True

    def stop(self):
        self._running = False
        logger = logging.getLogger("WebMonitor")
        logger.info("[Web] Monitor stopped")
        print("[WebMonitor] 监控服务已停止")

    def _run_server(self):
        try:
            logging.getLogger('werkzeug').setLevel(logging.ERROR)
            self._app.run(
                host=self._host,
                port=self._port,
                debug=False,
                use_reloader=False,
                threaded=True,
            )
        except Exception as e:
            print(f"[WebMonitor] Server error: {e}")
            self._running = False

    def is_running(self):
        return self._running
