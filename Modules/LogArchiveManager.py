######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
#The core class for AutoArchiveManger#
#                                    #
######################################

#! python3.13
#for General
import os
import time
import shutil
import re
import sys
from .simple_localization import local
#for logging
import logging
import functools
import traceback
from logging.handlers import RotatingFileHandler
#for yaml and cmd loading
import getopt
import yaml
from pathlib import Path
from dataclasses import dataclass
#for GUI
from tkinter import filedialog, simpledialog, messagebox
#for Functions
from .CCTasks import CCTasks
from .Sevenzip import ArchiveTask


# Customer Failure moe --------------------------------------------------
class LogManagerError(Exception):
    """Basic LogManager Error"""

    def __init__(self, message, original_exception=None):
        super().__init__(message)
        self.original_exception = original_exception
        self.timestamp = time.strftime('[%H:%M:%S]')
        # Get the line number of the error
        if original_exception:
            tb = traceback.extract_tb(original_exception.__traceback__)
            if tb:
                self.error_line = tb[-1].lineno
            else:
                self.error_line = None
        else:
            self.error_line = None

    def __str__(self):
        if self.original_exception:
            error_line_info = f" at line {self.error_line}" if self.error_line else ""
            return f"{self.timestamp} - {super().__str__()}{error_line_info} (Original: {type(self.original_exception).__name__}: {str(self.original_exception)})"
        return f"{self.timestamp} - {super().__str__()}"


class ConfigError(LogManagerError):
    """Configuration Error"""
    pass


