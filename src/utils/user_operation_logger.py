# src/utils/user_operation_logger.py
"""
用户操作日志记录器 (Debug 模式)

功能: 记录用户的所有重要操作 + 系统调试信息。
特点: 可通过 settings.debug_mode 动态开启/关闭 —— 设置保存后立即生效, 无需重启。
      所有方法在 enabled=False 时直接返回, 零开销。

记录内容分两大类:
    1. 用户操作 [OP]  — 页面导航、任务操作、主题切换、窗口事件、托盘/悬浮窗操作等
    2. 系统调试 [DBG] — 启动信息、环境信息、配置加载、模块发现、状态变更等

启用方式二选一:
    1. 启动时: operation_logger.init_from_settings(settings_dict)
    2. 运行中: operation_logger.set_enabled(True/False)
"""

import os
import sys
import platform
import logging
import traceback
import time
from typing import Optional, Any, Dict


class UserOperationLogger:
    """
    用户操作日志记录器 (单例)

    默认关闭。所有 log() 调用在 enabled=False 时直接跳过, 零开销。
    输出到主日志系统 (logging.getLogger(__name__))。
    """

    _instance = None

    def __new__(cls) -> "UserOperationLogger":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self._enabled: bool = False
        self._start_time: float = time.time()
        self._logger: logging.Logger = logging.getLogger()
        self._logger.propagate = True

    # ------------------------------------------------------------------
    # 启用 / 禁用
    # ------------------------------------------------------------------

    def set_enabled(self, enabled: bool):
        """动态切换开关, 立即生效"""
        if enabled == self._enabled:
            return
        self._enabled = enabled
        if enabled:
            self._start_time = time.time()
            self._logger.info("[Operator] Debug 模式已启用")
            self._log_system_info()
        else:
            self._logger.info("[Operator] Debug 模式已禁用")

    @property
    def enabled(self) -> bool:
        return self._enabled

    # ------------------------------------------------------------------
    # 通用记录
    # ------------------------------------------------------------------

    def log(self, action: str, detail: str = ""):
        """记录一条用户操作"""
        if not self._enabled:
            return
        msg = f"[Operator] {action}"
        if detail:
            msg += f" — {detail}"
        self._logger.info(msg)

    def log_dbg(self, action: str, detail: str = ""):
        """记录一条调试信息"""
        if not self._enabled:
            return
        msg = f"[System] {action}"
        if detail:
            msg += f" — {detail}"
        self._logger.info(msg)

    def log_error(self,
                  action: str,
                  detail: str = "",
                  exc: Exception | None = None):
        """记录错误信息 (即使 debug 关闭也会记)"""
        msg = f"[System] {action}"
        if detail:
            msg += f" — {detail}"
        if exc:
            msg += f"\n{traceback.format_exc()}"
        self._logger.error(msg)

    # ==================================================================
    # 应用生命周期
    # ==================================================================

    def log_app_start(self):
        """应用启动完成"""
        self.log_dbg("应用启动完成", "进入主事件循环")

    def log_app_exit(self, reason: str = ""):
        """应用退出"""
        elapsed = time.time() - self._start_time
        detail = f"运行时长 {elapsed:.1f}s"
        if reason:
            detail += f" | 原因: {reason}"
        self.log_dbg("应用退出", detail)

    def _log_system_info(self):
        """记录完整的系统环境信息"""
        try:
            from .constants import APP_NAME, VERSION
            self._logger.info("[System] ═══ 系统环境信息 ═══")
            self._logger.info(f"           应用: {APP_NAME} v{VERSION}")
            self._logger.info(f"           平台: {platform.platform()}")
            self._logger.info(
                f"           系统: {platform.system()} {platform.release()} ({platform.machine()})"
            )
            self._logger.info(
                f"           Python: {platform.python_version()}")
            self._logger.info(f"           可执行文件: {sys.executable}")
            self._logger.info(
                f"           frozen: {getattr(sys, 'frozen', False)}")
            self._logger.info(f"           工作目录: {os.getcwd()}")
            self._logger.info(f"           命令行参数: {sys.argv}")

            try:
                import PySide6
                from PySide6.QtCore import QLibraryInfo
                from PySide6.QtGui import QGuiApplication
                self._logger.info(
                    f"           Qt: PySide6 {PySide6.__version__} "
                    f"(Qt {QLibraryInfo.version()})")
                screen = QGuiApplication.primaryScreen()
                if screen:
                    geo = screen.geometry()
                    self._logger.info(
                        f"           屏幕: {geo.width()}x{geo.height()} "
                        f"({screen.name()})")
                    self._logger.info(
                        f"           DPI: {screen.logicalDotsPerInch()}")
            except ImportError:
                self._logger.info("           Qt PySide6: 未安装")
            except Exception as e:
                self._logger.info(f"           Qt 信息获取失败: {e}")

            try:
                import psutil
                mem = psutil.virtual_memory()
                self._logger.info(
                    f"           内存: 已用 {mem.percent}% | 总计 {mem.total / (1024**3):.1f}GB"
                )
                cpu_count = psutil.cpu_count(logical=True)
                self._logger.info(f"           CPU 核心: {cpu_count}")
            except ImportError:
                pass
            except Exception:
                pass

            self._logger.info("[System] ════════════════════")
        except Exception:
            pass

    # ==================================================================
    # 页面导航
    # ==================================================================

    def log_navigation(self, target_page: str, source_page: str = ""):
        """记录页面导航"""
        detail = f"→ {target_page}"
        if source_page:
            detail = f"{source_page} → {target_page}"
        self.log("页面导航", detail)

    def log_page_switch(self, page_id: str):
        """记录页面切换 (简化版)"""
        self.log("切换页面", page_id)

    # ==================================================================
    # 任务操作
    # ==================================================================

    def log_setting(self, key: str, old: str = "", new: str = ""):
        """记录设置变更"""
        detail = ""
        if old and new:
            detail = f"{old} → {new}"
        elif new:
            detail = f"= {new}"
        self.log(f"设置变更 [{key}]", detail)

    def log_task(self, task_id: str, action: str, detail: str = ""):
        """记录任务相关操作"""
        self.log(f"任务 [{task_id}] {action}", detail)

    def log_task_status_change(self,
                               task_id: str,
                               old_status: str,
                               new_status: str,
                               detail: str = ""):
        """记录任务状态变更"""
        info = f"{old_status} → {new_status}"
        if detail:
            info += f" | {detail}"
        self.log(f"任务 [{task_id}] 状态变更", info)

    def log_task_queue(self, task_id: str, position: int, reason: str = ""):
        """记录任务入队"""
        detail = f"排队位置 #{position}"
        if reason:
            detail += f" — {reason}"
        self.log(f"任务 [{task_id}] 进入队列", detail)

    def log_manual_trigger(self, task_id: str):
        """手动触发任务"""
        self.log_task(task_id, "手动触发 (立即运行)")

    def log_schedule_trigger(self, task_id: str):
        """定时自动触发"""
        self.log_task(task_id, "定时自动触发")

    def log_task_start(self, task_id: str, mode: str = "single"):
        """任务开始执行"""
        self.log_task(task_id, "开始执行", f"模式: {mode}")

    def log_task_pause(self, task_id: str, method: str = "manual"):
        """任务暂停"""
        self.log_task(task_id, "暂停", f"方式: {method}")

    def log_task_resume(self, task_id: str, method: str = "manual"):
        """任务恢复"""
        self.log_task(task_id, "恢复执行", f"方式: {method}")

    def log_task_stop(self, task_id: str, reason: str = "manual"):
        """任务停止"""
        self.log_task(task_id, "停止", f"原因: {reason}")

    def log_task_complete(self, task_id: str, duration: float = 0):
        """任务完成"""
        detail = f"耗时 {duration:.1f}s" if duration > 0 else ""
        self.log_task(task_id, "执行完成", detail)

    def log_task_fail(self, task_id: str, error: str = ""):
        """任务失败"""
        self.log_task(task_id, "执行失败", error[:200] if error else "")

    def log_task_loop_start(self, task_id: str, interval: int = 0):
        """循环模式启动"""
        detail = f"间隔 {interval}s" if interval > 0 else ""
        self.log_task(task_id, "循环模式启动", detail)

    def log_task_loop_stop(self, task_id: str):
        """循环模式停止"""
        self.log_task(task_id, "循环模式停止")

    def log_task_create(self, task_id: str, name: str = ""):
        self.log_task(task_id, "创建任务", name)

    def log_task_delete(self, task_id: str):
        self.log_task(task_id, "删除任务")

    def log_task_edit(self, task_id: str, field: str = ""):
        self.log_task(task_id, "编辑任务", field)

    def log_task_rename(self, task_id: str, old_name: str, new_name: str):
        self.log_task(task_id, "重命名", f"{old_name} → {new_name}")

    # ==================================================================
    # 窗口事件
    # ==================================================================

    def log_window_action(self, action: str, detail: str = ""):
        """记录窗口操作"""
        self.log("窗口操作", f"{action}" + (f" — {detail}" if detail else ""))

    def log_window_maximize(self):
        self.log_window_action("最大化")

    def log_window_restore(self):
        self.log_window_action("还原")

    def log_window_minimize(self):
        self.log_window_action("最小化")

    def log_window_hide(self):
        self.log_window_action("隐藏到托盘")

    def log_window_show(self):
        self.log_window_action("显示窗口")

    def log_window_close(self, reason: str = ""):
        detail = reason if reason else "用户关闭"
        self.log_window_action("关闭", detail)

    def log_window_drag(self):
        self.log_dbg("窗口拖拽中")

    # ==================================================================
    # 侧边栏 / 导航
    # ==================================================================

    def log_sidebar_collapse(self):
        self.log("侧边栏", "折叠")

    def log_sidebar_expand(self):
        self.log("侧边栏", "展开")

    def log_sidebar_mode_change(self, mode: str):
        self.log("侧边栏模式", mode)

    def log_sidebar_select(self, item_type: str, item_id: str):
        self.log("侧边栏选择", f"{item_type}: {item_id}")

    def log_nav_column_click(self, column: str):
        self.log("导航栏点击", column)

    # ==================================================================
    # 主题 / 语言
    # ==================================================================

    def log_theme_change(self, old_theme: str, new_theme: str):
        self.log("主题切换", f"{old_theme} → {new_theme}")

    def log_language_change(self, old_lang: str, new_lang: str):
        self.log("语言切换", f"{old_lang} → {new_lang}")

    # ==================================================================
    # 托盘操作
    # ==================================================================

    def log_tray_action(self, action: str):
        self.log("托盘操作", action)

    def log_tray_double_click(self):
        self.log_tray_action("双击")

    def log_tray_menu_open(self):
        self.log_tray_action("右键菜单打开")

    def log_tray_show_window(self):
        self.log_tray_action("菜单: 打开主窗口")

    def log_tray_show_sticky(self):
        self.log_tray_action("菜单: 打开悬浮窗")

    def log_tray_quit(self):
        self.log_tray_action("菜单: 退出程序")

    # ==================================================================
    # 悬浮窗
    # ==================================================================

    def log_sticky_open(self):
        self.log("悬浮窗", "打开")

    def log_sticky_close(self):
        self.log("悬浮窗", "关闭")

    def log_sticky_show(self):
        self.log_dbg("悬浮窗显示")

    def log_sticky_hide(self):
        self.log_dbg("悬浮窗隐藏")

    # ==================================================================
    # 调试辅助
    # ==================================================================

    def log_verbose(self, msg: str):
        """输出一条 verbose 调试信息"""
        if not self._enabled:
            return
        self._logger.info(f"[System] {msg}")


operation_logger = UserOperationLogger()
