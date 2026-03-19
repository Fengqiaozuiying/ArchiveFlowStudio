######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
#    The Core Class for ZIPTaskss    #
#                                    #
######################################

import re
import os
import sys
import shutil
import time
import threading
import logging
from queue import Queue
from subprocess import Popen, PIPE
import winreg  # 用于读取注册表

try:
    from Modules.animate import animate
except ImportError:  # 回退./main.py时平行引用 __package__ 为 None
    from ..animate import animate

try:
    from Modules.simple_localization import local
except ImportError:  # 回退./main.py时平行引用 __package__ 为 None
    from ..simple_localization import local


class ArchiveTask:
    """ArchiveTask class for handling archive operations with proper error recovery."""

    # === 类变量（所有实例共享，只初始化一次）===
    _initialized = False  # 是否已初始化
    _executable_path = None  # 7zip可执行文件路径
    _is_7z = False  # 是否为完整版7z.exe
    _lock = threading.Lock()  # 线程锁，防止多线程重复初始化

    # 7z.exe特定的优化参数（仅在检测到时添加）
    _PERFORMANCE_OPTS = ['-m0=LZMA2']  # LZMA2算法提供更好的多线程性能

    @classmethod
    def _initialize_class(cls, logger=None):
        """类级别的一次性初始化，检测系统7z.exe"""
        with cls._lock:  # 确保线程安全
            if cls._initialized:
                return

            # 创建临时logger用于初始化日志
            if logger is None:
                logger = logging.getLogger("ArchiveTask_Init")
                if not logger.handlers:
                    logger.addHandler(logging.NullHandler())

            base = getattr(sys, "_MEIPASS", os.path.abspath("."))
            bundled_7za = os.path.join(base, "Modules", "Sevenzip",
                                       "7z2409-extra", "7za.exe")

            # 检测系统是否安装了7z.exe
            system_7z_path = cls._detect_system_7z()

            if system_7z_path:
                cls._executable_path = system_7z_path
                cls._is_7z = True
                logger.info(
                    f"[Class Init] Using system 7z.exe: {system_7z_path}")
            else:
                cls._executable_path = bundled_7za
                cls._is_7z = False
                logger.info(
                    f"[Class Init] Using bundled 7za.exe: {bundled_7za}")

            cls._initialized = True

    @classmethod
    def _detect_system_7z(cls) -> str | None:
        """检测系统是否安装了7z.exe，返回路径或None（类方法）"""

        # 常见安装路径
        system_paths = [
            r"C:\Program Files\7-Zip\7z.exe",
            r"C:\Program Files (x86)\7-Zip\7z.exe",
        ]

        # 尝试从注册表读取
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\7-Zip") as key:
                install_dir = winreg.QueryValueEx(key, "Path")[0]
                system_paths.insert(0, os.path.join(install_dir, "7z.exe"))
        except (FileNotFoundError, WindowsError):
            pass

        # 检查路径是否存在
        for path in system_paths:
            if os.path.exists(path):
                return path

        return None

    @classmethod
    def _convert_params_for_7z(cls,
                               params: list[str],
                               logger=None) -> list[str]:
        """将7za格式的参数转换为7z.exe兼容格式（类方法）
        
        Args:
            params: 原始参数列表
            logger: 可选的logger实例
        
        Returns:
            转换后的参数列表
        """
        if logger is None:
            logger = logging.getLogger("ArchiveTask_Convert")

        optimized = []
        skipped_params = []

        for param in params:
            if not param.startswith('-'):
                # 非参数选项（如文件名）直接保留
                optimized.append(param)
                continue

            # 转换已知的参数格式
            if param.startswith('-mmt'):
                if param == '-mmt':
                    # 无参数的情况：-mmt -> -mmt=on
                    optimized.append('-mmt=on')
                else:
                    value = param[4:]
                    if value.isdigit():
                        optimized.append(f'-mmt={value}')
                    else:
                        logger.warning(
                            f"Skipping invalid -mmt parameter: {param}")
                        skipped_params.append(param)

            elif param.startswith('-mx'):
                # -mx5 -> -mx=5
                value = param[3:]
                if value.isdigit() and 0 <= int(value) <= 9:
                    optimized.append(f'-mx={value}')
                else:
                    logger.warning(f"Skipping invalid -mx parameter: {param}")
                    skipped_params.append(param)

            elif param.startswith('-md'):
                # -md32m -> -md=32m
                value = param[3:]
                # 验证格式：数字+单位(m/k/g)
                if re.match(r'^\d+[mMkKgG]?$', value):
                    optimized.append(f'-md={value}')
                else:
                    logger.warning(f"Skipping invalid -md parameter: {param}")
                    skipped_params.append(param)

            elif param.startswith('-mfb'):
                # -mfb273 -> -mfb=273
                value = param[4:]
                if value.isdigit():
                    optimized.append(f'-mfb={value}')
                else:
                    logger.warning(f"Skipping invalid -mfb parameter: {param}")
                    skipped_params.append(param)

            elif param.startswith('-t'):
                # 格式类型参数保持不变
                optimized.append(param)

            elif param.startswith('-m0=') or param.startswith(
                    '-ms') or param.startswith('-mf'):
                # 这些格式7z.exe和7za.exe都兼容，直接保留
                optimized.append(param)

            else:
                logger.warning(
                    f"Skipping unknown parameter not supported by 7z.exe: {param}"
                )
                skipped_params.append(param)

        # 如果有跳过的参数，记录汇总信息
        if skipped_params:
            logger.debug(
                f"Skipped {len(skipped_params)} parameters: {skipped_params}")

        # 添加性能优化参数
        for opt in cls._PERFORMANCE_OPTS:
            opt_type = opt.split('=')[0]
            if not any(o.startswith(opt_type) for o in optimized):
                optimized.append(opt)
                logger.debug(f"Added performance optimization: {opt}")

        return optimized

    def __init__(self,
                 zip_Opts: list[str],
                 new_name: str,
                 path: str,
                 target_path: str,
                 logger: logging.Logger,
                 delete: bool = True):
        """ArchiveTask constructor.

        Args:
            zip_Opts (list[str]): Zip Options for 7za, e.g. ['-t7z', '-mx5', '-mmt2']
            new_name (str): archive name without extension, e.g. 'LogsArchive'
            path (str): Origin Folders to be archived
            target_path (str): Target path for the archive
            logger (logging.Logger): Logger instance for logging messages
            delete (bool): Whether to delete original files after archiving, Defaults to True
        """
        # 先设置基本属性
        self.new_name = new_name
        self.path = path
        self.target_path = target_path
        self.logger = logger
        self.delete = delete
        self.interrupted = False
        self.name_created = False

        # === 类级别初始化（只执行一次）===
        self.__class__._initialize_class(logger)

        # 使用类变量
        self.executable_path = self.__class__._executable_path
        self.is_7z = self.__class__._is_7z

        # 处理参数
        if self.is_7z:
            # 使用7z.exe时，转换参数格式
            self.zip_Opts = self.__class__._convert_params_for_7z(
                zip_Opts, logger)
            self.logger.debug(
                f"Using system 7z.exe (cached): {self.executable_path}")
            self.logger.debug(f"Converted options: {' '.join(self.zip_Opts)}")
        else:
            self.zip_Opts = zip_Opts  # 保持原样
            self.logger.debug(
                f"Using bundled 7za.exe (cached): {self.executable_path}")

        # 确定压缩类型
        all_opts_str = " ".join(self.zip_Opts)
        if "-t" not in all_opts_str:
            self.zip_type = "7z"
        else:
            match = re.search(r'-t(\S+)', all_opts_str)
            self.zip_type = match.group(1) if match else "7z"

    def create_zip_name(self):
        """Create a new name for the archive."""
        new_name = f"{self.new_name}-{time.strftime('%y%m%d%H%M%S', time.localtime())}"
        self.new_path_name = os.path.join(self.target_path, new_name)
        self.new_path_name_type = f'{self.new_path_name}.{self.zip_type}'
        self.name_created = True

    def _szipcore(self, cmd: str, msg_q: Queue, zipend: threading.Event):
        """Core 7zip execution with output parsing."""
        total, status = "", ""
        state, progress, msg, extra = -1, -1, "", ""
        #-- Please refer to Ziplog.txt for 7Zip Output
        pattern1 = re.compile(
            r'^(?!Add new data to archive:)(\d+) folders, (\d+) files, (\d+) bytes \((\d+) [KMGT]iB\)'
        )
        pattern2 = re.compile(r"M?%?\s+\d*\s*(Scan|Removing|\+)\s+")
        zipreturn = [
            "7-Zip", "Scanning the drive:", "state2", "state3",
            "Creating archive:", "Add new data to archive:", "state6",
            "Files read from disk:", "Archive size:", "state9",
            "Everything is Ok", "WARNING:"
        ]
        i, found = 0, False

        try:
            with Popen(cmd, stdout=PIPE, bufsize=1,
                       universal_newlines=True) as ret:
                for line in ret.stdout:
                    li = line.rstrip()
                    if not li.replace(" ", ""):
                        continue

                    i, found = 0, False
                    for zret in zipreturn:
                        if li.startswith(zret):
                            found = True
                            state, msg, extra = (i, zret, li[len(zret):])
                            if state == 5:
                                mat = re.search(r'(\d+)\s+files', li)
                                if mat:
                                    total = str(mat.group(1))
                            break
                        i += 1

                    if not found:
                        if state == 11:
                            state, msg = (-1, li)
                        elif pattern1.search(li):
                            state, msg, extra = (3, "", li)
                        elif li == "  0%":
                            state = 6
                            progress = 0
                            status = f" {0:0{len(total)}d}/{total}[{0:02d}%] "
                            msg = f"{status}"
                            extra = ""
                        elif pattern2.search(li):
                            out = [s for s in li.split(" ") if s.strip()]
                            filename = (out[-1]).split("\\")[-1]
                            if len(filename) > 25:
                                filename = ".." + filename[-25:]

                            match pattern2.search(li).group(1):
                                case "+":
                                    state = 6
                                    progress = int(out[0][:-1])
                                    matches = re.search(r"%\s+(\d+)\s*\+", li)
                                    done = (int(matches.group(1))
                                            if matches else 0)
                                    msg = f" {done:0{len(total)}d}/{total}[{progress:02d}%] "
                                    extra = " + " + filename
                                case others:  # Scan, Removing
                                    state = 2 if others == "Scan" else 9
                                    progress = -1
                                    matches = re.search(
                                        r"M\s+(\d+)\s*Scan" if state == 2 else
                                        r"M\s+(\d+)\s*Removing", li)
                                    done = (int(matches.group(1))
                                            if matches else 0)
                                    msg = f"{out[0]}/{done}  "
                                    extra = f"{others[0]} {filename}"
                        else:
                            continue

                    msg_q.put((state, progress, msg, extra))

        except Exception as e:
            self.logger.error(f"Error in 7zip subprocess: {e}")
            msg_q.put((12, -1, "", ""))  # 传递错误代码
        finally:
            msg_q.put(
                (12, ret.returncode if 'ret' in locals() else -1, "", ""))
            while not msg_q.empty():
                time.sleep(0.5)
            zipend.set()

        return

    def _safe_rename(self,
                     src: str,
                     dst: str,
                     max_retries: int = 5,
                     delay: int = 2) -> bool:
        """Safely rename a file/folder with retries."""
        for attempt in range(max_retries):
            try:
                if os.path.exists(dst):
                    if os.path.isdir(dst):
                        shutil.rmtree(dst)
                    else:
                        os.remove(dst)
                os.rename(src, dst)
                return True
            except (OSError, PermissionError) as e:
                if attempt < max_retries - 1:
                    self.logger.warning(
                        f"Rename attempt {attempt + 1} failed: {e}, retrying in {delay}s"
                    )
                    time.sleep(delay)
                else:
                    self.logger.error(
                        f"Failed to rename {src} to {dst} after {max_retries} attempts"
                    )
        return False

    def _safe_remove(self,
                     path: str,
                     max_retries: int = 5,
                     delay: int = 2) -> bool:
        """Safely remove a file/folder with retries."""
        for attempt in range(max_retries):
            try:
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path, ignore_errors=False)
                return True
            except (OSError, PermissionError) as e:
                if attempt < max_retries - 1:
                    self.logger.warning(
                        f"Remove attempt {attempt + 1} failed: {e}, retrying in {delay}s"
                    )
                    time.sleep(delay)
                else:
                    self.logger.error(
                        f"Failed to remove {path} after {max_retries} attempts"
                    )
        return False

    def _merge_folders(self, src: str, dst: str) -> bool:
        """Merge source folder into destination folder."""
        try:
            if not os.path.exists(dst):
                os.makedirs(dst, exist_ok=True)

            for entry in os.listdir(src):
                src_entry = os.path.join(src, entry)
                dst_entry = os.path.join(dst, entry)

                if os.path.exists(dst_entry):
                    if os.path.isdir(src_entry):
                        if not self._merge_folders(src_entry, dst_entry):
                            return False
                    else:
                        os.replace(src_entry, dst_entry)
                else:
                    shutil.move(src_entry, dst_entry)

            return True
        except Exception as e:
            self.logger.error(f"Failed to merge {src} into {dst}: {e}")
            return False

    def run(self):
        """Run the Archive with proper error handling and recovery."""
        if not self.name_created:
            self.create_zip_name()

        workpath = os.path.join(os.path.dirname(self.path), self.new_name)
        original_path = self.path
        renamed_successfully = False
        returncode = -1
        alt = None

        try:
            # === 1. 准备工作：检查目标路径 ===
            if os.path.exists(workpath):
                self.logger.error(local['LogF_tarExist'] % workpath)
                try:
                    # 尝试合并现有文件夹
                    if self._merge_folders(workpath, self.path):
                        self._safe_remove(workpath)
                        self.logger.info(
                            f"Successfully merged {workpath} into {self.path}")
                    else:
                        return -70
                except Exception as e:
                    self.logger.error(local['LogF_MergeFail'] %
                                      (workpath, self.path) + f"{e}")
                    return -70

            # === 2. 重命名原始文件夹 ===
            self.logger.info(f"Renaming to {workpath}")
            if not self._safe_rename(self.path, workpath):
                self.logger.error(local['LogF_renameErr'] % self.path)
                return -71
            renamed_successfully = True

            # === 3. 创建文件列表 ===
            list_txt = os.path.join(workpath, "Files List_by Yingest.txt")
            if os.path.exists(list_txt):
                self._safe_remove(list_txt)

            zip_txt = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {self.path} ==> {self.new_path_name_type}"
            try:
                with open(list_txt, 'w', encoding='utf-8') as fs:
                    fs.write(
                        f"Files List  _  by Yingest\n{zip_txt}\r\nZipped Items:\n"
                        + '\n'.join(os.listdir(workpath)))
                alt = open(list_txt, 'r')
            except Exception as e:
                self.logger.error(f"Failed to create file list: {e}")
                return -72

            # === 4. 执行压缩 ===
            # 7za/cmd= exepath + switch + newzipname + oldPath
            cmd = f'"{self.executable_path}" a -bso1 -bsp1 -bse1 {" ".join(self.zip_Opts)} "{self.new_path_name}" "{workpath}"'
            self.logger.debug(f"Executing: {cmd}")

            zipend = threading.Event()
            msg_q = Queue()
            zip_thread = threading.Thread(target=self._szipcore,
                                          args=(cmd, msg_q, zipend))
            zip_thread.daemon = True
            ani = animate(25, 12)
            state, laststate, progress, msg, extra = 0, 0, 0, "", ""
            flash, disp = "", ""

            zip_thread.start()

            try:
                while True:
                    time.sleep(0.15)
                    timestamp = time.strftime("[%H:%M:%S]", time.localtime())

                    if not msg_q.empty():
                        try:
                            state, progress, msg, extra = msg_q.get(
                                timeout=0.1)
                        except:
                            continue

                        match state:
                            case 0:
                                pass
                            case 1 | 3 | 4 | 5 | 7 | 8 | 10:
                                print(flash + f"{timestamp}  {msg}{extra}")
                                flash = ""
                            case 2 | 6 | 9:
                                disp = ani.next1(progress) + ani.next2(
                                ) + "|" + msg + ani.timetake() + extra
                                print(flash + disp, end='')
                                flash = "\r" + len(disp) * " " + "\r"
                            case 12:
                                returncode = progress

                        laststate = state
                        if laststate + 1 == state:
                            ani.reset()

                    elif state in [2, 6, 9]:
                        disp = ani.next1(progress) + ani.next2(
                        ) + "|" + msg + ani.timetake() + extra
                        print(flash + disp, end='')
                        flash = "\r" + len(disp) * " " + "\r"

                    laststate = state

                    if zipend.is_set() and msg_q.empty():
                        break

            except KeyboardInterrupt:
                # 用户按下 Ctrl+C
                self.interrupted = True
                self.logger.info("Archive task interrupted by user")
                # 给压缩线程一点时间清理
                zip_thread.join(timeout=3.0)
                return -99

            finally:
                # 确保压缩线程结束
                if zip_thread.is_alive():
                    zip_thread.join(timeout=2.0)
                if alt:
                    alt.close()

            zip_thread.join()

            # === 5. 处理压缩结果 ===
            if returncode == 0:
                self.logger.info(
                    f"Archive created successfully: {self.new_path_name_type}")

                if self.delete:
                    timestamp = time.strftime("[%H:%M:%S]", time.localtime())
                    print(f"{timestamp}  " + local['LogF_DelStart'] % workpath)

                    if self._safe_remove(workpath):
                        timestamp = time.strftime("[%H:%M:%S]",
                                                  time.localtime())
                        print(f"{timestamp}  " +
                              local['LogF_DelSuccess'] % workpath)
                    else:
                        self.logger.error(local['LogF_DelErr'] % workpath)
                        return -90
            else:
                self.logger.error(f"7-Zip returned error code: {returncode}")
                # 压缩失败，保留原始文件
                return returncode

        except Exception as e:
            self.logger.error(f"Unexpected error during archive: {e}")
            return -100

        finally:
            # === 6. 最终的清理和恢复 ===
            if renamed_successfully:
                # 检查是否需要恢复文件夹
                should_restore = (
                    returncode != 0 or  # 压缩失败
                    self.interrupted or  # 被中断
                    (returncode == 0 and not self.delete)  # 压缩成功但保留原始文件
                )

                if should_restore and os.path.exists(
                        workpath) and not os.path.exists(original_path):
                    self.logger.info(
                        f"Restoring original folder: {original_path}")

                    # 尝试恢复原始文件夹
                    retry_count = 0
                    while retry_count < 5:
                        try:
                            os.rename(workpath, original_path)
                            self.logger.info("Folder restored successfully")
                            break
                        except Exception as e:
                            retry_count += 1
                            if retry_count < 5:
                                self.logger.warning(
                                    f"Restore attempt {retry_count} failed: {e}, retrying..."
                                )
                                time.sleep(2)
                            else:
                                self.logger.error(
                                    f"Failed to restore folder after 5 attempts. Manual intervention needed: {workpath}"
                                )

                # 清理可能残留的文件
                elif returncode == 0 and self.delete:
                    # 压缩成功且已删除，确保workpath被清理
                    if os.path.exists(workpath):
                        self._safe_remove(workpath)
            # 记录最终状态
            if self.interrupted:
                self.logger.info("Archive task was interrupted")
            elif returncode == 0:
                self.logger.info("Archive task completed successfully")
            else:
                self.logger.info(
                    f"Archive task completed with return code: {returncode}")
            # 打印最终的换行
            print()

        return returncode


if __name__ == "__main__":
    # 测试代码 - 创建多个实例验证只初始化一次
    import logging

    # 配置日志
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("TestLogger")

    # 模拟多个文件需要压缩
    test_files = [
        (r"C:\Temp\TestFolder1", "Test1"),
        (r"C:\Temp\TestFolder2", "Test2"),
        (r"C:\Temp\TestFolder3", "Test3"),
    ]

    zip_opts = ['-t7z', '-mx5', '-mmt2']
    target_path = r"C:\Temp\Archives"

    # 创建多个实例 - 初始化只会发生一次
    archives = []
    for path, name in test_files:
        archive = ArchiveTask(zip_opts,
                              name,
                              path,
                              target_path,
                              logger,
                              delete=True)
        archives.append(archive)
        # 注意：日志中只会看到一次初始化信息

    print(f"Created {len(archives)} archive tasks with shared configuration")
