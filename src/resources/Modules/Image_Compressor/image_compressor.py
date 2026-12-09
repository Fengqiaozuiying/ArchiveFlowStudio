"""Image_Compressor 模块 — 按匹配规则压缩图片。

本模块独立自包含:
  - ImageCompress 类: 图片压缩核心逻辑
  - convert_image 系列: 图像转换辅助函数
  - MODULE 定义: 注册到模块发现器
"""

import os
import re
import time
import numpy as np
from PIL import Image
from typing import List, Optional, Tuple

from src.core.core_Modules.module_api import ModuleDefinition, SettingDefinition, ValidationError
from src.core.core_Modules.file_processing_base import (
    BASE_MODULE_TRANSLATIONS, FileProcessingBase, PermanentActionError,
    retry_setting_definitions, validate_retry_settings)
from src.core.archive_file_traversal import LogFolderDir
from src.core.archive_manager import LogArchiveManager
from src.core.module_context import ModuleContext
from src.core.errors import ArchiveInterruptedError

MODULE_TRANSLATIONS = {
    **BASE_MODULE_TRANSLATIONS,
    "Start": "开始压缩图片..",
    "Task_Interrupt": "Image_Compressor 任务被中断",
    "Task_Disabled": "Image_Compressor 任务 %s 已禁用",
    "Tasks_Start": "[>>>>] 已加载 %d 个图片压缩任务, 处理任务开始执行...",
    "Failure_Notification_Title": "图片转换失败",
    "Failure_Subject": "图片转换",
    "Unsupported_Format": "不支持的输出格式",
    "Input_Missing": "输入文件不存在",
    "Unsupported_BIN_Size": "不支持的 BIN 文件大小",
    "Bytes": "字节",
}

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
        return -1, f"{MODULE_TRANSLATIONS['Unsupported_Format']}: {output_ext}"
    if not os.path.exists(input_path):
        return -2, f"{MODULE_TRANSLATIONS['Input_Missing']}: {input_path}"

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
            return -2, f"{MODULE_TRANSLATIONS['Unsupported_BIN_Size']}: {file_size} {MODULE_TRANSLATIONS['Bytes']}"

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


def paraCheck(module_def: ModuleDefinition, values: dict) -> list:
    errors = []
    validate_retry_settings(values, errors)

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
    parsed_mark_depth: Optional[int] = None
    if mark_depth is not None and mark_depth != "":
        try:
            d = int(mark_depth)
            parsed_mark_depth = d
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
    min_depth: int | None = None
    for idx, task in enumerate(task_lists):
        if not isinstance(task, dict):
            continue
        scope = f"task_lists[{idx}]"

        name = str(task.get("name", "") or "").strip()
        if name.startswith("-"):
            continue

        if not name:
            errors.append(
                ValidationError(
                    key=f"{scope}.name",
                    message="任务名称不能为空；以 '-' 开头可临时关闭该任务",
                ))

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

    if min_depth is not None and parsed_mark_depth is not None and \
            min_depth <= parsed_mark_depth:
        errors.append(
            ValidationError(
                key="markDepth",
                message=
                f"标记文件位置深度 {parsed_mark_depth} 应小于所有任务中最小匹配数组长度 {min_depth}",
            ))

    return errors


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context
    g_threshold = int(settings.get("time_threshold", 10))

    if manager._check_interrupted():
        ctx.log(ctx.mtr('Task_Interrupt'))
        return

    if ctx.debug:
        ctx.log(f"Image_Compressor 源路径: {folder.orig_path}", level='debug')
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
            ctx.log(ctx.mtr('Task_Disabled') % name[1:])
            continue
        l_threshold = task.get('remaining', 0)
        threshold = l_threshold if l_threshold > 0 else g_threshold
        prepared_tasks.append([
            name,
            task.get('format', ''),
            threshold,
            task.get('matchs', []),
        ])
        if ctx.debug:
            ctx.log(f"加载任务 name={name!r}, "
                    f"format={task.get('format', '')}, "
                    f"threshold={threshold}s, "
                    f"matchs={task.get('matchs', [])}, ")

    if not prepared_tasks:
        ctx.log(ctx.mtr('No_Tasks_Configured'))
        return

    ctx.log(ctx.mtr('Tasks_Start') % len(prepared_tasks))
    handler = ImageCompress(
        folder.orig_path,
        folder.relative_path,
        ctx,
        progress_reporter=manager.report_module_progress,
        retry_count=settings.get("retry_count", 3),
        retry_delay=settings.get("retry_delay", 0.1),
        force_mark_success=settings.get("force_mark_success", False),
        delete_on_failure=settings.get("delete_on_failure", False),
        windows_notification=settings.get("windows_notification", False),
        control=manager.control)
    try:
        ccd, skd, all_ok = handler.run(prepared_tasks, mark_depth)
    except ArchiveInterruptedError:
        ctx.log(ctx.mtr('Task_Interrupt'))
        all_ok = False
        ccd, skd = handler.ccd, handler.skd

    cc_count, sk_count = ccd, skd

    if cc_count > 0 or sk_count > 0:
        ctx.log(ctx.mtr('Done') % (cc_count, folder.orig_path))

    if sk_count > 0:
        ctx.log(ctx.mtr('Skip') % sk_count, level='warning')
    if sk_count > 0 or not all_ok:
        ctx.log(ctx.mtr('NotAllDone'), level='warning')
    else:
        ctx.log(ctx.mtr('AllDone') if cc_count > 0 else ctx.mtr('Zero'))

    total = cc_count + sk_count
    completion = (cc_count / total * 100.0) if total > 0 else 100.0
    folder.set_module_status(
        MODULE.name,
        success=all_ok,
        completion=completion,
        all_done=(sk_count == 0 and all_ok),
        all_processed=handler.all_processed,
        skipped_due_to_time=(handler.time_skip_count > 0),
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
        *retry_setting_definitions(),
    ],
    execute=execute,
    order=10,
    version="1.0",
    module_translations=MODULE_TRANSLATIONS,
)