def timed(func):
    """record the time of function"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        logger = logging.getLogger('ArchiveManager')
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            logger.debug(f"[PERF] {func.__name__} executed in {duration:.2f}s")
            return result
        except Exception as e:
            duration = time.time() - start_time
            logger.error(
                f"[PERF-ERROR] {func.__name__} failed after {duration:.2f}s")
            raise

    return wrapper


# Logger Configure --------------------------------------------------------
def configure_logging(log_dir: Path, debug: bool = False):
    """Config Logging system"""
    log_dir.mkdir(parents=True, exist_ok=True)
    # Define Formatters
    formatter_f_iwec = logging.Formatter(
        '[%(asctime)s] [%(levelname)-4s]   %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S')
    formatter_debug = logging.Formatter(
        '>>  [%(asctime)s] [%(levelname)s] %(module)s: %(lineno)d - %(message)s',
        datefmt='%H:%M:%S')
    formatter_c_i = logging.Formatter('[%(asctime)s]  %(message)s',
                                      datefmt='%H:%M:%S')
    formatter_c_wec = logging.Formatter(
        '[%(asctime)s]  [%(levelname)-4s] %(message)s', datefmt='%H:%M:%S')
    # Special formater
    formatter_orig = logging.Formatter('\n%(message)s')
    formatter_title = logging.Formatter('--%(message)s>----------------------')
    formatter_end = logging.Formatter('%(message)s')

    # Custom filters to apply different formats based on log level
    class LFFilter(logging.Filter):

        def __init__(self, level, formatter, skip_console=False):
            self.level = level
            self.formatter = formatter
            self.skip_console = skip_console  # the flag to skip console handler
            super().__init__()

        def filter(self, record):
            if record.levelno == self.level:
                record.formatter = self.formatter
            if record.getMessage().startswith(
                    "\n") or record.getMessage().startswith("->"):
                record.formatter = formatter_orig
            elif record.getMessage().startswith('-->'):
                record.formatter = formatter_title
            elif record.getMessage() == '' or record.getMessage().startswith(
                    ' ·'):
                record.formatter = formatter_end
            if hasattr(record, 'file_only') and record.file_only:
                return not self.skip_console
            return True

    # File Log Handler _ By Day
    file_handler = RotatingFileHandler(
        log_dir / f'Archive_Manager_{time.strftime("%Y-%m-%d")}.log',
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=30,
        encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_handler.addFilter(LFFilter(logging.DEBUG, formatter_debug))
    file_handler.addFilter(LFFilter(logging.INFO, formatter_f_iwec))
    file_handler.addFilter(LFFilter(logging.WARN, formatter_f_iwec))
    file_handler.addFilter(LFFilter(logging.ERROR, formatter_f_iwec))
    file_handler.addFilter(LFFilter(logging.CRITICAL, formatter_f_iwec))

    # Console Log Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    console_handler.addFilter(LFFilter(logging.DEBUG, formatter_debug))
    console_handler.addFilter(
        LFFilter(logging.INFO, formatter_c_i, skip_console=True))
    console_handler.addFilter(LFFilter(logging.WARN, formatter_c_wec))
    console_handler.addFilter(LFFilter(logging.ERROR, formatter_c_wec))
    console_handler.addFilter(LFFilter(logging.CRITICAL, formatter_c_wec))

    # format the message
    class CustomFormatter(logging.Formatter):

        def format(self, record):
            if hasattr(record, 'formatter'):
                formatter = record.formatter
            else:
                formatter = self._fmt
            if formatter == formatter_title:
                original_msg = record.getMessage()
                trimmed_msg = original_msg[3:]
                width = 0
                for char in trimmed_msg:
                    if ord(char) > 127: width += 2
                    else: width += 1
                padding_length = 30 - width  # fixed width of 30 characters
                if padding_length > 0:
                    padded_msg = trimmed_msg + ' ' * padding_length
                else:
                    padded_msg = trimmed_msg
                record.msg = '-->' + padded_msg
            return formatter.format(record)

    custom_formatter = CustomFormatter()
    file_handler.setFormatter(custom_formatter)
    console_handler.setFormatter(custom_formatter)
    # Master Logger Configuration
    logger = logging.getLogger()
    logger.setLevel(logging.NOTSET)
    logger.handlers = [file_handler, console_handler]


# Config Manager --------------------------------------------------------
@dataclass(frozen=True)
class AppConfig:
    """App config class"""
    machine: str
    directory: Path
    arc_directory: Path | None
    zipArgvs: list[str]
    cc_t: int
    zip_t: int
    wait_t: int
    zip_qty: int
    listDepth: int
    cleanDepth: int
    saveDepth: int
    ccTasks: dict[list[dict[str, str, int, list[str], str]], int]
    ccdisable: bool = False
    ardisable: bool = False
    help: str = ''
    debug: bool = False

    @classmethod
    def loading(cls, config_path: Path, argv: str) -> 'AppConfig':
        """Load Config data from YAML file"""
        ### Read YAML Files
        try:
            with config_path.open() as f:
                setup = yaml.safe_load(f)
        except (KeyError, yaml.YAMLError) as e:
            raise ConfigError(f"[YAML] Read Config File Fail: {str(e)}",
                              original_exception=e)
        ### Configuration Validation
        required_keys = ['task_name', 'cc_zip_waitTime', 'zip_qty', 'machines']
        for key in required_keys:
            if key not in setup:
                raise ConfigError(f"[YAML] Missing required key: {key}")
        # Verify Machine Configuration
        if not isinstance(setup['machines'], list) or len(
                setup['machines']) == 0:
            raise ConfigError(f"[YAML] Invalid machines configuration")
        # Verify the Machine config
        for machine in setup['machines']:
            if not all(
                    k in machine for k in
                ['machine', 'directory', 'list_clean_saveDepth', 'ccTasks']):
                raise ConfigError(f"[YAML] Invalid machine config: {machine}")

        # Loading Configuration from Command Line Parameters
        cls.task_name = setup['task_name']
        cls.cc_t, cls.zip_t, cls.wait_t = setup['cc_zip_waitTime']
        cls.zip_qty = setup['zip_qty']
        machines = setup['machines']
        try:
            opts, _ = getopt.getopt(argv, "n:m:d:a:t:q:z:l:ch", [
                "name=", "machine=", "directory=", "ccdisable", "ardisable",
                "debug"
            ])
        except getopt.GetoptError as e:
            raise ConfigError(f"[Argv] Wrong Input->{e.opt}: {e}")
        # Zip default Argues; please refer to https://documentation.help/7-Zip-18.0/add1.html
        cls.zipArgvs = ['-t7z', '-mx5']
        try:
            for opt, arg in opts:
                match opt:
                    case '-n' | '--name':
                        cls.task_name = arg
                    case '-m' | '--machine':
                        mType = int(arg)
                    case '-d' | '--directory':
                        root_dir = arg
                    case '-a' | '--archiveDir':
                        arc_dir = arg
                    case '--ccdisable':
                        cls.ccdisable = True
                    case '--ardisable':
                        cls.ardisable = True
                    case '--debug':
                        cls.debug = True
                    case '-t':  #format is '-t-c10-z100-w5' or '-tc10 -tz100'
                        ars = arg.split('-')
                        for ar in ars:
                            if ar.startswith('c'): cls.cc_t = int(ar[1:])
                            elif ar.startswith('z'): cls.zip_t = int(ar[1:])
                            elif ar.startswith('w'): cls.wait_t = int(ar[1:])
                    case '-q':
                        cls.zip_qty = int(arg)
                    case '-z':  # format is '-zmmt2-mx5' or '-zmmt2 -zmx5'
                        ars = arg.split('-')
                        cls._zip_Args(cls, ars)
                    case '-l':
                        local.change_language(arg)
                    case '-c':
                        cls._CleanTemp()
                    case '-h':
                        cls.help = cls._print_help(cls)
                        return cls
        except Exception as e:
            raise ConfigError(f"[Argv] Wrong Input->{opt}<XX>: {e}",
                              original_exception=e)
        invalid_chars = r'[<>:"/\\|?*\x00-\x1F]'
        cls.task_name = re.sub(invalid_chars, '', cls.task_name)
        if cls.task_name == '':
            cls.task_name = "General"
        mlists = local['AppC_SelC'] % (len(machines) - 1, " " * 60)
        for i, man in enumerate(machines):
            mlists += "    %d  ->   %s;\n" % (i, man['machine'])
        while True:
            if 'mType' not in locals():
                mType = simpledialog.askinteger(local['AppC_SelT'], mlists)
            else:
                if mType is None:
                    raise ConfigError(
                        "[Argv] Machine selection cancelled by user.")
                if not (0 <= mType <
                        len(machines)):  # Check the machine input is valid
                    messagebox.showwarning(local['AppC_WarT'],
                                           local['AppC_SelErr'])
                    mType = simpledialog.askinteger(local['AppC_SelT'], mlists)
                else:
                    cls.machine = machines[mType]['machine']
                    root_dir_read = machines[mType]['directory']
                    cls.listDepth, cls.cleanDepth, cls.saveDepth = machines[
                        mType]['list_clean_saveDepth']
                    cls.ccTasks = machines[mType]['ccTasks']
                    break

        if not 'root_dir' in locals(): root_dir = root_dir_read
        if not cls._dir_check(root_dir):
            root_dir = filedialog.askdirectory()
            if not cls._dir_check(root_dir):
                raise ValueError("Invalid directory")
        cls.directory = Path(root_dir)

        if 'arc_dir' in locals():
            if not cls._dir_check(arc_dir):
                raise ValueError("Invalid archive directory")
            cls.arc_directory = Path(arc_dir)
        else:
            cls.arc_directory = None

        ### Configuration Validation for the detail parameters
        try:
            if not (cls.listDepth >= cls.cleanDepth >= cls.saveDepth):
                raise ValueError("list_depth>=clean_depth>=save_depth")
            tasks = cls.ccTasks["Tasks"]
            markDepth = cls.ccTasks["markDepth"]
            if int(markDepth) < 0:
                raise ValueError("markDepth >= 0")
            ccnameTemp = []
            for cc in tasks:
                if cc["name"] == "":
                    raise ValueError(
                        "ConfigLoading: ccTask name shoud not be empty")
                elif not cc["name"] == re.sub(invalid_chars, '', cc["name"]):
                    raise ValueError(
                        "ConfigLoading: ccTask name shoud not be with invalid chars"
                    )
                else:
                    if cc["name"] in ccnameTemp:
                        raise ValueError(
                            "ConfigLoading: ccTask name shoud be unic for each task"
                        )
                    ccnameTemp.append(cc["name"])
                # if cc start with"-", the cc task is disabled, No need to check the detail config.
                if not cc['name'].startswith('-'):
                    if not cc["action"] in ["co", "cl", "cc", "cv"]:
                        raise ValueError(
                            "ConfigLoading: ccTask action should be choosen in [cv,co,cl,cc]"
                        )
                    if cc['action'] in ["co", "cc"
                                        ] and (not cls._dir_check(cc['argv'])):
                        raise ValueError(
                            "ConfigLoading: valid targetPath for clTask")
                    if cc['action'] == "cv" and (not cc['argv'] in [
                            '.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp'
                    ]):
                        raise ValueError(
                            "ConfigLoading: Invalid format for cvTask")
                    if not cc['matchs']:
                        raise ValueError(
                            "ConfigLoading: Martch should not be empty!")
                    if len(cc['matchs']) < int(markDepth):
                        raise ValueError(
                            "ConfigLoading: markDepth should be <= len(match)")
        except ValueError as e:
            raise ConfigError(
                f"[Config] Invalid parameter input; Require: {e}",
                original_exception=e)
        return cls

    @classmethod
    def _print_help(cls):
        """打印程序帮助信息"""
        match local.language:
            case 'zh_cn':
                help_text = r"""
