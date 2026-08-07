# src/core/cc_tasks.py
"""
CC清理任务 - 清理、复制、转换文件
"""

import os
import re
import time
import yaml
import shutil
import logging
import threading
from pathlib import Path
from typing import List, Tuple, Dict, Any

from .image_converter import convert_image
from ..utils.animate import animate


class CCTasks:
    """CC清理任务类"""

    MARK_PATTERN = re.compile(r'CC Tasks(?:\[(.*?)\])?(?:_(\d+))?\.mark')

    def __init__(self, path: str, relative_path: List[str],
                 logger: logging.Logger):
        """
        初始化CC任务
        
        Args:
            path: 目录路径
            relative_path: 相对路径列表
            logger: 日志记录器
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
        self.msg_q = threading.Queue()
        self.ccend = threading.Event()
        self.running = False

    def _cc_check(self, tasks: List[Tuple], path: str) -> List[Tuple]:
        """
        检查CC任务状态
        
        Args:
            tasks: 任务列表
            path: 目录路径
            
        Returns:
            List[Tuple]: 待执行的任务列表
        """
        self.done = []
        self.history = []
        self.mark_path = ''
        self.markDir = path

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

        pending_tasks = []
        for task in tasks:
            if task[0] not in self.done:
                pending_tasks.append(task)

        if pending_tasks and self.mark_path:
            try:
                with open(self.mark_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if content:
                        mark = yaml.safe_load(content)
                        self.history = mark.get('history', []) if isinstance(
                            mark, dict) else []
                    else:
                        self.history = []
            except Exception as e:
                self.logger.error(f"读取标记文件失败 {self.mark_path}: {str(e)}")
                self.history = []

        return pending_tasks

    def _update_mark_file(self) -> bool:
        """更新标记文件"""
        try:
            if self.mark_path and os.path.exists(self.mark_path):
                if self.done:
                    temp_path = os.path.join(self.markDir,
                                             'CC Tasks_Saving.mark')
                    os.rename(self.mark_path, temp_path)
                    mtime = int(os.path.getmtime(self.markDir))
                    done_str = '-'.join(self.done) if self.done else ''
                    new_path = os.path.join(
                        self.markDir, f'CC Tasks[{done_str}]_{mtime}.mark')
                    os.rename(temp_path, new_path)
                    self.mark_path = new_path
            else:
                if self.done:
                    mtime = int(os.path.getmtime(self.markDir))
                    done_str = '-'.join(self.done) if self.done else ''
                    self.mark_path = os.path.join(
                        self.markDir, f'CC Tasks[{done_str}]_{mtime}.mark')
                else:
                    self.mark_path = os.path.join(self.markDir,
                                                  'CC Tasks.mark')

            os.makedirs(os.path.dirname(self.mark_path), exist_ok=True)

            with open(self.mark_path, 'w', encoding='utf-8') as f:
                mark = {'done': self.done, 'history': self.history}
                yaml.dump(mark,
                          f,
                          default_flow_style=False,
                          allow_unicode=True)

            return True

        except Exception as e:
            self.logger.error(f"写入标记文件失败 {self.mark_path}: {str(e)}")
            return False

    def _cc_action(self, path: str, task: Tuple, target: str) -> bool:
        """
        执行CC操作
        
        Args:
            path: 源路径
            task: 任务配置
            target: 目标路径
            
        Returns:
            bool: 是否成功
        """
        action = task[1]
        argv = task[4]

        try:
            if action == 'cv':  # 转换图像
                if not path.lower().endswith(('.bin', '.bmp')):
                    self.logger.warning(f"[CC] [SKIP] 非图像文件: {path}")
                    return False

                target_path = path.replace('.bin', argv).split('\\')[-1]
                if os.path.isfile(path):
                    ret = convert_image(path, argv)
                    if ret == 0:
                        self._record_log(
                            f"[CC]  [Convert] {path} -> {target_path}")
                        os.remove(path)
                        self._record_log(f"[CC]  [DEL] {path}")
                    else:
                        self._record_log(
                            f"[CC]  [ConvertFail] {path} -> {target_path}, code: {ret}"
                        )
                    return True
                return False

            if action in ['co', 'cc']:  # 复制
                if os.path.isfile(path):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.copyfile(path, target)
                else:
                    shutil.copytree(path, target, dirs_exist_ok=True)
                self._record_log(f"[CC]  [COPY] {path} -> {target}")
                return True

            if action in ['cl', 'cc']:  # 删除
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path)
                self._record_log(f"[CC]  [DEL] {path}")
                return True

        except Exception as e:
            self.logger.error(f"执行 {action} 时出错 {path}: {e}")
            return False

    def _cc_lookup(self,
                   tasks: List[Tuple],
                   mark_level: int,
                   re_ph: List[str] = None):
        """
        递归查找并处理文件
        
        Args:
            tasks: 任务列表
            mark_level: 标记级别
            re_ph: 相对路径
        """
        if re_ph is None:
            re_ph = []

        current_time = int(time.time())
        ab_ph = os.path.join(self.path, *re_ph)

        if not os.path.exists(ab_ph):
            self.logger.warning(f"目录不存在: {ab_ph}")
            return

        if mark_level == 0:
            tasks = self._cc_check(tasks, ab_ph)
            for task in tasks:
                self.all_ccd[task[0]] = True

        if not tasks:
            return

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
                                self.logger.error(f"无法获取文件状态 {file_abph}: {e}")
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
            self.logger.error(f"遍历目录时出错 {ab_ph}: {e}")

        if mark_level == 0:
            try:
                for key in self.all_ccd:
                    if self.all_ccd.get(key, False) and key not in self.done:
                        self.done.append(key)
                if not self._update_mark_file():
                    for key in self.all_ccd:
                        self.all_ccd[key] = False
                    self.logger.error("更新标记文件失败")
            except Exception as e:
                self.logger.error(f"写入标记文件时出错: {e}")
                for key in self.all_ccd:
                    self.all_ccd[key] = False

    def _record_log(self, msg: str):
        """记录日志"""
        self.logger.info(msg, extra={"file_only": True})

    def _msg_put(self, act: str, msg: str):
        """发送消息到队列"""
        while not self.msg_q.empty():
            try:
                self.msg_q.get_nowait()
            except:
                break

        if len(msg) > 25:
            msg = ".." + msg[-25:]
        self.msg_q.put((act, msg))

    def _cc_main(self, tasks: List[Tuple], mark_level: int):
        """CC任务主线程"""
        try:
            self.running = True
            self._cc_lookup(tasks, mark_level)
        except Exception as e:
            self.logger.error(f"CC主线程错误: {e}")
        finally:
            while not self.msg_q.empty():
                try:
                    self.msg_q.get_nowait()
                except:
                    break
            self.msg_q.put(("END", ""))
            self.ccend.set()
            self.running = False

    def run(self, tasks: List[Tuple],
            mark_level: int) -> Tuple[int, int, bool]:
        """
        运行CC任务
        
        Args:
            tasks: 任务列表
            mark_level: 标记级别
            
        Returns:
            Tuple[int, int, bool]: (处理数, 跳过数, 是否成功)
        """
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
            self.logger.info("CC任务被用户中断")
            print("\n\n用户中断")
            return self.ccd, self.skd, False
        except Exception as e:
            self.logger.error(f"运行循环错误: {e}")
            return self.ccd, self.skd, False
        finally:
            cc_thread.join(timeout=2.0)
            print()

        return self.ccd, self.skd, True
