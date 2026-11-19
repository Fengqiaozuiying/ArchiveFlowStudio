"""File_Handler 模块 — 按匹配规则处理文件/文件夹。

本模块独立自包含:
  - FileHandler 类: 文件处理核心逻辑
  - MODULE 定义: 注册到模块发现器
"""

import os
import re
import json
import time
import shutil
import logging
import numpy as np
from pathlib import Path
from PIL import Image
from typing import List, Tuple, Dict, Any, Optional

from .module_api import ModuleDefinition, SettingDefinition, ValidationError
from ..archive_file_traversal import LogFolderDir
from ..archive_manager import LogArchiveManager
from ..module_context import ModuleContext

MODULE_TRANSLATIONS = {
    "Start": "开始处理文件..",
    "Task_Interrupt": "File_Handler任务被中断",
    "Task_Disabled": "File_Handler任务 %s 已禁用",
    "No_Tasks_Configured": "没有可执行任务",
    "Tasks_Start": "[>>>>] 已加载 %d 个文件处理任务, 处理任务开始执行...",
    "Keyboard_Interrupt": "收到键盘中断信号，程序终止！",
    "Done": "已处理 %d 个文件，目录: %s",
    "InvidPath": "无效目录: %s",
    "OSError": "无法获取文件状态 %s: %s",
    "Action_Error": "执行 [%s] %s操作失败: %s",
    "Lookup_Error": "遍历目录时出错 %s: %s",
    "Symlink_Skip": "跳过符号链接或越界路径: %s",
    "Update_Mark_File_Failed": "更新标记文件失败",
    "Write_Mark_File_Failed": "写入标记文件失败: %s",
    "Skip": "跳过 %d 个文件",
    "AllDone": "所有文件处理完成",
    "Zero": "没有文件需要处理",
    "NotAllDone": "部分文件未处理完成",
    "File_TargetExist": "目标文件已存在: %s",
    "File_MergeFail": "合并文件夹失败: %s -> %s",
    "File_RenameErr": "重命名失败: %s",
    "File_DelStart": "删除源文件: %s",
    "File_DelErr": "删除源文件失败: %s",
}