===============================================================================
                    文件压缩与清理工具 - 使用说明
===============================================================================

【基本用法】
    LAM_Launcher.exe [选项]

【必选配置】
    程序必须通过YAML配置文件提供基本设置，包括任务名称、压缩参数、机器配置等。

【命令行选项】
    
    -n, --name <任务名称>         设置本次执行的任务名称
                                示例: -n "日常备份"
    
    -m, --machine <机器索引>       选择要使用的机器配置（索引从0开始）
                                示例: -m 0  # 使用第一台机器的配置
    
    -d, --directory <目录路径>     设置要处理的工作目录
                                示例: -d "C:\Work\Projects"
    
    -a, --archiveDir <目录路径>    设置归档目录（压缩文件的存放位置）
                                示例: -a "D:\Archives"
    
    -t <压缩等待时间设置>          设置压缩和等待时间参数
                                格式1: -tc<数量>-z<数量>-w<数量>
                                示例: -t-c10-z100-w5
                                        c10: 清理超过10S的文件
                                        z100: 压缩压缩超过100S的文件
                                        w5: 完成任务后等待5S关闭
                                格式2: -tc<数量> -tz<数量> -tw<数量>
                                示例: -tc10 -tz100 -tw5
                                        tc10: 清理超过10S的文件
                                        tz100: 压缩压缩超过100S的文件
                                        tw5: 完成任务后等待5S关闭
    
    -q, --zip_qty <数量>           设置单次压缩的文件数量上限
                                示例: -q 50  # 每次最多压缩50个文件
    
    -z <7-Zip参数>                  设置7-Zip压缩参数
                                格式: -z<参数1>-<参数2>...
                                示例: -zmmt2-mx5
                                        mmt2: 使用2线程
                                        mx5: 设置压缩等级为5
                                默认参数: -t7z -mx5 -mmt2
    
    -l <语言>                       设置界面语言
                                示例: -l zh_CN  # 使用中文界面
    
    --ccdisable                     禁用CC任务（清理）
                                使用此选项将跳过清理步骤
    
    --ardisable                     禁用AR任务（压缩）
                                使用此选项将跳过压缩步骤
    
    --debug                         启用调试模式
                                显示详细的运行日志和错误信息
    
    -c                              清理系统临时文件
                                程序运行开始前删除可以删除的临时文件
    
    -h                              显示本帮助信息

