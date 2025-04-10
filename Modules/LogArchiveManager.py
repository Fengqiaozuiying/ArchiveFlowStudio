######################################
# File Auto zip Core - By Yingest    #
#                                    #
# The core class for copyclean &zip  #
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
from .binToPNG import convert_bin_to_bmp as b2bmp
from .Sevenzip import sevenzip as szip


# Customer Failure moe --------------------------------------------------
class LogManagerError(Exception):
    """基础异常类型"""

    def __init__(self, message, original_exception=None):
        super().__init__(message)
        self.original_exception = original_exception
        self.timestamp = time.strftime('[%H:%M:%S]')
        # 获取原始异常的行号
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
    """配置错误"""
    pass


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
            self.skip_console = skip_console  # 标记是否跳过控制台
            super().__init__()

        def filter(self, record):
            if record.levelno == self.level:
                record.formatter = self.formatter
            if record.getMessage().startswith("->"):
                record.formatter = formatter_orig
            elif record.getMessage().startswith('-->'):
                record.formatter = formatter_title
            elif record.getMessage() == '':
                record.formatter = formatter_end
            if hasattr(record, 'file_only') and record.file_only:
                return not self.skip_console  # 文件处理器返回True，控制台处理器返回False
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

    # 自定义格式化器，根据记录中的 formatter 属性应用格式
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
                padding_length = 30 - width  # 固定长度30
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
    zipArgvs: list[str]
    cc_t: int
    zip_t: int
    wait_t: int
    zip_qty: int
    listDepth: int
    cleanDepth: int
    saveDepth: int
    ccTasks: dict[list[dict[str, str, int, list[str], str]], int]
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
            opts, _ = getopt.getopt(
                argv, "n:m:d:t:q:z:l:ch",
                ["name=", "machine=", "directory=", "debug"])
        except getopt.GetoptError as e:
            raise ConfigError(f"[Argv] Wrong Input->{e.opt}: {e}")
        # Zip default Argues; please refer to https://documentation.help/7-Zip-18.0/add1.html
        cls.zipArgvs = ['-t7z', '-mx5', '-mmt2']
        try:
            for opt, arg in opts:
                match opt:
                    case '-n' | '--name':
                        cls.task_name = arg
                    case '-m' | '--machine':
                        mType = int(arg)
                    case '-d' | '--directory':
                        root_dir = Path(arg)
                        if not cls._dir_check(root_dir):
                            raise ValueError("Invalid directory")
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
                    case '-z':  # format is '-z-mmt2-mx5' or '-zmmt2 -zmx5'
                        ars = arg.split('-')
                        cls._zip_Args(cls, ars)
                    case '-l':
                        local.change_language(arg)
                    case '-c':
                        cls._CleanTemp()
                    case '-h':
                        return print(local['AppC_Help'])
        except Exception as e:
            raise ConfigError(f"[Argv] Wrong Input->{opt}<XX>: {e}",
                              original_exception=e)
        invalid_chars = r'[<>:"/\\|?*\x00-\x1F]'
        cls.task_name = re.sub(invalid_chars, '', cls.task_name)
        if cls.task_name == '':
            cls.task_name = "General"
        #判断是否需要手动输入机器号码
        mlists = local['AppC_SelC'] % (len(machines) - 1, " " * 60)
        for i, man in enumerate(machines):
            mlists += "    %d  ->   %s;\n" % (i, man['machine'])
        while True:
            if 'mType' not in locals():
                mType = simpledialog.askinteger(local['AppC_SelT'], mlists)
            else:
                if mType is None: return
                if not (0 <= mType <
                        len(machines)):  # Check the machine input is valid
                    messagebox.showwarning(local['AppC_WarT'],
                                           local['AppC_SelErr'])
                    mType = simpledialog.askinteger(local['AppC_SelT'], mlists)
                else:
                    cls.machine = machines[mType]['machine']
                    cls.directory = Path(machines[mType]['directory'])
                    cls.listDepth, cls.cleanDepth, cls.saveDepth = machines[
                        mType]['list_clean_saveDepth']
                    cls.ccTasks = machines[mType]['ccTasks']
                    break

        if 'root_dir' in locals(): cls.directory = root_dir

        if not (os.path.exists(cls.directory)
                and os.path.isdir(cls.directory)):
            root_dir = filedialog.askdirectory()
            if root_dir == "": return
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
                    raise ValueError("ccTask name shoud not be empty")
                elif not cc["name"] == re.sub(invalid_chars, '', cc["name"]):
                    raise ValueError(
                        "ccTask name shoud not be with invalid chars")
                else:
                    if cc["name"] in ccnameTemp:
                        raise ValueError(
                            "ccTask name shoud be unic for each task")
                    ccnameTemp.append(cc["name"])
                if not cc["action"] in ["co", "cl", "cc", "cv"]:
                    raise ValueError("ccTask action in [cv,co,cl,cc]")
                if cc['action'] != "cl" and (not cls._dir_check(
                        Path(cc['argv']))):
                    raise ValueError("valid targetPath for clTask")
                if cc['action'] == "cv" and (not cc['argv']
                                             in [".bmp", ".png", ".jpeg"]):
                    raise ValueError("Valid format for cvTask")
                if not cc['martch']:
                    raise ValueError("Martch is not empty")
                if len(cc['martch']) < int(markDepth):
                    raise ValueError("markDepth <= len(match)")
        except ValueError as e:
            raise ConfigError(
                f"[Config] Invalid parameter input; Require: {e}",
                original_exception=e)
        return cls

    def _dir_check(dir: Path):
        # To be edit if you modify default cls:zipArgvs
        if (os.path.exists(dir) and os.path.isdir(dir)) or dir != Path(''):
            return True
        else:
            return False

    def _zip_Args(cls, ars: list[str]):
        # To be edit if you modify default cls:zipArgvs
        for ar in ars:
            if ar != "":
                arg = '-' + ar
                if arg[0:2] == '-t': cls.zipArgvs[0] = arg
                elif arg[0:3] == '-mx': cls.zipArgvs[1] = arg
                elif arg[0:4] == '-mmt': cls.zipArgvs[2] = arg
                else: cls.zipArgvs.append(arg)
        return

    def _CleanTemp():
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
                Logger (logging.Logger): For record the Logger
            """
        self.new_name = '_'.join(
            relative_path)  # Folder name format: 2024_12_24...
        self.path = os.path.join(cfg.directory, *relative_path)
        self.relative = relative_path
        self.target_path = os.path.join(cfg.directory,
                                        *relative_path[:cfg.saveDepth])
        self.m_time = os.stat(self.path).st_mtime
        self.logger = logger
        # for CC Tasks
        self.done = []
        self.history = []
        self.mark_path = ''
        self.markDir = ''
        # for Archive Tasks
        self.all_cld = True
        self.zip_t = cfg.zip_t

    def cc_main(self,
                tasks: list[tuple[str, str, int, list[str], str]],
                mark_level: int,
                re_ph: list[str] = None) -> tuple[int, int, bool]:
        """Clean the folder based on specified conditions."""
        if re_ph is None: re_ph = []
        ccd, skipped, all_ccd = 0, 0, {}
        current_time = int(time.time())
        # Create the current Folder Path
        ab_ph = os.path.join(self.path, *re_ph)
        if mark_level == 0:
            tasks = self._cc_check(tasks, ab_ph)
        if not tasks:
            return 0, 0, {}
        for task in tasks:
            all_ccd[task[0]] = True  # Init for all tasks clean status
        for file_name in os.listdir(ab_ph):
            file_abph = os.path.join(ab_ph, file_name)
            updt_tasks = []
            for task in tasks:
                name, action, timing, match_str, argv = task
                match_level = len(match_str)
                if re.search(match_str[0], file_name):
                    if match_level == 1:
                        file_time = int(os.stat(file_abph).st_mtime)
                        if current_time - file_time < timing:
                            all_ccd[name] = False
                            continue
                        target_path = os.path.join(argv, *self.relative,
                                                   *re_ph, file_name)
                        if self._cc_core(file_abph, task, target_path):
                            ccd += 1
                            timestamp = time.strftime('[%Y-%m-%d %H:%M:%S]  ',
                                                      time.localtime())
                            self.history.append(
                                f'{timestamp}[{name}]  [{action}]  {file_name}'
                            )
                        else:
                            skipped += 1
                            all_ccd[name] = False
                    else:
                        updt_tasks.append(
                            (name, action, timing, match_str[1:], argv))
            if os.path.isdir(file_abph) and updt_tasks:
                cld, skd, ac = self.cc_main(updt_tasks, mark_level - 1,
                                            [*re_ph, file_name])
                ccd += cld
                skipped += skd
                all_ccd = {**all_ccd, **ac}

        if mark_level == 0:
            try:
                for key in all_ccd:
                    if all_ccd[key]:
                        self.done.append(key)
                self._cc_updateMark()
            except Exception as e:
                self.logger.error(f"Error write the mark file: {e}")
                for key in all_ccd:
                    all_ccd[key] = False
        return ccd, skipped, all_ccd

    def _cc_check(self, tasks, path) -> bool:
        mark_pattern = r'CC Tasks(?:\[(.*?)\])?.mark'
        newTasks = []
        self.markDir = path
        for file in os.listdir(path):
            matches = re.match(mark_pattern, file)
            if matches and os.path.isfile(os.path.join(path, file)):
                if matches.group(1) is None:
                    self.done = []
                else:
                    self.done = matches.group(1).split('-')
                self.mark_path = os.path.join(path, file)
                break
        for task in tasks:
            if task[0] not in self.done: newTasks.append(task)
        if newTasks and self.mark_path != '':
            try:
                with open(self.mark_path, 'r') as f:
                    mark = yaml.safe_load(f)
                    self.history = mark['history']
            except (KeyError, yaml.YAMLError) as e:
                raise ConfigError(f"read Mark history with issues: {str(e)}")
        return newTasks

    def _cc_updateMark(self) -> bool:
        if self.done:
            new_full_path = os.path.join(
                self.markDir, 'CC Tasks[' + '-'.join(self.done) + '].mark')
        else:
            new_full_path = os.path.join(self.markDir, 'CC Tasks.mark')
        if self.mark_path != '' and Path(
                self.mark_path) != Path(new_full_path):
            os.rename(self.mark_path, new_full_path)
        self.mark_path = new_full_path
        with open(self.mark_path, 'w') as f:
            mark = {'done': self.done, 'history': self.history}
            yaml.dump(mark, f, default_flow_style=False)
        return

    def _cc_core(self, path: str, task: tuple[str, str, int, list[str], str],
                 target: str) -> bool:
        """copy or clean a file or folder."""
        action = task[1]
        argv = task[4]
        try:
            if action in ['cv']:
                if not path.endswith('.bin'):
                    self.logger.warning(f"[CC] [SKIP] Not a .bin file: {path}")
                    return False
                targetPath = path.replace('.bin', argv).split('\\')[-1]
                if os.path.isfile(path):
                    b2bmp(path, argv)
                else:
                    return False
                self._record_log(f"[CC]  [Convert] {path} -> {targetPath}")
                os.remove(path)
                self._record_log(f"[CC]  [DEL] {path}")
                return True
            if action in ['co', 'cc']:
                if os.path.isfile(path):
                    if not os.path.exists(os.path.dirname(target)):
                        os.makedirs(os.path.dirname(target))
                    shutil.copyfile(path, target)
                else:
                    shutil.copytree(path, target)
                self._record_log(f"[CC]  [COPY] {path} -> {target}")
                return True
            if action in ['cl', 'cc']:
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path)
                self._record_log(f"[CC]  [DEL] {path}")
                return True
        except Exception as e:
            self.logger.error(f"Error occur during {action}ing {path}: {e}")
            return False

    def _record_log(self, msg: str):
        """Record log only in files"""
        self.logger.info(msg, extra={"file_only": True})

    def sevenzip(self, zip_opts: str, flush_locker) -> int:
        """ Archive files using 7za.exe. """
        if not self.all_cld or (time.time() - self.m_time) <= self.zip_t:
            return 0  # Folder is not clean enough or File is not old enough
        list_txt = os.path.join(self.path, "Files List_by Yingest.txt")
        if os.path.exists(list_txt):
            try:
                os.remove(list_txt)
                self.logger.debug(f"Removed existing list file: {list_txt}")
            except Exception as e:
                self.logger.error(f"Error removing file: {e}")
                self.logger.warning(local['LogA_ConflictErr'])
                messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                return -2

        new_name = f"{self.new_name}-{time.strftime('%y%m%d%H%M%S', time.localtime())}"
        new_path_name = os.path.join(self.target_path, new_name)
        zip_type = "7z" if "-t" not in zip_opts else re.search(
            r'-t(\S+)', zip_opts).group(1)
        zip_txt = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {self.path} ==> {new_path_name}.{zip_type}"
        flush_locker(f"\n{zip_txt}  ⋙")

        with open(list_txt, 'w', encoding='utf-8') as fs:
            fs.write(
                f"Files List  _  by Yingest\n{zip_txt}\r\nZipped Items:\n" +
                '\n'.join(os.listdir(self.path)))
        alt = open(list_txt)
        result = szip(zip_opts, new_path_name, self.path)
        alt.close()
        if result == 0:
            while True:
                try:
                    if os.path.isfile(self.path):
                        os.remove(self.path)
                    else:
                        shutil.rmtree(self.path)
                except:
                    messagebox.showwarning("⚠︎",
                                           local['LogF_DelErr'] % self.path)
                    continue
                break
            flush_locker("  ✅")
            self._record_log(f"[AR]  [Done]  {new_path_name}.{zip_type}")
            return 1
        else:
            self.logger.error(f"[AR]  [Error]  {new_path_name}.{zip_type}")
            self.logger.error(f"Zip Error Occurred: {result}")
            flush_locker(f"⚠︎{result}")
            return -1


class LogArchiveManager:
    """Core Class for auto archive."""

    def __init__(self, config_path: str, argv: str):
        """initialization Data

        Args:
            config_path (str): yaml config path
            argv (str): _description_

        """
        print("""
    -<-<-<-<                                >->->->-  
  ->->->->    Auto Archive Tool is RUNNING    <-<-<-<-
    -<-<-<-<                  -- by Yingest >->->->-
    """)
        self.started = False
        try:
            self.cfg = AppConfig.loading(Path(config_path), argv)
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(5)
            sys.exit(1)
        if self.cfg is None:
            print(local['AppC_SelCan'])
            sys.exit(0)
        self.lockTXT = os.path.join(
            self.cfg.directory,
            local['LogA_LockTXT'] + ".processinglock.By_Yingest.txt")
        configure_logging(
            Path(os.getcwd()) / 'Logs' / self.cfg.task_name, self.cfg.debug)
        self.logger = logging.getLogger('ArchiveManager')
        self.all_CCed = False

    def __enter__(self):
        """Context Management Portal"""
        if os.path.exists(self.lockTXT):
            try:
                os.remove(self.lockTXT)
            except OSError:
                messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                self.logger.warning(local['LogA_ConflictErr'])
                sys.exit(2)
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
        self.folder_list = self._get_all_folders()
        if len(self.folder_list) == 0:
            self.logger.info(local['LogA_NoF'])
        else:
            self.logger.info(local['LogA_GOF'] % (len(self.folder_list)))
            self.started = True
        return self

    def __exit__(self, exc_type, *_):
        """上下文管理出口"""
        # Release the lock(and Delete the TXT File)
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
        if rel_path is None:
            rel_path = []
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
        self.locker.write(updates)
        self.locker.flush()
        return

    def _checkstarted(self):
        if not self.started:
            raise ValueError("Error: LogArchiveManager have not been started.")

    def ccTasks(self) -> None:
        """CopyClean or Convert... the folder based on specified conditions."""
        self._checkstarted()
        self._flush_locker("\nCC Tasks Ongoing .........")
        if self.cfg.cc_t < 0:
            self.logger.warning(local['LogA_CCDisa1'])
            return
        self.logger.info(local['LogA_CCStart'])
        tasks = []
        for task in self.cfg.ccTasks['Tasks']:
            if task['name'].startswith('-'):
                self.logger.warning(local['LogA_CCDisa2'] % (task['name'][1:]))
            else:
                tasks.append([
                    task['name'], task['action'],
                    self.cfg.cc_t if self.cfg.cc_t > 0 else task['remaining'],
                    task['martch'], task['argv']
                ])
        markDepth = int(self.cfg.ccTasks['markDepth'])
        cced, skipped, all_cced = 0, 0, True
        cd, skd, acced = 0, 0, {}
        for folder in self.folder_list:
            self._flush_locker(
                f"\n{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {folder.path}  ⋙"
            )
            cd, skd, acced = folder.cc_main(tasks, markDepth)
            if acced and (cd > 0 or skd > 0):
                folder.all_cld = all(acced.values())
                if cd > 0:
                    self.logger.info(local['LogA_CCDone'] % (cd, folder.path))
                cced += cd
                skipped += skd
                all_cced = all_cced and folder.all_cld
            self._flush_locker("  ✅")
        self.logger.info(local['LogA_CCSucc'] % (cced, self.cfg.cc_t / 60))
        if skipped > 0:
            self.logger.warning(local['LogA_CCSkip'] % skipped)
        if skipped > 0 or not all_cced:
            self.logger.warning(local['LogA_nAllCCed'])
        else:
            self.logger.info((local['LogA_AllCCed']) if cced > 0 else (
                local['LogA_CCZero']))

    def archive(self):
        """ Archive the Logs to specified type """
        #TODO 压缩出现问题时不会跳过：出现在文件夹有异常字符时，需要手动删除错误
        self._checkstarted()
        self._flush_locker("\nArchive Ongoing .........")
        zipmsg = "7-Zip (a) 24.09 (x86) : Copyright (c) 1999-2024 Igor Pavlov : 2024-11-29"
        if self.cfg.zip_qty <= 0 or self.cfg.zip_t <= 0:
            self.logger.info(local['LogA_ArcDisale'])
            return 0
        self.logger.info(local['LogA_ArcStart'])
        count, i = 0, 0
        if self.folder_list: print(zipmsg)
        for folder in self.folder_list:
            if count >= self.cfg.zip_qty:
                break
            self.logger.info(
                local['LogA_ArcCount'] %
                (count, self.cfg.zip_qty, i, len(self.folder_list)))
            result = folder.sevenzip(" ".join(self.cfg.zipArgvs),
                                     self._flush_locker)
            if result in (-1, -2):
                self.logger.error(local['LogA_ArcStop'])
                break
            count += 1
            i += 1
        #TODO 出现删除已压缩但是不能删除的错误时不弹窗，--应该已经解决，待确认
        self.logger.info(local['LogA_ArcZero'] if count ==
                         0 else local['LogA_ArcSucc'] % count)
        return count

    def remove_empty(self, working_dir="", rel_path=None, depth=1):
        """ Delete empty folders after Archving. """
        self._checkstarted()
        if rel_path is None:
            rel_path = []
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
                    while True:
                        try:
                            shutil.rmtree(full_path)
                            self.logger.info(f"[RE]  [DEL]: {full_path}")
                            break
                        except Exception as e:
                            self.logger.error(
                                f"{local['LogA_REerror'] % full_path}{e}")
        return


if __name__ == "__main__":
    argv = "-m2  -tc2-z3-w3 -q1  -lzh_cn"
    with LogArchiveManager("machines.yaml", argv) as lam:
        if lam.started:
            lam.ccTasks()  # Start Clean
            lam.archive()  # Strat Zip process
            lam.remove_empty()  # Clean the empty folders caused by zip action.
