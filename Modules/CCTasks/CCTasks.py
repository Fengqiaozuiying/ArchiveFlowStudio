# CCTasks.py 修复版本

######################################
#                                    #
#  AutoArchiveManager - By Yingest   #
#                                    #
#    The Core Class for CC Taskss    #
#                                    #
######################################

import os
import re
import time
import yaml
from pathlib import Path
import logging
import threading
import shutil
from queue import Queue
from datetime import datetime

try:
    from Modules.animate import animate
except ImportError:  # 回退./main.py时平行引用 __package__ 为 None
    from ..animate import animate

from .imageConverter import convert_image


class CCTasks:
    MARK_PATTERN = re.compile(r'CC Tasks(?:\[(.*?)\])?(?:_(\d+))?\.mark')

    def __init__(self, path: str, relative_path: list[str],
                 logger: logging.Logger):
        """CC Tasks Constructor

        Args:
            path (str): directory path for CC tasks
            relative_path (list[str]): list of relative paths to consider for CC tasks, used for mark file management and target path construction.
            logger (logging.Logger): logger for CC tasks, should be set with file_only handler to avoid duplicate log with main logger.
        """
        self.path = path
        self.relative = relative_path
        self.logger = logger
        self.ccd = 0
        self.skd = 0
        self.all_ccd = {}
        self.done = []
        self.history = []
        self.mark_path = ''
        self.markDir = ''
        self.msg_q = Queue()
        self.ccend = threading.Event()
        self.running = False  # 添加运行状态标志

    def _cc_check(self, tasks, path) -> bool:
        self.done = []
        self.history = []
        self.mark_path = ''
        self.markDir = ''
        pending_tasks = []
        path_obj = Path(path)
        self.markDir = path
        for file in path_obj.iterdir():
            if file.is_file():
                matches = self.MARK_PATTERN.match(file.name)
                if matches:
                    self.mark_path = str(file)
                    if matches.group(1) is None or matches.group(2) is None:
                        self.done = []
                    else:
                        newT = os.path.getmtime(self.markDir)
                        oldT = int(matches.group(2))
                        if abs(newT - oldT) < 2:
                            self.done = matches.group(1).split('-')
                    break
        for task in tasks:
            if task[0] not in self.done: pending_tasks.append(task)
        if pending_tasks and self.mark_path:
            try:
                with open(self.mark_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if content:  # 检查文件是否为空
                        mark = yaml.safe_load(content)
                        self.history = mark['history'] if mark and isinstance(
                            mark, dict) else []
                    else:
                        self.history = []
                        self.logger.warning(
                            f"Empty mark file: {self.mark_path}")
            except (KeyError, yaml.YAMLError, UnicodeDecodeError) as e:
                self.logger.error(
                    f"Error reading mark file {self.mark_path}: {str(e)}")
                # 备份损坏的文件
                if os.path.exists(self.mark_path):
                    backup_path = self.mark_path + '.bak'
                    try:
                        shutil.copy2(self.mark_path, backup_path)
                        self.logger.info(
                            f"Backed up corrupted mark file to: {backup_path}")
                    except:
                        pass
                self.history = []
        return pending_tasks

    def _update_mark_file(self) -> bool:
        try:
            if self.mark_path and os.path.exists(self.mark_path):
                if self.done:
                    try:
                        temp_path = os.path.join(self.markDir,
                                                 'CC Tasks_Saving.mark')
                        os.rename(self.mark_path, temp_path)
                        mtime = int(os.path.getmtime(self.markDir))
                        done_str = '-'.join(self.done) if self.done else ''
                        new_path = os.path.join(
                            self.markDir, f'CC Tasks[{done_str}]_{mtime}.mark')
                        os.rename(temp_path, new_path)
                        self.mark_path = new_path
                    except OSError as e:
                        self.logger.error(f"Error renaming file: {e}")
                        return False
            else:
                if self.done:
                    mtime = int(os.path.getmtime(self.markDir))
                    done_str = '-'.join(self.done) if self.done else ''
                    self.mark_path = os.path.join(
                        self.markDir, f'CC Tasks[{done_str}]_{mtime}.mark')
                else:
                    self.mark_path = os.path.join(self.markDir,
                                                  'CC Tasks.mark')

            # 确保目录存在
            os.makedirs(os.path.dirname(self.mark_path), exist_ok=True)

            # 写入YAML文件，使用更安全的设置
            with open(self.mark_path, 'w', encoding='utf-8') as f:
                mark = {'done': self.done, 'history': self.history}
                # 使用更安全的YAML转储选项
                yaml.dump(mark,
                          f,
                          default_flow_style=False,
                          allow_unicode=True,
                          encoding='utf-8')

            return True

        except Exception as e:
            self.logger.error(
                f"Error writing mark file {self.mark_path}: {str(e)}")
            return False

    def _cc_action(self, path: str, task: tuple[str, str, int, list[str], str],
                   target: str) -> bool:
        """copy or clean a file or folder."""
        action = task[1]
        argv = task[4]
        try:
            if action in ['cv']:
                if not path.lower().endswith(('.bin', '.bmp')):
                    self.logger.warning(
                        f"[CC] [SKIP] Not a .bin or .bmp file: {path}")
                    return False
                targetPath = path.replace('.bin', argv).split('\\')[-1]
                if os.path.isfile(path):
                    ret = convert_image(path, argv)
                    if ret == 0:
                        self._record_log(
                            f"[CC]  [Convert] {path} -> {targetPath}")
                        os.remove(path)
                        self._record_log(f"[CC]  [DEL] {path}")
                    else:
                        self._record_log(
                            f"[CC]  [ConvertFail] {path} to {targetPath}, return code: {ret}"
                        )
                    return True  #Function is only for dave disk space,So even if the conversion fails, to avoid infinite retry on unsupported files, Make it as done and Skip delete the original file.
                else:
                    return False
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
                if os.path.isfile(path): os.remove(path)
                else: shutil.rmtree(path)
                self._record_log(f"[CC]  [DEL] {path}")
                return True
        except Exception as e:
            self.logger.error(f"Error occur during {action}ing {path}: {e}")
            return False

    def _cc_lookup(
            self,
            tasks: list[tuple[str, str, int, list[str], str]],
            mark_level: int,
            re_ph: list[str] = None) -> tuple[int, int, dict[str, bool]]:
        """Clean the folder based on specified conditions."""
        if re_ph is None: re_ph = []
        current_time = int(time.time())
        # Create the current Folder Path
        ab_ph = os.path.join(self.path, *re_ph)

        # 检查目录是否存在
        if not os.path.exists(ab_ph):
            self.logger.warning(f"Directory does not exist: {ab_ph}")
            return 0, 0, {}

        if mark_level == 0:
            tasks = self._cc_check(tasks, ab_ph)
            for task in tasks:
                self.all_ccd[task[0]] = True  # Init for all tasks clean status
        if not tasks:
            return 0, 0, {}

        try:
            for file_name in os.listdir(ab_ph):
                file_abph = os.path.join(ab_ph, file_name)
                updt_tasks = []
                for task in tasks:
                    name, action, timing, match_str, argv = task
                    match_level = len(match_str)
                    if re.search(match_str[0], file_name):
                        if match_level == 1:
                            try:
                                file_time = int(os.stat(file_abph).st_mtime)
                            except OSError as e:
                                self.logger.error(
                                    f"Cannot stat file {file_abph}: {e}")
                                self.skd += 1
                                self.all_ccd[name] = False
                                continue

                            if current_time - file_time < timing:
                                self.all_ccd[name] = False
                                self.skd += 1
                                self._msg_put("SK", file_name)
                                continue
                            target_path = os.path.join(argv, *self.relative,
                                                       *re_ph, file_name)
                            if self._cc_action(file_abph, task, target_path):
                                self.ccd += 1
                                timestamp = time.strftime(
                                    '[%Y-%m-%d %H:%M:%S]  ', time.localtime())
                                self.history.append(
                                    f'{timestamp}[{name}]  [{action}]  {file_name}'
                                )
                                self._msg_put(action, file_name)
                            else:
                                self.skd += 1
                                self.all_ccd[name] = False
                                self._msg_put("X", file_name)
                        else:
                            updt_tasks.append(
                                (name, action, timing, match_str[1:], argv))
                if os.path.isdir(file_abph) and updt_tasks:
                    self._cc_lookup(updt_tasks, mark_level - 1,
                                    [*re_ph, file_name])
        except Exception as e:
            self.logger.error(f"Error during directory lookup {ab_ph}: {e}")

        if mark_level == 0:
            try:
                for key in self.all_ccd:
                    if self.all_ccd.get(key, False) and key not in self.done:
                        self.done.append(key)
                if not self._update_mark_file():
                    for key in self.all_ccd:
                        self.all_ccd[key] = False
                    self.logger.error("Failed to update mark file")
            except Exception as e:
                self.logger.error(f"Error writing the mark file: {e}")
                for key in self.all_ccd:
                    self.all_ccd[key] = False
        return

    def _record_log(self, msg: str):
        self.logger.info(msg, extra={"file_only": True})

    def _msg_put(self, act: str, msg: str) -> None:
        while not self.msg_q.empty():
            try:
                self.msg_q.get_nowait()
            except:
                break
        if len(msg) > 25: msg = ".." + msg[-25:]
        self.msg_q.put((act, msg))

    def _cc_main(self, tasks: list[tuple[str, str, int, list[str], str]],
                 mark_level: int) -> None:
        try:
            self.running = True
            self._cc_lookup(tasks, mark_level)
        except Exception as e:
            self.logger.error(f"Fatal error in CC main thread: {e}")
        finally:
            while not self.msg_q.empty():
                try:
                    self.msg_q.get_nowait()
                except:
                    break
            self.msg_q.put(("END", ""))
            self.ccend.set()
            self.running = False
        return

    def run(
        self,
        tasks: list[tuple[str, str, int, list[str], str]],
        mark_level: int,
    ) -> tuple[int, int, bool]:
        """Run the CC task in another Thread."""
        # 重置计数器
        self.ccd = 0
        self.skd = 0
        self.all_ccd = {}
        self.ccend.clear()
        self.running = False

        cc_thread = threading.Thread(target=self._cc_main,
                                     args=(tasks, mark_level))
        cc_thread.daemon = True
        ani = animate(25, 12)
        action, msg, flash, disp = "", "", "", ""

        cc_thread.start()
        try:
            while True:
                time.sleep(0.15)
                if not self.msg_q.empty():
                    try:
                        action, msg = self.msg_q.get(timeout=0.1)
                    except:
                        continue

                    if action == "END":
                        print(flash, end='')
                        break
                    else:
                        disp = f"{ani.next2()}| {self.ccd}|{self.skd} {ani.timetake()} [{action}] {msg}"
                        print(flash + disp, end='')
                        flash = "\r" + len(disp) * " " + "\r"
                else:
                    disp = f"{ani.next2()}| {self.ccd}|{self.skd} {ani.timetake()} [{action}] {msg}"
                    print(flash + disp, end='')
                    flash = "\r" + len(disp) * " " + "\r"

                if self.ccend.is_set() and self.msg_q.empty():
                    break

        except KeyboardInterrupt:
            self.logger.info("CC Tasks interrupted by user")
            print("\n\nInterrupted by user")
            return self.ccd, self.skd, False
        except Exception as e:
            self.logger.error(f"Error in run loop: {e}")
            return self.ccd, self.skd, False
        finally:
            # 确保线程结束
            cc_thread.join(timeout=2.0)
            # 最后打印一个换行
            print()

        return self.ccd, self.skd, True
