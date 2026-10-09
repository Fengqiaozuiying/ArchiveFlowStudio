"""复制、删除和剪切模块的元数据。"""

import os
import re
import time
import yaml
import shutil
import logging
import threading
from pathlib import Path
from typing import List, Tuple, Dict, Any

from ..image_converter import convert_image
from ...utils.animate import animate

from .module_api import ModuleDefinition, SettingDefinition
from ..archive_manager import LogFolderDir, LogArchiveManager
from ...utils.localization import local


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    cc_t = int(settings.get("time_threshold", 10))
    if cc_t < 0:
        manager.logger.info(local['CC_Disabled_Time'])
        return

    if manager._check_interrupted():
        manager.logger.info("file_CDC任务被中断")
        return

    cc_tasks_def = settings.get("cc_tasks") or {"Tasks": [], "markDepth": 0}
    raw_tasks = cc_tasks_def.get("Tasks") or []
    mark_depth = int(cc_tasks_def.get("markDepth", 0))

    prepared_tasks = []
    for task in raw_tasks:
        name = task.get('name', '') if isinstance(task, dict) else ''
        if name.startswith('-'):
            manager.logger.info(local['CC_Config_Disabled'] % name[1:])
            continue
        threshold = cc_t if cc_t > 0 else task.get('remaining', 0)
        prepared_tasks.append([
            name,
            task.get('action', ''), threshold,
            task.get('matchs', []),
            task.get('argv', '')
        ])

    if not prepared_tasks:
        manager.logger.info(local['CC_Config_Empty'])
        return
    manager.logger.info(local['CC_Config_Loaded'] % len(prepared_tasks))
    cc = CCTasks(folder.orig_path, folder.relative_path, manager.logger)
    ccd, skd, all_ok = cc.run(prepared_tasks, mark_depth)

    cc_count = ccd
    sk_count = skd
    all_done = all_ok
    all_ccd = getattr(cc, 'all_ccd', {})

    if cc.all_ccd and (cc_count > 0 or sk_count > 0):
        folder.all_cld = all(cc.all_ccd.values())
        manager.logger.info(local['CC_Done'] % (cc_count, folder.orig_path))

    if folder.all_cld:
        change_T = os.path.getmtime(folder.orig_path)
        mark_path = os.path.join(folder.orig_path, 'CC TimeStamp.txt')
        try:
            with open(mark_path, 'w') as f:
                f.write(str(change_T))
        except Exception as e:
            manager.logger.error(f"写入时间戳失败: {str(e)}")

    if sk_count > 0:
        manager.logger.warning(local['CC_Skip'] % sk_count)
    if sk_count > 0 or not all_done:
        manager.logger.warning(local['CC_NotAllDone'])
    else:
        manager.logger.info(local['CC_AllDone'] if cc_count >
                            0 else local['CC_Zero'])


MODULE = ModuleDefinition(
    name="file_CDC",
    display_name="复制 / 删除 / 剪切",
    description="按匹配规则处理文件或文件夹。",
    settings=[
        SettingDefinition("time_threshold", "全局存在时长阈值", "integer", 10),
        SettingDefinition(
            "cc_tasks",
            "CC 任务配置",
            "object",
            default={
                "Tasks": [],
                "markDepth": 0
            },
            schema=[
                SettingDefinition("markDepth", "完成标志深度 / markDepth", "integer",
                                  0),
                SettingDefinition(
                    "Tasks",
                    "CC 任务列表",
                    "list",
                    default=[],
                    item_label="任务",
                    add_label="+ 添加 CC 任务",
                    schema=[
                        SettingDefinition("name",
                                          "任务名称",
                                          "string",
                                          "",
                                          description="以 '-' 开头可禁用该任务"),
                        SettingDefinition(
                            "action",
                            "执行操作",
                            "choice",
                            "co",
                            choices=["co", "cl", "cc"],
                            description="co=复制, cl=剪切, cc=复制+校验"),
                        SettingDefinition(
                            "remaining",
                            "文件存在时长阈值 (秒)",
                            "integer",
                            0,
                            description="0 = 使用全局 time_threshold"),
                        SettingDefinition("matchs",
                                          "正则匹配数组",
                                          "list",
                                          default=[],
                                          description="留空则匹配所有文件; 支持正则"),
                        SettingDefinition("argv",
                                          "额外参数",
                                          "string",
                                          "",
                                          description="可选，传递给动作的额外参数"),
                    ]),
            ]),
    ],
    execute=execute,
    order=10,
    version="2.0",
)


class CCTasks:
    """CC清理任务类"""

    MARK_PATTERN = re.compile(r'CC Tasks(?:\[(.*?)\])?(?:_(\d+))?\.mark')

    def __init__(self, path: str, relative_path: List[str],
                 logger: logging.Logger):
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
        action = task[1]
        argv = task[4]

        try:
            if action == 'cv':
                if not path.lower().endswith(('.bin', '.bmp')):
                    self.logger.warning(f"[CC] [SKIP] 非图像文件: {path}")
                    return False

                target_path = os.path.basename(
                    path.replace('.bin', argv).replace('.bmp', argv))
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

            if action in ['co', 'cc']:
                if os.path.isfile(path):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.copyfile(path, target)
                else:
                    shutil.copytree(path, target, dirs_exist_ok=True)
                self._record_log(f"[CC]  [COPY] {path} -> {target}")
                return True

            if action in ['cl']:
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
        self.logger.info(msg, extra={"file_only": True})

    def _msg_put(self, act: str, msg: str):
        while not self.msg_q.empty():
            try:
                self.msg_q.get_nowait()
            except Exception:
                break

        if len(msg) > 25:
            msg = ".." + msg[-25:]
        self.msg_q.put((act, msg))

    def _cc_main(self, tasks: List[Tuple], mark_level: int):
        try:
            self.running = True
            self._cc_lookup(tasks, mark_level)
        except Exception as e:
            self.logger.error(f"CC主线程错误: {e}")
        finally:
            while not self.msg_q.empty():
                try:
                    self.msg_q.get_nowait()
                except Exception:
                    break
            self.msg_q.put(("END", ""))
            self.ccend.set()
            self.running = False

    def run(self, tasks: List[Tuple],
            mark_level: int) -> Tuple[int, int, bool]:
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
                    except Exception:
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