def paraCheck(module_def: ModuleDefinition, values: dict) -> list:
    errors = []

    g_threshold = values.get("time_threshold")
    if g_threshold is not None and g_threshold != "":
        try:
            t = int(g_threshold)
            if t < 0:
                errors.append(
                    ValidationError(
                        key="time_threshold",
                        message="全局时长阈值不能为负数",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="time_threshold",
                    message="全局时长阈值必须是整数",
                ))

    mark_depth = values.get("markDepth")
    if mark_depth is not None and mark_depth != "":
        try:
            d = int(mark_depth)
            if d < 0 or d > 10:
                errors.append(
                    ValidationError(
                        key="markDepth",
                        message="标记文件位置深度应在 0 ~ 10 之间",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="markDepth",
                    message="标记文件位置深度必须是整数",
                ))

    task_lists = values.get("task_lists", [])
    if not isinstance(task_lists, list):
        return errors

    min_depth = None
    for idx, task in enumerate(task_lists):
        if not isinstance(task, dict):
            continue
        scope = f"task_lists[{idx}]"

        name = str(task.get("name", "") or "").strip()
        if name.startswith("-"):
            continue

        action = str(task.get("action", "") or "").strip()
        if action not in ("copy", "cut", "delete"):
            errors.append(
                ValidationError(
                    key=f"{scope}.action",
                    message=f"操作类型无效: {action or '(空)'}，应为 copy/cut/delete",
                ))

        if action in ("copy", "cut"):
            target_dir = str(task.get("targetDir", "") or "").strip()
            if not target_dir:
                errors.append(
                    ValidationError(
                        key=f"{scope}.targetDir",
                        message=f"任务 \"{name or idx}\" 选择了 {action}，目标文件夹不能为空",
                    ))
            else:
                p = Path(target_dir)
                if p.exists() and not p.is_dir():
                    errors.append(
                        ValidationError(
                            key=f"{scope}.targetDir",
                            message=f"目标路径不是文件夹: {target_dir}",
                        ))

        remaining = task.get("remaining")
        if remaining is not None and remaining != "":
            try:
                r = int(remaining)
                if r < 0:
                    errors.append(
                        ValidationError(
                            key=f"{scope}.remaining",
                            message="文件时长阈值不能为负数",
                        ))
            except (ValueError, TypeError):
                errors.append(
                    ValidationError(
                        key=f"{scope}.remaining",
                        message="文件时长阈值必须是整数",
                    ))

        matchs = task.get("matchs", [])
        if isinstance(matchs, list):
            for m_idx, pattern in enumerate(matchs):
                if not pattern:
                    continue
                try:
                    re.compile(str(pattern))
                except re.error as exc:
                    errors.append(
                        ValidationError(
                            key=f"{scope}.matchs[{m_idx}]",
                            message=f"正则表达式无效: {exc}",
                        ))
            min_depth = len(matchs) if min_depth is None else min(
                min_depth, len(matchs))
    if min_depth is not None and min_depth <= mark_depth:
        errors.append(
            ValidationError(
                key="markDepth",
                message=f"标记文件位置深度 {mark_depth} 应小于所有任务中最小匹配数组长度 {min_depth}",
            ))

    return errors


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context
    g_threshold = int(settings.get("time_threshold", 10))

    if manager._check_interrupted():
        ctx.log(ctx.tr('Task_Interrupt'))
        return

    if ctx.debug:
        ctx.log(f"File_Handler 源路径: {folder.orig_path}", level='debug')
        ctx.log(f"相对路径: {folder.relative_path}", level='debug')
        ctx.log(
            f"文件夹 m_time: "
            f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(folder.m_time))}",
            level='debug')

    raw_tasks = settings.get("task_lists", [])
    mark_depth = int(settings.get("markDepth", 0))

    if ctx.debug:
        ctx.log(
            f"原始任务数: {len(raw_tasks)}, "
            f"mark_depth={mark_depth}, "
            f"全局阈值={g_threshold}s",
            level='debug')

    prepared_tasks = []
    for task in raw_tasks:
        name = task.get('name', '') if isinstance(task, dict) else ''
        if name.startswith('-'):
            ctx.log(ctx.tr('Task_Disabled') % name[1:])
            continue
        l_threshold = task.get('remaining', 0)
        threshold = l_threshold if l_threshold > 0 else g_threshold
        prepared_tasks.append([
            name,
            task.get('action', ''), threshold,
            task.get('matchs', []),
            task.get('targetDir', '')
        ])
        if ctx.debug:
            ctx.log(
                f"加载任务 name={name!r}, "
                f"action={task.get('action', '')}, "
                f"threshold={threshold}s, "
                f"matchs={task.get('matchs', [])}, "
                f"targetDir={task.get('targetDir', '')}",
                level='debug')

    if not prepared_tasks:
        ctx.log(ctx.tr('No_Tasks_Configured'))
        return

    ctx.log(ctx.tr('Tasks_Start') % len(prepared_tasks))
    handler = FileHandler(folder.orig_path, folder.relative_path, ctx)
    ccd, skd, all_ok = handler.run(prepared_tasks, mark_depth)

    cc_count, sk_count = ccd, skd

    if cc_count > 0 or sk_count > 0:
        ctx.log(ctx.tr('Done') % (cc_count, folder.orig_path))

    if sk_count > 0:
        ctx.log(ctx.tr('Skip') % sk_count, level='warning')
    if sk_count > 0 or not all_ok:
        ctx.log(ctx.tr('NotAllDone'), level='warning')
    else:
        ctx.log(ctx.tr('AllDone') if cc_count > 0 else ctx.tr('Zero'))

    total = cc_count + sk_count
    completion = (cc_count / total * 100.0) if total > 0 else 100.0
    folder.set_module_status(
        MODULE.name,
        success=all_ok,
        completion=completion,
        all_done=(sk_count == 0 and all_ok),
        skipped_due_to_time=(sk_count > 0),
    )


