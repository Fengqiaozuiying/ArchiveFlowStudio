"""Shared execution flow for file-oriented processing modules."""

import json
import math
import os
import re
import shutil
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from .module_api import SettingDefinition, ValidationError
from ..module_context import ModuleContext
from ..control_event import ControlEvent
from ..errors import ArchiveInterruptedError

BASE_MODULE_TRANSLATIONS = {
    "Action_Error": "执行 [%s] %s操作失败: %s",
    "Action_Retry_Attempt": "操作失败，第",
    "AllDone": "所有文件处理完成",
    "Convert_Failed": "转换失败",
    "Delete_On_Failure_Failed": "重试失败后删除源文件失败",
    "Dir_Bracket": "（目录：",
    "Dir_Traverse_Failed": "目录遍历失败",
    "Done": "已处理 %d 个文件，目录: %s",
    "Failure_Notification_Message": "%s 失败：%s",
    "Failure_Notification_Title": "(override)",
    "Failure_Subject": "(override)",
    "File_Bracket": "（文件：",
    "Force_Mark_Success": "已按设置强制将 %s 标记为成功。",
    "Hash_Check_Failed": "复制后的哈希校验失败",
    "Interrupted": "处理被键盘中断",
    "Invalid_Action": "无效操作",
    "InvidPath": "无效目录: %s",
    "Keyboard_Interrupt": "收到键盘中断信号，程序终止！",
    "Lookup_Error": "遍历目录时出错 %s: %s",
    "No_Error_Detail": "未提供错误详情",
    "No_Tasks_Configured": "没有可执行任务",
    "NotAllDone": "部分文件未处理完成",
    "Not_A_File": "不是文件",
    "Not_Image_File": "不是图片文件",
    "Notification_Unavailable": "系统托盘不可用，无法显示 Windows 通知。",
    "Notify_Failed": "发送 Windows 通知失败",
    "OSError": "无法获取文件状态 %s: %s",
    "Parallel_Failed": "并行处理失败",
    "Process_Exception": "处理异常",
    "Read_File_Info_Failed": "读取文件信息失败",
    "Read_Mark_Failed": "读取标记文件失败",
    "Retry_X_Times_Still_Failed": "，重试 {0} 次仍失败",
    "Runtime_Error": "运行错误",
    "Seconds_Retry_Later": "秒后重试",
    "Skip": "跳过 %d 个文件",
    "Start": "(override)",
    "Symlink_Skip": "跳过符号链接或越界路径: %s",
    "Task_Disabled": "(override)",
    "Task_Interrupt": "(override)",
    "Tasks_Start": "(override)",
    "Time_Condition_Not_Met_Full": "前置时间条件未满足：文件 {file_name}",
    "Times": "次尝试",
    "Update_Mark_File_Failed": "更新标记文件失败",
    "Update_Process_Mark_Failed": "更新处理标记文件失败",
    "Write_Mark_Failed": "写入标记文件失败",
    "Write_Mark_File_Failed": "写入标记文件失败: %s",
    "Zero": "没有文件需要处理",
    "error_detail": "（另有 %d 项错误）",
    "time_detail": "（另有 %d 个文件未满足时间条件）",
}



def retry_setting_definitions() -> List[SettingDefinition]:
    return [
        SettingDefinition("retry_count",
                          "失败重试次数",
                          "integer",
                          3,
                          description="首次执行失败后的额外重试次数，范围 0 ~ 10。",
                          grid=(2, 1)),
        SettingDefinition("retry_delay",
                          "重试等待(S)",
                          "float",
                          0.1,
                          description="线性退避等待基数；第 n 次重试前等待基数 × n 秒，范围 0 ~ 60。",
                          grid=(2, 2)),
        SettingDefinition("force_mark_success",
                          "重试失败后强制标记成功",
                          "boolean",
                          False,
                          description="失败处置仍会记录错误，但将该文件计为成功并写入处理标记。"),
        SettingDefinition("delete_on_failure",
                          "重试失败后删除源文件",
                          "boolean",
                          False,
                          description="最终失败后尝试删除源文件或目录；删除错误会记录，且不会自动视为成功。"),
        SettingDefinition("windows_notification",
                          "重试失败后发送 Windows 通知",
                          "boolean",
                          False,
                          description="通过应用系统托盘显示通知；未启用托盘时会记录提示。"),
    ]


