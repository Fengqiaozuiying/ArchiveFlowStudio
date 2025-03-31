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
from .simple_localization import local
#for logging
import logging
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


class ConfigurationError(LogManagerError):
    """配置错误"""


class CompressionError(LogManagerError):
    """压缩过程错误"""


class LockConflictError(LogManagerError):
    """操作冲突"""


# Logger Configure --------------------------------------------------------
def configure_logging(log_dir: Path):
    """Config Logging system"""
    log_dir.mkdir(parents=True, exist_ok=True)
    # Define Formatters
    formatter_f_debug = logging.Formatter('[%(asctime)s] [NOTE]   %(message)s',
                                          datefmt='%Y-%m-%d %H:%M:%S')
    formatter_f_iwec = logging.Formatter(
        '[%(asctime)s] [%(levelname)-4s]   %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S')
    formatter_c_debug = logging.Formatter(
        '[%(asctime)s] [%(levelname)s] %(module)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S')
    formatter_c_i = logging.Formatter('[%(asctime)s]  %(message)s',
                                      datefmt='%H:%M:%S')
    formatter_c_wec = logging.Formatter(
        '[%(asctime)s]  [%(levelname)-4s] %(message)s', datefmt='%H:%M:%S')
    # Special formater
    formatter_cf_mian = logging.Formatter('%(message)s')
    formatter_cf_no_timestamp = logging.Formatter(
        '--%(message)s>----------------------')
    formatter_cf_end = logging.Formatter('%(message)s\n')

    # Custom filters to apply different formats based on log level
    class LFFilter(logging.Filter):

        def __init__(self, level, formatter):
            self.level = level
            self.formatter = formatter
            super().__init__()

        def filter(self, record):
            if record.levelno == self.level:
                record.formatter = self.formatter
            if record.getMessage().startswith("->"):
                record.formatter = formatter_cf_mian
            if record.getMessage().startswith('-->'):
                record.formatter = formatter_cf_no_timestamp
            if record.getMessage() == '':
                record.formatter = formatter_cf_end
            return True

    # File Log Handler _ By Day

    file_handler = RotatingFileHandler(
        log_dir / f'Archive_Manager_{time.strftime("%Y-%m-%d")}.log',
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=30,
        encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.addFilter(LFFilter(logging.DEBUG, formatter_f_debug))
    file_handler.addFilter(LFFilter(logging.INFO, formatter_f_iwec))
    file_handler.addFilter(LFFilter(logging.WARN, formatter_f_iwec))
    file_handler.addFilter(LFFilter(logging.ERROR, formatter_f_iwec))
    file_handler.addFilter(LFFilter(logging.CRITICAL, formatter_f_iwec))

    # Console Log Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.addFilter(LFFilter(logging.DEBUG, formatter_c_debug))
    console_handler.addFilter(LFFilter(logging.INFO, formatter_c_i))
    console_handler.addFilter(LFFilter(logging.WARN, formatter_c_wec))
    console_handler.addFilter(LFFilter(logging.ERROR, formatter_c_wec))
    console_handler.addFilter(LFFilter(logging.CRITICAL, formatter_c_wec))

    # 自定义格式化器，根据记录中的 formatter 属性应用格式
    class CustomFormatter(logging.Formatter):
        FIXED_LENGTH = 30  # 固定长度

        def format(self, record):
            if hasattr(record, 'formatter'):
                formatter = record.formatter
            else:
                formatter = self._fmt
            # 处理 formatter_cf_no_timestamp 格式
            if formatter == formatter_cf_no_timestamp:
                original_msg = record.getMessage()
                #  去除前后缀 '--> ''>-- '
                trimmed_msg = original_msg[3:]
                # 计算需要补充的长度
                width = 0
                for char in trimmed_msg:
                    if ord(char) > 127: width += 2
                    else: width += 1
                padding_length = self.FIXED_LENGTH - width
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
    """应用配置数据类"""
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

    @classmethod
    def loading(cls, config_path: Path, argv: str) -> 'AppConfig':
        """从YAML文件加载配置"""
        try:
            with config_path.open() as f:
                setup = yaml.safe_load(f)
        except (KeyError, yaml.YAMLError) as e:
            raise ConfigurationError(f"Invalid configuration: {str(e)}")
        """从命令行参数加载配置"""
        cls.task_name = setup['task_name']
        cls.cc_t, cls.zip_t, cls.wait_t = setup['cc_zip_waitTime']
        cls.zip_qty = setup['zip_qty']
        machines = setup['machines']
        try:
            opts, _ = getopt.getopt(argv, "n:m:d:t:q:z:l:ch",
                                    ["name=", "machine=", "directory="])
        except getopt.GetoptError as e:
            cls._wait_exit(cls, f"Error parsing arguments: {e}")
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
                            raise ValueError("Invalid directory path")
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
            errstr = f"Wrong Input->{opt}<XX>: {e}"
            if e == ValueError:
                errstr += "\n Require: -m<Int>,-d<Path String>,-tc<Int>-z<Int>-w<Int> -q<Int>"
            cls._wait_exit(cls, errstr)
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
                if mType is None: return print(local['AppC_SelCan'])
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
            if root_dir == "": return print(local['AppC_SelCan'])
        try:
            if not (cls.listDepth >= cls.cleanDepth >= cls.saveDepth):
                raise ValueError(
                    "Require: list_depth>=clean_depth>=save_depth")
            tasks = cls.ccTasks["Tasks"]
            markDepth = cls.ccTasks["markDepth"]
            if int(markDepth) < 0:
                raise ValueError("Require: markDepth >= 0")
            ccnameTemp = []
            for cc in tasks:
                if cc["name"] == "":
                    raise ValueError("ccTask name shoud not be empty")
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
            cls._wait_exit(cls,
                           f"Error: Invalid parameter input; Require: {e}")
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

    def _wait_exit(cls, msg):  # Print a message and exit with code
        print(msg + "\n" + (local['AppC_ExitWait'] % cls.wait_t))
        time.sleep(cls.wait_t)
        raise ConfigurationError(local['Wrong configurationes Received.'])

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

    def __init__(self, root: str, relative_path: list[str], save_depth: int,
                 logger: logging.Logger):
        """
        Initialize a LogFolderDir instance.

            Args:
                root (str): The root directory path.
                    C:\\Log Root=root \\ Project=Depth 1 \\ year=Depth 2...
                    C:\\Log Root\\Project\\year\\month\\day
                relative_path (list[str]): The relative path of the log folder as a list of strings.
                save_depth (int): The depth at which the log folder should be saved.
            """
        self.new_name = '_'.join(
            relative_path)  # Folder name format: 2024_12_24...
        self.path = os.path.join(root, *relative_path)
        self.relative = relative_path
        self.target_path = os.path.join(root, *relative_path[:save_depth])
        self.m_time = os.stat(self.path).st_mtime
        self.logger = logger
        self.all_cld = True

    def cc_Scanfolder(self,
                      tasks: list[tuple[str, str, int, list[str], str]],
                      mark_level: int,
                      re_ph: list[str] = None) -> tuple[int, int, bool]:
        """Clean the folder based on specified conditions."""
        if re_ph is None:
            re_ph = []
        mark = 'CC Tasks.mark'
        ccd, skipped, all_ccd = 0, 0, {}
        for task in tasks:
            all_ccd[task[0]] = True
        current_time = int(time.time())
        ab_ph = os.path.join(self.path, *re_ph)
        if mark_level == 0:
            tasks = self._cc_check(tasks, os.path.join(ab_ph, mark))
            if not tasks:
                return 0, 0, {}
        for file_name in os.listdir(ab_ph):
            file_abph = os.path.join(ab_ph, file_name)
            updated_tasks = []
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
                        if self._cc_file_or_folder(file_abph, task,
                                                   target_path):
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
                        updated_tasks.append(
                            (name, action, timing, match_str[1:], argv))
            if os.path.isdir(file_abph) and updated_tasks:
                cld, skd, ac = self.cc_Scanfolder(updated_tasks,
                                                  mark_level - 1,
                                                  [*re_ph, file_name])
                ccd += cld
                skipped += skd
                all_ccd = {**all_ccd, **ac}

        if mark_level == 0:
            try:
                for key in all_ccd:
                    if all_ccd[key]:
                        self.done.append(key)
                if self.done:
                    self._cc_updateMark(os.path.join(ab_ph, mark))
            except Exception as e:
                self.logger.error(f"Error rewrite the mark file: {e}")
                for key in all_ccd:
                    all_ccd[key] = False
        return ccd, skipped, all_ccd

    def _cc_check(self, tasks, path) -> bool:
        if os.path.exists(path):
            newTasks = []
            try:
                with open(path, 'r') as f:
                    mark = yaml.safe_load(f)
                    self.done = mark['done']
                    self.history = mark['history']
                for task in tasks:
                    if task[0] not in self.done:
                        newTasks.append(task)
                return newTasks
            except (KeyError, yaml.YAMLError) as e:
                raise ConfigurationError(
                    f"read Mark history with issues: {str(e)}")
        else:
            self.done = []
            self.history = []
            return tasks

    def _cc_updateMark(self, path) -> bool:
        try:
            mark = {'done': self.done, 'history': self.history}
            with open(path, 'w') as f:
                yaml.dump(mark, f, default_flow_style=False)
            return
        except (KeyError, yaml.YAMLError) as e:
            raise ConfigurationError(
                f"Write Mark history with issues: {str(e)}")

    def _cc_file_or_folder(self, path: str, task: tuple[str, str, int,
                                                        list[str], str],
                           target: str) -> bool:
        """copy or clean a file or folder."""
        action = task[1]
        argv = task[4]
        if action in ['cv']:
            if not path.endswith('.bin'):
                return False
            targetPath = target.replace('.bin', argv)
            try:
                if os.path.isfile(path):
                    b2bmp(path, argv)
                else:
                    return False
                self.logger.debug(f"[CC]  [Convert] {path} -> {targetPath}")
                os.remove(path)
                self.logger.debug(f"[CC]  [DEL] {path}")
                return True
            except Exception as e:
                self.logger.error(f"Error occur during Copying {path}: {e}")
                return False

        if action in ['co', 'cc']:
            try:
                if os.path.isfile(path):
                    if not os.path.exists(os.path.dirname(target)):
                        os.makedirs(os.path.dirname(target))
                    shutil.copyfile(path, target)
                else:
                    shutil.copytree(path, target)
                self.logger.debug(f"[CC]  [COPY] {path} -> {target}")
                return True
            except Exception as e:
                self.logger.error(f"Error occur during Copying {path}: {e}")
                return False
        if action in ['cl', 'cc']:
            try:
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path)
                self.logger.debug(f"[CC]  [DEL] {path}")
                return True
            except Exception as e:
                self.logger.error(f"Error occur during deleting {path}: {e}")
                return False

    def sevenzip(self, remain_time: int, zip_opts: str, flush_locker) -> int:
        """ Archive files using 7za.exe. """
        if not self.all_cld:
            return 0  # Folder is not clean enough
        if (time.time() - self.m_time) <= remain_time:
            return 0  # File is not old enough

        list_txt = os.path.join(self.path, "Files List_by Yingest.txt")
        if os.path.exists(list_txt):
            try:
                os.remove(list_txt)
            except Exception as e:
                self.logger.error(f"Error removing file: {e}")
                return -2

        new_path_name = os.path.join(
            self.target_path,
            f"{self.new_name}-{time.strftime('%y%m%d%H%M%S', time.localtime())}"
        )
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
            self.logger.info(f"[AR]  [Done]  {new_path_name}.{zip_type}")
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
        self.cfg = AppConfig.loading(Path(config_path), argv)
        if self.cfg is None: return print(local['AppC_SelCan'])
        self.lockTXT = os.path.join(
            self.cfg.directory,
            local['LogA_LockTXT'] + ".processinglock.By_Yingest.txt")
        configure_logging(Path(os.getcwd()) / 'Logs' / self.cfg.task_name)
        self.logger = logging.getLogger('ArchiveManager')
        self.all_CCed = False

    def __enter__(self):
        """上下文管理入口"""
        # Check the lock and create the lock if it is not exist
        if os.path.exists(self.lockTXT):
            try:
                os.remove(self.lockTXT)
            except OSError:
                messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                self.logger.warning(local['LogA_ConflictErr'])
                self.started = False
                raise LockConflictError(local['LogA_ConflictErr'])
                #sys.exit(0)
        else:
            self.started = True
            self.logger.debug(
                "->->->->    Auto Archive Tool is RUNNING -By Yingest    <-<-<-<-"
            )
            self.logger.info(local['LogA_Start'])
            self.logger.info(f"{local['LogA_SeldM']} {self.cfg.machine}")
            self.logger.info(f"{local['LogA_SeldD']} {self.cfg.directory}")
            with open(self.lockTXT, 'w', encoding='utf-8') as fs:
                fs.write(local['LogA_LockC'])
            self.locker = open(self.lockTXT, 'a+', encoding='utf-8')
            self.folder_list = self._get_all_folders()
            self.logger.info(local['LogA_GOF'] % (len(self.folder_list)))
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
                    LogFolderDir(self.cfg.directory, re_path_add,
                                 self.cfg.saveDepth, self.logger))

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
        """CopyClean the folder based on specified conditions."""
        self._checkstarted()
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
            cd, skd, acced = folder.cc_Scanfolder(tasks, markDepth)
            if acced and (cd > 0 or skd > 0):
                folder.all_cld = all(acced.values())
                if cd > 0:
                    self.logger.info(local['LogA_CCDone'] % (cd, folder.path))
                cced += cd
                skipped += skd
                all_cced = all_cced and folder.all_cld
        self.logger.info(local['LogA_CCSucc'] % (cced, self.cfg.cc_t / 60))
        if skipped > 0:
            self.logger.warning(local['LogA_CCSkip'] % skipped)
        if skipped > 0 or not all_cced:
            self.logger.warning(local['LogA_nAllCCed'])
        else:
            self.logger.info((local['LogA_AllCCed']) if cced > 0 else (
                local['LogA_CCZero']))

    def archive(self):
        self._checkstarted()
        if self.cfg.zip_qty <= 0 or self.cfg.zip_t <= 0:
            self.logger.warning(local['LogA_ArcDisale'])
            return
        self.logger.info(local['LogA_ArcStart'])
        count, i = 0, 0
        if self.folder_list:
            print(
                "7-Zip (a) 24.09 (x86) : Copyright (c) 1999-2024 Igor Pavlov : 2024-11-29"
            )
        for folder in self.folder_list:
            if count >= self.cfg.zip_qty:
                break
            self.logger.info(
                local['LogA_ArcCount'] %
                (count, self.cfg.zip_qty, i, len(self.folder_list)))
            result = folder.sevenzip(self.cfg.zip_t,
                                     " ".join(self.cfg.zipArgvs),
                                     self._flush_locker)
            i += 1
            if result == 1: count += 1
            elif result in (-1, -2):
                return result
        match count:
            case -1:
                self.logger.error(local['LogA_ArcStop'])
                raise CompressionError(local['LogA_ArcStop'])
            case -2:
                messagebox.showwarning("⚠︎", local['LogA_ConflictErr'])
                self.logger.error(local['LogA_ConflictErr'])
                raise LockConflictError(local['LogA_ConflictErr'])
            case 0:
                self.logger.info(local['LogA_ArcZero'])
            case archQTY:
                self.logger.info(local['LogA_ArcSucc'] % archQTY)

    def remove_empty(self, working_dir="", rel_path=None, depth=1):
        """
        Delete empty folders.

        Args:
            working_dir (str, optional): root folder input. Defaults to "".
            rel_path (list[str], optional): Should be [].
            i (int, optional): Should be 1.

        Returns:
            list[log_folder_dir]: _description_
        """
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
    try:
        with LogArchiveManager("machines.yaml", argv) as lam:
            lam.ccTasks()  # Start Clean
            lam.archive()  # Strat Zip process
            lam.remove_empty()  # Clean the empty folders caused by zip action.
    except LogManagerError as e:
        print(e)
