# src/core/archive_task.py
"""
压缩任务 - 使用7-Zip执行压缩
"""

import os
import re
import sys
import time
import shutil
import logging
import threading
import subprocess
from typing import List, Optional
from queue import Queue

from ..utils.animate import animate
from ..utils.module_translator import module_translation as m_tr


class ArchiveTask:
    """压缩任务类"""

    def __init__(self,
                 zip_opts: List[str],
                 new_name: str,
                 path: str,
                 target_path: str,
                 logger: logging.Logger,
                 delete: bool = True):
        """
        初始化压缩任务
        
        Args:
            zip_opts: 7-Zip参数
            new_name: 压缩包名称
            path: 源路径
            target_path: 目标路径
            logger: 日志记录器
            delete: 是否删除源文件
        """
        self.zip_opts = zip_opts
        self.new_name = new_name
        self.path = path
        self.target_path = target_path
        self.logger = logger
        self.delete = delete
        self.interrupted = False
        self.name_created = False
        self.new_path_name = ""
        self.new_path_name_type = ""
        self.executable_path = self._find_7zip()

    def _find_7zip(self) -> str:
        """
        查找7-Zip可执行文件
        
        Returns:
            str: 7-Zip路径
        """
        # 检查打包环境
        if getattr(sys, 'frozen', False):
            base = sys._MEIPASS
        else:
            base = os.path.abspath(".")

        # 检查内置7za
        bundled_7za = os.path.join(base, "Modules", "Sevenzip", "7z2409-extra",
                                   "7za.exe")
        if os.path.exists(bundled_7za):
            return bundled_7za

        # 检查系统7z
        system_paths = [
            r"C:\Program Files\7-Zip\7z.exe",
            r"C:\Program Files (x86)\7-Zip\7z.exe",
        ]

        for path in system_paths:
            if os.path.exists(path):
                return path

        return bundled_7za

    def create_zip_name(self):
        """创建压缩包名称"""
        new_name = f"{self.new_name}-{time.strftime('%y%m%d%H%M%S', time.localtime())}"
        self.new_path_name = os.path.join(self.target_path, new_name)

        # 确定压缩类型
        all_opts_str = " ".join(self.zip_opts)
        if "-t" in all_opts_str:
            match = re.search(r'-t(\S+)', all_opts_str)
            zip_type = match.group(1) if match else "7z"
        else:
            zip_type = "7z"

        self.new_path_name_type = f'{self.new_path_name}.{zip_type}'
        self.name_created = True

    def _safe_rename(self,
                     src: str,
                     dst: str,
                     max_retries: int = 5,
                     delay: int = 2) -> bool:
        """安全重命名"""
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
                    self.logger.warning(f"重命名尝试 {attempt + 1} 失败: {e}")
                    time.sleep(delay)
        self.logger.error(f"重命名失败 {src} -> {dst}")
        return False

    def _safe_remove(self,
                     path: str,
                     max_retries: int = 5,
                     delay: int = 2) -> bool:
        """安全删除"""
        for attempt in range(max_retries):
            try:
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path)
                return True
            except (OSError, PermissionError) as e:
                if attempt < max_retries - 1:
                    self.logger.warning(f"删除尝试 {attempt + 1} 失败: {e}")
                    time.sleep(delay)
        self.logger.error(f"删除失败 {path}")
        return False

    def _zip_core(self, cmd: str, msg_q: Queue, zipend: threading.Event):
        """
        压缩核心方法
        
        Args:
            cmd: 命令字符串
            msg_q: 消息队列
            zipend: 结束事件
        """
        zipreturn = [
            "7-Zip", "Scanning the drive:", "", "", "Creating archive:",
            "Add new data to archive:", "", "Files read from disk:",
            "Archive size:", "", "Everything is Ok", "WARNING:"
        ]

        try:
            process = subprocess.Popen(cmd,
                                       stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT,
                                       text=True,
                                       bufsize=1)

            for line in process.stdout:
                line = line.rstrip()
                if not line.replace(" ", ""):
                    continue

                # 解析输出
                state = -1
                for i, zret in enumerate(zipreturn):
                    if zret and line.startswith(zret):
                        state = i
                        break

                if state >= 0:
                    msg_q.put((state, line))
                else:
                    # 解析进度
                    if "%" in line and ("█" in line or ">" in line):
                        match = re.search(r'(\d+)%', line)
                        if match:
                            progress = int(match.group(1))
                            msg_q.put((6, line, progress))
                    else:
                        msg_q.put((-1, line))

            process.wait()
            msg_q.put((12, process.returncode))

        except Exception as e:
            self.logger.error(f"压缩进程错误: {e}")
            msg_q.put((12, -1))
        finally:
            zipend.set()

    def run(self) -> int:
        """
        执行压缩
        
        Returns:
            int: 0表示成功，其他表示错误码
        """
        if not self.name_created:
            self.create_zip_name()

        workpath = os.path.join(os.path.dirname(self.path), self.new_name)
        original_path = self.path
        renamed_successfully = False
        returncode = -1

        try:
            # 检查目标路径
            if os.path.exists(workpath):
                self.logger.error(local['ArchiveManager.LogF_tarExist'] % workpath)
                try:
                    if self._merge_folders(workpath, self.path):
                        self._safe_remove(workpath)
                except Exception as e:
                    self.logger.error(f"合并文件夹失败: {e}")
                    return -70

            # 重命名原始文件夹
            self.logger.info(f"重命名为 {workpath}")
            if not self._safe_rename(self.path, workpath):
                self.logger.error(f"重命名失败 {self.path}")
                return -71
            renamed_successfully = True

            # 创建文件列表
            list_txt = os.path.join(workpath, "Files List_by Yingest.txt")
            if os.path.exists(list_txt):
                self._safe_remove(list_txt)

            zip_txt = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {self.path} ==> {self.new_path_name_type}"
            try:
                with open(list_txt, 'w', encoding='utf-8') as f:
                    f.write(
                        f"Files List  _  by Yingest\n{zip_txt}\r\nZipped Items:\n"
                    )
                    f.write('\n'.join(os.listdir(workpath)))
            except Exception as e:
                self.logger.error(f"创建文件列表失败: {e}")
                return -72

            # 执行压缩
            cmd = f'"{self.executable_path}" a -bso1 -bsp1 -bse1 {" ".join(self.zip_opts)} "{self.new_path_name}" "{workpath}"'
            self.logger.debug(f"执行: {cmd}")

            zipend = threading.Event()
            msg_q = Queue()
            zip_thread = threading.Thread(target=self._zip_core,
                                          args=(cmd, msg_q, zipend))
            zip_thread.daemon = True
            ani = animate(25, 12)

            state, progress, msg, flash, disp = 0, 0, "", "", ""
            zip_thread.start()

            try:
                while True:
                    time.sleep(0.15)

                    if not msg_q.empty():
                        try:
                            data = msg_q.get(timeout=0.1)
                            if isinstance(data, tuple):
                                if len(data) == 2:
                                    state, msg = data
                                else:
                                    state, msg, progress = data
                            else:
                                state = -1
                                msg = data
                        except:
                            continue

                        if state >= 0:
                            print(flash + f"{msg}")
                            flash = ""
                        elif progress:
                            disp = ani.next1(progress) + ani.next2(
                            ) + f"| {ani.timetake()} {msg}"
                            print(flash + disp, end='')
                            flash = "\r" + len(disp) * " " + "\r"
                        elif state == 12:
                            returncode = msg
                    else:
                        if progress:
                            disp = ani.next1(progress) + ani.next2(
                            ) + f"| {ani.timetake()} {msg}"
                            print(flash + disp, end='')
                            flash = "\r" + len(disp) * " " + "\r"

                    if zipend.is_set() and msg_q.empty():
                        break

            except KeyboardInterrupt:
                self.interrupted = True
                self.logger.info("压缩被用户中断")
                zip_thread.join(timeout=3.0)
                return -99

            zip_thread.join()

            # 处理结果
            if returncode == 0:
                self.logger.info(f"[AR]  [Created] {self.new_path_name_type}")

                if self.delete:
                    print(
                        f"{time.strftime('[%H:%M:%S]', time.localtime())}  " +
                        local['ArchiveManager.LogF_DelStart'] % workpath)
                    if self._safe_remove(workpath):
                        self.logger.info(f"[AR]  [Deleted] {workpath}")
                    else:
                        self.logger.error(local['ArchiveManager.LogF_DelErr'] % workpath)
                        return -90
            else:
                self.logger.error(f"7-Zip返回错误码: {returncode}")
                return returncode

        except Exception as e:
            self.logger.error(f"压缩过程中出现意外错误: {e}")
            return -100

        finally:
            # 恢复原始文件夹
            if renamed_successfully and (returncode != 0 or self.interrupted
                                         or not self.delete):
                if os.path.exists(
                        workpath) and not os.path.exists(original_path):
                    self.logger.info(f"恢复原始文件夹: {original_path}")
                    try:
                        os.rename(workpath, original_path)
                        self.logger.info("文件夹恢复成功")
                    except Exception as e:
                        self.logger.error(f"恢复文件夹失败: {e}")

            if self.interrupted:
                self.logger.info("压缩任务被中断")
            elif returncode == 0:
                self.logger.info("压缩任务完成")
            else:
                self.logger.info(f"压缩任务结束，返回码: {returncode}")

            print()

        return returncode

    def _merge_folders(self, src: str, dst: str) -> bool:
        """合并文件夹"""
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
            self.logger.error(f"合并文件夹失败 {src} -> {dst}: {e}")
            return False