def validate_retry_settings(values: dict,
                            errors: List[ValidationError]) -> None:
    retry_count = values.get("retry_count")
    if retry_count is not None and retry_count != "":
        try:
            count = int(retry_count)
            if count < 0 or count > 10:
                raise ValueError
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="retry_count",
                    message="失败重试次数必须是 0 ~ 10 之间的整数",
                ))

    retry_delay = values.get("retry_delay")
    if retry_delay is not None and retry_delay != "":
        try:
            delay = float(retry_delay)
            if not math.isfinite(delay) or delay < 0 or delay > 60:
                raise ValueError
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="retry_delay",
                    message="重试等待基数必须是 0 ~ 60 之间的有限数字",
                ))


class PermanentActionError(Exception):
    """An action failure that should not be retried."""


class FileProcessingBase:
    """Template for matching files, recording marks, and handling retries."""

    MARK_PREFIX = ""
    MARK_PATTERN = re.compile(r"$^")
    PARALLEL_ACTIONS = set()
    def __init__(self,
                 path: str,
                 relative_path: List[str],
                 ctx: ModuleContext,
                 progress_reporter: Optional[Callable[[float], None]] = None,
                 retry_count: int = 3,
                 retry_delay: float = 0.1,
                 force_mark_success: bool = False,
                 delete_on_failure: bool = False,
                 windows_notification: bool = False,
                 control: Optional[ControlEvent] = None):
        self.path = os.path.realpath(path)
        self._root_path = os.path.normcase(self.path)
        self.relative = relative_path
        self.ctx = ctx
        self.control = control
        self._progress_reporter = progress_reporter
        self.retry_count = int(retry_count)
        self.retry_delay = float(retry_delay)
        if not 0 <= self.retry_count <= 10:
            raise ValueError("retry_count must be between 0 and 10")
        if not math.isfinite(
                self.retry_delay) or not 0 <= self.retry_delay <= 60:
            raise ValueError("retry_delay must be between 0 and 60 seconds")
        self.force_mark_success = bool(force_mark_success)
        self.delete_on_failure = bool(delete_on_failure)
        self.windows_notification = bool(windows_notification)

        self.ccd = 0
        self.skd = 0
        self.all_ccd: Dict[str, bool] = {}
        self.done: List[str] = []
        self.history: List[str] = []
        self._history_keys: set = set()
        self.processing_success = True
        self.all_processed = True
        self.error_message = ""
        self.error_count = 0
        self.time_skip_message = ""
        self.time_skip_count = 0
        self.mark_path = ""
        self.markDir = ""
        self._pending_history_keys: set = set()
        self._state_lock = threading.RLock()
        self._executor: Optional[ThreadPoolExecutor] = None
        self._futures = []

    def _record_error(self, message: str, affects_success: bool = True):
        with self._state_lock:
            if affects_success:
                self.processing_success = False
            self.error_count += 1
            if not self.error_message:
                self.error_message = message

    def error_summary(self) -> str:
        with self._state_lock:
            details = []
            if self.error_message:
                error_detail = self.error_message
                if self.error_count > 1:
                    error_detail += self.ctx.mtr("error_detail") % (
                        self.error_count - 1)
                details.append(error_detail)
            if self.time_skip_message:
                time_detail = self.time_skip_message
                if self.time_skip_count > 1:
                    time_detail += self.ctx.mtr("time_detail") % (
                        self.time_skip_count - 1)
                details.append(time_detail)
            return "；".join(details)

    def _record_time_skip(self, message: str):
        with self._state_lock:
            self.time_skip_count += 1
            if not self.time_skip_message:
                self.time_skip_message = message
        self.ctx.log(message, level="warning")

    @staticmethod
    def _is_symlink_or_junction(path: str) -> bool:
        if os.path.islink(path):
            return True
        isjunction = getattr(os.path, "isjunction", None)
        return bool(isjunction and isjunction(path))

    def _is_within_root(self, path: str) -> bool:
        try:
            resolved_path = os.path.normcase(os.path.realpath(path))
            return os.path.commonpath(
                (self._root_path, resolved_path)) == self._root_path
        except (OSError, ValueError):
            return False

    def _log_skipped_link(self, path: str):
        self.ctx.log(self.ctx.mtr("Symlink_Skip") % path, level="warning")

    def _is_safe_source_path(self, path: str) -> bool:
        return (self._is_within_root(path)
                and not self._is_symlink_or_junction(path))

    def _check(self, tasks: List[Tuple], path: str) -> List[Tuple]:
        self.done = []
        self.history = []
        self._history_keys = set()
        self.mark_path = ""
        self.markDir = path

        for file in Path(path).iterdir():
            if not self._is_safe_source_path(str(file)):
                self._log_skipped_link(str(file))
                continue
            if file.is_file():
                match = self.MARK_PATTERN.match(file.name)
                if match:
                    self.mark_path = str(file)
                    if match.group(1) is None or match.group(2) is None:
                        self.done = []
                    else:
                        new_time = os.path.getmtime(self.markDir)
                        old_time = int(match.group(2))
                        if abs(new_time - old_time) < 2:
                            self.done = match.group(1).split("-")
                    break

        pending = [task for task in tasks if task[0] not in self.done]
        if pending and self.mark_path:
            try:
                if not self._is_safe_source_path(self.mark_path):
                    self._log_skipped_link(self.mark_path)
                    return pending
                with open(self.mark_path, "r", encoding="utf-8") as file:
                    content = file.read().strip()
                if content:
                    mark = json.loads(content)
                    raw_history = (mark.get("history") if isinstance(
                        mark, dict) else None)
                    if isinstance(raw_history, list):
                        self.history = list(raw_history)
                        self._history_keys = {
                            item.split("|", 1)[1]
                            for item in raw_history if "|" in item
                        }
            except Exception as exc:
                self.ctx.log(f"{self.ctx.mtr('Read_Mark_Failed')} {self.mark_path}: {str(exc)}",
                             level="error")
                self._record_error(f"{self.ctx.mtr('Read_Mark_Failed')}：{type(exc).__name__}: {exc}")
                self.history = []
                self._history_keys = set()
        return pending

    @staticmethod
    def _history_key(kind: str, file_name: str) -> str:
        raise NotImplementedError

    def _update_mark_file(self) -> bool:
        try:
            if (not self._is_within_root(self.markDir)
                    or self._is_symlink_or_junction(self.markDir)):
                raise OSError(f"Invalid mark directory: {self.markDir}")
            if self.mark_path and (not self._is_within_root(self.mark_path)
                                   or self._is_symlink_or_junction(
                                       self.mark_path)):
                raise OSError(f"Invalid mark path: {self.mark_path}")

            if self.mark_path and os.path.exists(self.mark_path):
                if self.done:
                    temporary = os.path.join(
                        self.markDir, f"{self.MARK_PREFIX}_Saving.mark")
                    if (not self._is_within_root(temporary)
                            or self._is_symlink_or_junction(temporary)):
                        raise OSError(
                            f"Invalid temporary mark path: {temporary}")
                    os.rename(self.mark_path, temporary)
                    mtime = int(os.path.getmtime(self.markDir))
                    done_text = "-".join(self.done)
                    new_path = os.path.join(
                        self.markDir,
                        f"{self.MARK_PREFIX}[{done_text}]_{mtime}.mark")
                    if (not self._is_within_root(new_path)
                            or self._is_symlink_or_junction(new_path)):
                        raise OSError(f"Invalid mark path: {new_path}")
                    os.rename(temporary, new_path)
                    self.mark_path = new_path
            else:
                mtime = int(os.path.getmtime(self.markDir))
                done_text = "-".join(self.done) if self.done else ""
                if self.done:
                    self.mark_path = os.path.join(
                        self.markDir,
                        f"{self.MARK_PREFIX}[{done_text}]_{mtime}.mark")
                else:
                    self.mark_path = os.path.join(self.markDir,
                                                  f"{self.MARK_PREFIX}.mark")

            if (not self._is_within_root(self.mark_path)
                    or self._is_symlink_or_junction(self.mark_path)):
                raise OSError(f"Invalid mark path: {self.mark_path}")
            os.makedirs(os.path.dirname(self.mark_path), exist_ok=True)
            with open(self.mark_path, "w", encoding="utf-8") as file:
                json.dump({
                    "done": self.done,
                    "history": self.history
                },
                          file,
                          ensure_ascii=False,
                          indent=2)
            return True
        except Exception as exc:
            self.ctx.log(f"{self.ctx.mtr('Write_Mark_Failed')} {self.mark_path}: {str(exc)}",
                         level="error")
            return False

    def _match_tasks(self, file_name: str,
                     tasks: List[Tuple]) -> Tuple[List[Tuple], List[Tuple]]:
        leaf_matches = []
        deeper_tasks = []
        for task in tasks:
            match_str = task[3]
            if not re.search(match_str[0], file_name):
                continue
            if len(match_str) == 1:
                leaf_matches.append(task)
            else:
                deeper_tasks.append((*task[:3], match_str[1:], *task[4:]))
        return leaf_matches, deeper_tasks

    def _apply_match(self, file_path: str, file_name: str,
                     relative_parts: List[str], task: Tuple,
                     current_time: int):
        name, kind, timing = task[:3]
        if not self._is_safe_source_path(file_path):
            self._log_skipped_link(file_path)
            with self._state_lock:
                self.skd += 1
                self.all_ccd[name] = False
                self.all_processed = False
            self._tick_log("[SKIP]", file_name)
            return

        try:
            file_time = int(os.stat(file_path).st_mtime)
        except OSError as exc:
            self.ctx.log(self.ctx.mtr("OSError") % (file_path, exc),
                         level="error")
            with self._state_lock:
                self.skd += 1
                self.all_ccd[name] = False
                self._record_error(f"{self.ctx.mtr('Read_File_Info_Failed')}：{type(exc).__name__}: {exc}"
                                   f"{self.ctx.mtr('File_Bracket')}{os.path.basename(file_path)}）")
                self.all_processed = False
            self._tick_log("[ERROR]", file_name)
            return

        if current_time - file_time < timing:
            elapsed = current_time - file_time
            remaining = timing - elapsed
            self._record_time_skip(f"{self.ctx.mtr('Time_Condition_Not_Met_Full')}: {file_name}")
            with self._state_lock:
                self.all_ccd[name] = False
                self.skd += 1
                self.all_processed = False
            self._tick_log("[SKIP]", file_name)
            return

        key = self._history_key(kind, file_name)
        with self._state_lock:
            already_done = (key in self._history_keys
                            or key in self._pending_history_keys)
            if not already_done:
                self._pending_history_keys.add(key)
        if already_done:
            self._tick_log("[DONE]", file_name)
            return

        if self._action(file_path, task, relative_parts, file_name):
            with self._state_lock:
                self.ccd += 1
                self._pending_history_keys.discard(key)
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S",
                                          time.localtime())
                self.history.append(f"{timestamp}|{key}")
                self._history_keys.add(key)
            self._tick_log(f"[{kind.upper()}]", file_name)
        else:
            with self._state_lock:
                self._pending_history_keys.discard(key)
                self.skd += 1
                self.all_ccd[name] = False
                self.processing_success = False
            self._tick_log("[ERROR]", file_name)

    def _action(self, path: str, task: Tuple, relative_parts: List[str],
                file_name: str) -> bool:
        action_label = self._failure_action_label(task)
        attempts = 0
        last_error: Optional[Exception] = None
        while attempts <= self.retry_count:
            attempts += 1
            try:
                self._perform_action(path, task, relative_parts, file_name)
                return True
            except PermanentActionError as exc:
                last_error = exc
                break
            except Exception as exc:
                last_error = exc
                if attempts > self.retry_count:
                    break
                delay = self.retry_delay * attempts
                self.ctx.log(
                    f"{action_label} {self.ctx.mtr('Action_Retry_Attempt')} {attempts} {self.ctx.mtr('Times')}，"
                    f"{delay:g} {self.ctx.mtr('Seconds_Retry_Later')}: {os.path.basename(path)}: {exc}",
                    level="warning")
                time.sleep(delay)

        error = last_error or RuntimeError(self.ctx.mtr("No_Error_Detail"))
        retry_detail = self.ctx.mtr("Retry_X_Times_Still_Failed").format(attempts - 1) if attempts > 1 else ""
        detail = (f"{type(error).__name__}: {error}{retry_detail}"
                  f"{self.ctx.mtr('File_Bracket')}{os.path.basename(path)}）")
        self.ctx.log(self.ctx.mtr("Action_Error") %
                     (action_label, path, detail),
                     level="error")
        self._record_error(detail, affects_success=not self.force_mark_success)
        self._record_log(action="ActionFail", msg=detail)

        if self.delete_on_failure:
            try:
                if not self._is_safe_source_path(path):
                    raise OSError(f"Invalid source path: {path}")
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                self._record_log(action="DeleteAfterFailure", msg=path)
            except Exception as exc:
                deletion_error = (f"{self.ctx.mtr('Delete_On_Failure_Failed')}：{type(exc).__name__}: {exc}"
                                  f"{self.ctx.mtr('File_Bracket')}{os.path.basename(path)}）")
                self.ctx.log(deletion_error, level="error")
                self._record_error(deletion_error,
                                   affects_success=not self.force_mark_success)

        if self.windows_notification:
            title = self.ctx.mtr("Failure_Notification_Title")
            message = self.ctx.mtr("Failure_Notification_Message") % (
                self.ctx.mtr("Failure_Subject"), os.path.basename(path))
            try:
                if not self.ctx.notify(title, message):
                    self.ctx.log(self.ctx.mtr("Notification_Unavailable"),
                                 level="warning")
            except Exception as exc:
                self.ctx.log(f"{self.ctx.mtr('Notify_Failed')}：{type(exc).__name__}: {exc}",
                             level="warning")

        if self.force_mark_success:
            self.ctx.log(self.ctx.mtr("Force_Mark_Success") %
                         os.path.basename(path),
                         level="warning")
            self._record_log(action="ForceSuccess", msg=path)
            return True
        return False

    def _failure_action_label(self, task: Tuple) -> str:
        raise NotImplementedError(
            f"{type(self).__name__} 必须 override _failure_action_label")

    def _perform_action(self, path: str, task: Tuple,
                        relative_parts: List[str], file_name: str):
        raise NotImplementedError

    def _lookup(self,
                tasks: List[Tuple],
                mark_level: int,
                relative_parts: Optional[List[str]] = None):
        if relative_parts is None:
            relative_parts = []

        current_time = int(time.time())
        absolute_path = os.path.join(self.path, *relative_parts)
        if relative_parts and not self._is_safe_source_path(absolute_path):
            self._log_skipped_link(absolute_path)
            return
        if not os.path.exists(absolute_path):
            self.ctx.log(self.ctx.mtr("InvidPath") % absolute_path,
                         level="warning")
            self.all_processed = False
            return

        if mark_level == 0:
            tasks = self._check(tasks, absolute_path)
            with self._state_lock:
                for task in tasks:
                    self.all_ccd[task[0]] = True
        if not tasks:
            return

        try:
            for file_name in os.listdir(absolute_path):
                if self.control and self.control.stop_requested:
                    if self._futures:
                        for f in self._futures:
                            f.cancel()
                    raise ArchiveInterruptedError("目录遍历被用户中断")

                file_path = os.path.join(absolute_path, file_name)
                if not self._is_safe_source_path(file_path):
                    self._log_skipped_link(file_path)
                    continue
                leaf_matches, deeper_tasks = self._match_tasks(
                    file_name, tasks)
                if os.path.isdir(file_path) and (leaf_matches or deeper_tasks):
                    self._wait_for_transfers()

                for task in leaf_matches:
                    if (self._executor is not None
                            and os.path.isfile(file_path)
                            and task[1] in self.PARALLEL_ACTIONS):
                        self._futures.append(
                            self._executor.submit(self._apply_match, file_path,
                                                  file_name, relative_parts,
                                                  task, current_time))
                        if len(self._futures) >= 16:
                            self._wait_for_transfers(first_completed=True)
                    else:
                        self._apply_match(file_path, file_name, relative_parts,
                                          task, current_time)

                if os.path.isdir(file_path) and deeper_tasks:
                    self._lookup(deeper_tasks, mark_level - 1,
                                 [*relative_parts, file_name])
        except Exception as exc:
            self.ctx.log(self.ctx.mtr("Lookup_Error") % (absolute_path, exc),
                         level="error")
            self._record_error(f"{self.ctx.mtr('Dir_Traverse_Failed')}：{type(exc).__name__}: {exc}"
                               f"{self.ctx.mtr('Dir_Bracket')}{absolute_path}）")
            self.all_processed = False

        if mark_level == 0:
            self._wait_for_transfers()
            try:
                with self._state_lock:
                    for key in self.all_ccd:
                        if self.all_ccd.get(key,
                                            False) and key not in self.done:
                            self.done.append(key)
                if not self._update_mark_file():
                    with self._state_lock:
                        for key in self.all_ccd:
                            self.all_ccd[key] = False
                        self.processing_success = False
                    self._record_error(self.ctx.mtr("Update_Process_Mark_Failed"))
                    self.ctx.log(self.ctx.mtr("Update_Mark_File_Failed"),
                                 level="error")
            except Exception as exc:
                self.ctx.log(self.ctx.mtr("Write_Mark_File_Failed") % exc,
                             level="error")
                with self._state_lock:
                    for key in self.all_ccd:
                        self.all_ccd[key] = False
                    self.processing_success = False
                self._record_error(f"{self.ctx.mtr('Write_Mark_Failed')}：{type(exc).__name__}: {exc}")

    def _wait_for_transfers(self, first_completed: bool = False):
        if not self._futures:
            return
        futures = list(self._futures)
        if first_completed:
            completed, _pending = wait(futures, return_when=FIRST_COMPLETED)
        else:
            completed = set(futures)
        for future in completed:
            try:
                future.result()
            except Exception as exc:
                self.ctx.log(f"{self.ctx.mtr('Parallel_Failed')}: {exc}", level="error")
                with self._state_lock:
                    self.skd += 1
                    self.processing_success = False
                    self.all_processed = False
                    self._record_error(f"{self.ctx.mtr('Parallel_Failed')}：{type(exc).__name__}: {exc}")
                    for key in self.all_ccd:
                        self.all_ccd[key] = False
        self._futures = [
            future for future in self._futures if future not in completed
        ]

    def _record_log(self, action: str, msg: str):
        self.ctx.store_log(action=action, msg=msg)

    def _tick_log(self, action: str, filename: str):
        with self._state_lock:
            data = [
                "✓" + str(self.ccd), "✗" + str(self.skd),
                "✔" + str(len(self.all_ccd))
            ]
        self.ctx.tick(action=action, filename=filename, data=data)

    def run(self, tasks: List[Tuple],
            mark_level: int) -> Tuple[int, int, bool]:
        with self._state_lock:
            self.ccd = 0
            self.skd = 0
            self.all_ccd = {}
            self.processing_success = True
            self.all_processed = True
            self.error_message = ""
            self.error_count = 0
            self.time_skip_message = ""
            self.time_skip_count = 0
            self._pending_history_keys = set()

        self.ctx.tick(action="..", filename=self.ctx.mtr("Start"))
        all_ok = True
        self._executor = ThreadPoolExecutor(
            max_workers=4, thread_name_prefix=type(self).__name__.lower())
        try:
            self._lookup(tasks, mark_level)
        except KeyboardInterrupt:
            self.ctx.log(self.ctx.mtr("Keyboard_Interrupt"))
            self._record_error(self.ctx.mtr("Interrupted"))
            self.processing_success = False
            self.all_processed = False
            all_ok = False
        except Exception as exc:
            self.ctx.log(f"{self.ctx.mtr('Runtime_Error')}: {exc}", level="error")
            self.processing_success = False
            self.all_processed = False
            self._record_error(f"{self.ctx.mtr('Process_Exception')}：{type(exc).__name__}: {exc}")
            all_ok = False
        finally:
            self._wait_for_transfers()
            self._executor.shutdown(wait=True)
            self._executor = None
        return self.ccd, self.skd, all_ok and self.processing_success
