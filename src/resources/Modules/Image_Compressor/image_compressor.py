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

from src.core.core_Modules.module_api import ModuleDefinition, SettingDefinition, ValidationError
from src.core.archive_file_traversal import LogFolderDir
from src.core.archive_manager import LogArchiveManager
from src.core.module_context import ModuleContext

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

CONVERT_MAX_ATTEMPTS = 3
CONVERT_RETRY_DELAY = 0.1

# ======================================================================
# 图像转换 (自包含)
# ======================================================================


def convert_image(input_path: str, output_format: str = '.png') -> int:
    """返回兼容状态码：0 成功，-1 格式不支持，-2 文件缺失，-3 转换失败。"""
    return convert_image_with_error(input_path, output_format)[0]


def convert_image_with_error(input_path: str,
                             output_format: str = '.png') -> Tuple[int, str]:
    """转换图像并返回 (状态码, 失败原因)。"""
    supported = ['.bmp', '.jpg', '.jpeg', '.png', '.tiff', '.webp']
    output_ext = output_format.lower()
    if not output_ext.startswith('.'):
        output_ext = '.' + output_ext
    if output_ext not in supported:
        return -1, f"不支持的输出格式: {output_ext}"
    if not os.path.exists(input_path):
        return -2, f"输入文件不存在: {input_path}"

    input_ext = os.path.splitext(input_path)[1].lower()
    base = os.path.splitext(input_path)[0]
    output_path = base + output_ext
    save_format = output_ext[1:].upper()
    if save_format == 'JPG':
        save_format = 'JPEG'

    if input_ext == ".bin":
        return _convert_bin(input_path, output_path, save_format)

    try:
        with Image.open(input_path) as img:
            if output_ext in ['.jpg', '.jpeg'] and img.mode in ('RGBA', 'P'):
                if img.mode == 'RGBA':
                    bg = Image.new('RGB', img.size, (255, 255, 255))
                    bg.paste(img, mask=img.split()[3])
                    img = bg
                else:
                    img = img.convert('RGB')
            img.save(output_path, format=save_format)
            return 0, ""
    except Exception as exc:
        detail = str(exc).strip()
        reason = f"{type(exc).__name__}: {detail}" if detail else type(
            exc).__name__
        return -3, reason


def _convert_bin(input_path: str, output_path: str,
                 save_format: str) -> Tuple[int, str]:
    try:
        size_map = [(1920, 1536), (3840, 2160)]
        file_size = os.path.getsize(input_path)
        width = height = None
        for w, h in size_map:
            if file_size == w * h * 2:
                width, height = w, h
                break
        if width is None or height is None:
            return -2, f"不支持的 BIN 文件大小: {file_size} 字节"

        import cv2

        with open(input_path, mode='rb') as f:
            pixel = np.fromfile(f, dtype=">u2", count=width * height)
        mn, mx = np.min(pixel), np.max(pixel)
        arr = ((pixel - mn) / (mx - mn) * 255).astype(np.uint8).reshape(
            (height, width))
        rgb = cv2.cvtColor(arr, cv2.COLOR_BayerGB2RGB)
        Image.fromarray(rgb).save(output_path, format=save_format)
        return 0, ""
    except Exception as exc:
        detail = str(exc).strip()
        reason = f"{type(exc).__name__}: {detail}" if detail else type(
            exc).__name__
        return -3, reason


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

    valid_formats = {"jpg", "png"}
    min_depth = None

    for idx, task in enumerate(task_lists):
        if not isinstance(task, dict):
            continue
        scope = f"task_lists[{idx}]"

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

    raw_tasks = settings.get("task_lists", [])
    mark_depth = int(settings.get("markDepth", 0))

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
        all_processed=handler.all_processed,
        skipped_due_to_time=(sk_count > 0),
        error_message=handler.error_summary(),
    )


