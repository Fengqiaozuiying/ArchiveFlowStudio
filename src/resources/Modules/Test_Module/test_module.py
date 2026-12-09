"""Test_Module — 模块开发模板 & 三通道测试。

⚠️  本文件既是**测试模块**也是**开发模板**。后续开发者可复制本文件，
    替换 docstring、helper 前缀、execute 内部逻辑和 MODULE 元数据，
    即可快速搭建新模块骨架。

═══════════════════════════════════════════════════════════════════
  模块开发规范（必读）
═══════════════════════════════════════════════════════════════════

  1. 模块入口固定导出：

        MODULE = ModuleDefinition(
            name           = "唯一英文标识 (不能重名, 会注册进 registry)",
            display_name   = "中文显示名",
            description    = "功能说明, 会显示在 GUI 模块列表里",
            settings       = [ SettingDefinition(...), ... ],
            execute        = execute,        # 执行函数引用
            order          = 50,             # 加载顺序, 越小越先执行
            version        = "1.0",
            author         = "",
            module_translations = {...},     # 可选, 多语言翻译表
            paraCheck      = paraCheck,      # 可选, 参数校验函数
        )

     模块 registry 在 module_api.py 里, 发现逻辑会扫描 core_Modules/ 目录
     下所有 .py 文件, 找到 MODULE 变量就加载。

  2. execute 函数签名 (必填):

        def execute(folder: LogFolderDir, manager: LogArchiveManager,
                    settings: dict):
            ctx: ModuleContext = manager.module_context
            ...

     - folder.orig_path        — 当前正在处理的物理路径
     - folder.relative_path    — 相对根目录的层级列表
     - folder.m_time           — 文件夹最后修改时间
     - manager._check_interrupted() — 返回 True 表示用户按了"停止"
     - settings                — 本模块当前的参数值 (已从 JSON 读取)
     - ctx                     — 统一接口对象 (见下文)

  3. ModuleContext 四通道 (module_context.py 定义):

        ctx.log(msg, level='info')         # 正式日志 → 文件 + GUI 日志 Tab
        ctx.store_log(action, msg, result, level)   # 结构化存储 → 只进文件
        ctx.tick(action, filename, progress=None, data=None)  # 动画 → 底部状态栏
        ctx.status(text, color='')         # 静态状态文本
        ctx.tick_done()                    # 停止动画线程 (外层 manager 也会调)
        ctx.mtr(key)                        # 多语言翻译 (会自动补模块前缀)

     tick 无 progress 时输出纯动画帧, 有 progress 时画进度条。
     动画线程固定 0.15s 刷新一次, tick() 被调用多快都没关系, 只保留最新一条。

  4. 中断检查 (重要):
        while ...:
            if manager._check_interrupted():
                ctx.log("被用户中断")
                raise ArchiveInterruptedError("被用户中断")
            ...

     manager.run() 里每调用一个模块都会在外层再调一次 tick_done() 和
     状态通知, 所以模块内部可以只管自己的 tick 节奏。

  5. paraCheck (可选):
        def paraCheck(module_def: ModuleDefinition, values: dict) -> list[ValidationError]:
            errors = []
            if some_invalid:
                errors.append(ValidationError(key="bad_key", message="说明"))
            return errors

     只在 GUI 用户修改模块参数时调用, 用于拒绝非法值。
     module_api.ValidationError 构造要带 key 才能在 UI 高亮定位。

═══════════════════════════════════════════════════════════════════

本模板的四个演示阶段:
  [阶段1] 检测中 tick —— 只发动画帧, 无进度条, 文件名随机, 时长可配
  [阶段2] 扫描大小 —— 递归统计 folder.orig_path 下每个子文件夹的大小, ctx.log 输出
  [阶段3] 处理中进度 —— 线性推进 progress, 时长可配, 时间用完刚好 100%
  [阶段4] 收尾摘要 —— 随机产生一定数量的 error 级别日志 (测试错误统计链路)
"""

import os
import time
import random
import string
from typing import Any, Dict, List

from src.core.core_Modules.module_api import (ModuleDefinition,
                                              SettingDefinition,
                                              ValidationError)
from src.core.archive_file_traversal import LogFolderDir
from src.core.archive_manager import LogArchiveManager
from src.core.errors import ArchiveInterruptedError
from src.core.module_context import ModuleContext

