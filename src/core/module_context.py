# src/core/module_context.py
"""模块执行上下文：统一日志、动画 tick、进度和翻译接口。"""

import logging
from typing import Any, Callable, Dict, Optional

from ..utils.animate import animate
from ..utils.module_translator import module_translation as m_tr


class ModuleContext:
    """
    模块执行上下文 — 统一日志、动画 tick、进度、翻译接口。

    三种输出通道:
        log()        — 正式日志, 进文件 + GUI 日志 Tab
        tick()       — 轻量动画, 不进日志, 只在底部状态栏/任务视图闪烁
        store_log()  — 结构化存储日志, 只进文件, 不影响任何 GUI 组件
        status()     — 推送一条静态状态文本, 不启动动画线程, 直接显示在底部状态栏

    tick 架构 (CLI + GUI 统一):
        ModuleContext 内部起一个 0.15s 后台线程, 自己驱动 animate 循环。
        模块调用 tick() 只把元数据塞进 self._tick_meta (覆盖式, 永远最新一条)。
        动画线程每一帧拼出完整字符串 → callback 往上发。
        这样无论 tick() 被调用多快, 输出帧频率恒定 0.15s, 消息过快自然只发最新。

    输出格式:
        有进度: |██████████    <        |    (*' v')    | 20155/46292 [50%] <00:01:26> + ReadVPIChannels.csv
        无进度: |    (*' v')    | 20155M/46292 <00:01:26> + ReadVPIChannels.csv
    """

    def __init__(self,
                 logger: logging.Logger | None = None,
                 backend: str = 'cli',
                 tick_callback: Optional[Callable[[str, str, str],
                                                  None]] = None,
                 notification_callback: Optional[Callable[[str, str],
                                                          bool]] = None,
                 debug: bool = False):
        import threading as _threading
        self.logger = logger
        self.backend = backend
        self._tick_cb = tick_callback
        self._notification_cb = notification_callback
        self._current_module: Optional[str] = None
        self.debug = debug

        self._ani: Optional[animate] = None
        self._ani_stop = _threading.Event()
        self._ani_thread: Optional[_threading.Thread] = None
        self._ani_started = False

        self._tick_meta: Dict[str, Any] = {}
        self._tick_lock = _threading.Lock()

    def _cb(self, msg_type: str, text: str, color: str = ""):
        if self._tick_cb:
            try:
                self._tick_cb(msg_type, text, color)
            except Exception as exc:
                if self.logger is not None:
                    self.logger.warning(f"tick_callback 调用失败: {exc}",
                                        extra={'category': 'Manager'})

    def _ensure_ani_running(self):
        """第一次 tick 到来时惰性启动动画线程 (CLI+GUI 通用)"""
        if self._ani_started:
            return
        self._ani_started = True
        gui = self.backend == 'gui'
        self._ani = animate(gui, 40 if gui else 25, 16 if gui else 12)
        self._ani_stop.clear()
        import threading as _threading
        self._ani_thread = _threading.Thread(target=self._ani_loop,
                                             daemon=True)
        self._ani_thread.start()

    def _ani_loop(self):
        is_cli = self.backend == 'cli'

        flash = ""
        while not self._ani_stop.is_set():
            with self._tick_lock:
                ani = self._ani
                output = self._build_frame(ani) if ani is not None else None
            if output is None:
                self._ani_stop.wait(0.15)
                continue

            if is_cli:
                print(flash + output, end='')
                flash = "\r" + len(output) * " " + "\r"
            else:
                self._cb('tick', output)

            self._ani_stop.wait(0.15)

        if is_cli and flash:
            print()

    def _build_frame(self, ani: animate) -> Optional[str]:
        """拼一帧完整字符串。tick_meta 为空返回 None (不输出)"""
        meta = dict(self._tick_meta)
        if not meta:
            return None

        sep = "&nbsp;" if ani.html_mode else " "
        parts = []
        progress = meta.get('progress')
        bar = ani.mergeBar_next(
            int(progress)) if progress is not None else ani.mergeBar_next(0)

        parts.append(bar)

        extra = meta.get('data') or []
        if extra:
            parts.append(ani.esc("/".join(str(d) for d in extra)))
        parts.append(f"[{progress:.0f}%]" if progress is not None else "")
        parts.append(ani.timetake())

        action = meta.get('action') or ''
        filename = meta.get('filename') or ''

        tail = ""
        if action and filename:
            tail = f"{action} {filename}"
        elif filename:
            tail = filename
        elif action:
            tail = action

        if tail:
            parts.append(ani.esc(tail))

        return sep.join(parts)

    # ------------------------------------------------------------------
    # 翻译
    # ------------------------------------------------------------------

    def mtr(self, key: str) -> str:
        """
        翻译 key → 当前语言下的字符串。

        自动补全模块前缀:
            ctx.mtr('Skip')              → 等价于 m_tr['File_Handler.Skip']
            ctx.mtr('ArchiveManager.X')  → key 已含 '.' 时原样使用

        优先使用 ctx.mtr('...') 而非直接 m_tr['ModuleName.xxx'],
        这样模块内部只需写短 key, 模块名由 _current_module 自动推断。
        """
        if '.' in key or not self._current_module:
            return m_tr[key]
        return m_tr[f"{self._current_module}.{key}"]

    # ------------------------------------------------------------------
    # 正式日志 — 进入日志文件和 GUI 日志 Tab
    # ------------------------------------------------------------------

    def log(self, msg: str, level: str = 'info'):
        cat = self._current_module
        kwargs = {'extra': {'category': cat}} if cat else {}
        getattr(self.logger, level)(msg, **kwargs)

    # ------------------------------------------------------------------
    # 结构化存储日志 — 只进文件, 不影响 GUI 任何组件
    # ------------------------------------------------------------------

    def store_log(self,
                  action: str,
                  msg: str,
                  result: Optional[str] = None,
                  level: str = 'info',
                  module: Optional[str] = None):
        """
        结构化存储日志。只写入日志文件 (RotatingFile + 额外保存文件),
        不传到 GUI 日志 Tab, 不显示在底部 tick 状态栏。

        自动格式: [模块名] [动作] [结果?] 消息内容
        (时间戳和日志级别由外层 handler 的 formatter 统一添加, 避免重复)

        Args:
            action: 动作标签, 如 COPY / DELETE / ZIP / SKIP / ERROR
            msg: 日志内容, 通常是文件路径或操作详情
            result: 可选, 结果标签, 如 SUCCESS / FAIL / SKIPPED
            level: 日志级别, info / warning / error / debug
            module: 可选, 模块名, 不传则使用 _current_module
        """
        module_tag = module or self._current_module or 'System'

        structured = f"[{action}]"
        if result:
            structured += f" [{result}]"
        structured += f" {msg}"

        getattr(self.logger, level)(structured,
                                    extra={
                                        'store_log': True,
                                        'category': module_tag
                                    })

    # ------------------------------------------------------------------
    # 轻量动画 tick — 不进日志, 只显示在底部
    # ------------------------------------------------------------------

    def tick(self,
             action: str = "",
             filename: str = "",
             progress: Optional[float] = None,
             data: Optional[list] = None):
        """
        推送一个 tick 元数据, 由内部 0.15s 动画线程统一渲染。

        参数:
            action:   动作符号/缩写, 如 "+" "zip" "COPY"
            filename: 当前文件名 (长于 25 字符自动截断)
            progress: 进度百分比 0~100, None 则不画进度条
            data:     额外数据数组, 如 ["20155/46292", "128M"]

        调用方式示例:
            ctx.tick(action="+", filename="xxx.csv")
            ctx.tick(action="zip", filename="a.zip", progress=75.0, data=["120/160"])
        """
        self._ensure_ani_running()

        if filename and len(filename) > 25:
            filename = ".." + filename[-25:]

        meta = {
            'action': action,
            'filename': filename,
            'progress': progress,
            'data': data,
        }
        with self._tick_lock:
            self._tick_meta.update(meta)

    def tick_action(self, action: str, msg: str):
        """薄包装 — 等价于 tick(action=action, filename=msg),而且会重置计时状态"""
        self._ensure_ani_running()
        if len(msg) > 25:
            msg = ".." + msg[-25:]
        with self._tick_lock:
            self._tick_meta['action'] = action
            self._tick_meta['filename'] = msg
            if self._ani is not None:
                self._ani.reset()

    def tick_done(self):
        """停止动画线程, 清空 tick 元数据, 通知 GUI 动画结束"""
        if self._ani_started:
            self._ani_stop.set()
            if self._ani_thread and self._ani_thread.is_alive():
                self._ani_thread.join(timeout=1.0)
            self._ani_started = False
            self._ani_thread = None
        self._ani = None
        with self._tick_lock:
            self._tick_meta.clear()
        self._cb('stop', '')

    def status(self, text: str, color: str = ""):
        """推送一条静态状态文本 — 不启动动画线程, 直接显示"""
        if self.backend == 'cli':
            print(text)
        else:
            self._cb('static', text, color)

    def notify(self, title: str, message: str) -> bool:
        """请求桌面通知；返回 False 表示当前没有可用通知接收器。"""
        if self._notification_cb is None:
            return False
        self._notification_cb(title, message)
        return True
