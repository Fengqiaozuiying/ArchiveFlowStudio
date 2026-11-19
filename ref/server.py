#!/usr/bin/env python3
"""
硬盘容量监控服务器端
用于接收局域网内多个客户端的硬盘使用情况并可视化显示
"""

import socket
import json
import threading
import time
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import defaultdict
import logging
from typing import Dict, List, Tuple, Any, Optional
import argparse
import matplotlib
import os
import sys
from pathlib import Path

# 配置日志
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 设置matplotlib不阻塞主线程
matplotlib.use('TkAgg')
plt.rcParams['toolbar'] = 'None'
plt.rcParams['figure.autolayout'] = True


def get_resource_path(relative_path):
    """获取资源的绝对路径，兼容开发环境和PyInstaller打包后的EXE"""
    try:
        # PyInstaller创建临时文件夹，将路径存储在_MEIPASS中
        base_path = sys._MEIPASS
    except Exception:
        # 如果不是打包后的EXE，使用当前文件所在目录
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, relative_path)


class ClientDiskCycler:
    """客户端硬盘循环显示管理器（用于表格显示所有硬盘）"""

    def __init__(self):
        self.client_disks = {}  # client_id -> [disk1, disk2, ...]
        self.current_indices = {}  # client_id -> current index
        self.last_switch_time = time.time()
        self.switch_interval = 2  # 2秒切换一次

    def update_client_disks(self, client_id: str, disks: List[Dict]):
        """更新客户端硬盘列表"""
        old_count = len(self.client_disks.get(client_id, []))
        new_count = len(disks)

        self.client_disks[client_id] = disks

        # 如果硬盘数量变化，重置索引到0
        if old_count != new_count:
            self.current_indices[client_id] = 0
            logger.debug(
                f"Client {client_id} disk count changed from {old_count} to {new_count}, reset index to 0"
            )

    def get_current_disk(self, client_id: str) -> Optional[Dict]:
        """获取当前应该显示的硬盘（用于表格）"""
        disks = self.client_disks.get(client_id, [])
        if not disks:
            return None

        index = self.current_indices.get(client_id, 0)
        if index >= len(disks):
            index = 0
            self.current_indices[client_id] = 0

        return disks[index]

    def cycle_all(self):
        """循环所有客户端的索引（每2秒调用一次）"""
        current_time = time.time()
        if current_time - self.last_switch_time >= self.switch_interval:
            for client_id in self.client_disks:
                disks = self.client_disks[client_id]
                if disks:
                    current = self.current_indices.get(client_id, 0)
                    self.current_indices[client_id] = (current +
                                                       1) % len(disks)
            self.last_switch_time = current_time


class ClientLimagitoCycler:
    """客户端Limagito规则循环显示管理器"""

    def __init__(self):
        self.client_rules = {}  # client_id -> [rule1, rule2, ...]
        self.current_indices = {}  # client_id -> current index
        self.last_switch_time = time.time()
        self.switch_interval = 2  # 2秒切换一次

    def update_client_rules(self, client_id: str, rules: List[Dict]):
        """更新客户端规则列表"""
        old_count = len(self.client_rules.get(client_id, []))
        new_count = len(rules)

        self.client_rules[client_id] = rules

        # 如果规则数量变化，重置索引到0
        if old_count != new_count:
            self.current_indices[client_id] = 0
            logger.debug(
                f"Client {client_id} rule count changed from {old_count} to {new_count}, reset index to 0"
            )

    def get_current_rule(self, client_id: str) -> Optional[Dict]:
        """获取当前应该显示的规则"""
        rules = self.client_rules.get(client_id, [])
        if not rules:
            return None

        index = self.current_indices.get(client_id, 0)
        if index >= len(rules):
            index = 0
            self.current_indices[client_id] = 0

        return rules[index]

    def cycle_all(self):
        """循环所有客户端的索引（每2秒调用一次）"""
        current_time = time.time()
        if current_time - self.last_switch_time >= self.switch_interval:
            for client_id in self.client_rules:
                rules = self.client_rules[client_id]
                if rules:
                    current = self.current_indices.get(client_id, 0)
                    self.current_indices[client_id] = (current +
                                                       1) % len(rules)
            self.last_switch_time = current_time