MODULE_TRANSLATIONS = {
    "display_name": "测试模块 (Template)",
    "description": "模块开发模板, 演示三通道输出 + 四阶段骨架, 可复制作为新模块起点。",
    "TPL_Phase1": "阶段1 — 检测中 (无进度)",
    "TPL_Phase2": "阶段2 — 扫描大小",
    "TPL_Phase3": "阶段3 — 处理中 (带进度)",
    "TPL_Phase4": "阶段4 — 收尾",
    "TPL_Summary": "总结 — tick=%d, log=%d, store=%d, errors=%d",
}

# ══════════════════════════════════════════════════════════════════
#  下面是模板用的 helper, 新模块可全部替换或删除
# ══════════════════════════════════════════════════════════════════


def _random_filename() -> str:
    ext = random.choice(['.log', '.csv', '.txt', '.json', '.zip', '.7z'])
    name = ''.join(
        random.choices(string.ascii_lowercase + string.digits,
                       k=random.randint(6, 14)))
    return f"sim_{name}{ext}"


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n}B"
    if n < 1024 * 1024:
        return f"{n // 1024}K"
    if n < 1024 * 1024 * 1024:
        return f"{n // (1024 * 1024)}M"
    return f"{n // (1024 * 1024 * 1024)}G"


def _folder_size(path: str) -> int:
    total = 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_symlink():
                    continue
                if entry.is_file(follow_symlinks=False):
                    total += entry.stat(follow_symlinks=False).st_size
                elif entry.is_dir(follow_symlinks=False):
                    total += _folder_size(entry.path)
            except (PermissionError, OSError):
                continue
    except (PermissionError, OSError):
        return total
    return total


def _pick_children(root: str, max_items: int) -> List[str]:
    """递归收集最多 max_items 个子路径, 返回有大小意义的节点。"""
    result = []
    try:
        entries = list(os.scandir(root))
    except (PermissionError, OSError):
        return result
    dirs = [e.path for e in entries if e.is_dir(follow_symlinks=False)]
    files = [e.path for e in entries if e.is_file(follow_symlinks=False)]
    for p in dirs[:max_items]:
        result.append(p)
        if len(result) >= max_items:
            break
    if len(result) < max_items:
        for p in files[:max_items - len(result)]:
            result.append(p)
    return result


# ══════════════════════════════════════════════════════════════════
#  paraCheck — 参数校验 (可选, 模板里演示一下)
# ══════════════════════════════════════════════════════════════════


def paraCheck(module_def: ModuleDefinition,
              values: dict) -> List[ValidationError]:
    errors: List[ValidationError] = []
    scan_secs = values.get("scan_duration_seconds", 5)
    if scan_secs is not None:
        try:
            s = float(scan_secs)
            if s < 0 or s > 600:
                errors.append(
                    ValidationError(
                        key="scan_duration_seconds",
                        message="检测时长应在 0 ~ 600 秒之间",
                    ))
        except (TypeError, ValueError):
            errors.append(
                ValidationError(
                    key="scan_duration_seconds",
                    message="检测时长必须是数字",
                ))

    process_secs = values.get("process_duration_seconds", 10)
    if process_secs is not None:
        try:
            p = float(process_secs)
            if p < 0 or p > 3600:
                errors.append(
                    ValidationError(
                        key="process_duration_seconds",
                        message="处理时长应在 0 ~ 3600 秒之间",
                    ))
        except (TypeError, ValueError):
            errors.append(
                ValidationError(
                    key="process_duration_seconds",
                    message="处理时长必须是数字",
                ))
    return errors