【配置文件要求】
    YAML配置文件必须包含以下关键部分：
    
    1. 基本设置:
        - task_name: 任务名称
        - cc_zip_waitTime: [清理时间, 压缩时间, 等待时间]
        - zip_qty: 压缩数量
    
    2. 机器配置 (machines):
        每台机器必须包含:
        - machine: 机器名称
        - directory: 默认工作目录
        - list_clean_saveDepth: [索引深度, 清理深度, 保存深度]
        - ccTasks: 任务配置
        
【使用示例】

    1. 基本使用（使用默认配置）:
        LAM_Launcher.exe
    
    2. 指定任务名称和机器:
        LAM_Launcher.exe -n "每周备份" -m 1
    
    3. 自定义工作目录和归档目录:
        LAM_Launcher.exe -d "D:\Data" -a "E:\Backup"
    
    4. 精细控制压缩参数:
        LAM_Launcher.exe -tc20-z200-w10 -q 100
    
    5. 使用高级压缩参数:
        LAM_Launcher.exe -zmmt4-mx9 -tc50-z500-w15
    
    6. 调试模式并清理临时文件:
        LAM_Launcher.exe --debug -c

【注意事项】
    
    1. 路径中避免使用特殊字符: <>:"/\|?*
    2. 确保有足够的磁盘空间用于压缩和归档
    3. 任务名称不能包含特殊字符，如果为空会被设为"General"
    4. 机器索引必须在有效范围内（0到机器数量-1）
    5. 深度设置必须满足: list_depth >= clean_depth >= save_depth
    
【错误处理】
    
    程序会检查:
    - YAML文件格式是否正确并存在于与执行文件相同的路径下
    - 必要配置项是否存在
    - 目录是否可访问
    - 参数格式是否正确
    
    遇到错误时会显示明确的错误信息并退出。

===============================================================================
                        版本 1.0.1 - 2026-03-16
===============================================================================
"""
            case _:
                help_text = r"""
===============================================================================
                File Compression & Cleanup Tool - User Guide
===============================================================================

【BASIC USAGE】
    LAM_Launcher.exe [options]

【REQUIRED CONFIGURATION】
    Program must be configured via YAML file with basic settings including task name,
    compression parameters, machine configurations, etc.