MODULE = ModuleDefinition(
    name="File_Handler",
    display_name="文件处理模块",
    description="按匹配规则处理文件或文件夹，支持复制、删除、剪切等操作，通过正则匹配定位目标文件。",
    settings=[
        SettingDefinition(
            "time_threshold",
            "全局时阈(S)",
            "integer",
            10,
            description=
            "文件最后一次修改至今需经过的最少秒数，作为所有任务的默认时长阈值。仅当任务自身的文件时长阈值为 0 时生效。",
            grid=(2, 1)),
        SettingDefinition(
            "markDepth",
            "标记位深",
            "integer",
            0,
            description="标记文件存放的目录层级。0 表示放在源目录根路径，1 表示放在第一级子目录内。范围 0 ~ 10。",
            grid=(2, 2)),
        SettingDefinition(
            "task_lists",
            "任务配置列表",
            "list",
            default=[],
            item_label="任务",
            add_label="+ 添加 处理任务",
            description="定义文件处理规则列表，每个任务可按正则匹配文件并执行复制/删除/剪切操作。",
            schema=[
                SettingDefinition(
                    "name",
                    "任务名称",
                    "string",
                    "",
                    description="任务名称，用于标记文件追踪执行进度。以 '-' 开头可禁用该任务，不会被加载执行。"),
                SettingDefinition(
                    "action",
                    "执行操作",
                    "choice",
                    "copy",
                    choices=["copy", "delete", "cut"],
                    description=
                    "对匹配文件执行的操作类型。copy = 复制到目标目录，delete = 直接删除文件，cut = 剪切（复制后删除源文件）。"
                ),
                SettingDefinition(
                    "remaining",
                    "文件时长阈值(S)",
                    "integer",
                    0,
                    description=
                    "文件最后一次修改至今需经过的最少秒数。0 表示使用全局 time_threshold 的值。设为正数则以此任务自己的阈值为准。"
                ),
                SettingDefinition(
                    "matchs",
                    "正则匹配数组",
                    "list",
                    default=[],
                    description=
                    "按目录层级渐进的正则表达式列表。每一层对应源目录下的一级子目录。留空则匹配该层所有文件/文件夹。"),
                SettingDefinition(
                    "targetDir",
                    "目标目录路径",
                    "path",
                    "",
                    description=
                    "复制或剪切操作的目标文件夹路径。仅当 action 为 copy 或 cut 时生效。留空则操作将无法执行。",
                    path_mode="directory"),
            ]),
    ],
    execute=execute,
    order=10,
    version="1.0",
    module_translations=MODULE_TRANSLATIONS,
)

# ======================================================================
# FileHandler — 核心类
# ======================================================================


