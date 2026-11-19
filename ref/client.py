#!/usr/bin/env python3
"""
硬盘容量监控客户端
用于收集本地硬盘信息和Limagito规则状态并发送到服务器
"""

import socket
import json
import time
import psutil
import platform
import logging
import sys
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional
import re
from pathlib import Path
import os
import glob

# 配置日志
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class LimagitoStatusParser:
    """Limagito运行状态解析器 - 读取指定文件夹内所有RuleID日志文件"""

    def __init__(self, log_folder_path: str = None):
        """
        初始化Limagito解析器
        
        Args:
            log_folder_path: 日志文件夹路径，如 C:\\ProgramData\\LimagitoX\\Log\\
        """
        self.log_folder_path = Path(
            log_folder_path) if log_folder_path else None
        self.rules_status = {}  # 存储所有规则的最新状态

        if self.log_folder_path:
            logger.info(
                f"LimagitoStatusParser initialized with log folder: {self.log_folder_path}"
            )
            # 检查文件夹是否存在
            if not self.log_folder_path.exists():
                logger.warning(
                    f"Log folder does not exist: {self.log_folder_path}")
        else:
            logger.warning(
                "LimagitoStatusParser initialized with no log folder")

    def find_rule_log_files(self) -> List[Path]:
        """查找文件夹内所有 LimagitoX.RuleID*.log 文件"""
        if not self.log_folder_path or not self.log_folder_path.exists():
            return []

        # 查找所有匹配 LimagitoX.RuleID*.log 的文件
        pattern = self.log_folder_path / "LimagitoX.RuleID*.log"
        log_files = list(glob.glob(str(pattern)))

        # 转换为Path对象并排序
        log_files = [Path(f) for f in log_files]
        log_files.sort(key=lambda x: x.name)  # 按文件名排序

        if log_files:
            logger.info(f"Found {len(log_files)} Limagito log files")
            for f in log_files:
                logger.debug(f"  - {f.name}")
        else:
            logger.info("No Limagito log files found")

        return log_files

    def read_log_file_tail(self,
                           file_path: Path,
                           max_lines: int = 500) -> List[str]:
        """只读取文件的最后max_lines行"""
        try:
            if not file_path.exists():
                logger.debug(f"Log file does not exist: {file_path}")
                return []

            # 使用seek从文件末尾读取
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                # 获取文件大小
                f.seek(0, os.SEEK_END)
                file_size = f.tell()

                if file_size == 0:
                    return []

                # 从文件末尾开始读取
                buffer_size = 8192  # 8KB缓冲区
                chunks = []
                lines_collected = 0

                # 从文件末尾向前读取
                for pos in range(max(0, file_size - buffer_size), -1,
                                 -buffer_size):
                    if pos < 0:
                        pos = 0

                    f.seek(pos)
                    chunk = f.read(min(buffer_size, file_size - pos))

                    if chunk:
                        chunks.insert(0, chunk)  # 插入到前面保持顺序
                        lines_collected += chunk.count('\n')

                        if lines_collected >= max_lines or pos == 0:
                            break

                # 合并所有chunk并分割行
                full_content = ''.join(chunks)
                all_lines = full_content.splitlines()

                # 只返回最后max_lines行
                return all_lines[-max_lines:] if len(
                    all_lines) > max_lines else all_lines

        except Exception as e:
            logger.error(f"Error reading log file {file_path}: {e}")
            return []

    def parse_rule_status(self) -> Dict[str, Dict[str, Any]]:
        """解析所有日志文件的规则状态，合并所有规则"""
        try:
            if not self.log_folder_path:
                logger.warning("No log folder specified")
                return {}

            # 查找所有日志文件
            log_files = self.find_rule_log_files()
            if not log_files:
                logger.info("No Limagito log files found")
                return {}

            all_rules = {}  # 存储所有规则的最新状态

            # 解析每个日志文件
            for log_file in log_files:
                # 从文件名提取规则ID（用于日志记录）
                file_rule_name = log_file.stem  # 获取不带扩展名的文件名
                logger.debug(f"Processing log file: {file_rule_name}")

                # 读取日志文件的最后500行
                lines = self.read_log_file_tail(log_file, max_lines=500)

                if not lines:
                    logger.debug(f"No lines read from log file: {log_file}")
                    continue

                # 解析每一行
                pattern = re.compile(
                    r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s+([^\s\[\]]+)\s+\[[^\]]+\]\s+(.+)'
                )

                for line in lines:
                    match = pattern.search(line)
                    if not match:
                        continue

                    timestamp, rule_name_from_line, message = match.groups()

                    # 使用从日志行中提取的规则名
                    rule_name = rule_name_from_line.strip()

                    # 初始化规则状态（如果还没记录）
                    if rule_name not in all_rules:
                        all_rules[rule_name] = {
                            'last_seen': timestamp,
                            'status': 'unknown',
                            'last_message': message,
                            'log_file': log_file.name  # 记录来自哪个日志文件
                        }
                    else:
                        # 如果已有记录且当前时间更新，则更新
                        if timestamp > all_rules[rule_name]['last_seen']:
                            all_rules[rule_name]['last_seen'] = timestamp
                            all_rules[rule_name]['last_message'] = message
                            all_rules[rule_name]['log_file'] = log_file.name

                    # 将字符串时间转换为时间戳（浮点数）以便后续比较
                    try:
                        timestamp_float = datetime.strptime(
                            timestamp, '%Y-%m-%d %H:%M:%S').timestamp()
                    except:
                        timestamp_float = time.time()

                    # 判断状态
                    if 'Rule Enabled' in message:
                        all_rules[rule_name]['status'] = 'Enabled'
                    elif 'Rule Disabled' in message:
                        all_rules[rule_name]['status'] = 'Disabled'
                    elif 'Execute Rule' in message:
                        all_rules[rule_name]['status'] = 'Running'
                    elif 'Error' in message or 'Failed' in message:
                        all_rules[rule_name]['status'] = 'Error'
                    elif time.time() - timestamp_float > 10:
                        all_rules[rule_name]['status'] = 'Idle'
                    elif 'Moved' in message:
                        all_rules[rule_name]['status'] = 'Moving'
                    elif 'Remove' in message:
                        all_rules[rule_name]['status'] = 'Cleaning'

            if all_rules:
                logger.info(
                    f"Parsed {len(all_rules)} rules from {len(log_files)} log files"
                )
                for rule_name, info in all_rules.items():
                    logger.debug(
                        f"  - {rule_name}: {info['status']} (from {info['log_file']})"
                    )
            else:
                logger.info("No rules found in any log file")

            return all_rules

        except Exception as e:
            logger.error(f"Error parsing rule status: {e}")
            return {}

    def get_status_summary(self) -> List[Dict[str, Any]]:
        """获取所有规则的状态摘要，用于发送到服务器"""
        rules = self.parse_rule_status()
        summary = []

        for rule_name, info in rules.items():
            # 解析时间
            try:
                timestamp_float = datetime.strptime(
                    info['last_seen'], '%Y-%m-%d %H:%M:%S').timestamp()
                interval = time.time() - timestamp_float
            except:
                interval = 3600  # 默认1小时

            summary.append({
                'rule_name': rule_name,
                'status': info['status'],
                'last_seen': info['last_seen'],
                'last_message': info.get('last_message', ''),
                'display_text': f"{rule_name}-{info['status']}",
                'interval_since_last_action': interval,
                'log_file': info.get('log_file', '')
            })

        # 按时间排序，最旧的在前面
        summary.sort(key=lambda x: x['last_seen'], reverse=False)
        return summary