【COMMAND LINE OPTIONS】
    
    -n, --name <task_name>         Set the name for current execution
                                   Example: -n "Daily Backup"
    
    -m, --machine <machine_index>   Select machine configuration (index starts from 0)
                                   Example: -m 0  # Use first machine's config
    
    -d, --directory <path>         Set working directory to process
                                   Example: -d "C:\Work\Projects"
    
    -a, --archiveDir <path>        Set archive directory (where compressed files are stored)
                                   Example: -a "D:\Archives"
    
    -t <compression_wait_settings>  Set cleanup and compression time parameters
                                   Format 1: -tc<count>-z<count>-w<count>
                                   Example: -tc10-z100-w5
                                        c10: Clean files older than 10 seconds
                                        z100: Compress files older than 100 seconds
                                        w5: Wait 5 seconds before closing after completion
                                   Format 2: -tc<count> -tz<count> -tw<count>
                                   Example: -tc10 -tz100 -tw5
                                        tc10: Clean files older than 10 seconds
                                        tz100: Compress files older than 100 seconds
                                        tw5: Wait 5 seconds before closing after completion
    
    -q, --zip_qty <quantity>       Set maximum number of files to compress in one batch
                                   Example: -q 50  # Compress up to 50 files at a time
    
    -z <7-Zip_parameters>          Set 7-Zip compression parameters
                                   Format: -z<param1>-<param2>...
                                   Example: -zmmt2-mx5
                                        mmt2: Use 2 threads
                                        mx5: Set compression level to 5
                                   Default: -t7z -mx5 -mmt2
    
    -l <language>                   Set interface language
                                   Example: -l en_US  # Use English interface
    
    --ccdisable                     Disable CC tasks (cleanup)
                                   Skip cleanup steps when used
    
    --ardisable                     Disable AR tasks (compression)
                                   Skip compression steps when used
    
    --debug                         Enable debug mode
                                   Show detailed runtime logs and error information
    
    -c                              Clean system temporary files
                                   Delete deletable temporary files before program starts
    
    -h                              Display this help information

【CONFIGURATION FILE REQUIREMENTS】
    YAML configuration file must include the following key sections:
    
    1. Basic Settings:
        - task_name: Task name
        - cc_zip_waitTime: [cleanup_time, compression_time, wait_time]
        - zip_qty: Compression quantity
    
    2. Machine Configuration (machines):
        Each machine must include:
        - machine: Machine name
        - directory: Default working directory
        - list_clean_saveDepth: [list_depth, clean_depth, save_depth]
        - ccTasks: Task configuration
        
【USAGE EXAMPLES】

    1. Basic usage (using default configuration):
        LAM_Launcher.exe
    
    2. Specify task name and machine:
        LAM_Launcher.exe -n "Weekly Backup" -m 1
    
    3. Custom working directory and archive directory:
        LAM_Launcher.exe -d "D:\Data" -a "E:\Backup"
    
    4. Fine-tune compression parameters:
        LAM_Launcher.exe -tc20-z200-w10 -q 100
    
    5. Advanced compression parameters:
        LAM_Launcher.exe -zmmt4-mx9 -tc50-z500-w15
    
    6. Debug mode with temporary file cleanup:
        LAM_Launcher.exe --debug -c

【IMPORTANT NOTES】
    
    1. Avoid special characters in paths: <>:"/\|?*
    2. Ensure sufficient disk space for compression and archiving
    3. Task name cannot contain special characters; defaults to "General" if empty
    4. Machine index must be valid (0 to number_of_machines-1)
    5. Depth settings must satisfy: list_depth >= clean_depth >= save_depth
    
【ERROR HANDLING】
    
    Program validates:
    - YAML file format correctness and existence in same path as executable
    - Required configuration items presence
    - Directory accessibility
    - Parameter format correctness
    
    Clear error messages will be displayed upon issues, and program will exit.

===============================================================================
                        Version 1.0.1 - 2026-03-16
