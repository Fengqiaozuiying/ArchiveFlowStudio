# src/models/enums.py
"""
枚举定义 - 所有状态枚举
"""

from enum import Enum


class TaskStatus(Enum):
    """任务运行状态枚举 — 支持单次运行 + 循环倒计时 + 暂停/停止请求"""
    IDLE = "idle"  # 空闲/完成/停止后
    COUNTDOWN = "countdown"  # 循环模式倒计时等待中 (蓝色闪烁点)
    PENDING = "pending"  # 启动后等待线程初始化
    RUNNING = "running"  # 正常运行中 (绿色常亮点, 橘黄暂停图标)
    PAUSING = "pausing"  # 暂停请求已发出, 当前模块完成后暂停 (绿色闪烁点)
    WAITING_RESUME = "wait_resume"  # 已暂停, 等待继续 (蓝色常亮点, 恢复三角图标)
    STOPPING = "stopping"  # 停止请求已发出, 正在强制停止 (红色闪烁点)
    COMPLETED = "completed"  # 单次执行完成 或 循环正常完成 (灰色点)
    FAILED = "failed"  # 异常失败
    INTERRUPTED = "interrupted"  # 被强制中止完成

    def display_name(self) -> str:
        return {
            TaskStatus.IDLE: "就绪",
            TaskStatus.COUNTDOWN: "倒计时中",
            TaskStatus.PENDING: "启动中",
            TaskStatus.RUNNING: "运行中",
            TaskStatus.PAUSING: "暂停中…",
            TaskStatus.WAITING_RESUME: "已暂停",
            TaskStatus.STOPPING: "停止中…",
            TaskStatus.COMPLETED: "已完成",
            TaskStatus.FAILED: "失败",
            TaskStatus.INTERRUPTED: "已中断",
        }.get(self, self.value)

    def sidebar_icon_state(self) -> str:
        """侧边栏图标应显示的状态名 (映射到 tasks/*.svg)"""
        if self in (TaskStatus.RUNNING, TaskStatus.PAUSING):
            return "running"  # 橘黄双竖 = pause 图标
        if self in (TaskStatus.STOPPING, TaskStatus.INTERRUPTED):
            return "interrupted"  # 红色方块
        if self == TaskStatus.FAILED:
            return "failed"
        if self == TaskStatus.COMPLETED:
            return "completed"
        if self == TaskStatus.WAITING_RESUME:
            return "idle"  # 恢复绿色三角
        return "idle"  # IDLE / COUNTDOWN / PENDING → 绿色三角

    def dot_color(self) -> str:
        """状态点颜色"""
        return {
            TaskStatus.IDLE: "#95a5a6",
            TaskStatus.COUNTDOWN: "#3498db",
            TaskStatus.PENDING: "#f39c12",
            TaskStatus.RUNNING: "#27ae60",
            TaskStatus.PAUSING: "#27ae60",
            TaskStatus.WAITING_RESUME: "#3498db",
            TaskStatus.STOPPING: "#e74c3c",
            TaskStatus.COMPLETED: "#95a5a6",
            TaskStatus.FAILED: "#e74c3c",
            TaskStatus.INTERRUPTED: "#95a5a6",
        }.get(self, "#7f8c8d")

    def dot_blink(self) -> str:
        """状态点闪烁模式: 'none' | 'slow' | 'fast'"""
        if self in (TaskStatus.COUNTDOWN, TaskStatus.PAUSING,
                    TaskStatus.STOPPING):
            return "fast"
        return "none"

    def progress_bar_color(self) -> str:
        """进度条 chunk 颜色"""
        return {
            TaskStatus.RUNNING: "#f39c12",
            TaskStatus.PAUSING: "#f39c12",
            TaskStatus.STOPPING: "#f39c12",
            TaskStatus.COMPLETED: "#27ae60",
            TaskStatus.INTERRUPTED: "#95a5a6",
            TaskStatus.FAILED: "#e74c3c",
        }.get(self, "#95a5a6")

    def is_active(self) -> bool:
        """是否占用执行槽位 (有线程在跑或即将跑)"""
        return self in (TaskStatus.PENDING, TaskStatus.RUNNING,
                        TaskStatus.PAUSING, TaskStatus.WAITING_RESUME,
                        TaskStatus.STOPPING)

    def is_finished(self) -> bool:
        """是否已到达终态"""
        return self in (TaskStatus.COMPLETED, TaskStatus.FAILED,
                        TaskStatus.INTERRUPTED)

    def is_idle(self) -> bool:
        """完全空闲 (可以配置/删除)"""
        return self in (TaskStatus.IDLE, TaskStatus.COUNTDOWN)

    def can_start_once(self) -> bool:
        """是否允许触发一次单次执行 (空闲+终态+倒计时+暂停等待)"""
        return self in (TaskStatus.IDLE, TaskStatus.COUNTDOWN,
                        TaskStatus.WAITING_RESUME, TaskStatus.COMPLETED,
                        TaskStatus.FAILED, TaskStatus.INTERRUPTED)

    def can_start_loop(self) -> bool:
        """是否允许开启循环倒计时 (空闲+终态)"""
        return self in (TaskStatus.IDLE, TaskStatus.COMPLETED,
                        TaskStatus.FAILED, TaskStatus.INTERRUPTED)

    def can_pause(self) -> bool:
        """是否允许发出暂停请求"""
        return self in (TaskStatus.RUNNING, )

    def can_resume(self) -> bool:
        """是否允许从暂停恢复"""
        return self in (TaskStatus.WAITING_RESUME, )

    def can_stop(self) -> bool:
        """是否允许发出停止请求"""
        return self in (TaskStatus.PENDING, TaskStatus.RUNNING,
                        TaskStatus.PAUSING, TaskStatus.WAITING_RESUME,
                        TaskStatus.COUNTDOWN, TaskStatus.STOPPING)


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
    ABORTED = "aborted"
    SKIPPED_AFTER_INTERRUPT = "skipped_after_interrupt"

    def display_name(self) -> str:
        return {
            ModuleExecStatus.WAITING: "等待中",
            ModuleExecStatus.RUNNING: "进行中",
            ModuleExecStatus.COMPLETED: "已完成",
            ModuleExecStatus.FAILED: "失败",
            ModuleExecStatus.SKIPPED: "跳过",
            ModuleExecStatus.ABORTED: "执行被中止",
            ModuleExecStatus.SKIPPED_AFTER_INTERRUPT: "中止后跳过",
        }.get(self, self.value)

    def icon(self) -> str:
        return {
            ModuleExecStatus.WAITING: "⏳",
            ModuleExecStatus.RUNNING: "🔄",
            ModuleExecStatus.COMPLETED: "✅",
            ModuleExecStatus.FAILED: "❌",
            ModuleExecStatus.SKIPPED: "⏭️",
            ModuleExecStatus.ABORTED: "🛑",
            ModuleExecStatus.SKIPPED_AFTER_INTERRUPT: "🚫",
        }.get(self, "•")

    def is_finished(self) -> bool:
        return self in [
            ModuleExecStatus.COMPLETED, ModuleExecStatus.FAILED,
            ModuleExecStatus.SKIPPED, ModuleExecStatus.ABORTED,
            ModuleExecStatus.SKIPPED_AFTER_INTERRUPT
        ]


class FolderOverallStatus(Enum):
    """文件夹整体状态（决定整行颜色）"""
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"
    INTERRUPTED = "interrupted"  # 被强制停止 (红色)

    def color(self) -> str:
        return {
            FolderOverallStatus.PENDING: "#cccccc",
            FolderOverallStatus.RUNNING: "#f39c12",
            FolderOverallStatus.DONE: "#27ae60",
            FolderOverallStatus.ERROR: "#e74c3c",
            FolderOverallStatus.INTERRUPTED: "#e74c3c",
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