class DiskMonitorClient:

    def __init__(
            self,
            server_host: str,
            server_port: int = 8888,
            interval: int = 10,
            client_id: str = None,
            monitor_drive: str = None,  # 重点关注硬盘，用于柱状图
            limagito_log_folder: str = None):
        """
        初始化客户端
        
        Args:
            server_host: 服务器主机地址
            server_port: 服务器端口
            interval: 数据发送间隔(秒)
            client_id: 客户端ID，如果为None则自动生成
            monitor_drive: 要重点监控的硬盘盘符，如"C:"，用于柱状图显示。如果没有指定则默认使用C盘
            limagito_log_folder: Limagito日志文件夹路径
        """
        self.server_host = server_host
        self.server_port = server_port
        self.interval = interval
        self.client_id = client_id or self._generate_client_id()

        # 处理重点关注硬盘参数
        self.monitor_drive = None
        if monitor_drive:
            # 移除可能的引号，确保盘符格式正确
            monitor_drive = monitor_drive.strip('"\'')
            if not monitor_drive.endswith(':'):
                monitor_drive = monitor_drive + ':'
            self.monitor_drive = monitor_drive.upper()
            logger.info(
                f"Primary monitoring drive (for chart): {self.monitor_drive}")
        else:
            logger.info(
                "No primary drive specified, will use C: drive as default for chart"
            )

        self.running = False

        # 初始化Limagito解析器，传入日志文件夹路径
        self.limagito_parser = LimagitoStatusParser(
            log_folder_path=limagito_log_folder)

        if limagito_log_folder:
            logger.info(
                f"DiskMonitorClient initialized with Limagito log folder: {limagito_log_folder}"
            )
        else:
            logger.info(
                "DiskMonitorClient initialized without Limagito monitoring")

    def _generate_client_id(self) -> str:
        """生成客户端ID"""
        hostname = platform.node()
        return f"{hostname}_{platform.system()}"

    def get_all_disks_info(self) -> List[Dict[str, Any]]:
        """获取所有磁盘信息（用于表格循环显示）"""
        all_disks = []

        try:
            # 获取所有磁盘分区
            partitions = psutil.disk_partitions()

            logger.debug(f"Found {len(partitions)} disk partitions")

            for partition in partitions:
                try:
                    # 跳过CD-ROM等只读设备
                    if partition.fstype and 'cdrom' not in partition.opts:
                        usage = psutil.disk_usage(partition.mountpoint)

                        disk_data = {
                            'device': partition.device,
                            'mountpoint': partition.mountpoint,
                            'fstype': partition.fstype,
                            'total_gb': round(usage.total / (1024**3), 2),
                            'used_gb': round(usage.used / (1024**3), 2),
                            'free_gb': round(usage.free / (1024**3), 2),
                            'percent': usage.percent,
                            'free_percent': round(100 - usage.percent, 1)
                        }

                        all_disks.append(disk_data)
                        logger.debug(
                            f"Found disk: {partition.device} - {disk_data['total_gb']:.1f}GB"
                        )

                except Exception as e:
                    logger.warning(
                        f"Cannot get partition {partition.mountpoint} info: {e}"
                    )
                    continue

        except Exception as e:
            logger.error(f"Failed to get disk information: {e}")

        logger.info(f"Collected info for {len(all_disks)} disk(s) total")
        return all_disks

    def get_primary_disk_info(
            self, all_disks: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        获取重点关注硬盘的信息（用于柱状图显示）
        
        Args:
            all_disks: 所有硬盘信息列表
            
        Returns:
            重点关注硬盘的信息，如果没有找到则返回None
        """
        # 如果没有指定重点关注硬盘，默认使用C盘
        target_drive = self.monitor_drive or 'C:'

        # 查找指定的硬盘
        for disk in all_disks:
            if disk['device'].upper().startswith(target_drive.upper()):
                logger.info(
                    f"Primary drive for chart: {disk['device']} ({disk['total_gb']:.1f}GB, {disk['percent']:.1f}% used)"
                )
                return disk

        # 如果没有找到指定的硬盘，尝试查找C盘
        if target_drive != 'C:':
            logger.warning(
                f"Specified drive {target_drive} not found, trying C: drive")
            for disk in all_disks:
                if disk['device'].upper().startswith('C:'):
                    logger.info(
                        f"Using C: drive as fallback for chart: {disk['device']}"
                    )
                    return disk

        # 如果还是没有找到，返回第一个可用硬盘
        if all_disks:
            logger.warning(
                f"No matching drive found, using first available drive for chart: {all_disks[0]['device']}"
            )
            return all_disks[0]

        logger.error("No disks found at all")
        return None

    def get_system_info(self) -> Dict[str, Any]:
        """获取系统信息"""
        try:
            return {
                'cpu_percent': psutil.cpu_percent(interval=1),
                'memory_percent': psutil.virtual_memory().percent,
                'hostname': platform.node(),
                'system': platform.system(),
                'release': platform.release(),
                'processor': platform.processor()
            }
        except Exception as e:
            logger.error(f"Failed to get system information: {e}")
            return {}

    def get_limagito_status(self) -> List[Dict[str, Any]]:
        """获取所有Limagito规则状态"""
        try:
            return self.limagito_parser.get_status_summary()
        except Exception as e:
            logger.error(f"Failed to get Limagito status: {e}")
            return []

    def collect_data(self) -> Dict[str, Any]:
        """收集所有监控数据"""
        # 1. 获取所有硬盘信息（用于表格循环显示）
        all_disks = self.get_all_disks_info()

        # 2. 获取重点关注硬盘信息（用于柱状图显示）
        primary_disk = self.get_primary_disk_info(all_disks)

        # 3. 获取系统信息
        system_info = self.get_system_info()

        # 4. 获取Limagito规则状态
        limagito_status = self.get_limagito_status()

        data = {
            'client_id':
            self.client_id,
            'hostname':
            system_info.get('hostname', 'Unknown Host'),
            'timestamp':
            datetime.now().isoformat(),

            # 两部分硬盘信息：
            # - primary_disk: 重点关注硬盘，用于柱状图显示
            # - disks_all: 所有硬盘，用于表格循环显示
            'primary_disk':
            primary_disk,  # 重点关注硬盘（柱状图用）
            'disks_all':
            all_disks,  # 所有硬盘（表格循环用）
            'cpu_percent':
            system_info.get('cpu_percent', 0),
            'memory_percent':
            system_info.get('memory_percent', 0),
            'system_info': {
                'system': system_info.get('system', ''),
                'release': system_info.get('release', ''),
                'processor': system_info.get('processor', '')
            },
            'monitor_drive':
            self.monitor_drive,  # 记录用户指定的重点关注硬盘
            'limagito_status':
            limagito_status,  # 所有Limagito规则状态
            'limagito_log_folder':
            str(self.limagito_parser.log_folder_path)
            if self.limagito_parser.log_folder_path else None,
            'limagito_rule_count':
            len(limagito_status)
        }

        # 日志输出
        if primary_disk:
            logger.info(
                f"Primary drive (for chart): {primary_disk.get('device', 'N/A')} - "
                f"{primary_disk.get('free_gb', 0):.1f}GB free ({primary_disk.get('free_percent', 0):.1f}%)"
            )

        logger.info(f"Total disks (for table cycling): {len(all_disks)}")

        if limagito_status:
            logger.info(f"Collected {len(limagito_status)} Limagito rules")
            for rule in limagito_status[:3]:  # 只显示前3个
                logger.debug(f"  Rule: {rule['rule_name']} - {rule['status']}")
        else:
            logger.info("No Limagito rules found")

        return data

    def send_data(self, data: Dict[str, Any]) -> bool:
        """发送数据到服务器"""
        try:
            # 创建socket连接
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)

            # 连接到服务器
            logger.info(
                f"Connecting to server {self.server_host}:{self.server_port}")
            sock.connect((self.server_host, self.server_port))

            # 发送数据
            json_data = json.dumps(data, ensure_ascii=False)

            # 记录关键信息
            primary_disk = data.get('primary_disk', {})
            all_disks_count = len(data.get('disks_all', []))
            limagito_count = data.get('limagito_rule_count', 0)

            logger.info(
                f"Sending data: Primary drive: {primary_disk.get('device', 'N/A')} "
                f"({primary_disk.get('free_gb', 0):.1f}GB free), "
                f"Total {all_disks_count} disk(s) for table, "
                f"CPU: {data.get('cpu_percent', 0):.1f}%, "
                f"Memory: {data.get('memory_percent', 0):.1f}%, "
                f"Limagito rules: {limagito_count}")

            sock.sendall(json_data.encode('utf-8'))

            # 接收响应
            response = sock.recv(1024)
            if response:
                try:
                    resp_data = json.loads(response.decode('utf-8'))
                    logger.debug(f"Server response: {resp_data}")
                except:
                    logger.debug(
                        f"Server response: {response.decode('utf-8')}")

            sock.close()
            return True

        except ConnectionRefusedError:
            logger.error(
                f"Cannot connect to server {self.server_host}:{self.server_port}"
            )
        except socket.timeout:
            logger.warning("Connection to server timed out (5 seconds)")
        except ConnectionError as e:
            logger.warning(f"Connection error: {e}")
        except Exception as e:
            logger.warning(f"Failed to send data: {type(e).__name__}: {e}")

        return False

    def run_once(self):
        """运行一次数据收集和发送"""
        try:
            data = self.collect_data()

            if data['primary_disk']:
                logger.info(
                    f"Primary drive for chart: {data['primary_disk'].get('device', 'N/A')}"
                )
            else:
                logger.warning("No primary disk data collected for chart")

            logger.info(
                f"Total disks for table: {len(data.get('disks_all', []))}")

            if self.send_data(data):
                logger.info("✓ Data sent successfully to server")
            else:
                logger.warning("✗ Failed to send data to server")

        except Exception as e:
            logger.error(f"Error during execution: {type(e).__name__}: {e}")

    def run_continuous(self):
        """持续运行客户端"""
        self.running = True
        logger.info(f"=== Client Started ===")
        logger.info(f"Client ID: {self.client_id}")
        logger.info(
            f"Primary drive for chart: {self.monitor_drive or 'C: (default)'}")
        logger.info(f"Will collect all drives for table cycling")

        if self.limagito_parser.log_folder_path:
            logger.info(
                f"Limagito log folder: {self.limagito_parser.log_folder_path}")
        else:
            logger.info("Limagito monitoring: Disabled")

        logger.info(f"Server: {self.server_host}:{self.server_port}")
        logger.info(f"Interval: {self.interval} seconds")
        logger.info("=" * 40)
        logger.info("Press Ctrl+C to stop")

        try:
            while self.running:
                self.run_once()

                # 等待指定间隔
                for i in range(self.interval):
                    if not self.running:
                        break
                    if i % 10 == 0 and i > 0:
                        logger.debug(
                            f"Next update in {self.interval - i} seconds")
                    time.sleep(1)

        except KeyboardInterrupt:
            logger.info("\nReceived interrupt signal")
        except Exception as e:
            logger.error(f"Client runtime error: {type(e).__name__}: {e}")
        finally:
            self.running = False
            logger.info("Client stopped")

    def stop(self):
        """停止客户端"""
        self.running = False


def discover_server(timeout=2):
    """自动发现局域网中的服务器（简化版）"""
    logger.info("Trying to automatically discover server...")

    # 获取本地IP段
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        ip_parts = local_ip.split('.')
        ip_base = '.'.join(ip_parts[:3])

        # 尝试常见的端口
        ports = [8888, 8889, 8890]

        for port in ports:
            for i in range(1, 255):
                if not i == int(ip_parts[3]):  # 跳过自己
                    server_ip = f"{ip_base}.{i}"

                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(timeout)

                    try:
                        result = sock.connect_ex((server_ip, port))
                        if result == 0:
                            sock.close()
                            logger.info(f"Found server: {server_ip}:{port}")
                            return server_ip, port
                    except:
                        pass
                    finally:
                        sock.close()

    except Exception as e:
        logger.error(f"Server discovery failed: {e}")

    return None, None


def main():
    parser = argparse.ArgumentParser(
        description='Disk Capacity Monitoring Client')
    parser.add_argument('--server',
                        help='Server address (e.g., 192.168.1.100)')
    parser.add_argument('--port',
                        type=int,
                        default=8888,
                        help='Server port (default: 8888)')
    parser.add_argument('--interval',
                        type=int,
                        default=10,
                        help='Data sending interval in seconds (default: 10)')
    parser.add_argument('--client-id', help='Client ID (e.g., Office-PC-1)')
    parser.add_argument(
        '--drive',
        help=
        'Primary drive to monitor for chart (e.g., C:, D:). If not specified, uses C: drive'
    )
    parser.add_argument(
        '--log-folder',
        default=r"C:\ProgramData\LimagitoX\Log",
        help=
        'Limagito log folder path (default: C:\\ProgramData\\LimagitoX\\Log). Will find all LimagitoX.RuleID*.log files'
    )
    parser.add_argument('--once',
                        action='store_true',
                        help='Run only once and exit')
    parser.add_argument('--discover',
                        action='store_true',
                        help='Auto-discover server in LAN')
    parser.add_argument('--debug',
                        action='store_true',
                        help='Enable debug logging')

    args = parser.parse_args()

    # 设置日志级别
    if args.debug:
        logger.setLevel(logging.DEBUG)

    # 如果启用了自动发现
    server_host = args.server
    server_port = args.port

    if args.discover or not server_host:
        discovered_host, discovered_port = discover_server()
        if discovered_host:
            server_host = discovered_host
            server_port = discovered_port
            logger.info(
                f"Using discovered server: {server_host}:{server_port}")
        elif not server_host:
            logger.error(
                "Server address not specified and auto-discovery failed")
            logger.error("Please specify server address with --server option")
            sys.exit(1)

    # 检查日志文件夹是否存在
    log_folder = args.log_folder
    if log_folder:
        if not os.path.exists(log_folder):
            logger.warning(f"Log folder does not exist: {log_folder}")
            logger.warning("Limagito status will not be available")
            log_folder = None
        elif not os.path.isdir(log_folder):
            logger.warning(f"Log path is not a folder: {log_folder}")
            logger.warning("Limagito status will not be available")
            log_folder = None

    # 创建客户端，传入日志文件夹路径
    client = DiskMonitorClient(
        server_host=server_host,
        server_port=server_port,
        interval=args.interval,
        client_id=args.client_id,
        monitor_drive=args.drive,  # 重点关注硬盘，用于柱状图
        limagito_log_folder=log_folder  # 传递日志文件夹路径
    )

    # 运行客户端
    try:
        if args.once:
            client.run_once()
        else:
            client.run_continuous()
    except KeyboardInterrupt:
        logger.info("Client stopped")
    except Exception as e:
        logger.error(f"Client runtime error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