===============================================================================
"""
        return help_text

    @classmethod
    def _dir_check(cls, dir: str):
        """Check if it is a directory"""
        p_dir = Path(dir)
        if os.path.exists(p_dir) and os.path.isdir(p_dir) and dir != "":
            return True
        else:
            return False

    def _zip_Args(cls, ars: list[str]):
        """To be edit if you modify default cls:zipArgvs"""
        for ar in ars:
            if ar != "":
                arg = '-' + ar
                if arg[0:2] == '-t': cls.zipArgvs[0] = arg
                elif arg[0:3] == '-mx': cls.zipArgvs[1] = arg
                else: cls.zipArgvs.append(arg)
        return

    @classmethod
    def _CleanTemp(cls):
        """Clean the temp folder of the system"""
        deleteFileCount = 0
        deleteFolderCount = 0
        folder = 'C:/Users/' + os.getlogin() + '/AppData/Local/Temp'
        print(local['TempC_Start'])
        for the_file in os.listdir(folder):
            file_path = os.path.join(folder, the_file)
            indexNo = file_path.find('\\')
            itemName = file_path[indexNo + 1:]
            try:
                if os.path.isfile(file_path):
                    os.unlink(file_path)
                    print('' % itemName)
                    deleteFileCount = deleteFileCount + 1
                elif os.path.isdir(file_path):
                    if file_path.__contains__('chocolatey'): continue
                    shutil.rmtree(file_path)
                    print(f"[CT]  [DEL]  {itemName}")
                    deleteFolderCount = deleteFolderCount + 1
            except Exception as e:
                print(f"[CT]  [DEL]  [FAIL]{itemName}")
        print(local['TempC_Done'] % (deleteFileCount, deleteFolderCount))
        return


class LogFolderDir:
    """Class representing a log folder directory."""

    def __init__(self, cfg: AppConfig, relative_path: list[str],
                 logger: logging.Logger):
        """
        Initialize a LogFolderDir instance.

            Args:
                cfg (AppConfig): Cfg include root dir ,Zip time and SaveDepth
                relative_path (list[str]): The relative path of the log folder as a list of strings.
                logger (logging.Logger): For record the Logger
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
        self.cc = CCTasks(self.orig_path, relative_path, logger)
        self.ac = ArchiveTask(cfg.zipArgvs, '_'.join(relative_path),
                              self.orig_path, self.target_path, logger)