class DiskMonitorServer:

    def __init__(self, host='0.0.0.0', port=8888, update_interval=10):
        """
        初始化服务器
        
        Args:
            host: 监听地址
            port: 监听端口
            update_interval: 数据更新间隔(秒)
        """
        self.host = host
        self.port = port
        self.update_interval = update_interval
        self.clients_data = defaultdict(dict)  # 存储客户端数据
        self.clients_last_seen = {}  # 客户端最后通信时间
        self.server_socket = None
        self.running = False
        self.lock = threading.Lock()

        # 循环管理器
        self.disk_cycler = ClientDiskCycler()  # 用于表格循环显示所有硬盘
        self.limagito_cycler = ClientLimagitoCycler()

    def start(self):
        """启动服务器"""
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR,
                                      1)

        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True

            # 获取本机IP
            local_ip = socket.gethostbyname(socket.gethostname())
            logger.info(f"Server started on {local_ip}:{self.port}")
            logger.info("Waiting for client connections...")

            # 启动清理线程
            cleanup_thread = threading.Thread(target=self._cleanup_old_clients,
                                              daemon=True)
            cleanup_thread.start()

            # 启动循环切换线程
            cycle_thread = threading.Thread(target=self._run_cycles,
                                            daemon=True)
            cycle_thread.start()

            # 接受客户端连接
            while self.running:
                try:
                    client_socket, client_address = self.server_socket.accept()
                    client_thread = threading.Thread(
                        target=self._handle_client,
                        args=(client_socket, client_address),
                        daemon=True)
                    client_thread.start()
                except Exception as e:
                    if self.running:
                        logger.error(f"Error accepting connection: {e}")

        except Exception as e:
            logger.error(f"Failed to start server: {e}")
        finally:
            self.stop()

    def _run_cycles(self):
        """运行循环切换"""
        while self.running:
            time.sleep(1)  # 每秒检查一次
            with self.lock:
                self.disk_cycler.cycle_all()
                self.limagito_cycler.cycle_all()

    def _handle_client(self, client_socket: socket.socket,
                       client_address: Tuple[str, int]):
        """处理客户端连接"""
        client_ip, client_port = client_address
        logger.info(f"New client connected: {client_ip}:{client_port}")

        try:
            while self.running:
                # 接收数据
                data = client_socket.recv(4096)
                if not data:
                    break

                try:
                    # 记录服务器接收时间
                    receive_time = datetime.now()

                    # 解析JSON数据
                    message = json.loads(data.decode('utf-8'))

                    with self.lock:
                        client_id = message.get('client_id', client_ip)

                        # 获取重点关注硬盘信息（用于柱状图）
                        primary_disk = message.get('primary_disk', {})

                        # 获取所有硬盘信息（用于表格循环显示）
                        disks_all = message.get('disks_all', [])

                        # 获取Limagito状态
                        limagito_status = message.get('limagito_status', [])
                        limagito_rule_count = message.get(
                            'limagito_rule_count', len(limagito_status))

                        # 更新硬盘循环器（使用所有硬盘用于表格）
                        self.disk_cycler.update_client_disks(
                            client_id, disks_all)

                        # 更新Limagito循环器
                        self.limagito_cycler.update_client_rules(
                            client_id, limagito_status)

                        self.clients_data[client_id] = {
                            'client_id':
                            client_id,
                            'hostname':
                            message.get('hostname', 'Unknown Host'),
                            'ip':
                            client_ip,
                            'primary_disk':
                            primary_disk,  # 重点关注硬盘（柱状图用）
                            'disks_all':
                            disks_all,  # 所有硬盘（表格循环用）
                            'timestamp':
                            receive_time,
                            'cpu_percent':
                            message.get('cpu_percent', 0),
                            'memory_percent':
                            message.get('memory_percent', 0),
                            'has_custom_id':
                            'client_id' in message
                            and message['client_id'] is not None,
                            'limagito_status':
                            limagito_status,  # 存储所有Limagito规则
                            'limagito_rule_count':
                            limagito_rule_count,
                            'monitor_drive':
                            message.get('monitor_drive', 'C:')  # 记录用户指定的重点关注硬盘
                        }
                        self.clients_last_seen[client_id] = time.time()

                    logger.info(
                        f"Received data from {client_id}: Primary drive: {primary_disk.get('device', 'N/A')}, "
                        f"{len(disks_all)} total disk(s) for table, "
                        f"{limagito_rule_count} Limagito rule(s)")

                    # 发送响应给客户端
                    response = json.dumps({
                        'status':
                        'ok',
                        'received_at':
                        datetime.now().isoformat()
                    })
                    client_socket.sendall(response.encode('utf-8'))

                except json.JSONDecodeError as e:
                    logger.error(f"Failed to parse JSON data: {e}")
                    response = json.dumps({
                        'status': 'error',
                        'message': 'Invalid JSON'
                    })
                    client_socket.sendall(response.encode('utf-8'))

        except ConnectionError:
            logger.info(f"Client disconnected: {client_ip}")
        except Exception as e:
            logger.error(f"Error handling client {client_ip}: {e}")
        finally:
            client_socket.close()

    def _cleanup_old_clients(self):
        """清理超过30秒没有通信的客户端"""
        while self.running:
            time.sleep(10)
            current_time = time.time()

            with self.lock:
                to_remove = []
                for client_id, last_seen in self.clients_last_seen.items():
                    if current_time - last_seen > 30:
                        to_remove.append(client_id)

                for client_id in to_remove:
                    del self.clients_data[client_id]
                    del self.clients_last_seen[client_id]
                    # 也从循环器中移除
                    if client_id in self.disk_cycler.client_disks:
                        del self.disk_cycler.client_disks[client_id]
                    if client_id in self.limagito_cycler.client_rules:
                        del self.limagito_cycler.client_rules[client_id]
                    logger.info(f"Cleaned up expired client: {client_id}")

    def get_dashboard_data(self) -> Dict:
        """获取仪表板数据"""
        with self.lock:
            # 返回客户端数据的副本，避免在排序时被修改
            clients_copy = {}
            for client_id, data in self.clients_data.items():
                # 获取当前循环显示的硬盘（用于表格）
                current_disk = self.disk_cycler.get_current_disk(client_id)

                # 复制数据并添加当前显示的硬盘
                client_copy = dict(data)
                client_copy['current_disk'] = current_disk  # 当前显示的硬盘（表格用）

                # 硬盘信息仍然保留 primary_disk（柱状图用）和 disks_all（所有硬盘）

                # 添加硬盘循环信息
                disks = data.get('disks_all', [])
                client_copy['disk_count'] = len(disks)
                client_copy[
                    'disk_index'] = self.disk_cycler.current_indices.get(
                        client_id, 0) + 1 if disks else 0

                # 添加Limagito循环信息
                rules = data.get('limagito_status', [])
                client_copy['limagito_rule_count'] = len(rules)
                client_copy[
                    'limagito_index'] = self.limagito_cycler.current_indices.get(
                        client_id, 0) + 1 if rules else 0
                client_copy[
                    'current_limagito_rule'] = self.limagito_cycler.get_current_rule(
                        client_id)

                clients_copy[client_id] = client_copy

            return {
                'clients': clients_copy,
                'total_clients': len(clients_copy),
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

    def stop(self):
        """停止服务器"""
        self.running = False
        if self.server_socket:
            self.server_socket.close()
        logger.info("Server stopped")


class Dashboard:
    """数据可视化仪表板"""

    def __init__(self, server: DiskMonitorServer):
        self.server = server
        self.fig = None
        self.axs = None
        self.current_table = None  # 存储当前表格对象
        self.last_update_time = time.time()  # 记录上次更新时间
        self.update_interval = 1  # 更新间隔（秒）
        self.table_data_cache = []  # 缓存表格数据
        self.table_rows_display = 15  # 默认显示的行数
        self.ax2 = None  # 存储twinx轴对象
        self.status_bar_initial_pos = None  # 存储状态条的初始位置
        self.cycle_interval = 2  # 2秒切换一次

    def create_dashboard(self):
        """创建仪表板"""
        self.fig = plt.figure(figsize=(18, 12))
        self.fig.suptitle('LAN Disk Capacity Monitoring System',
                          fontsize=16,
                          fontweight='bold')

        # 创建网格布局
        gs = self.fig.add_gridspec(3,
                                   4,
                                   height_ratios=[1.0, 0.15, 1.5],
                                   hspace=0.1)

        # 左上角：System Overview
        self.ax_system_overview = self.fig.add_subplot(gs[0, 0])

        # 右上区域：合并的硬盘和系统资源图表（使用重点关注硬盘数据）
        self.ax_combined_chart = self.fig.add_subplot(gs[0, 1:])
        self.ax2 = None  # 初始化时没有twinx轴

        # 中间行：Host Status Distribution
        self.ax_status_bar = self.fig.add_subplot(gs[1, :])

        # 保存初始位置，用于固定偏移量
        self.status_bar_initial_pos = self.ax_status_bar.get_position()

        # 底部：主机状态表格（使用所有硬盘数据循环显示）
        self.ax_status_table = self.fig.add_subplot(gs[2, :])
        self.ax_status_table.axis('off')

        plt.tight_layout()

    def clear_axes_completely(self):
        """完全清空所有坐标轴，包括twinx轴"""
        # 清空系统概览
        self.ax_system_overview.clear()
        self.ax_system_overview.set_facecolor('white')

        # 清空合并图表
        if hasattr(self, 'ax2') and self.ax2:
            self.ax2.remove()
            self.ax2 = None

        self.ax_combined_chart.clear()
        self.ax_combined_chart.set_facecolor('white')

        # 清空状态条
        self.ax_status_bar.clear()
        self.ax_status_bar.set_facecolor('white')

        # 恢复状态条到固定位置
        if self.status_bar_initial_pos:
            self.ax_status_bar.set_position(self.status_bar_initial_pos)

        # 清空表格区域
        self.ax_status_table.clear()
        self.ax_status_table.axis('off')

    def update_dashboard(self, frame):
        """更新仪表板内容"""
        current_time = time.time()

        # 控制更新频率，避免卡顿
        if current_time - self.last_update_time < self.update_interval:
            return

        self.last_update_time = current_time

        try:
            data = self.server.get_dashboard_data()
            clients = data['clients']

            # 完全清空所有子图
            self.clear_axes_completely()

            if not clients:
                self._plot_empty_dashboard()
                return

            # 1. System Overview
            self._plot_system_overview(clients)

            # 2. 合并的硬盘和系统资源图表（使用重点关注硬盘数据）
            self._plot_combined_chart(clients)

            # 3. Host Status Distribution 状态条
            self._plot_status_bar(clients)

            # 4. 主机状态表格（使用所有硬盘数据循环显示）
            self._plot_full_table(clients, data['update_time'])

            # 强制重绘图形
            self.fig.canvas.draw_idle()

        except Exception as e:
            logger.error(f"Error updating dashboard: {e}")

    def _plot_empty_dashboard(self):
        """绘制空仪表板"""
        self.ax_system_overview.text(0.5,
                                     0.5,
                                     'Waiting for client connections...',
                                     ha='center',
                                     va='center',
                                     fontsize=14)
        self.ax_system_overview.axis('off')

        self.ax_combined_chart.text(
            0.5,
            0.5,
            'No data available\nWaiting for client connections...',
            ha='center',
            va='center',
            fontsize=12)
        self.ax_combined_chart.axis('off')

        self.ax_status_bar.text(0.5,
                                0.5,
                                'No clients connected',
                                ha='center',
                                va='center',
                                fontsize=12)
        self.ax_status_bar.axis('off')

        # 创建空表格
        self._create_empty_table()

    def _create_empty_table(self):
        """创建空表格"""
        headers = [
            '#', 'Client ID', 'Hostname', 'IP Address', 'Drive (Cycling)',
            'Total(GB)', 'Remain(GB)', 'Used%', 'CPU%', 'Memory%',
            'Last Update', 'Limagito Rule', 'Last Activity'
        ]

        # 创建空数据表格
        empty_data = [['', '', '', '', '', '', '', '', '', '', '', '', '']
                      for _ in range(self.table_rows_display)]

        # 创建表格
        table = self.ax_status_table.table(cellText=empty_data,
                                           colLabels=headers,
                                           cellLoc='center',
                                           loc='center',
                                           colColours=['#f0f0f0'] *
                                           len(headers),
                                           bbox=[0.02, 0.12, 0.96, 0.80])

        # 设置表格样式
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.2)

        # 添加表格标题
        self.ax_status_table.text(0.5,
                                  0.94,
                                  'Host Status Details - No Clients Connected',
                                  ha='center',
                                  va='top',
                                  fontsize=11,
                                  fontweight='bold',
                                  transform=self.ax_status_table.transAxes)

        self.ax_status_table.axis('off')

    def _plot_system_overview(self, clients: Dict):
        """绘制系统概览"""
        total_clients = len(clients)

        # 设置标题
        self.ax_system_overview.set_title('System Overview',
                                          fontsize=12,
                                          fontweight='bold')
        self.ax_system_overview.axis('off')

        # 显示当前时间
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.ax_system_overview.text(
            0.02,
            0.95,
            f'Current Time: {current_time}',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            fontweight='bold')

        # 显示连接状态
        self.ax_system_overview.text(
            0.02,
            0.85,
            f'Connected Clients: {total_clients}',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            fontweight='bold',
            color='#339af0')

        # 显示使用容量统计（基于重点关注硬盘）
        critical_count = 0
        warning_count = 0
        healthy_count = 0

        for client_id, client_data in clients.items():
            primary_disk = client_data.get('primary_disk', {})
            used_percent = primary_disk.get('percent',
                                            0) if primary_disk else 0

            if used_percent >= 80:
                critical_count += 1
            elif used_percent >= 50:
                warning_count += 1
            else:
                healthy_count += 1

        # 显示统计信息
        y_pos = 0.75
        line_height = 0.08

        self.ax_system_overview.text(
            0.02,
            y_pos,
            'Primary Disk Usage Summary:',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            fontweight='bold')

        y_pos -= line_height
        self.ax_system_overview.text(
            0.05,
            y_pos,
            f'Critical (≥80% used): {critical_count}',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            color='#ff6b6b')

        y_pos -= line_height
        self.ax_system_overview.text(
            0.05,
            y_pos,
            f'Warning (50-80% used): {warning_count}',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            color='#ffd43b')

        y_pos -= line_height
        self.ax_system_overview.text(
            0.05,
            y_pos,
            f'Healthy (<50% used): {healthy_count}',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            color='#51cf66')

        # 显示系统资源平均值
        y_pos -= line_height * 1.5

        if total_clients > 0:
            avg_cpu = sum(c.get('cpu_percent', 0)
                          for c in clients.values()) / total_clients
            avg_memory = sum(
                c.get('memory_percent', 0)
                for c in clients.values()) / total_clients
        else:
            avg_cpu = avg_memory = 0

        self.ax_system_overview.text(
            0.02,
            y_pos,
            'Average Resource Usage:',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            fontweight='bold')

        y_pos -= line_height
        cpu_color = '#ff6b6b' if avg_cpu >= 80 else '#ff922b'
        self.ax_system_overview.text(
            0.05,
            y_pos,
            f'CPU: {avg_cpu:.1f}%',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            color=cpu_color)

        y_pos -= line_height
        memory_color = '#ff6b6b' if avg_memory >= 80 else '#5c7cfa'
        self.ax_system_overview.text(
            0.05,
            y_pos,
            f'Memory: {avg_memory:.1f}%',
            transform=self.ax_system_overview.transAxes,
            fontsize=10,
            color=memory_color)

        # 显示循环状态
        y_pos -= line_height * 1.5
        self.ax_system_overview.text(
            0.02,
            y_pos,
            f'Table Cycle: {self.cycle_interval}s',
            transform=self.ax_system_overview.transAxes,
            fontsize=9,
            style='italic',
            color='#666666')

    def _plot_combined_chart(self, clients: Dict):
        """绘制合并的硬盘和系统资源图表 - 使用重点关注硬盘数据"""
        display_names = []  # 存储客户端编号列表
        devices = []  # 存储硬盘设备名称
        used_space_gb = []  # 已使用空间（GB）
        total_space_gb = []  # 总空间（GB）
        used_percentages = []  # 已使用百分比
        disk_colors = []  # 硬盘使用颜色
        cpu_values = []  # CPU使用率
        memory_values = []  # 内存使用率
        primary_drive_info = []  # 重点关注硬盘信息

        # 按client_id排序处理客户端数据
        sorted_clients = sorted(clients.items(),
                                key=lambda x: x[1].get('client_id', ''))

        client_index = 1
        for client_id, client_data in sorted_clients:
            # 使用重点关注硬盘数据
            primary_disk = client_data.get('primary_disk', {})

            client_id_display = client_data.get('client_id', client_id)
            #如果client_id_dispay 包含"-"却其后面有数据，则client_id_display显示"-",否则显示client_id_display后三位加上"..."
            if '-' in client_id_display and len(
                    client_id_display.split('-')) > 1:
                client_id_display = (client_id_display.split('-'))[1]
            else:
                client_id_display = "..." + client_id_display[-3:]
            device = primary_disk.get('device', 'N/A')
            used_gb = primary_disk.get('used_gb', 0) if primary_disk else 0
            total_gb = primary_disk.get('total_gb', 0) if primary_disk else 0
            used_percent = primary_disk.get('percent',
                                            0) if primary_disk else 0

            # 使用编号和简化名字作为横坐标标签
            display_names.append(str(client_index) + ". " + client_id_display)

            devices.append(device)
            used_space_gb.append(used_gb)
            total_space_gb.append(total_gb)
            used_percentages.append(used_percent)

            # 根据使用百分比设置硬盘颜色
            if used_percent >= 80:
                disk_colors.append('#ff6b6b')  # 红色
            elif used_percent >= 50:
                disk_colors.append('#ffd43b')  # 黄色
            else:
                disk_colors.append('#51cf66')  # 绿色

            cpu_values.append(client_data.get('cpu_percent', 0))
            memory_values.append(client_data.get('memory_percent', 0))

            # 添加重点关注硬盘信息
            drive_name = primary_disk.get('device',
                                          'N/A') if primary_disk else 'N/A'
            monitor_drive = client_data.get('monitor_drive', 'C:')
            primary_drive_info.append(
                f"{drive_name} (Primary: {monitor_drive})")

            client_index += 1

        if display_names:
            x = range(len(display_names))
            bar_width = 0.35  # 柱状图宽度

            # 计算每个客户端CPU和内存的堆叠顺序
            bottom_values = []  # 底部的值（较小的）
            top_values = []  # 顶部的值（较大的）
            bottom_colors = []  # 底部颜色
            top_colors = []  # 顶部颜色

            for i in range(len(cpu_values)):
                cpu = cpu_values[i]
                mem = memory_values[i]

                if cpu >= mem:
                    # CPU更高，放在底部，内存放在顶部
                    bottom_values.append(mem)
                    top_values.append(cpu - mem)
                    bottom_colors.append(
                        '#5c7cfa' if mem < 80 else '#ff6b6b')  # 内存颜色
                    top_colors.append(
                        '#ff922b' if cpu < 80 else '#ff6b6b')  # CPU颜色
                else:
                    # 内存更高，放在底部，CPU放在顶部
                    bottom_values.append(cpu)
                    top_values.append(mem - cpu)
                    bottom_colors.append(
                        '#ff922b' if cpu < 80 else '#ff6b6b')  # CPU颜色
                    top_colors.append(
                        '#5c7cfa' if mem < 80 else '#ff6b6b')  # 内存颜色

            # 创建双Y轴
            ax1 = self.ax_combined_chart
            self.ax2 = ax1.twinx()

            # 在左侧Y轴绘制硬盘已使用空间
            used_bars = ax1.bar([i - bar_width / 2 for i in x],
                                used_space_gb,
                                bar_width,
                                color=disk_colors,
                                alpha=0.8,
                                label='Used Space (GB)')

            # 在左侧Y轴绘制总空间（灰色边框）
            total_bars = ax1.bar([i - bar_width / 2 for i in x],
                                 total_space_gb,
                                 bar_width,
                                 fill=False,
                                 edgecolor='#cccccc',
                                 linewidth=1.5,
                                 label='Total Space (GB)')

            # 在右侧Y轴绘制堆叠的CPU和内存使用率
            bottom_bars = self.ax2.bar([i + bar_width / 2 for i in x],
                                       bottom_values,
                                       bar_width,
                                       color=bottom_colors,
                                       alpha=0.8,
                                       label='Resource (lower)')

            top_bars = self.ax2.bar([i + bar_width / 2 for i in x],
                                    top_values,
                                    bar_width,
                                    bottom=bottom_values,
                                    color=top_colors,
                                    alpha=0.8,
                                    label='Resource (higher)')

            for i, (used_bar, device, used_percent) in enumerate(
                    zip(used_bars, devices, used_percentages)):
                height = used_bar.get_height()
                if height > 5:
                    # 在硬盘使用柱状图上添加百分比标签
                    ax1.text(used_bar.get_x() + used_bar.get_width() / 2.,
                             height,
                             f'{used_percent:.0f}%',
                             ha='center',
                             va='bottom',
                             fontsize=8,
                             fontweight='bold',
                             color='black')
                if height > 50:
                    # 在硬盘使用柱状图下方显示device盘符
                    ax1.text(used_bar.get_x() + used_bar.get_width() / 2.,
                             height - 6,
                             f'{device}',
                             ha='center',
                             va='top',
                             fontsize=8,
                             fontweight='bold',
                             color='black')

            # 在资源使用堆叠柱状图的上方添加总使用率标签
            for i in range(len(cpu_values)):
                x_pos = i + bar_width / 2
                total_height = bottom_values[i] + top_values[i]
                self.ax2.text(x_pos,
                              total_height,
                              f'{max(cpu_values[i], memory_values[i]):.0f}%',
                              ha='center',
                              va='bottom',
                              fontsize=7,
                              fontweight='bold',
                              color='black')
                if abs(cpu_values[i] - memory_values[i]) > 5:
                    height = bottom_values[i]
                    self.ax2.text(
                        x_pos,
                        height,
                        f'{min(cpu_values[i], memory_values[i]):.0f}%',
                        ha='center',
                        va='bottom',
                        fontsize=7,
                        fontweight='bold',
                        color='black')

            # 设置左侧Y轴（GB）
            ax1.set_xlabel('Client Number', fontsize=10)
            ax1.set_ylabel('Primary Disk Space (GB)',
                           color='#2c3e50',
                           fontsize=10)
            ax1.tick_params(axis='y', labelcolor='#2c3e50', labelsize=8)
            ax1.set_xticks([i for i in x])
            ax1.set_xticklabels(display_names, fontsize=8)

            # 设置右侧Y轴（百分比）
            self.ax2.set_ylabel('Resource Usage (%)',
                                color='#2c3e50',
                                fontsize=10)
            self.ax2.tick_params(axis='y', labelcolor='#2c3e50', labelsize=8)
            self.ax2.set_ylim(0, 100)

            # 添加图例
            from matplotlib.patches import Patch

            legend_elements = [
                Patch(facecolor='#51cf66',
                      alpha=0.8,
                      label='Primary Disk (<50%)'),
                Patch(facecolor='#ffd43b',
                      alpha=0.8,
                      label='Primary Disk (50-80%)'),
                Patch(facecolor='#ff6b6b',
                      alpha=0.8,
                      label='Primary Disk (≥80%)'),
                Patch(facecolor='#ff922b', alpha=0.8, label='CPU'),
                Patch(facecolor='#5c7cfa', alpha=0.8, label='Memory'),
                Patch(facecolor='none',
                      edgecolor='#cccccc',
                      label='Total Space')
            ]

            ax1.legend(handles=legend_elements,
                       loc='upper left',
                       fontsize=7,
                       ncol=2)

            # 设置标题和网格
            ax1.set_title(
                'Primary Disk Space & System Resource Usage by Client',
                fontsize=11,
                fontweight='bold',
                pad=10)
            ax1.grid(True, alpha=0.3, axis='y')

            # 当客户端数量过多时，调整x轴标签显示
            if len(display_names) > 15:
                step = len(display_names) // 10 + 1
                visible_indices = range(0, len(display_names), step)
                ax1.set_xticks([i for i in visible_indices])
                ax1.set_xticklabels(
                    [display_names[i] for i in visible_indices], fontsize=7)

    def _plot_status_bar(self, clients: Dict):
        """绘制Host Status Distribution状态条"""
        total_clients = len(clients)

        if total_clients == 0:
            self.ax_status_bar.text(0.5,
                                    0.5,
                                    'No clients connected',
                                    ha='center',
                                    va='center',
                                    fontsize=12)
            self.ax_status_bar.axis('off')
            return

        # 统计各状态数量（基于重点关注硬盘）
        critical_count = 0
        warning_count = 0
        healthy_count = 0

        for client_id, client_data in clients.items():
            primary_disk = client_data.get('primary_disk', {})
            used_percent = primary_disk.get('percent',
                                            0) if primary_disk else 0

            if used_percent >= 80:
                critical_count += 1
            elif used_percent >= 50:
                warning_count += 1
            else:
                healthy_count += 1

        # 计算比例
        critical_ratio = critical_count / total_clients if total_clients > 0 else 0
        warning_ratio = warning_count / total_clients if total_clients > 0 else 0
        healthy_ratio = healthy_count / total_clients if total_clients > 0 else 0

        # 绘制堆叠水平条形图
        colors = ['#ff6b6b', '#ffd43b', '#51cf66']
        left_pos = 0

        # 绘制各状态条
        for ratio, color, label in zip(
            [critical_ratio, warning_ratio, healthy_ratio], colors,
            ['Critical', 'Warning', 'Healthy']):
            if ratio > 0:
                self.ax_status_bar.barh(0,
                                        ratio,
                                        left=left_pos,
                                        color=color,
                                        edgecolor='white',
                                        height=0.6)
                if ratio >= 0.1:
                    x_pos = left_pos + ratio / 2
                    self.ax_status_bar.text(x_pos,
                                            0,
                                            f'{label}\n({ratio*100:.0f}%)',
                                            ha='center',
                                            va='center',
                                            color='black',
                                            fontsize=9,
                                            fontweight='bold')
                left_pos += ratio

        # 设置图表属性
        self.ax_status_bar.set_xlim(0, 1)
        self.ax_status_bar.set_ylim(-0.5, 0.5)

        # 移除所有坐标轴标签和标题
        self.ax_status_bar.set_xlabel('')
        self.ax_status_bar.set_ylabel('')

        # 移除Y轴
        self.ax_status_bar.get_yaxis().set_visible(False)

        # 隐藏X轴
        self.ax_status_bar.get_xaxis().set_visible(False)

        # 移除边框
        for spine in self.ax_status_bar.spines.values():
            spine.set_visible(False)

    def _get_limagito_status_color(self, status: str, interval: int) -> tuple:
        """
        获取Limagito状态的颜色
        返回: (显示文本颜色, 背景颜色)
        """

        # 根据状态确定显示文本颜色
        if status == 'Disabled' or status == 'Error':
            text_color = "#900000"  # 红色
        elif status == 'Idle':
            text_color = "#000090"  # 蓝色
        else:
            text_color = "#009000"  # 绿色

        # 根据时间差确定背景颜色
        if interval > timedelta(hours=2).total_seconds():
            bg_color = '#ffebee'  # 浅红色背景
        elif interval > timedelta(minutes=20).total_seconds():
            bg_color = '#fff3cd'  # 浅黄色背景
        else:
            bg_color = '#d4edda'  # 浅绿色背景

        return text_color, bg_color

    def _plot_full_table(self, clients: Dict, update_time: str):
        """绘制全屏主机状态表格 - 使用所有硬盘数据循环显示"""
        # 准备表格数据
        table_data = []
        headers = [
            '#', 'Client ID', 'Hostname', 'IP Address', 'Drive (Cycling)',
            'Total(GB)', 'Remain(GB)', 'Used%', 'CPU%', 'Memory%',
            'Last Update', 'Limagito Rule (Cycling)', 'Last Activity'
        ]

        now = datetime.now()
        client_index = 1
        latest_update = None

        # 按client_id排序客户端数据
        sorted_clients = sorted(clients.items(),
                                key=lambda x: x[1].get('client_id', ''))
        sorted_clients_dict = dict(sorted_clients)

        for client_id, client_data in sorted_clients_dict.items():
            # 使用当前循环显示的硬盘（来自所有硬盘列表）
            current_disk = client_data.get('current_disk', {})

            # 使用当前循环显示的Limagito规则
            current_rule = client_data.get('current_limagito_rule', {})

            timestamp = client_data.get('timestamp', now)

            if not latest_update:
                latest_update = timestamp
            elif latest_update < timestamp:
                latest_update = timestamp

            # 获取Limagito信息
            limagito_rule = ''
            limagito_time = ''
            rule_status = ''

            if current_rule:
                limagito_rule = current_rule.get('display_text', '')
                rule_status = current_rule.get('status', 'unknown')
                interval = int(
                    current_rule.get('interval_since_last_action', 3600))

                if interval < 60:
                    limagito_time = f"{interval} sec"
                elif interval < 3600:
                    limagito_time = f"{interval // 60} min"
                else:
                    limagito_time = f"{interval // 3600} hr"
            else:
                # 如果没有规则，显示占位符
                limagito_rule = "No rules"
                limagito_time = "-"

            # 获取硬盘显示信息（循环显示的硬盘）
            drive_display = current_disk.get('device',
                                             'N/A') if current_disk else 'N/A'

            # 如果有多个硬盘，添加循环指示
            disk_count = client_data.get('disk_count', 0)
            disk_index = client_data.get('disk_index', 0)
            if disk_count > 1:
                drive_display += f" [{disk_index}/{disk_count}]"

            # 获取规则计数和当前索引
            rule_count = client_data.get('limagito_rule_count', 0)
            rule_index = client_data.get('limagito_index', 0)

            # 如果有多个规则，添加循环指示
            limagito_rule_display = limagito_rule
            if rule_count > 1:
                limagito_rule_display += f" [{rule_index}/{rule_count}]"

            table_data.append([
                str(client_index),
                client_data.get('client_id', 'N/A'),
                client_data.get('hostname', 'N/A'),
                client_data.get('ip', 'N/A'), drive_display,
                f'{current_disk.get("total_gb", 0):.1f}'
                if current_disk else '0.0',
                f'{(current_disk.get("total_gb", 0) - current_disk.get("used_gb", 0)):.1f}'
                if current_disk else '0.0',
                f'{current_disk.get("percent", 0):.1f}' if current_disk else
                '0.0', f'{client_data.get("cpu_percent", 0):.1f}',
                f'{client_data.get("memory_percent", 0):.1f}',
                timestamp.strftime('%H:%M:%S'), limagito_rule_display,
                limagito_time
            ])
            client_index += 1

        # 缓存表格数据
        self.table_data_cache = table_data

        # 计算需要显示的行数
        total_rows = len(table_data)
        display_rows = min(total_rows, self.table_rows_display)

        # 如果实际数据少于显示行数，用空行填充
        if total_rows < self.table_rows_display:
            for _ in range(self.table_rows_display - total_rows):
                table_data.append(
                    ['', '', '', '', '', '', '', '', '', '', '', '', ''])
            display_data = table_data
        else:
            display_data = table_data[:self.table_rows_display]

        # 创建表格
        table = self.ax_status_table.table(cellText=display_data,
                                           colLabels=headers,
                                           cellLoc='center',
                                           loc='center',
                                           colColours=['#f0f0f0'] *
                                           len(headers),
                                           bbox=[0.02, 0.12, 0.96, 0.75])

        self.current_table = table

        # 设置表格字体大小
        table.auto_set_font_size(False)
        table.set_fontsize(8)

        # 设置表格单元格高度
        table.scale(1, 1.2)

        # 设置列宽
        col_widths = {
            0: 0.02,  # # 列
            1: 0.08,  # Client ID列
            4: 0.06,  # Drive列 - 加宽以显示循环信息
            5: 0.04,  # Total(GB)列
            6: 0.04,  # Remain(GB)列
            7: 0.04,  # Used%列
            8: 0.04,  # CPU%列
            9: 0.04,  # Memory%列
            11: 0.12,  # Limagito Rule列 - 加宽以显示循环信息
            12: 0.06,  # Last Activity列
        }

        for col, width in col_widths.items():
            for row in range(len(display_data) + 1):  # +1 for header
                cell = table[(row, col)]
                cell.set_width(width)

        # 设置单元格颜色
        for i, (client_id,
                client_data) in enumerate(sorted_clients_dict.items()):
            if i >= self.table_rows_display:
                break

            row = i  # 表格行索引
            current_disk = client_data.get('current_disk', {})

            # 设置Remain列颜色（第6列，索引6）
            if current_disk:
                remain_gb = current_disk.get("total_gb", 0) - current_disk.get(
                    "used_gb", 0)
                if remain_gb < 50:
                    remain_color = '#ffebee'
                elif remain_gb < 160:
                    remain_color = '#fff3cd'
                else:
                    remain_color = '#d4edda'
            else:
                remain_color = '#ffffff'

            if row + 1 < len(display_data) + 1:
                table[(row + 1, 6)].set_facecolor(remain_color)

            # 设置Used%列颜色（第7列，索引7）
            used_percent = current_disk.get('percent',
                                            0) if current_disk else 0
            if used_percent >= 80:
                cell_color = '#ffebee'
            elif used_percent >= 50:
                cell_color = '#fff3cd'
            else:
                cell_color = '#d4edda'

            if row + 1 < len(display_data) + 1:
                table[(row + 1, 7)].set_facecolor(cell_color)

            # 设置CPU%列颜色（第8列，索引8）
            cpu_percent = client_data.get('cpu_percent', 0)
            if cpu_percent >= 80:
                cpu_color = '#ffebee'
            elif cpu_percent >= 50:
                cpu_color = '#fff3cd'
            else:
                cpu_color = '#d4edda'

            if row + 1 < len(display_data) + 1:
                table[(row + 1, 8)].set_facecolor(cpu_color)

            # 设置Memory%列颜色（第9列，索引9）
            memory_percent = client_data.get('memory_percent', 0)
            if memory_percent >= 80:
                memory_color = '#ffebee'
            elif memory_percent >= 50:
                memory_color = '#fff3cd'
            else:
                memory_color = '#d4edda'

            if row + 1 < len(display_data) + 1:
                table[(row + 1, 9)].set_facecolor(memory_color)

            # 设置Last Update列颜色（第10列，索引10）
            timestamp = client_data.get('timestamp', now)
            time_diff = now - timestamp
            if time_diff > timedelta(minutes=5):
                update_color = '#ffebee'
            elif time_diff > timedelta(seconds=30):
                update_color = '#fff3cd'
            else:
                update_color = '#d4edda'

            if row + 1 < len(display_data) + 1:
                table[(row + 1, 10)].set_facecolor(update_color)

            # 设置Limagito Rule和Last Activity列的颜色
            current_rule = client_data.get('current_limagito_rule', {})
            if current_rule:
                status = current_rule.get('status', 'unknown')
                interval = int(
                    current_rule.get('interval_since_last_action', 3600))

                text_color, bg_color = self._get_limagito_status_color(
                    status, interval)

                # Limagito Rule列（第11列，索引11）
                if row + 1 < len(display_data) + 1:
                    table[(row + 1, 11)].set_facecolor(bg_color)
                    table[(row + 1, 11)].get_text().set_color(text_color)

                # Last Activity列（第12列，索引12）
                if row + 1 < len(display_data) + 1:
                    table[(row + 1, 12)].set_facecolor(bg_color)
                    table[(row + 1, 12)].get_text().set_color(text_color)

        # 添加表格标题
        self.ax_status_table.text(
            0.5,
            0.96,
            f'Host Status Details (ALL drives cycling every {self.cycle_interval}s) | Last Update: {latest_update.strftime("%H:%M:%S") if latest_update else "N/A"} | Total Hosts: {total_rows}',
            ha='center',
            va='top',
            fontsize=11,
            fontweight='bold',
            transform=self.ax_status_table.transAxes)

        # 如果行数超过显示限制，添加滚动提示
        if total_rows > self.table_rows_display:
            self.ax_status_table.text(
                0.5,
                0.04,
                f'Showing {self.table_rows_display} of {total_rows} hosts. Table is scrollable.',
                ha='center',
                va='bottom',
                fontsize=8,
                style='italic',
                transform=self.ax_status_table.transAxes)

        # 添加颜色图例
        self.ax_status_table.text(
            0.02,
            0.89, 'Disk Remain: ■ <50GB:R | ■ 50-160GB:Y | ■ ≥160GB:G || '
            'Used%/CPU/Mem: ■ <50%:G | ■ 50-80%:Y | ■ ≥80%:R || '
            'Limagito: ■ Enabled/Running:Green | ■ Idle:Blue | ■ Disabled:Red || '
            'Limagito Update Time: ■ <20m:G | ■ 20m-2h:Y | ■ >2h:R',
            fontsize=7,
            style='italic',
            transform=self.ax_status_table.transAxes)

        # 隐藏坐标轴
        self.ax_status_table.axis('off')

    def show(self):
        """显示仪表板"""
        if not self.fig:
            self.create_dashboard()

        # 设置自定义图标
        try:
            icon_path = get_resource_path('server.ico')

            if os.path.exists(icon_path):
                manager = plt.get_current_fig_manager()
                manager.window.wm_iconbitmap(icon_path)
                logger.info(f"Custom icon set successfully: {icon_path}")
            else:
                alt_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), 'server.ico')
                if os.path.exists(alt_path):
                    manager.window.wm_iconbitmap(alt_path)
                    logger.info(
                        f"Custom icon set from alternative path: {alt_path}")
                else:
                    logger.warning(f"Icon file not found: {icon_path}")
        except Exception as e:
            logger.warning(f"Failed to set custom icon: {e}")

        # 使用动画定期更新
        ani = animation.FuncAnimation(self.fig,
                                      self.update_dashboard,
                                      interval=1000,
                                      cache_frame_data=False,
                                      blit=False)

        # 设置窗口属性
        self.fig.canvas.manager.set_window_title('Disk Monitor Dashboard')

        # 显示图表
        plt.show(block=True)


def main():
    parser = argparse.ArgumentParser(
        description='Disk Capacity Monitoring Server')
    parser.add_argument('--host',
                        default='0.0.0.0',
                        help='Server listening address')
    parser.add_argument('--port',
                        type=int,
                        default=8888,
                        help='Server listening port')
    parser.add_argument('--interval',
                        type=int,
                        default=10,
                        help='Data update interval (seconds)')

    args = parser.parse_args()

    # 创建并启动服务器
    server = DiskMonitorServer(host=args.host,
                               port=args.port,
                               update_interval=args.interval)

    # 在后台线程中启动服务器
    server_thread = threading.Thread(target=server.start, daemon=True)
    server_thread.start()

    logger.info("Server starting... waiting 3 seconds")
    time.sleep(3)

    # 创建并显示仪表板
    try:
        dashboard = Dashboard(server)
        logger.info("Starting dashboard...")
        dashboard.show()
    except KeyboardInterrupt:
        logger.info("Shutting down server...")
    finally:
        server.stop()


if __name__ == '__main__':
    main()
