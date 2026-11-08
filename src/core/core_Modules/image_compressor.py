"""Image_Compressor 模块 — 按匹配规则压缩图片。

本模块独立自包含:
  - ImageCompress 类: 图片压缩核心逻辑
  - convert_image 系列: 图像转换辅助函数
  - MODULE 定义: 注册到模块发现器
"""

import os
import re
import json
import time
import shutil
import numpy as np
from pathlib import Path
from PIL import Image
from typing import List, Tuple, Dict, Any, Optional

from .module_api import ModuleDefinition, SettingDefinition, ValidationError
from ..archive_manager import LogFolderDir, LogArchiveManager, ModuleContext

MODULE_TRANSLATIONS = {
    "Start": "开始压缩图片..",
    "Task_Interrupt": "Image_Compressor 任务被中断",
    "Task_Disabled": "Image_Compressor 任务 %s 已禁用",
    "No_Tasks_Configured": "没有可执行任务",
    "Tasks_Start": "[>>>>] 已加载 %d 个图片压缩任务, 处理任务开始执行...",
    "Keyboard_Interrupt": "收到键盘中断信号，程序终止！",
    "Done": "已处理 %d 个文件，目录: %s",
    "InvidPath": "无效目录: %s",
    "OSError": "无法获取文件状态 %s: %s",
    "Action_Error": "执行 [%s] %s操作失败: %s",
    "Lookup_Error": "遍历目录时出错 %s: %s",
    "Update_Mark_File_Failed": "更新标记文件失败",
    "Write_Mark_File_Failed": "写入标记文件失败: %s",
    "Skip": "跳过 %d 个文件",
    "AllDone": "所有文件处理完成",
    "Zero": "没有文件需要处理",
    "NotAllDone": "部分文件未处理完成",
}

# ======================================================================
# 图像转换 (自包含)
# ======================================================================


def convert_image(input_path: str, output_format: str = '.png') -> int:
    """转换图像文件。返回 0=成功, -1=不支持格式, -2=文件不存在, -3=转换异常。"""
    supported = ['.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp']
    if output_format.lower() not in supported:
        return -1
    if not os.path.exists(input_path):
        return -2

    input_ext = os.path.splitext(input_path)[1].lower()
    base = os.path.splitext(input_path)[0]
    output_path = base + output_format
    save_format = output_format[1:].upper()
    if save_format == 'JPG':
        save_format = 'JPEG'

    if input_ext == ".bin":
        return _convert_bin(input_path, output_path, save_format)

    try:
        with Image.open(input_path) as img:
            if output_format.lower() in ['.jpg', '.jpeg'
                                         ] and img.mode in ('RGBA', 'P'):
                if img.mode == 'RGBA':
                    bg = Image.new('RGB', img.size, (255, 255, 255))
                    bg.paste(img, mask=img.split()[3])
                    img = bg
                else:
                    img = img.convert('RGB')
            img.save(output_path, format=save_format)
            return 0
    except Exception:
        return -3


def _convert_bin(input_path: str, output_path: str, save_format: str) -> int:
    size_map = [(1920, 1536), (3840, 2160)]
    file_size = os.path.getsize(input_path)
    width = height = None
    for w, h in size_map:
        if file_size == w * h * 2:
            width, height = w, h
            break
    if width is None or height is None:
        return -2

    import cv2
    try:
        with open(input_path, mode='rb') as f:
            pixel = np.fromfile(f, dtype=">u2", count=width * height)
        mn, mx = np.min(pixel), np.max(pixel)
        arr = ((pixel - mn) / (mx - mn) * 255).astype(np.uint8).reshape(
            (height, width))
        rgb = cv2.cvtColor(arr, cv2.COLOR_BayerGB2RGB)
        Image.fromarray(rgb).save(output_path, format=save_format)
        return 0
    except Exception:
        return -3