class LogArchiveManager:
    """Core Class for auto archive."""

    def __init__(self, config_path: str, argv: str):
        """initialization Data

        Args:
            config_path (str): yaml config path
            argv (str): argument from cmd

        """
        self.started = False
        try:
            self.cfg = AppConfig.loading(Path(config_path), argv)
        except Exception as e:
            configure_logging(Path(os.getcwd()) / 'Logs' / 'Loading', False)
            self.logger = logging.getLogger('ArchiveManager')
            self.logger.error(f"Error: {e}")
            time.sleep(5)
            sys.exit(1)
        if self.cfg.help:
            configure_logging(Path(os.getcwd()) / 'Logs' / 'Loading', False)
            self.logger = logging.getLogger('ArchiveManager')
            self.logger.info(self.cfg.help)
            sys.exit(0)
        configure_logging(
            Path(os.getcwd()) / 'Logs' / self.cfg.task_name, self.cfg.debug)
        self.logger = logging.getLogger('ArchiveManager')

        new_title = f"Auto Archive Tool - {self.cfg.machine} - {self.cfg.directory}"
        os.system(f"title {new_title}")
        self.lockTXT = os.path.join(
            self.cfg.directory,
            local['LogA_LockTXT'] + ".processinglock.By_Yingest.txt")

    def __enter__(self):
        """Context manager entrance"""
        if os.path.exists(self.lockTXT):
            try:
                os.remove(self.lockTXT)
            except OSError:
                messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                self.logger.warning(local['LogA_ConflictErr'])
                sys.exit(2)
        self.logger.info("""
    -<-<-<-<                                >->->->-  
  ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)
        self.logger.debug(f"""Debug mode enabled.
machine info:
    Machine: {self.cfg.machine}
    Directoy: {self.cfg.directory}
    ListDepeh: {self.cfg.listDepth}
    CleanDepth:{self.cfg.cleanDepth}
    SaveDepth: {self.cfg.saveDepth}
    ZipTime: {self.cfg.zip_t}
    ZipQTY: {self.cfg.zip_qty}
    CCTime: {self.cfg.cc_t}
    CCTasks:{self.cfg.ccTasks}""")
        self.logger.info(
            "->->->->    Auto Archive Tool is RUNNING -By Yingest    <-<-<-<-",
            extra={"file_only": True})
        self.logger.info(local['LogA_Start'])
        self.logger.info(f"{local['LogA_SeldM']} {self.cfg.machine}")
        self.logger.info(f"{local['LogA_SeldD']} {self.cfg.directory}")
        with open(self.lockTXT, 'w', encoding='utf-8') as fs:
            fs.write(local['LogA_LockC'])
        self.locker = open(self.lockTXT, 'a+', encoding='utf-8')
        # Handle CC Tasks configuration.
        self.cc_tasks = []
        if self.cfg.ccdisable:
            self.logger.info(local['LogA_CCDisa'])
        elif self.cfg.ccTasks['Tasks']:
            for task in self.cfg.ccTasks['Tasks']:
                if task['name'].startswith('-'):
                    self.logger.info(local['LogA_CCConfig1'] %
                                     (task['name'][1:]))
                else:
                    self.cc_tasks.append([
                        task['name'], task['action'], self.cfg.cc_t
                        if self.cfg.cc_t > 0 else task['remaining'],
                        task['matchs'], task['argv']
                    ])
            if len(self.cc_tasks) == 0:
                self.logger.info(local['LogA_CCConfig2'])
            self.markDepth = int(self.cfg.ccTasks['markDepth'])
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

    def __exit__(self, exc_type, *_):
        """context manager exit"""
        if self.started:
            self.locker.close()
            os.remove(self.lockTXT)
        if exc_type is None:
            self.logger.info(local['LogA_Done'])
        elif exc_type == KeyboardInterrupt:
            print("")
            self.logger.info(local['LogA_Interrupt'])
        else:
            self.logger.error(
                f"Error: {exc_type.__name__} - {exc_type.__doc__}")
            self.logger.info(local['LogA_DoneIssue'])
        if self.cfg.wait_t > 0:
            print(local['LogA_DoneWait'] % self.cfg.wait_t)
            time.sleep(self.cfg.wait_t)
        self.logger.info('')

    def _get_all_folders(self,
                         working_dir="",
                         rel_path=None,
                         depth=1) -> list[LogFolderDir]:
        """Traverse all folders in the path."""
        if rel_path is None: rel_path = []
        if depth > self.cfg.listDepth:
            return []
        folders = sorted(
            os.listdir(working_dir if depth > 1 else self.cfg.directory))
        folder_list = []
        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(
                working_dir if depth > 1 else self.cfg.directory, folder)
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

    def _flush_locker(self, updates: str) -> None:
        self._checkstarted()
        if updates == "✅":
            self.locker.write(updates)
        elif "Ongoing........." in updates or "Done." in updates:
            self.locker.write("\n" + updates)
        else:
            updates = f"\n{time.strftime('[%H:%M:%S]', time.localtime())} {updates}"
            self.locker.write(updates)
        self.locker.flush()
        return

    def _checkstarted(self):
        if not self.started:
            raise ValueError("Error: LogArchiveManager have not been started.")

    @timed
    def ccTasks(self) -> None:
        """CopyClean or Convert... the folder based on specified conditions."""
        self._checkstarted()
        self._flush_locker("CC Tasks Ongoing.........")
        if self.cfg.cc_t < 0:
            self.logger.info(local['LogA_CCDisa1'])
            return
        self.logger.info(local['LogA_CCStart'])
        cced, skipped, all_cced, count = 0, 0, True, 0
        for fo in self.folder_list:
            count += 1
            self._flush_locker(
                f"[{count}/{self.folder_len}] {fo.orig_path}  ⋙  ")
            self.logger.info(f"[CC]  [>>>>] {fo.orig_path}")
            fo.cc.run(self.cc_tasks, self.markDepth)
            if fo.cc.all_ccd and (fo.cc.ccd > 0 or fo.cc.skd > 0):
                fo.all_cld = all(fo.cc.all_ccd.values())
                self.logger.info(local['LogA_CCDone'] %
                                 (fo.cc.ccd, fo.orig_path))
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
                    self.logger.error(
                        f"write Mark time Stamp with issues: {str(e)}")
                    raise (f"write Mark time Stamp with issues: {str(e)}")
            self.logger.info(
                f"[CC]  [Done] {count}/{self.folder_len} ...{fo.orig_path[-30:]}"
            )
            self._flush_locker("✅")
        self.logger.info(local['LogA_CCSucc'] % (cced, self.cfg.cc_t / 60))
        if skipped > 0:
            self.logger.warning(local['LogA_CCSkip'] % skipped)
        if skipped > 0 or not all_cced:
            self.logger.warning(local['LogA_nAllCCed'])
        else:
            self.logger.info((local['LogA_AllCCed']) if cced > 0 else (
                local['LogA_CCZero']))

    @timed
    def archive(self):
        """ Archive the Logs to specified type """
        self._checkstarted()
        zipmsg = "7-Zip (a) 24.09 (x86) : Copyright (c) 1999-2024 Igor Pavlov : 2024-11-29"
        if self.cfg.ardisable:
            self.logger.info(local['LogA_ArcDisa'])
            self._flush_locker(local['LogA_ArcDisa'])
            return 0
        if self.cfg.zip_qty <= 0 or self.cfg.zip_t <= 0:
            self.logger.info(local['LogA_ArcDisale'])
            self._flush_locker(local['LogA_ArcDisale'])
            return 0
        self._flush_locker("Archive Ongoing.........")
        self.logger.info(local['LogA_ArcStart'])
        count, i = 0, 0
        if self.folder_list: print(zipmsg)
        for fo in self.folder_list:
            if count >= self.cfg.zip_qty:
                break
            self.logger.info(
                local['LogA_ArcCount'] %
                (count + 1, self.cfg.zip_qty, i + 1, self.folder_len))
            self.logger.info(f"[AR]  [>>>>] {fo.orig_path}")
            if (time.time() - fo.m_time) <= self.cfg.zip_t:
                self.logger.info(local['LogA_ZipTcheck'] %
                                 (fo.orig_path,
                                  (self.cfg.zip_t -
                                   (time.time() - fo.m_time)) / 60))
                i += 1
                self._flush_locker(local['LogA_ZipTcheck'] %
                                   (fo.orig_path,
                                    (self.cfg.zip_t -
                                     (time.time() - fo.m_time)) / 60))
                self.logger.info(
                    f"[AR]  [Skip] [{(self.cfg.zip_t - (time.time() - fo.m_time)) / 60}mins] {fo.orig_path}"
                )
                continue
            # Function to run cctask again before archiving.
            if self.cc_tasks:
                if fo.all_cld:
                    mark_path = os.path.join(fo.orig_path, 'CC TimeStamp.txt')
                    try:
                        change_T = os.path.getmtime(fo.orig_path)
                        with open(mark_path, 'r') as f:
                            mark_time = float(f.read())
                        # if the log is changed after last CC, run CC Tasks again before archiving.
                        if abs(mark_time - change_T) > 5:
                            self.logger.info(local['LogA_CCRecheck'] %
                                             fo.orig_path)
                            i += 1
                            self._flush_locker(local['LogA_CCRecheck'] %
                                               fo.orig_path)
                            continue
                        else:
                            os.remove(mark_path)
                    except Exception as e:
                        self.logger.error(
                            f"Read Mark time Stamp with issues: {str(e)}")
                        raise (f"Read Mark time Stamp with issues: {str(e)}")
                else:
                    self.logger.info(local['LogA_CCcheck'] % fo.orig_path)
                    i += 1
                    self._flush_locker(local['LogA_CCcheck'] % fo.orig_path)
                    continue
            # Must run create_zip_before _flash_locker to get the new path name for the locker and log.
            fo.ac.create_zip_name()
            self._flush_locker(
                f"[{count + 1}/{min(self.cfg.zip_qty, self.folder_len)}] {fo.ac.path} ==> {fo.ac.new_path_name_type}  ⋙  "
            )
            result = fo.ac.run()
            if result == 0:
                self._flush_locker("✅")
                self.logger.info(f"[AR]  [Done]  {fo.ac.new_path_name_type}")
                count += 1
                i += 1
            else:
                if result == -88:
                    self.logger.warning(local['LogA_ConflictErr'])
                    # messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                else:
                    self.logger.error(
                        f"[AR]  [Error]  {fo.ac.new_path_name_type}")
                    self.logger.error(f"Zip Error Occurred: {result}")
                    self._flush_locker(f"⚠︎{result}")
                self.logger.error(local['LogA_ArcStop'])
                continue
        self.logger.info(local['LogA_ArcZero'] if count ==
                         0 else local['LogA_ArcSucc'] % count)
        return count

    def remove_empty(self, working_dir="", rel_path=None, depth=1):
        """ Delete empty folders after Archving. """
        self._checkstarted()
        if rel_path is None: rel_path = []
        if depth > self.cfg.listDepth:
            return

        folders = sorted(
            os.listdir(working_dir if depth > 1 else self.cfg.directory))
        for folder in folders:
            re_path_add = rel_path + [folder]
            root_add_folder = os.path.join(
                working_dir if depth > 1 else self.cfg.directory, folder)
            if os.path.isfile(root_add_folder):
                continue
            if depth <= self.cfg.listDepth:
                self.remove_empty(root_add_folder, re_path_add, depth + 1)
                full_path = os.path.join(self.cfg.directory, *re_path_add)
                if depth > self.cfg.cleanDepth and not os.listdir(full_path):
                    retry_count = 0
                    while True:
                        if retry_count >= 3:
                            self.logger.error(
                                f"{local['LogA_REerror'] % full_path}{e}")
                            break
                        try:
                            shutil.rmtree(full_path)
                        except Exception as e:
                            retry_count += 1
                            time.sleep(1)
                            continue
                        if not Path(full_path).exists():
                            self.logger.info(f"[RE]  [DEL]: {full_path}")
                            break
        return

    def run(self):
        """Run the whole process"""
        if self.started:
            if self.cc_tasks:
                self.ccTasks()
            self.archive()
            self.remove_empty()
        return


if __name__ == "__main__":
    argv = "-m2  -tc2-z3-w3 -q1  -lzh_cn"
    with LogArchiveManager("machines.yaml", argv) as lam:
        lam.run()