# ══════════════════════════════════════════════════════════════════
#  execute — 模块主入口 (新模块只改这个函数内部逻辑)
# ══════════════════════════════════════════════════════════════════


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context

    scan_duration = float(settings.get("scan_duration_seconds", 5))
    process_duration = float(settings.get("process_duration_seconds", 10))
    tick_interval = float(settings.get("tick_interval", 0.15))
    max_children = int(settings.get("scan_max_children", 20))
    error_count = int(settings.get("simulate_error_count", 0))
    force_result = str(settings.get("force_result", "success"))

    tick_count = 0
    log_count = 0
    store_count = 0
    error_total = 0

    ctx.log("=" * 50)
    ctx.log(f"开始 — 目标文件夹: {folder.orig_path}")
    ctx.store_log(
        action="TASK_START",
        msg=folder.orig_path,
        result="OK",
    )

    # ──────────────────────────────────────────────────────────
    # 阶段 1: 检测中 tick —— 只发动画帧, 无进度条
    # ──────────────────────────────────────────────────────────
    ctx.log(ctx.mtr('TPL_Phase1'))
    start = time.perf_counter()
    deadline = start + scan_duration
    while time.perf_counter() < deadline:
        if manager._check_interrupted():
            ctx.log("被用户中断")
            raise ArchiveInterruptedError("被用户中断")

        ctx.tick(action="检测中", filename=_random_filename())
        tick_count += 1

        wait = min(tick_interval, deadline - time.perf_counter())
        if wait > 0:
            time.sleep(wait)

    ctx.log(f"阶段1 结束 — tick 帧数 {tick_count}")

    # ──────────────────────────────────────────────────────────
    # 阶段 2: 扫描大小 —— 递归统计每个子文件夹的大小, ctx.log 输出
    # ──────────────────────────────────────────────────────────
    ctx.log(ctx.mtr('TPL_Phase2'))
    ctx.store_log(action="PHASE_START", msg="扫描大小", result="OK")

    if not os.path.exists(folder.orig_path):
        ctx.log(f"路径不存在, 跳过扫描: {folder.orig_path}", level='warning')
    else:
        children = _pick_children(folder.orig_path, max_children)
        ctx.log(f"共发现 {len(children)} 个条目, 限制最多展示 {max_children} 个")

        total_root = 0
        for i, child in enumerate(children, 1):
            if manager._check_interrupted():
                ctx.log("被用户中断")
                raise ArchiveInterruptedError("被用户中断")

            size = _folder_size(child)
            total_root += size
            label = os.path.basename(child) or child
            is_dir = os.path.isdir(child)
            tag = "[DIR ]" if is_dir else "[FILE]"
            ctx.log(
                f"  {tag} [{i:>2}/{len(children)}] {label}  —  {_fmt_bytes(size)}"
            )
            log_count += 1

            ctx.tick(
                action="扫描",
                filename=label,
                data=[f"{i}/{len(children)}",
                      _fmt_bytes(size)],
            )
            tick_count += 1

            wait = min(tick_interval, 0.3)
            if wait > 0:
                time.sleep(wait)

        ctx.log(f"扫描完成 — 累计 {_fmt_bytes(total_root)}")
        ctx.store_log(
            action="SCAN_DONE",
            msg=folder.orig_path,
            result="OK",
            level='info',
        )
        store_count += 1

    # ──────────────────────────────────────────────────────────
    # 阶段 3: 处理中进度 —— 线性推进, 时间用完刚好 100%
    # ──────────────────────────────────────────────────────────
    ctx.log(ctx.mtr('TPL_Phase3'))
    ctx.store_log(action="PHASE_START", msg="处理中", result="OK")

    start = time.perf_counter()
    deadline = start + process_duration
    work_name = f"process_{random.randint(1000, 9999)}.dat"

    while True:
        elapsed = time.perf_counter() - start
        if elapsed >= process_duration:
            pct = 100.0
        else:
            pct = elapsed / process_duration * 100.0

        if manager._check_interrupted():
            ctx.log("被用户中断")
            raise ArchiveInterruptedError("被用户中断")

        ctx.tick(
            action="处理中",
            filename=work_name,
            progress=pct,
            data=[
                f"{pct:.1f}%",
                f"ETA {max(0.0, process_duration - elapsed):.1f}s"
            ],
        )
        tick_count += 1

        if pct >= 100.0 or time.perf_counter() >= deadline:
            break

        wait = min(tick_interval, deadline - time.perf_counter())
        if wait > 0:
            time.sleep(wait)

    ctx.log(f"阶段3 结束 — 进度精确达到 100%")

    # ──────────────────────────────────────────────────────────
    # 阶段 4: 收尾 —— 随机产生 error 数量
    # ──────────────────────────────────────────────────────────
    ctx.log(ctx.mtr('TPL_Phase4'))

    if error_count > 0:
        ctx.log(f"模拟产生 {error_count} 条 error 级别日志")
        for i in range(error_count):
            if manager._check_interrupted():
                ctx.log("被用户中断")
                raise ArchiveInterruptedError("被用户中断")
            tag = random.choice(
                ['ENOENT', 'PERMISSION', 'DISK_FULL', 'UNKNOWN'])
            fake_path = os.path.join(folder.orig_path, _random_filename())
            ctx.log(f"  [模拟错误 #{i+1}/{error_count}] {tag} — {fake_path}",
                    level='error')
            ctx.store_log(
                action="SIM_ERROR",
                msg=f"{tag}: {fake_path}",
                result="FAIL",
                level='error',
            )
            error_total += 1
            store_count += 1
            time.sleep(0.02)

    # ──────────────────────────────────────────────────────────
    # 总结
    # ──────────────────────────────────────────────────────────
    ctx.log("-" * 50)
    ctx.log(
        ctx.mtr('TPL_Summary') %
        (tick_count, log_count, store_count, error_total))

    final = "FAIL" if (force_result == "failure"
                       or error_total > 0) else "COMPLETED"
    ctx.store_log(
        action="SUMMARY",
        msg=(f"tick={tick_count}, log={log_count}, store={store_count}, "
             f"errors={error_total}, force={force_result}"),
        result=final,
        level='error' if final == "FAIL" else 'info',
    )