# ======================================================================
# Module execute 入口
# ======================================================================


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

    tasks_obj = values.get("tasks") or {}
    if not isinstance(tasks_obj, dict):
        return errors

    mark_depth = tasks_obj.get("markDepth")
    if mark_depth is not None and mark_depth != "":
        try:
            d = int(mark_depth)
            if d < 0 or d > 10:
                errors.append(
                    ValidationError(
                        key="tasks.markDepth",
                        message="标记文件位置深度应在 0 ~ 10 之间",
                    ))
        except (ValueError, TypeError):
            errors.append(
                ValidationError(
                    key="tasks.markDepth",
                    message="标记文件位置深度必须是整数",
                ))

    task_lists = tasks_obj.get("task_lists", [])
    if not isinstance(task_lists, list):
        return errors

    valid_formats = {"jpg", "png"}
    min_depth = None

    for idx, task in enumerate(task_lists):
        if not isinstance(task, dict):
            continue
        scope = f"tasks.task_lists[{idx}]"

        name = str(task.get("name", "") or "").strip()
        if name.startswith("-"):
            continue

        fmt = str(task.get("format", "") or "").strip().lower()
        if fmt and fmt not in valid_formats:
            errors.append(
                ValidationError(
                    key=f"{scope}.format",
                    message=f"压缩格式无效: {fmt}，应为 jpg 或 png",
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
                key="tasks.markDepth",
                message=f"标记文件位置深度 {mark_depth} 应小于所有任务中最小匹配数组长度 {min_depth}",
            ))

    return errors


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context
    g_threshold = int(settings.get("time_threshold", 10))

    if manager._check_interrupted():
        ctx.log(ctx.tr('Task_Interrupt'))
        return

    tasks_def = settings.get("tasks") or {"task_lists": [], "markDepth": 0}
    raw_tasks = tasks_def.get("task_lists", [])
    mark_depth = int(tasks_def.get("markDepth", 0))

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
            task.get('format', ''),
            threshold,
            task.get('matchs', []),
        ])

    if not prepared_tasks:
        ctx.log(ctx.tr('No_Tasks_Configured'))
        return

    ctx.log(ctx.tr('Tasks_Start') % len(prepared_tasks))
    handler = ImageCompress(folder.orig_path, folder.relative_path, ctx)
    ccd, skd, all_ok = handler.run(prepared_tasks, mark_depth)

    cc_count, sk_count = ccd, skd
    all_ccd = handler.all_ccd

    if all_ccd and (cc_count > 0 or sk_count > 0):
        folder.all_cld = all(all_ccd.values())
        if folder.all_cld:
            change_T = os.path.getmtime(folder.orig_path)
            mark_path = os.path.join(folder.orig_path,
                                     'Image Compressor TimeStamp.txt')
            try:
                with open(mark_path, 'w') as f:
                    f.write(str(change_T))
            except Exception as e:
                ctx.log(f"write Mark time Stamp with issues: {str(e)}",
                        level='error')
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
    name="Image_Compressor",
    display_name="图片压缩模块",
    description="按正则匹配规则批量压缩图片，支持 BMP/BIN 格式的格式转换与压缩。",
    settings=[
        SettingDefinition(
            "tasks",
            "任务配置",
            "object",
            default={
                "task_lists": [],
                "markDepth": 0
            },
            description="配置图片压缩任务列表和标记文件深度。包含任务列表和标记文件位置深度两个子项。",
            schema=[
                SettingDefinition(
                    "markDepth",
                    "标记文件位置深度",
                    "integer",
                    0,
                    description=
                    "标记文件存放的目录层级。0 表示放在源目录根路径，1 表示放在第一级子目录内。范围 0 ~ 10。"),
                SettingDefinition(
                    "task_lists",
                    "任务列表",
                    "list",
                    default=[],
                    item_label="任务",
                    add_label="+ 添加 压缩任务",
                    description="定义图片压缩规则列表，每个任务可按正则匹配文件并转换为指定格式。",
                    schema=[
                        SettingDefinition(
                            "name",
                            "任务名称",
                            "string",
                            "",
                            description=
                            "任务名称，用于标记文件追踪压缩进度。以 '-' 开头可禁用该任务，不会被加载执行。"),
                        SettingDefinition(
                            "format",
                            "目标格式",
                            "choice",
                            "jpg",
                            choices=["jpg", "png"],
                            description=
                            "图片转换的目标格式。jpg = JPEG 格式（有损压缩、文件更小），png = PNG 格式（无损压缩、保留透明度）。"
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
                            "按目录层级渐进的正则表达式列表。每一层对应源目录下的一级子目录。留空则匹配该层所有图片文件。"),
                    ]),
            ]),
        SettingDefinition(
            "time_threshold",
            "全局时长阈值(S)",
            "integer",
            10,
            description=
            "文件最后一次修改至今需经过的最少秒数，作为所有压缩任务的默认时长阈值。仅当任务自身的文件时长阈值为 0 时生效。"),
    ],
    execute=execute,
    order=10,
    version="1.0",
    module_translations=MODULE_TRANSLATIONS,
)

# ======================================================================
# ImageCompress — 核心类
# ======================================================================


