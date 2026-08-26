# src/core/config_loader.py
"""
配置加载器 - 从YAML文件和命令行参数加载配置
"""

import os
import re
import yaml
import getopt
import logging
import sys
import shutil
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, List, Dict, Any, Union

# for GUI
from tkinter import filedialog, simpledialog, messagebox

from ..utils.localization import local
from ..utils.path_utils import get_config_path
from ..models.task import TaskMode, CCTaskConfig, TaskSettings, TaskConfig
from ..models.settings import GlobalSettings, Language


class ConfigError(Exception):
    """配置错误异常"""
    pass


@dataclass
class AppConfig:
    """
    应用配置类
    
    包含所有运行时配置参数
    """
    machine: str
    directory: Path
    arc_directory: Optional[Path]
    zipArgvs: List[str]
    cc_t: int
    zip_t: int
    wait_t: int
    zip_qty: int
    listDepth: int
    cleanDepth: int
    saveDepth: int
    ccTasks: Dict[str, Any]
    ccdisable: bool = False
    ardisable: bool = False
    debug: bool = False
    task_name: str = "General"
    help: str = ''

    # 扩展字段 - 支持新UI
    task_mode: TaskMode = TaskMode.ONCE
    schedule_time: Optional[int] = None
    mark_depth: int = 0
    settings: Optional[TaskSettings] = None
    module_settings: Dict[str, Dict[str, Any]] = None
    module_order: List[str] = None

    @classmethod
    def loading(cls, config_path: Path, argv: Union[List[str],
                                                    str]) -> 'AppConfig':
        """
        从YAML文件和命令行参数加载配置
        
        Args:
            config_path: machines.yaml 文件路径
            argv: 命令行参数列表或字符串
            
        Returns:
            AppConfig: 配置实例
            
        Raises:
            ConfigError: 配置错误
        """
        if isinstance(argv, str):
            argv = argv.split()

        # 读取YAML文件
        try:
            with config_path.open('r', encoding='utf-8') as f:
                setup = yaml.safe_load(f)
        except (KeyError, yaml.YAMLError) as e:
            raise ConfigError(f"[YAML] 读取配置文件失败: {str(e)}")

        # 验证必要配置
        required_keys = ['task_name', 'cc_zip_waitTime', 'zip_qty', 'machines']
        for key in required_keys:
            if key not in setup:
                raise ConfigError(f"[YAML] 缺少必要配置项: {key}")

        # 验证机器配置
        if not isinstance(setup['machines'], list) or len(
                setup['machines']) == 0:
            raise ConfigError("[YAML] 机器配置无效")

        for machine in setup['machines']:
            required_machine_keys = [
                'machine', 'directory', 'list_clean_saveDepth', 'ccTasks'
            ]
            for key in required_machine_keys:
                if key not in machine:
                    raise ConfigError(f"[YAML] 机器配置缺少 {key}")

        # 解析命令行参数
        try:
            opts, _ = getopt.getopt(argv, "n:m:d:a:t:q:z:l:ch", [
                "name=", "machine=", "directory=", "archiveDir=", "ccdisable",
                "ardisable", "debug", "help"
            ])
        except getopt.GetoptError as e:
            raise ConfigError(f"[Argv] 参数错误: {e}")

        # 设置默认值
        task_name = setup['task_name']
        cc_t, zip_t, wait_t = setup['cc_zip_waitTime']
        zip_qty = setup['zip_qty']
        zip_argvs = ['-t7z', '-mx5', '-mmt2']
        ccdisable = False
        ardisable = False
        debug = False
        machine_index = None
        directory = None
        archive_dir = None
        task_mode = TaskMode.ONCE
        schedule_time = None

        # 解析命令行参数
        for opt, arg in opts:
            if opt in ('-n', '--name'):
                task_name = arg
            elif opt in ('-m', '--machine'):
                machine_index = int(arg)
            elif opt in ('-d', '--directory'):
                directory = arg
            elif opt in ('-a', '--archiveDir'):
                archive_dir = arg
            elif opt == '--ccdisable':
                ccdisable = True
            elif opt == '--ardisable':
                ardisable = True
            elif opt == '--debug':
                debug = True
            elif opt == '-h':
                return cls._create_help_config()
            elif opt == '-c':
                cls._clean_temp()
            elif opt == '-t':
                parts = arg.split('-')
                for part in parts:
                    if part.startswith('c'):
                        cc_t = int(part[1:])
                    elif part.startswith('z'):
                        zip_t = int(part[1:])
                    elif part.startswith('w'):
                        wait_t = int(part[1:])
            elif opt == '-q':
                zip_qty = int(arg)
            elif opt == '-z':
                parts = arg.split('-')
                for part in parts:
                    if part:
                        if part.startswith('t'):
                            zip_argvs[0] = '-' + part
                        elif part.startswith('mx'):
                            zip_argvs[1] = '-' + part
                        else:
                            zip_argvs.append('-' + part)
            elif opt == '-l':
                local.change_language(arg)

        # 清理任务名称中的非法字符
        invalid_chars = r'[<>:"/\\|?*\x00-\x1F]'
        task_name = re.sub(invalid_chars, '', task_name)
        if not task_name:
            task_name = "General"

        # 选择机器
        machines = setup['machines']
        if machine_index is None:
            machine_index = cls._select_machine(machines)
            if machine_index is None:
                raise ConfigError("用户取消选择机器")

        # 验证机器索引
        if not (0 <= machine_index < len(machines)):
            raise ConfigError(f"机器索引 {machine_index} 无效")

        # 获取机器配置
        machine_config = machines[machine_index]
        machine_name = machine_config['machine']
        list_depth, clean_depth, save_depth = machine_config[
            'list_clean_saveDepth']
        cc_tasks = machine_config['ccTasks']

        # 验证目录
        if not directory:
            directory = machine_config['directory']

        if not cls._check_directory(directory):
            directory = filedialog.askdirectory(title="选择工作目录")
            if not cls._check_directory(directory):
                raise ConfigError("无效的工作目录")

        # 验证归档目录
        if archive_dir and not cls._check_directory(archive_dir):
            raise ConfigError("无效的归档目录")

        # 验证配置参数
        cls._validate_config(list_depth, clean_depth, save_depth, cc_tasks)

        # 创建配置实例
        return cls(machine=machine_name,
                   directory=Path(directory),
                   arc_directory=Path(archive_dir) if archive_dir else None,
                   zipArgvs=zip_argvs,
                   cc_t=cc_t,
                   zip_t=zip_t,
                   wait_t=wait_t,
                   zip_qty=zip_qty,
                   listDepth=list_depth,
                   cleanDepth=clean_depth,
                   saveDepth=save_depth,
                   ccTasks=cc_tasks,
                   ccdisable=ccdisable,
                   ardisable=ardisable,
                   debug=debug,
                   task_name=task_name,
                   task_mode=task_mode,
                   schedule_time=schedule_time,
                   mark_depth=cc_tasks.get('markDepth', 0))

    @classmethod
    def _select_machine(cls, machines: List[Dict]) -> Optional[int]:
        """选择机器"""
        machine_list = f"请选择机器 (0-{len(machines)-1}):\n"
        for i, m in enumerate(machines):
            machine_list += f"    {i}  ->  {m['machine']}\n"

        while True:
            try:
                result = simpledialog.askinteger("选择机器",
                                                 machine_list,
                                                 minvalue=0,
                                                 maxvalue=len(machines) - 1)
                return result
            except ValueError:
                messagebox.showwarning("错误", "请输入有效的数字")

    @classmethod
    def _create_help_config(cls) -> 'AppConfig':
        """创建帮助配置"""
        config = cls(machine="",
                     directory=Path("."),
                     arc_directory=None,
                     zipArgvs=[],
                     cc_t=0,
                     zip_t=0,
                     wait_t=0,
                     zip_qty=0,
                     listDepth=0,
                     cleanDepth=0,
                     saveDepth=0,
                     ccTasks={},
                     help=cls._get_help_text())
        return config

    @classmethod
    def _get_help_text(cls) -> str:
        """获取帮助文本"""
        return """
===============================================================================
                    文件压缩与清理工具 - 使用说明
===============================================================================

【基本用法】
    LAM_Launcher.exe [选项]

【命令行选项】
    
    -n, --name <任务名称>         设置本次执行的任务名称
    -m, --machine <机器索引>       选择要使用的机器配置
    -d, --directory <目录路径>     设置要处理的工作目录
    -a, --archiveDir <目录路径>    设置归档目录
    -t <时间参数>                  格式: -tc<数量>-z<数量>-w<数量>
    -q, --zip_qty <数量>           设置单次压缩的文件数量上限
    -z <7-Zip参数>                 设置7-Zip压缩参数
    -l <语言>                      设置界面语言
    --ccdisable                     禁用清理任务
    --ardisable                     禁用压缩任务
    --debug                         启用调试模式
    -c                              清理系统临时文件
    -h                              显示本帮助信息

【使用示例】
    LAM_Launcher.exe -n"每周备份" -m0 -d"C:\\Work"
    LAM_Launcher.exe --debug -tc10-z100-w5

===============================================================================
"""

    @classmethod
    def _check_directory(cls, path: str) -> bool:
        """检查目录是否有效"""
        if not path:
            return False
        p = Path(path)
        return p.exists() and p.is_dir()

    @classmethod
    def _validate_config(cls, list_depth: int, clean_depth: int,
                         save_depth: int, cc_tasks: Dict):
        """验证配置参数"""
        # 验证深度
        if not (list_depth >= clean_depth >= save_depth):
            raise ConfigError(
                "深度设置必须满足: list_depth >= clean_depth >= save_depth")

        # 验证CC任务
        if 'Tasks' not in cc_tasks:
            raise ConfigError("ccTasks 缺少 Tasks 字段")

        if 'markDepth' not in cc_tasks:
            raise ConfigError("ccTasks 缺少 markDepth 字段")

        if int(cc_tasks['markDepth']) < 0:
            raise ConfigError("markDepth 必须 >= 0")

        tasks = cc_tasks['Tasks']
        task_names = []
        invalid_chars = r'[<>:"/\\|?*\x00-\x1F]'

        for task in tasks:
            name = task.get('name', '')
            if not name:
                raise ConfigError("CC任务名称不能为空")

            if re.search(invalid_chars, name):
                raise ConfigError(f"CC任务名称包含非法字符: {name}")

            if name in task_names:
                raise ConfigError(f"CC任务名称重复: {name}")
            task_names.append(name)

            # 验证任务配置
            if not name.startswith('-'):
                action = task.get('action', '')
                if action not in ['co', 'cl', 'cc', 'cv']:
                    raise ConfigError(f"无效的action: {action}")

                if action in [
                        'co', 'cc'
                ] and not cls._check_directory(task.get('argv', '')):
                    raise ConfigError(f"无效的目标路径: {task.get('argv', '')}")

                if action == 'cv' and task.get('argv', '') not in [
                        '.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp'
                ]:
                    raise ConfigError(f"无效的图像格式: {task.get('argv', '')}")

                if not task.get('matchs', []):
                    raise ConfigError("matchs 不能为空")

    @classmethod
    def _clean_temp(cls):
        """清理系统临时文件"""
        delete_file_count = 0
        delete_folder_count = 0
        temp_folder = f'C:/Users/{os.getlogin()}/AppData/Local/Temp'

        print(local['TempC_Start'])

        for item in os.listdir(temp_folder):
            item_path = os.path.join(temp_folder, item)
            item_name = item_path.split('\\')[-1]

            try:
                if os.path.isfile(item_path):
                    os.unlink(item_path)
                    delete_file_count += 1
                elif os.path.isdir(item_path):
                    if 'chocolatey' in item_path:
                        continue
                    shutil.rmtree(item_path)
                    delete_folder_count += 1
            except Exception as e:
                print(f"[CT]  [DEL]  [FAIL] {item_name}")

        print(local['TempC_Done'] % (delete_file_count, delete_folder_count))

    @classmethod
    def from_task_config(cls, task_config: TaskConfig,
                         machines: List[Dict]) -> 'AppConfig':
        """
        从 TaskConfig 创建 AppConfig
        
        Args:
            task_config: 任务配置
            machines: 机器列表
            
        Returns:
            AppConfig: 应用配置
        """
        machine_index = task_config.machine_index
        if 0 <= machine_index < len(machines):
            machine_config = machines[machine_index]
            machine_name = machine_config['machine']
            list_depth, clean_depth, save_depth = machine_config[
                'list_clean_saveDepth']
            cc_tasks = machine_config['ccTasks']
        else:
            machine_name = "默认机器"
            list_depth = 3
            clean_depth = 2
            save_depth = 1
            cc_tasks = {'Tasks': [], 'markDepth': 0}

        return cls(machine=machine_name,
                   directory=Path(task_config.directory),
                   arc_directory=Path(task_config.archive_dir)
                   if task_config.archive_dir else None,
                   zipArgvs=task_config.zip_args.split('-')
                   if task_config.zip_args else ['-t7z', '-mx5', '-mmt2'],
                   cc_t=task_config.cc_time,
                   zip_t=task_config.zip_time,
                   wait_t=task_config.wait_time,
                   zip_qty=task_config.zip_qty,
                   listDepth=getattr(task_config, 'list_depth', list_depth),
                   cleanDepth=getattr(task_config, 'clean_depth', clean_depth),
                   saveDepth=getattr(task_config, 'save_depth', save_depth),
                   ccTasks=cc_tasks,
                   ccdisable=task_config.ccdisable,
                   ardisable=task_config.ardisable,
                   debug=task_config.debug,
                   task_name=task_config.task_name,
                   task_mode=getattr(task_config, 'task_mode', TaskMode.ONCE),
                   schedule_time=getattr(task_config, 'schedule_time', None),
                   mark_depth=getattr(task_config, 'mark_depth', 0),
                   module_settings=getattr(task_config, 'module_settings', {})
                   or {},
                   module_order=getattr(task_config, 'module_order', []) or [])