class FileHandler:
    """文件处理核心类 — 同步执行, 通过 ModuleContext 报告过程"""
    MARK_PREFIX = 'FileHandlerTasks'
    MARK_PATTERN = re.compile(rf'{MARK_PREFIX}(?:\[(.*?)\])?(?:_(\d+))?\.mark')

    def __init__(self, path: str, relative_path: List[str],
                 ctx: ModuleContext):
        self.path = os.path.realpath(path)
        self._root_path = os.path.normcase(self.path)
        self.relative = relative_path
        self.ctx = ctx
        self.ccd = 0
        self.skd = 0
        self.all_ccd: Dict[str, bool] = {}
        self.done: List[str] = []
        self.history: List[str] = []
        self._history_keys: set = set()
        self.mark_path = ''
        self.markDir = ''

    @staticmethod
    def _is_symlink_or_junction(path: str) -> bool:
        if os.path.islink(path):
            return True
        isjunction = getattr(os.path, 'isjunction', None)
        return bool(isjunction and isjunction(path))

    def _is_within_root(self, path: str) -> bool:
        try:
            resolved_path = os.path.normcase(os.path.realpath(path))
            return os.path.commonpath(
                (self._root_path, resolved_path)) == self._root_path
        except (OSError, ValueError):
            return False

    def _log_skipped_link(self, path: str):
        self.ctx.log(self.ctx.tr('Symlink_Skip') % path, level='warning')

    def _is_safe_source_path(self, path: str) -> bool:
        return (self._is_within_root(path)
                and not self._is_symlink_or_junction(path))

    # ------------------------------------------------------------------
    # mark file 检查 / 更新
    # ------------------------------------------------------------------

    def _fh_check(self, tasks: List[Tuple], path: str) -> List[Tuple]:
        self.done = []
        self.history: List[str] = []
        self._history_keys: set = set()
        self.mark_path = ''
        self.markDir = path

        for file in Path(path).iterdir():
            if not self._is_safe_source_path(str(file)):
                self._log_skipped_link(str(file))
                continue
            if file.is_file():
                m = self.MARK_PATTERN.match(file.name)
                if m:
                    self.mark_path = str(file)
                    if m.group(1) is None or m.group(2) is None:
                        self.done = []
                    else:
                        newT = os.path.getmtime(self.markDir)
                        oldT = int(m.group(2))
                        if abs(newT - oldT) < 2:
                            self.done = m.group(1).split('-')
                    break

        pending = [t for t in tasks if t[0] not in self.done]

        if pending and self.mark_path:
            try:
                if not self._is_safe_source_path(self.mark_path):
                    self._log_skipped_link(self.mark_path)
                    return pending
                with open(self.mark_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                if content:
                    mark = json.loads(content)
                    raw_history = mark.get('history') if isinstance(
                        mark, dict) else None
                    if isinstance(raw_history, list):
                        self.history = list(raw_history)
                        self._history_keys = {
                            item.split('|', 1)[1]
                            for item in raw_history if '|' in item
                        }
            except Exception as e:
                self.ctx.log(f"读取标记文件失败 {self.mark_path}: {str(e)}",
                             level='error')
                self.history = []
                self._history_keys = set()

        return pending

    @staticmethod
    def _history_key(action: str, file_name: str) -> str:
        return f"{action}|{file_name}"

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
                    tmp = os.path.join(self.markDir,
                                       f'{self.MARK_PREFIX}_Saving.mark')
                    if (not self._is_within_root(tmp)
                            or self._is_symlink_or_junction(tmp)):
                        raise OSError(f"Invalid temporary mark path: {tmp}")
                    os.rename(self.mark_path, tmp)
                    mtime = int(os.path.getmtime(self.markDir))
                    done_str = '-'.join(self.done)
                    new_path = os.path.join(
                        self.markDir,
                        f'{self.MARK_PREFIX}[{done_str}]_{mtime}.mark')
                    if (not self._is_within_root(new_path)
                            or self._is_symlink_or_junction(new_path)):
                        raise OSError(f"Invalid mark path: {new_path}")
                    os.rename(tmp, new_path)
                    self.mark_path = new_path
            else:
                mtime = int(os.path.getmtime(self.markDir))
                done_str = '-'.join(self.done) if self.done else ''
                if self.done:
                    self.mark_path = os.path.join(
                        self.markDir,
                        f'{self.MARK_PREFIX}[{done_str}]_{mtime}.mark')
                else:
                    self.mark_path = os.path.join(self.markDir,
                                                  f'{self.MARK_PREFIX}.mark')

            if (not self._is_within_root(self.mark_path)
                    or self._is_symlink_or_junction(self.mark_path)):
                raise OSError(f"Invalid mark path: {self.mark_path}")
            os.makedirs(os.path.dirname(self.mark_path), exist_ok=True)
            with open(self.mark_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'done': self.done,
                    'history': self.history
                },
                          f,
                          ensure_ascii=False,
                          indent=2)
            return True
        except Exception as e:
            self.ctx.log(f"写入标记文件失败 {self.mark_path}: {str(e)}", level='error')
            return False

    # ------------------------------------------------------------------
    # 单个文件动作
    # ------------------------------------------------------------------

    def _fh_action(self, path: str, task: Tuple, target_path: str) -> bool:
        action = task[1]

        try:
            if not self._is_safe_source_path(path):
                self._log_skipped_link(path)
                return False

            if action in ['copy']:
                if os.path.isfile(path):
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    shutil.copyfile(path, target_path)
                else:
                    shutil.copytree(path,
                                    target_path,
                                    dirs_exist_ok=True,
                                    ignore=self._ignore_links)
                self._record_log(action="COPY", msg=f"{path} -> {target_path}")
                return True

            if action in ['delete']:
                if os.path.isfile(path):
                    os.remove(path)
                else:
                    shutil.rmtree(path)
                self._record_log(action="[DELETE]", msg=f"{path}")
                return True

            if action in ['cut']:
                if os.path.isfile(path):
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    shutil.copyfile(path, target_path)
                    os.remove(path)
                else:
                    shutil.copytree(path,
                                    target_path,
                                    dirs_exist_ok=True,
                                    ignore=self._ignore_links)
                    shutil.rmtree(path)
                self._record_log(action="[CUT]", msg=f"{path}-> {target_path}")
                return True

        except Exception as e:
            self.ctx.log(self.ctx.tr('Action_Error') % (action, path, e),
                         level='error')
            return False
        return False

    def _ignore_links(self, directory: str, names: List[str]) -> List[str]:
        ignored = []
        for name in names:
            path = os.path.join(directory, name)
            if not self._is_safe_source_path(path):
                self._log_skipped_link(path)
                ignored.append(name)
        return ignored

    # ------------------------------------------------------------------
    # 任务匹配：对单路径匹配所有任务，分流叶子匹配和深层任务
    # ------------------------------------------------------------------

    def _match_tasks(self, file_name: str,
                     tasks: List[Tuple]) -> Tuple[List[Tuple], List[Tuple]]:
        """
        Returns:
            leaf_matches:  匹配且 match_level==1 的任务 (执行)
            deeper_tasks:  匹配但 match_level>1 的任务 (递归, match_str 已截取)
        """
        leaf_matches = []
        deeper_tasks = []
        for task in tasks:
            name, action, timing, match_str, targetDir = task
            if not re.search(match_str[0], file_name):
                continue
            if len(match_str) == 1:
                leaf_matches.append(task)
            else:
                deeper_tasks.append(
                    (name, action, timing, match_str[1:], targetDir))
        return leaf_matches, deeper_tasks

    # ------------------------------------------------------------------
    # 叶子匹配处理：时间检查 → 历史检查 → 执行动作 → 更新 mark
    # ------------------------------------------------------------------

    def _apply_match(self, file_abph: str, file_name: str, re_ph: List[str],
                     task: Tuple, current_time: int):
        name, action, timing, match_str, targetDir = task

        if not self._is_safe_source_path(file_abph):
            self._log_skipped_link(file_abph)
            self.skd += 1
            self.all_ccd[name] = False
            self._tick_log('[SKIP]', file_name)
            return

        try:
            file_time = int(os.stat(file_abph).st_mtime)
        except OSError as e:
            self.ctx.log(self.ctx.tr('OSError') % (file_abph, e),
                         level='error')
            self.skd += 1
            self.all_ccd[name] = False
            self._tick_log('[ERROR]', file_name)
            return

        if current_time - file_time < timing:
            self.all_ccd[name] = False
            self.skd += 1
            self._tick_log('[SKIP]', file_name)
            return

        if self._history_key(action, file_name) in self._history_keys:
            self._tick_log('[DONE]', file_name)
            return

        target_path = os.path.join(targetDir, *self.relative, *re_ph,
                                   file_name)
        if self._fh_action(file_abph, task, target_path):
            self.ccd += 1
            key = self._history_key(action, file_name)
            ts = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())
            self.history.append(f"{ts}|{key}")
            self._history_keys.add(key)
            self._tick_log(f"[{action.upper()}] ", file_name)
        else:
            self.skd += 1
            self.all_ccd[name] = False
            self._tick_log('[ERROR]', file_name)

    # ------------------------------------------------------------------
    # 递归遍历
    # ------------------------------------------------------------------

    def _fh_lookup(self,
                   tasks: List[Tuple],
                   mark_level: int,
                   re_ph: List[str] = None):
        if re_ph is None:
            re_ph = []

        current_time = int(time.time())
        ab_ph = os.path.join(self.path, *re_ph)

        if re_ph and not self._is_safe_source_path(ab_ph):
            self._log_skipped_link(ab_ph)
            return

        if not os.path.exists(ab_ph):
            self.ctx.log(self.ctx.tr('InvidPath') % ab_ph, level='warning')
            return

        if mark_level == 0:
            tasks = self._fh_check(tasks, ab_ph)
            for task in tasks:
                self.all_ccd[task[0]] = True

        if not tasks:
            return

        try:
            for file_name in os.listdir(ab_ph):
                file_abph = os.path.join(ab_ph, file_name)

                if not self._is_safe_source_path(file_abph):
                    self._log_skipped_link(file_abph)
                    continue

                leaf_matches, deeper_tasks = self._match_tasks(
                    file_name, tasks)

                for task in leaf_matches:
                    self._apply_match(file_abph, file_name, re_ph, task,
                                      current_time)

                if os.path.isdir(file_abph) and deeper_tasks:
                    self._fh_lookup(deeper_tasks, mark_level - 1,
                                    [*re_ph, file_name])

        except Exception as e:
            self.ctx.log(self.ctx.tr('Lookup_Error') % (ab_ph, e),
                         level='error')

        if mark_level == 0:
            try:
                for key in self.all_ccd:
                    if self.all_ccd.get(key, False) and key not in self.done:
                        self.done.append(key)
                if not self._update_mark_file():
                    for key in self.all_ccd:
                        self.all_ccd[key] = False
                    self.ctx.log(self.ctx.tr('Update_Mark_File_Failed'),
                                 level='error')
            except Exception as e:
                self.ctx.log(self.ctx.tr('Write_Mark_File_Failed') % e,
                             level='error')
                for key in self.all_ccd:
                    self.all_ccd[key] = False

    # ------------------------------------------------------------------
    # 辅助
    # ------------------------------------------------------------------

    def _record_log(self, action: str, msg: str):
        self.ctx.store_log(action=action, msg=msg)

    def _tick_log(self, action: str, filename: str):
        data = [
            "✓" + str(self.ccd), "✗" + str(self.skd),
            "✔" + str(len(self.all_ccd))
        ]
        self.ctx.tick(action=action, filename=filename, data=data)

    # ------------------------------------------------------------------
    # 同步 run — 替代原有的线程+msg_q模型
    # ------------------------------------------------------------------

    def run(self, tasks: List[Tuple],
            mark_level: int) -> Tuple[int, int, bool]:
        self.ccd = 0
        self.skd = 0
        self.all_ccd = {}

        # 启动一个空动画帧, 让 tick 机制有持续输出
        self.ctx.tick(action="..", filename=self.ctx.tr('Start'))

        try:
            self._fh_lookup(tasks, mark_level)
        except KeyboardInterrupt:
            self.ctx.log(self.ctx.tr('Keyboard_Interrupt'))
            return self.ccd, self.skd, False
        except Exception as e:
            self.ctx.log(f"运行错误: {e}", level='error')
            return self.ccd, self.skd, False

        return self.ccd, self.skd, True