# ══════════════════════════════════════════════════════════════════
#  MODULE — 模块对外元数据 (registry 靠这个发现模块)
# ══════════════════════════════════════════════════════════════════

MODULE = ModuleDefinition(
    name="Test_Module",
    display_name="测试模块 (Template)",
    description="模块开发模板, 演示三通道输出 + 四阶段骨架: "
    "[阶段1] 检测中 tick (无进度); "
    "[阶段2] 递归扫描大小; "
    "[阶段3] 处理中进度条 (线性推进, 时间用完刚好 100%); "
    "[阶段4] 收尾 + 模拟错误。"
    "新开发者可复制本文件作为起点。",
    settings=[
        SettingDefinition("sep_general", "通用设置", "separator", None),
        SettingDefinition(
            "tick_interval",
            "推送间隔(S)",
            "number",
            0.15,
            description="两次 tick() 调用之间的最小间隔。"
            "底层动画线程固定 0.15s 刷新, 此值主要控制模块主动发消息的频率。",
            grid=(2, 1),
        ),
        SettingDefinition(
            "force_result",
            "强制结果",
            "choice",
            "success",
            choices=["success", "failure"],
            description="强制指定模块的最终执行状态。"
            "failure 会在收尾时额外记一条 FAIL 的 store_log, "
            "便于测试上层模块的依赖跳过逻辑。",
            grid=(2, 2),
        ),
        SettingDefinition("sep_phase", "阶段设置", "separator", None),
        SettingDefinition(
            "scan_duration_seconds",
            "P1检测时长(S)",
            "number",
            5,
            description="阶段1 '检测中' tick 动画的持续时长。"
            "默认 5 秒, 期间不发进度条, 文件名随机刷新。",
            grid=(2, 1),
        ),
        SettingDefinition(
            "scan_max_children",
            "P2扫描条目上限",
            "integer",
            20,
            description="阶段2 扫描时, 最多统计并展示多少个子路径 (目录 + 文件)。"
            "避免超大目录下产生过多日志。取值范围 1 ~ 200。",
            grid=(2, 2),
        ),
        SettingDefinition(
            "process_duration_seconds",
            "P3处理时长(S)",
            "number",
            10,
            description="阶段3 '处理中' 的持续时长。"
            "进度条会随时间线性推进, 时间到达时精确显示 100%。",
            grid=(2, 1),
        ),
        SettingDefinition(
            "simulate_error_count",
            "模拟错误数量",
            "integer",
            0,
            description="阶段4 收尾时, 随机产生多少条 error 级别日志。"
            "设为 0 表示不产生错误。用于测试 GUI 错误计数链路。",
            grid=(2, 2),
        ),
    ],
    execute=execute,
    paraCheck=paraCheck,
    order=999,
    version="3.0",
    author="Template by Yingest",
    module_translations=MODULE_TRANSLATIONS,
)