# ======================================================================
# ImageCompress — 核心类
# ======================================================================


class ImageCompress(FileProcessingBase):
    """Image conversion hooks for the shared file-processing workflow."""

    MARK_PREFIX = "ImageCompressTasks"
    MARK_PATTERN = re.compile(rf'{MARK_PREFIX}(?:\[(.*?)\])?(?:_(\d+))?\.mark')
    PARALLEL_ACTIONS = {"jpg", "png"}

    def _failure_action_label(self, task: Tuple) -> str:
        return "convert"

    @staticmethod
    def _history_key(kind: str, file_name: str) -> str:
        fmt = kind
        src_name = file_name
        stem = os.path.splitext(src_name)[0]
        return f"{src_name}->{stem}.{fmt}"

    @staticmethod
    def _safe_remove_file(path: str):
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass

    def _perform_action(self, path: str, task: Tuple,
                        relative_parts: List[str], file_name: str):
        re_ph = relative_parts
        output_format = task[1]
        if not path.lower().endswith((".bin", ".bmp")):
            raise PermanentActionError(
                f"{self.ctx.mtr('Not_Image_File')}: {path}")
        if not os.path.isfile(path):
            raise PermanentActionError(f"{self.ctx.mtr('Not_A_File')}: {path}")

        output_ext = output_format.lower()
        if not output_ext.startswith("."):
            output_ext = "." + output_ext
        output_path = os.path.splitext(path)[0] + output_ext

        if self.control and self.control.stop_requested:
            raise ArchiveInterruptedError()

        try:
            result, reason = convert_image_with_error(path, output_format)
            if self.control and self.control.stop_requested:
                raise ArchiveInterruptedError()
            if result == -3:
                raise OSError(reason or self.ctx.mtr("Convert_Failed"))
            if result != 0:
                raise PermanentActionError(
                    f"{reason or self.ctx.mtr('Converter_No_Detail')} (code {result})"
                )

            self._record_log(action="Convert", msg=f"{path} -> {output_path}")
            os.remove(path)
            self._record_log(action="Delete", msg=path)
        except ArchiveInterruptedError:
            self._safe_remove_file(output_path)
            raise