class ImageCompress:
    """图片压缩核心类 — 同步执行, 通过 ModuleContext 报告过程"""
    MARK_PREFIX = 'ImageCompressTasks'
    MARK_PATTERN = re.compile(rf'{MARK_PREFIX}(?:\[(.*?)\])?(?:_(\d+))?\.mark')

    def __init__(self, path: str, relative_path: List[str],
                 ctx: ModuleContext):
        self.path = path
        self.relative = relative_path
        self.ctx = ctx
        self.ccd = 0
        self.skd = 0
        self.all_ccd: Dict[str, bool] = {}
        self.done: List[str] = []
        self.history: Dict[str, str] = {}
        self._history_keys: set = set()
        self.mark_path = ''
        self.markDir = ''

    # ------------------------------------------------------------------
    # mark file 检查 / 更新
    # ------------------------------------------------------------------

    def _cc_check(self, tasks: List[Tuple], path: str) -> List[Tuple]:
        self.done = []
        self.history: Dict[str, str] = {}
        self._history_keys: set = set()
        self.mark_path = ''
        self.markDir = path

        for file in Path(path).iterdir():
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
                with open(self.mark_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                if content:
                    mark = json.loads(content)
                    raw_history = mark.get('history') if isinstance(
                        mark, dict) else None
                    if isinstance(raw_history, dict):
                        self.history = raw_history
                        self._history_keys = set(raw_history.values())
                    elif isinstance(raw_history, list):
                        self.history = {k: "" for k in raw_history}
                        self._history_keys = set(raw_history)
            except Exception as e:
                self.ctx.log(f"读取标记文件失败 {self.mark_path}: {str(e)}",
                             level='error')
                self.history = {}
                self._history_keys = set()

        return pending

    @staticmethod
    def _history_key(action: str, file_name: str) -> str:
        return f"{action}|{file_name}"

    def _update_mark_file(self) -> bool:
        try:
            if self.mark_path and os.path.exists(self.mark_path):
                if self.done:
                    tmp = os.path.join(self.markDir,
                                       f'{self.MARK_PREFIX}_Saving.mark')
                    os.rename(self.mark_path, tmp)
                    mtime = int(os.path.getmtime(self.markDir))
                    done_str = '-'.join(self.done)
                    new_path = os.path.join(
                        self.markDir,
                        f'{self.MARK_PREFIX}[{done_str}]_{mtime}.mark')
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

    def _cc_action(self,
                   path: str,
                   task: Tuple,
                   target_path: str = "") -> bool:
        fmt = task[1]

        try:
            if not path.lower().endswith(('.bin', '.bmp')):
                self.ctx.log(f"[CC] [SKIP] 非图像文件: {path}", level='warning')
                return False
            if not os.path.isfile(path):
                return False
            ret = convert_image(path, fmt)
            if ret == 0:
                new_ext = '.' + fmt
                new_path = os.path.splitext(path)[0] + new_ext
                self._record_log(action="Convert", msg=f"{path} -> {new_path}")
                os.remove(path)
                self._record_log(action="Delete", msg=f"{path}")
            else:
                self._record_log(action="ConvertFail",
                                 msg=f"{path}, code: {ret}")
            return True

        except Exception as e:
            self.ctx.log(self.ctx.tr('Action_Error') % ("convert", path, e),
                         level='error')
            return False
        return False

    # ------------------------------------------------------------------
    # 递归遍历
    # ------------------------------------------------------------------

    def _cc_lookup(self,
                   tasks: List[Tuple],
                   mark_level: int,
                   re_ph: List[str] = None):
        if re_ph is None:
            re_ph = []

        current_time = int(time.time())
        ab_ph = os.path.join(self.path, *re_ph)

        if not os.path.exists(ab_ph):
            self.ctx.log(self.ctx.tr('InvidPath') % ab_ph, level='warning')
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
                    name, fmt, timing, match_str = task
                    match_level = len(match_str)

                    if re.search(match_str[0], file_name):
                        if match_level == 1:
                            try:
                                file_time = int(os.stat(file_abph).st_mtime)
                            except OSError as e:
                                self.ctx.log(self.ctx.tr('OSError') %
                                             (file_abph, e),
                                             level='error')
                                self.skd += 1
                                self.all_ccd[name] = False
                                self._tick_log('[ERROR]', file_name)
                                continue

                            if current_time - file_time < timing:
                                self.all_ccd[name] = False
                                self.skd += 1
                                self._tick_log('[SKIP]', file_name)
                                continue
                            if self._history_key(
                                    fmt, file_name) in self._history_keys:
                                self._tick_log('[DONE]', file_name)
                                continue

                            target_path = os.path.join("", *self.relative,
                                                       *re_ph, file_name)
                            if self._cc_action(file_abph, task, target_path):
                                self.ccd += 1
                                ts = time.strftime(
                                    '%Y-%m-%d %H:%M:%S.'
                                ) + f"{int((time.time() % 1) * 1000):03d}"
                                key = self._history_key(fmt, file_name)
                                self.history[ts] = key
                                self._history_keys.add(key)
                                self._tick_log(f"[{fmt.upper()}]", file_name)
                            else:
                                self.skd += 1
                                self.all_ccd[name] = False
                                self._tick_log('[ERROR]', file_name)
                        else:
                            updt_tasks.append(
                                (name, fmt, timing, match_str[1:]))

                if os.path.isdir(file_abph) and updt_tasks:
                    self._cc_lookup(updt_tasks, mark_level - 1,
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

        self.ctx.tick(action="..", filename=self.ctx.tr('Start'))

        try:
            self._cc_lookup(tasks, mark_level)
        except KeyboardInterrupt:
            self.ctx.log(self.ctx.tr('Keyboard_Interrupt'))
            return self.ccd, self.skd, False
        except Exception as e:
            self.ctx.log(f"运行错误: {e}", level='error')
            return self.ccd, self.skd, False

        return self.ccd, self.skd, True
