# src/models/enums.py
"""
枚举定义 - 所有状态枚举
"""

from enum import Enum


class TaskStatus(Enum):
    """任务状态枚举"""
    IDLE = "idle"  # 已配置，等待启动
    PENDING = "pending"  # 等待中 (已启动)
    RUNNING = "running"  # 运行中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"  # 失败
    INTERRUPTED = "interrupted"  # 已中断
    PAUSED = "paused"  # 已暂停

    def display_name(self) -> str:
        """获取显示名称"""
        return {
            TaskStatus.IDLE: "就绪",
            TaskStatus.PENDING: "等待中",
            TaskStatus.RUNNING: "运行中",
            TaskStatus.COMPLETED: "已完成",
            TaskStatus.FAILED: "失败",
            TaskStatus.INTERRUPTED: "已中断",
            TaskStatus.PAUSED: "已暂停"
        }.get(self, self.value)

    def icon(self) -> str:
        """获取状态图标"""
        return {
            TaskStatus.IDLE: "⏸️",
            TaskStatus.PENDING: "⏳",
            TaskStatus.RUNNING: "▶️",
            TaskStatus.COMPLETED: "✅",
            TaskStatus.FAILED: "❌",
            TaskStatus.INTERRUPTED: "⏸️",
            TaskStatus.PAUSED: "⏸️"
        }.get(self, "📋")

    def color(self) -> str:
        """获取状态颜色"""
        return {
            TaskStatus.IDLE: "#95a5a6",
            TaskStatus.PENDING: "#95a5a6",
            TaskStatus.RUNNING: "#f39c12",
            TaskStatus.COMPLETED: "#27ae60",
            TaskStatus.FAILED: "#e74c3c",
            TaskStatus.INTERRUPTED: "#e67e22",
            TaskStatus.PAUSED: "#3498db"
        }.get(self, "#7f8c8d")

    def is_active(self) -> bool:
        """是否活动状态"""
        return self in [
            TaskStatus.PENDING, TaskStatus.RUNNING, TaskStatus.PAUSED
        ]

    def is_finished(self) -> bool:
        """是否已结束"""
        return self in [
            TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.INTERRUPTED
        ]

    def is_idle(self) -> bool:
        """是否就绪状态"""
        return self == TaskStatus.IDLE

    def can_start(self) -> bool:
        """是否可以启动"""
        return self in [TaskStatus.IDLE, TaskStatus.PENDING, TaskStatus.PAUSED]

    def can_stop(self) -> bool:
        """是否可以停止"""
        return self in [
            TaskStatus.RUNNING, TaskStatus.PENDING, TaskStatus.PAUSED
        ]


class FolderStatus(Enum):
    """文件夹状态枚举"""
    WAITING = "waiting"  # 等待中
    PROCESSING = "processing"  # 处理中
    COMPLETED = "completed"  # 已完成
    ERROR = "error"  # 错误
    SKIPPED = "skipped"  # 跳过

    def display_name(self) -> str:
        """获取显示名称"""
        return {
            FolderStatus.WAITING: "等待中",
            FolderStatus.PROCESSING: "处理中",
            FolderStatus.COMPLETED: "✓ 已完成",
            FolderStatus.ERROR: "✗ 错误",
            FolderStatus.SKIPPED: "跳过"
        }.get(self, self.value)

    def icon(self) -> str:
        """获取状态图标"""
        return {
            FolderStatus.WAITING: "⏳",
            FolderStatus.PROCESSING: "🔄",
            FolderStatus.COMPLETED: "✅",
            FolderStatus.ERROR: "❌",
            FolderStatus.SKIPPED: "⏭️"
        }.get(self, "•")


class ArchiveStatus(Enum):
    """压缩状态枚举"""
    WAITING = "waiting"  # 等待中
    COMPRESSING = "compressing"  # 压缩中
    COMPLETED = "completed"  # 已完成
    ERROR = "error"  # 错误
    SKIPPED = "skipped"  # 跳过

    def display_name(self) -> str:
        """获取显示名称"""
        return {
            ArchiveStatus.WAITING: "等待中",
            ArchiveStatus.COMPRESSING: "压缩中",
            ArchiveStatus.COMPLETED: "✓ 已完成",
            ArchiveStatus.ERROR: "✗ 错误",
            ArchiveStatus.SKIPPED: "跳过"
        }.get(self, self.value)


class ModuleExecStatus(Enum):
    """模块执行状态枚举"""
    WAITING = "waiting"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"

    def display_name(self) -> str:
        return {
            ModuleExecStatus.WAITING: "等待中",
            ModuleExecStatus.RUNNING: "进行中",
            ModuleExecStatus.COMPLETED: "已完成",
            ModuleExecStatus.FAILED: "失败",
            ModuleExecStatus.SKIPPED: "跳过",
        }.get(self, self.value)

    def icon(self) -> str:
        return {
            ModuleExecStatus.WAITING: "⏳",
            ModuleExecStatus.RUNNING: "🔄",
            ModuleExecStatus.COMPLETED: "✅",
            ModuleExecStatus.FAILED: "❌",
            ModuleExecStatus.SKIPPED: "⏭️",
        }.get(self, "•")

    def is_finished(self) -> bool:
        return self in [
            ModuleExecStatus.COMPLETED, ModuleExecStatus.FAILED,
            ModuleExecStatus.SKIPPED
        ]


class FolderOverallStatus(Enum):
    """文件夹整体状态（决定整行颜色）"""
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"

    def color(self) -> str:
        return {
            FolderOverallStatus.PENDING: "#cccccc",
            FolderOverallStatus.RUNNING: "#f39c12",
            FolderOverallStatus.DONE: "#27ae60",
            FolderOverallStatus.ERROR: "#e74c3c",
        }.get(self, "#cccccc")


class TaskMode(Enum):
    """任务模式枚举"""
    ONCE = "once"  # 单次执行
    SCHEDULED = "scheduled"  # 定时执行

    def display_name(self) -> str:
        """获取显示名称"""
        return {
            TaskMode.ONCE: "单次 (Once)",
            TaskMode.SCHEDULED: "定时 (Scheduled)"
        }.get(self, self.value)
