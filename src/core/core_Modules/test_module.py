"""Test_Module — 日志/动画/存储三通道测试模块。

本模块用于验证 ModuleContext 三种输出通道行为:
  - ctx.log()       — 正式日志 (进文件 + GUI 日志 Tab)
  - ctx.tick()      — 轻量动画 (TaskView 底部, 新接口支持 action/filename/progress/data)
  - ctx.store_log() — 结构化存储 (只进文件)

演示新 tick 接口的两种输出格式:
  无进度: |    (*' v')    | 20155M/46292 <00:01:26> + ReadVPIChannels.csv
  有进度: |██████████    <        |    (*' v')    | 120/480 <00:01:26> zip bigfile.zip
"""

import time
import random
import string
from typing import Any, Dict

from .module_api import ModuleDefinition, SettingDefinition
from ..archive_manager import LogFolderDir, LogArchiveManager, ModuleContext

ACTION_SYMBOLS = ['+', '-', 'zip', 'COPY', 'DEL', 'SK', '>>']


def _random_filename() -> str:
    ext = random.choice(['.log', '.csv', '.txt', '.json', '.zip', '.7z'])
    name = ''.join(
        random.choices(string.ascii_lowercase + string.digits,
                       k=random.randint(6, 14)))
    return f"sim_{name}{ext}"


def _random_result() -> str:
    return random.choice(
        ['SUCCESS', 'FAIL', 'SKIP', 'RETRY', 'TIME_NOT_READY'])


def _random_level() -> str:
    r = random.random()
    if r < 0.70:
        return 'info'
    if r < 0.88:
        return 'warning'
    return 'error'


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n}B"
    if n < 1024 * 1024:
        return f"{n // 1024}K"
    return f"{n // (1024 * 1024)}M"


def _phase_process_files(ctx: ModuleContext, folder: LogFolderDir,
                         duration: float, tick_interval: float,
                         log_every_n: int, store_every_n: int,
                         manager: LogArchiveManager) -> Dict[str, int]:
    """阶段1: 处理若干独立文件 — 无进度条, 用 action + filename"""
    ctx.log(f"[TestModule] 阶段1 — 处理文件 (无进度条)")
    ctx.store_log(action="PHASE_START", msg="处理文件", result="OK")

    count = 0
    log_count = 0
    store_count = 0
    error_count = 0

    start = time.perf_counter()
    deadline = start + duration

    while time.perf_counter() < deadline:
        if manager._check_interrupted():
            ctx.log("[TestModule] 被中断")
            break

        filename = _random_filename()
        action = random.choice(ACTION_SYMBOLS)

        ctx.tick(action=action, filename=filename)
        count += 1

        if count % log_every_n == 0:
            level = _random_level()
            log_count += 1
            if level == 'error':
                error_count += 1
            ctx.log(f"[TestModule] 文件#{count} {filename}, 级别={level}",
                    level=level)

        if count % store_every_n == 0:
            store_count += 1
            result = _random_result()
            ctx.store_log(
                action=action if action.isupper() else "PROCESS",
                msg=f"{folder.orig_path}\\{filename}",
                result=result,
                level='warning' if result in ('FAIL', 'RETRY') else 'info',
            )

        elapsed = time.perf_counter() - start
        wait = tick_interval * random.uniform(0.7, 1.3)
        wait = min(wait, deadline - elapsed)
        if wait > 0:
            time.sleep(wait)

    ctx.log(
        f"[TestModule] 阶段1 结束 — tick={count}, log={log_count}, store={store_count}"
    )
    return {
        'ticks': count,
        'logs': log_count,
        'stores': store_count,
        'errors': error_count
    }


