# src/utils/user_operation_logger.py
"""
用户操作日志记录器

功能: 记录用户的重要操作 (设置变更、任务操作、触发等) 到主日志文件。
特点: 可通过 settings.debug_mode 动态开启/关闭 —— 设置保存后立即生效, 无需重启。

启用方式二选一:
    1. 启动时: operation_logger.init_from_settings(settings_dict)
    2. 运行中: operation_logger.set_enabled(True/False)

使用示例:
    from src.utils.user_operation_logger import operation_logger

    operation_logger.log("切换主题", "浅色 → 深色")
    operation_logger.log_setting("主题", "dark", "light")
    operation_logger.log_task("my_task", "START", "手动启动")
"""

import logging
from typing import Optional


class UserOperationLogger:
    """
    用户操作日志记录器 (单例)

    默认关闭。所有 log() 调用在 enabled=False 时直接跳过, 零开销。
    输出到主日志系统 (logging.getLogger(__name__)) , 带 [OP] 前缀。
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
        self._logger: logging.Logger = logging.getLogger("UserOperationLogger")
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
            self._logger.info("[OP] ─── 用户操作日志已启用 (Debug 模式 ON) ───")
        else:
            self._logger.info("[OP] ─── 用户操作日志已禁用 (Debug 模式 OFF) ───")

    @property
    def enabled(self) -> bool:
        return self._enabled

    # ------------------------------------------------------------------
    # 通用记录
    # ------------------------------------------------------------------

    def log(self, action: str, detail: str = ""):
        """记录一条操作"""
        if not self._enabled:
            return
        msg = f"[OP] {action}"
        if detail:
            msg += f" — {detail}"
        self._logger.info(msg)

    # ------------------------------------------------------------------
    # 便捷方法
    # ------------------------------------------------------------------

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

    def log_manual_trigger(self, task_id: str):
        """手动触发任务"""
        self.log_task(task_id, "手动触发")

    def log_schedule_trigger(self, task_id: str):
        """定时自动触发"""
        self.log_task(task_id, "定时自动触发")

    def log_task_create(self, task_id: str, name: str = ""):
        self.log_task(task_id, "创建任务", name)

    def log_task_delete(self, task_id: str):
        self.log_task(task_id, "删除任务")

    def log_task_edit(self, task_id: str, field: str = ""):
        self.log_task(task_id, "编辑任务", field)


operation_logger = UserOperationLogger()