MODULE = ModuleDefinition(
    name="Image_Compressor",
    display_name="图片压缩模块",
    description="按正则匹配规则批量压缩图片，支持 BMP/BIN 格式的格式转换与压缩。",
    settings=[
        SettingDefinition(
            "time_threshold",
            "全局时阈(S)",
            "integer",
            10,
            description=
            "文件最后一次修改至今需经过的最少秒数，作为所有压缩任务的默认时长阈值。仅当任务自身的文件时长阈值为 0 时生效。",
            grid=(2, 1)),
        SettingDefinition(
            "markDepth",
            "标记位置深度",
            "integer",
            0,
            description="标记文件存放的目录层级。0 表示放在木匾文件夹根路径，1 表示放在第一级子目录内。范围 0 ~ 10。",
            grid=(2, 2)),
        SettingDefinition(
            "task_lists",
            "任务配置列表",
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
                    description="任务名称，用于标记文件追踪压缩进度。以 '-' 开头可禁用该任务，不会被加载执行。"),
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
                    description="按目录层级渐进的正则表达式列表。每一层对应源目录下的一级子目录。留空则匹配该层所有图片文件。"
                ),
            ]),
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
        self.processing_success = True
        self.all_processed = True
        self.error_message = ""
        self.error_count = 0
        self.time_skip_message = ""
        self.time_skip_count = 0
        self.done: List[str] = []
        self.history: List[str] = []
        self._history_keys: set = set()
        self.mark_path = ''
        self.markDir = ''

    def _record_error(self, message: str):
        self.processing_success = False
        self.error_count += 1
        if not self.error_message:
            self.error_message = message

    def error_summary(self) -> str:
        details = []
        if self.error_message:
            error_detail = self.error_message
            if self.error_count > 1:
                error_detail += f"（另有 {self.error_count - 1} 项错误）"
            details.append(error_detail)
        if self.time_skip_message:
            time_detail = self.time_skip_message
            if self.time_skip_count > 1:
                time_detail += (
                    f"（另有 {self.time_skip_count - 1} 个文件未满足时间条件）")
            details.append(time_detail)
        return "；".join(details)

    def _record_time_skip(self, message: str):
        self.time_skip_count += 1
        if not self.time_skip_message:
            self.time_skip_message = message
        self.ctx.log(message, level='warning')

    # ------------------------------------------------------------------
    # mark file 检查 / 更新
    # ------------------------------------------------------------------

    def _ic_check(self, tasks: List[Tuple], path: str) -> List[Tuple]:
        self.done = []
        self.history: List[str] = []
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
                    if isinstance(raw_history, list):
                        self.history = list(raw_history)
                        self._history_keys = {
                            item.split('|', 1)[1]
                            for item in raw_history if '|' in item
                        }
            except Exception as e:
                self.ctx.log(f"读取标记文件失败 {self.mark_path}: {str(e)}",
                             level='error')
                self._record_error(f"读取标记文件失败：{type(e).__name__}: {e}")
                self.history = []
                self._history_keys = set()

        return pending

    @staticmethod
    def _history_key(src_name: str, fmt: str) -> str:
        stem = os.path.splitext(src_name)[0]
        return f"{src_name}->{stem}.{fmt}"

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

    def _ic_action(self,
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
            ret = -3
            reason = ""
            attempts = 0
            while attempts < CONVERT_MAX_ATTEMPTS:
                attempts += 1
                ret, reason = convert_image_with_error(path, fmt)
                if ret != -3 or attempts == CONVERT_MAX_ATTEMPTS:
                    break
                self.ctx.log(
                    f"转换暂时失败，第 {attempts} 次尝试，将重试："
                    f"{os.path.basename(path)}：{reason}",
                    level='warning')
                time.sleep(CONVERT_RETRY_DELAY * attempts)

            if ret == 0:
                new_ext = fmt.lower()
                if not new_ext.startswith('.'):
                    new_ext = '.' + new_ext
                new_path = os.path.splitext(path)[0] + new_ext
                self._record_log(action="Convert", msg=f"{path} -> {new_path}")
                os.remove(path)
                self._record_log(action="Delete", msg=f"{path}")
            else:
                retry_detail = (f"，重试 {attempts - 1} 次仍失败"
                                if attempts > 1 else "")
                detail = reason or "转换器未提供错误详情"
                error_message = (f"{detail}（code {ret}{retry_detail}；文件："
                                 f"{os.path.basename(path)}）")
                self._record_error(error_message)
                self.ctx.log(f"[CC] [ERROR] {error_message}", level='error')
                self._record_log(action="ConvertFail", msg=error_message)
                return False
            return True

        except Exception as e:
            self.ctx.log(self.ctx.tr('Action_Error') % ("convert", path, e),
                         level='error')
            self._record_error(
                f"{type(e).__name__}: {e}（文件：{os.path.basename(path)}）")
            return False
        return False

    # ------------------------------------------------------------------
    # 递归遍历
    # ------------------------------------------------------------------

    def _ic_lookup(self,
                   tasks: List[Tuple],
                   mark_level: int,
                   re_ph: List[str] = None):
        if re_ph is None:
            re_ph = []

        current_time = int(time.time())
        ab_ph = os.path.join(self.path, *re_ph)

        if not os.path.exists(ab_ph):
            self.ctx.log(self.ctx.tr('InvidPath') % ab_ph, level='warning')
            self.all_processed = False
            return

        if mark_level == 0:
            tasks = self._ic_check(tasks, ab_ph)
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
                                self._record_error(
                                    f"读取文件信息失败：{type(e).__name__}: {e}"
                                    f"（文件：{os.path.basename(file_abph)}）")
                                self.all_processed = False
                                self._tick_log('[ERROR]', file_name)
                                continue

                            if current_time - file_time < timing:
                                elapsed = current_time - file_time
                                remaining = timing - elapsed
                                self._record_time_skip(
                                    f"压缩前置时间条件未满足：文件 {file_name}，"
                                    f"已静置 {elapsed} 秒，要求至少 {timing} 秒，"
                                    f"还需等待 {remaining} 秒")
                                self.all_ccd[name] = False
                                self.skd += 1
                                self.all_processed = False
                                self._tick_log('[SKIP]', file_name)
                                continue
                            if self._history_key(file_name,
                                                 fmt) in self._history_keys:
                                self._tick_log('[DONE]', file_name)
                                continue

                            target_path = os.path.join("", *self.relative,
                                                       *re_ph, file_name)
                            if self._ic_action(file_abph, task, target_path):
                                self.ccd += 1
                                ts = time.strftime('%Y-%m-%d %H:%M:%S',
                                                   time.localtime())
                                key = self._history_key(file_name, fmt)
                                self.history.append(f"{ts}|{key}")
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
                    self._ic_lookup(updt_tasks, mark_level - 1,
                                    [*re_ph, file_name])

        except Exception as e:
            self.ctx.log(self.ctx.tr('Lookup_Error') % (ab_ph, e),
                         level='error')
            self._record_error(f"目录遍历失败：{type(e).__name__}: {e}（目录：{ab_ph}）")
            self.all_processed = False

        if mark_level == 0:
            try:
                for key in self.all_ccd:
                    if self.all_ccd.get(key, False) and key not in self.done:
                        self.done.append(key)
                if not self._update_mark_file():
                    for key in self.all_ccd:
                        self.all_ccd[key] = False
                    self._record_error("更新图片处理标记文件失败")
                    self.ctx.log(self.ctx.tr('Update_Mark_File_Failed'),
                                 level='error')
            except Exception as e:
                self.ctx.log(self.ctx.tr('Write_Mark_File_Failed') % e,
                             level='error')
                for key in self.all_ccd:
                    self.all_ccd[key] = False
                self._record_error(f"写入标记文件失败：{type(e).__name__}: {e}")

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
        self.processing_success = True
        self.all_processed = True
        self.error_message = ""
        self.error_count = 0
        self.time_skip_message = ""
        self.time_skip_count = 0

        self.ctx.tick(action="..", filename=self.ctx.tr('Start'))

        try:
            self._ic_lookup(tasks, mark_level)
        except KeyboardInterrupt:
            self.ctx.log(self.ctx.tr('Keyboard_Interrupt'))
            self._record_error("图片处理被键盘中断")
            self.all_processed = False
            return self.ccd, self.skd, False
        except Exception as e:
            self.ctx.log(f"运行错误: {e}", level='error')
            self._record_error(f"处理异常：{type(e).__name__}: {e}")
            self.all_processed = False
            return self.ccd, self.skd, False

        return self.ccd, self.skd, self.processing_success
