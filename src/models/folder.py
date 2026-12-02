# src/models/folder.py
"""
文件夹数据模型
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any
from datetime import datetime

from PySide6.QtCore import QCoreApplication

from .enums import ModuleExecStatus, FolderOverallStatus


@dataclass
class ModuleStatusInfo:
    """单个模块在某个文件夹上的执行状态"""
    module_name: str
    display_name: str = ""
    status: str = "waiting"
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error_message: str = ""
    duration_seconds: float = 0.0

    @property
    def status_enum(self) -> ModuleExecStatus:
        try:
            return ModuleExecStatus(self.status)
        except ValueError:
            return ModuleExecStatus.WAITING

    @staticmethod
    def _fmt_duration(seconds: float) -> str:
        if seconds <= 0:
            return ""
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        if mins > 0:
            text = QCoreApplication.translate("ModuleStatusInfo",
                                              "，耗时%1min%2s")
            return text.replace("%1", str(mins)).replace("%2", f"{secs:02d}")
        text = QCoreApplication.translate("ModuleStatusInfo", "，耗时%1s")
        return text.replace("%1", str(secs))

    @staticmethod
    def _truncate(text: str, max_len: int = 40) -> str:
        if not text:
            return ""
        return text if len(text) <= max_len else text[:max_len - 3] + "..."

    def display_text(self) -> str:
        s = self.status_enum
        if s == ModuleExecStatus.WAITING:
            return QCoreApplication.translate("ModuleStatusInfo", "等待中")
        if s == ModuleExecStatus.RUNNING:
            return QCoreApplication.translate("ModuleStatusInfo", "进行中")
        if s == ModuleExecStatus.COMPLETED:
            text = QCoreApplication.translate("ModuleStatusInfo", "已完成")
            return f"🌟 {text}{self._fmt_duration(self.duration_seconds)}"
        if s == ModuleExecStatus.FAILED:
            fallback = QCoreApplication.translate("ModuleStatusInfo", "未知原因")
            reason = self._truncate(self.error_message or fallback)
            text = QCoreApplication.translate("ModuleStatusInfo", "执行失败：%1")
            return f"❌ {text.replace('%1', reason)}"
        if s == ModuleExecStatus.SKIPPED:
            fallback = QCoreApplication.translate("ModuleStatusInfo", "前置不满足！")
            reason = self._truncate(self.error_message or fallback)
            text = QCoreApplication.translate("ModuleStatusInfo", "此次跳过：%1")
            return f"➦ {text.replace('%1', reason)}"
        if s == ModuleExecStatus.SKIPPED_ON_FAILURE:
            reason = self._truncate(self.error_message or "")
            if reason:
                text = QCoreApplication.translate("ModuleStatusInfo",
                                                  "前置失败跳过：%1")
                return f"❌︎ {text.replace('%1', reason)}"
            text = QCoreApplication.translate("ModuleStatusInfo", "前置失败跳过")
            return f"❌︎ {text}"
        if s == ModuleExecStatus.ABORTED:
            text = QCoreApplication.translate("ModuleStatusInfo", "执行被中止")
            return f"⭕ {text}{self._fmt_duration(self.duration_seconds)}"
        if s == ModuleExecStatus.SKIPPED_AFTER_INTERRUPT:
            reason = self._truncate(self.error_message or "")
            if reason:
                text = QCoreApplication.translate("ModuleStatusInfo",
                                                  "中止后跳过：%1")
                return f"🟥 {text.replace('%1', reason)}"
            text = QCoreApplication.translate("ModuleStatusInfo", "中止后跳过")
            return f"🟥 {text}"
        return s.display_name()

    def to_dict(self) -> dict:
        return {
            'module_name': self.module_name,
            'display_name': self.display_name,
            'status': self.status,
            'start_time':
            self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'error_message': self.error_message,
            'duration_seconds': self.duration_seconds,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'ModuleStatusInfo':
        return cls(
            module_name=data.get('module_name', ''),
            display_name=data.get('display_name', ''),
            status=data.get('status', 'waiting'),
            start_time=datetime.fromisoformat(data['start_time'])
            if data.get('start_time') else None,
            end_time=datetime.fromisoformat(data['end_time'])
            if data.get('end_time') else None,
            error_message=data.get('error_message', ''),
            duration_seconds=data.get('duration_seconds', 0.0),
        )


_TERMINAL_NORMAL = (ModuleExecStatus.COMPLETED, )
_TERMINAL_SKIP = (ModuleExecStatus.SKIPPED, )
_TERMINAL_FAIL = (ModuleExecStatus.FAILED, )
_TERMINAL_ABORT = (ModuleExecStatus.ABORTED,
                   ModuleExecStatus.SKIPPED_AFTER_INTERRUPT)
_TERMINAL_FAIL_CHAIN = (ModuleExecStatus.SKIPPED_ON_FAILURE, )


@dataclass
class FolderInfo:
    """
    文件夹信息数据类
    """
    index: int
    path: str
    name: str
    modified_time: str

    module_statuses: Dict[str, ModuleStatusInfo] = field(default_factory=dict)

    is_completed: bool = False
    error_message: str = ""

    # 右键菜单"此次跳过"标记 — 仅运行时状态, 不参与持久化
    skip_this_time: bool = False

    def ensure_module(self,
                      module_name: str,
                      display_name: str = "") -> ModuleStatusInfo:
        if module_name not in self.module_statuses:
            self.module_statuses[module_name] = ModuleStatusInfo(
                module_name=module_name,
                display_name=display_name or module_name,
            )
        elif display_name and not self.module_statuses[
                module_name].display_name:
            self.module_statuses[module_name].display_name = display_name
        return self.module_statuses[module_name]

    def set_module_running(self, module_name: str, display_name: str = ""):
        info = self.ensure_module(module_name, display_name)
        info.status = ModuleExecStatus.RUNNING.value
        info.start_time = datetime.now()
        info.end_time = None
        info.error_message = ""
        info.duration_seconds = 0.0

    def set_module_completed(self, module_name: str):
        info = self.ensure_module(module_name)
        info.status = ModuleExecStatus.COMPLETED.value
        info.end_time = datetime.now()
        if info.start_time:
            info.duration_seconds = (info.end_time -
                                     info.start_time).total_seconds()

    def set_module_failed(self, module_name: str, error_message: str = ""):
        info = self.ensure_module(module_name)
        info.status = ModuleExecStatus.FAILED.value
        info.end_time = datetime.now()
        info.error_message = error_message
        if info.start_time:
            info.duration_seconds = (info.end_time -
                                     info.start_time).total_seconds()

    def set_module_skipped(self, module_name: str, reason: str = ""):
        info = self.ensure_module(module_name)
        info.status = ModuleExecStatus.SKIPPED.value
        info.end_time = datetime.now()
        info.error_message = reason

    def set_module_skipped_on_failure(self,
                                      module_name: str,
                                      reason: str = ""):
        info = self.ensure_module(module_name)
        info.status = ModuleExecStatus.SKIPPED_ON_FAILURE.value
        info.end_time = datetime.now()
        info.error_message = reason

    def set_module_aborted(self, module_name: str, reason: str = ""):
        info = self.ensure_module(module_name)
        info.status = ModuleExecStatus.ABORTED.value
        info.end_time = datetime.now()
        info.error_message = reason

    def set_module_skipped_after_interrupt(self,
                                           module_name: str,
                                           reason: str = ""):
        info = self.ensure_module(module_name)
        info.status = ModuleExecStatus.SKIPPED_AFTER_INTERRUPT.value
        info.end_time = datetime.now()
        info.error_message = reason

    @property
    def overall_status(self) -> FolderOverallStatus:
        if not self.module_statuses:
            return FolderOverallStatus.PENDING

        has_running = False
        has_waiting = False
        has_failed = False
        has_aborted = False
        has_skip_on_failure = False
        all_terminal = True

        for info in self.module_statuses.values():
            s = info.status_enum
            if s == ModuleExecStatus.RUNNING:
                has_running = True
                all_terminal = False
            elif s == ModuleExecStatus.WAITING:
                has_waiting = True
                all_terminal = False
            elif s == ModuleExecStatus.FAILED:
                has_failed = True
            elif s in _TERMINAL_ABORT:
                has_aborted = True
            elif s in _TERMINAL_FAIL_CHAIN:
                has_skip_on_failure = True

        if has_aborted:
            return FolderOverallStatus.INTERRUPTED
        if has_failed:
            return FolderOverallStatus.ERROR
        if has_skip_on_failure:
            return FolderOverallStatus.ERROR
        if has_running:
            return FolderOverallStatus.RUNNING
        if all_terminal and not has_waiting:
            return FolderOverallStatus.DONE
        return FolderOverallStatus.PENDING

    @property
    def overall_color(self) -> str:
        return self.overall_status.color()

    def to_dict(self) -> dict:
        return {
            'index': self.index,
            'path': self.path,
            'name': self.name,
            'modified_time': self.modified_time,
            'module_statuses': {
                k: v.to_dict()
                for k, v in self.module_statuses.items()
            },
            'is_completed': self.is_completed,
            'error_message': self.error_message,
            'overall_status': self.overall_status.value,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'FolderInfo':
        module_statuses = {}
        raw_ms = data.get('module_statuses') or {}
        if isinstance(raw_ms, dict):
            for k, v in raw_ms.items():
                if isinstance(v, dict):
                    module_statuses[k] = ModuleStatusInfo.from_dict(v)
                elif isinstance(v, ModuleStatusInfo):
                    module_statuses[k] = v

        return cls(
            index=data.get('index', 0),
            path=data.get('path', ''),
            name=data.get('name', ''),
            modified_time=data.get('modified_time', ''),
            module_statuses=module_statuses,
            is_completed=data.get('is_completed', False),
            error_message=data.get('error_message', ''),
        )

    def get_summary(self) -> str:
        mods = ", ".join(
            f"{v.display_name or k}: {v.status_enum.display_name()}"
            for k, v in self.module_statuses.items())
        return f"[{self.index}] {self.name} | {mods}"


@dataclass
class FolderStats:
    """
    文件夹统计信息
    """
    total: int = 0
    processed: int = 0
    completed: int = 0
    failed: int = 0
    skipped: int = 0

    @property
    def progress_percent(self) -> float:
        if self.total == 0:
            return 0.0
        return (self.processed / self.total) * 100

    @property
    def remaining(self) -> int:
        return self.total - self.processed

    def update(self, folder: FolderInfo):
        self.processed += 1
        overall = folder.overall_status
        if overall == FolderOverallStatus.DONE:
            self.completed += 1
        elif overall in (FolderOverallStatus.ERROR,
                         FolderOverallStatus.INTERRUPTED):
            self.failed += 1

    def to_dict(self) -> dict:
        return {
            'total': self.total,
            'processed': self.processed,
            'completed': self.completed,
            'failed': self.failed,
            'skipped': self.skipped,
            'progress': self.progress_percent,
            'remaining': self.remaining
        }