def _phase_with_progress(ctx: ModuleContext, folder: LogFolderDir,
                         duration: float, tick_interval: float,
                         manager: LogArchiveManager) -> Dict[str, int]:
    """阶段2: 模拟压缩/上传 — 带进度条 + data 数组"""
    ctx.log(f"[TestModule] 阶段2 — 模拟压缩 (带进度条 + data)")
    ctx.store_log(action="PHASE_START", msg="压缩/上传", result="OK")

    total = random.randint(300, 800)
    total_bytes = random.randint(200 * 1024 * 1024, 2 * 1024 * 1024 * 1024)
    current = 0
    tick_count = 0
    file_count = 0

    archive_name = f"archive_{random.randint(1000, 9999)}.7z"
    ctx.log(f"[TestModule] 创建归档文件 {archive_name}, 总计 {total} 个文件")

    start = time.perf_counter()
    deadline = start + duration

    while time.perf_counter() < deadline and current < total:
        if manager._check_interrupted():
            ctx.log("[TestModule] 被中断")
            break

        step = random.randint(1, 5)
        current = min(current + step, total)
        pct = current / total * 100
        bytes_now = int(total_bytes * current / total)

        speed = random.randint(500, 50000)
        eta_s = int((total - current) / max(step, 1) * tick_interval * 2)
        eta_str = f"{eta_s // 60}:{eta_s % 60:02d}"

        ctx.tick(
            action="zip",
            filename=archive_name,
            progress=pct,
            data=[
                f"{current}/{total}",
                f"{_fmt_bytes(bytes_now)}/{_fmt_bytes(total_bytes)}",
                f"{speed}KB/s", f"ETA {eta_str}"
            ],
        )
        tick_count += 1

        if current % max(1, total // 20) == 0:
            file_count += 1
            ctx.log(f"[TestModule] 压缩进度 {current}/{total} ({pct:.0f}%)",
                    level='info')
            ctx.store_log(
                action="ZIP_PROGRESS",
                msg=f"{archive_name} → {current}/{total}",
                result="OK",
            )

        elapsed = time.perf_counter() - start
        wait = min(tick_interval, deadline - elapsed)
        if wait > 0:
            time.sleep(wait)

    ctx.log(f"[TestModule] 阶段2 结束 — 进度 {current}/{total}")
    return {'ticks': tick_count, 'files': current}


def execute(folder: LogFolderDir, manager: LogArchiveManager, settings):
    ctx: ModuleContext = manager.module_context

    duration = float(settings.get("duration_seconds", 20))
    tick_interval = float(settings.get("tick_interval", 0.15))
    log_every_n = int(settings.get("log_every_n_ticks", 5))
    store_every_n = int(settings.get("store_every_n_ticks", 3))
    simulate_failure = bool(settings.get("simulate_failure", False))
    enable_phase2 = bool(settings.get("enable_phase2", True))

    ctx.log("=" * 50)
    ctx.log(f"[TestModule] 开始测试 — 时长 {duration}s, tick间隔 {tick_interval}s")
    ctx.log(f"[TestModule] 扫描目录: {folder.orig_path}")
    ctx.store_log(
        action="TASK_START",
        msg=f"目录 {folder.orig_path}, 时长 {duration}s",
        result="OK",
    )

    results_phase1 = _phase_process_files(
        ctx,
        folder,
        duration=duration * 0.6 if enable_phase2 else duration,
        tick_interval=tick_interval,
        log_every_n=log_every_n,
        store_every_n=store_every_n,
        manager=manager,
    )

    if enable_phase2 and not manager._check_interrupted():
        results_phase2 = _phase_with_progress(
            ctx,
            folder,
            duration=duration * 0.4,
            tick_interval=tick_interval,
            manager=manager,
        )
    else:
        results_phase2 = {}

    ctx.tick(action="..", filename="测试收尾中 ...")
    time.sleep(0.3)

    total_ticks = results_phase1.get('ticks', 0) + results_phase2.get(
        'ticks', 0)
    total_logs = results_phase1.get('logs', 0)
    total_stores = results_phase1.get('stores', 0)
    total_errors = results_phase1.get('errors', 0)

    ctx.log("-" * 50)
    ctx.log(f"[TestModule] 测试结束 — tick={total_ticks}, "
            f"log={total_logs}, store={total_stores}, errors={total_errors}")
    ctx.store_log(
        action="SUMMARY",
        msg=
        f"tick={total_ticks}, log={total_logs}, store={total_stores}, errors={total_errors}",
        result="PARTIAL_FAIL" if
        (simulate_failure or total_errors > 0) else "COMPLETED",
    )

    if simulate_failure and total_errors == 0:
        ctx.log("[TestModule] 模拟了一个最终失败状态", level='error')
        ctx.store_log(action="FINAL_CHECK",
                      msg="simulate_failure=True",
                      result="FAIL",
                      level='error')


MODULE = ModuleDefinition(
    name="Test_Module",
    display_name="测试模块 (Log/Tick/Store)",
    description="验证 ModuleContext 三通道输出。阶段1无进度条, 阶段2带进度条+data数组。",
    settings=[
        SettingDefinition("duration_seconds",
                          "执行时长 (秒)",
                          "integer",
                          20,
                          description="模块运行总时长 (自动按阶段拆分)"),
        SettingDefinition("tick_interval",
                          "tick 消息间隔 (秒)",
                          "number",
                          0.15,
                          description="tick 消息发送频率, 越小越密集 (动画线程恒定 0.15s 帧)"),
        SettingDefinition("log_every_n_ticks",
                          "每 N 个 tick 发一条 log",
                          "integer",
                          5,
                          description="控制正式日志密度"),
        SettingDefinition("store_every_n_ticks",
                          "每 N 个 tick 发一条 store_log",
                          "integer",
                          3,
                          description="控制结构化存储日志密度"),
        SettingDefinition("enable_phase2",
                          "启用阶段2 (带进度条)",
                          "boolean",
                          True,
                          description="开启后演示 progress+data 的完整 tick 格式"),
        SettingDefinition("simulate_failure",
                          "模拟失败状态",
                          "boolean",
                          False,
                          description="开启后额外产生 error 级别 store_log"),
    ],
    execute=execute,
    order=999,
    version="2.0",
)
