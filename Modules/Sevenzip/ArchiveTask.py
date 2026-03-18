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
        base = getattr(sys, "_MEIPASS", os.path.abspath("."))
        self.PATH_7ZA = os.path.join(base, "Modules", "Sevenzip",
                                     "7z2409-extra", "7za.exe")
        self.zip_Opts = " ".join(zip_Opts)
        self.new_name = new_name
        self.path = path
        if not os.path.exists(target_path):
            os.makedirs(target_path, exist_ok=True)
        self.target_path = target_path
        self.name_created = False
        self.zip_type = "7z" if "-t" not in self.zip_Opts else re.search(
            r'-t(\S+)', self.zip_Opts).group(1)
        self.delete = delete
        self.logger = logger
        self.interrupted = False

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
            # 7za cmd= exepath + switch + newzipname + oldPath
            # Please refer to https://documentation.help/7-Zip-18.0/index6.html for support.
            cmd = f'"{self.PATH_7ZA}" a -bso1 -bsp1 -bse1 {self.zip_Opts} "{self.new_path_name}" "{workpath}"'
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
                self.logger.error(f"7za returned error code: {returncode}")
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
    # 测试代码
    zip_opts = ['-t7z', '-mx5', '-mmt2']
    newname = "TestArchive"
    target_path = r"C:\Temp"
    file_path = r"C:\Temp\TestFolder"
    logger = logging.getLogger("TestLogger")

    # 配置日志
    logging.basicConfig(level=logging.INFO)

    # 创建测试文件夹
    if not os.path.exists(file_path):
        os.makedirs(file_path)
        with open(os.path.join(file_path, "test.txt"), "w") as f:
            f.write("Test content")

    # 执行压缩
    archive = ArchiveTask(zip_opts,
                          newname,
                          file_path,
                          target_path,
                          logger,
                          delete=True)
    result = archive.run()
    print(f"Result: {result}")
