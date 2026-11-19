"""单个模块的累计统计数据模型。"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ModuleStatistics:
    """单个模块的累计统计数据。"""

    module_name: str
    display_name: str = ""
    success_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    aborted_count: int = 0
    run_count: int = 0
    last_run_time: Optional[str] = None

    @property
    def total_processed(self) -> int:
        return (self.success_count + self.failed_count + self.skipped_count +
                self.aborted_count)

    def to_dict(self) -> dict:
        return {
            "module_name": self.module_name,
            "display_name": self.display_name,
            "success_count": self.success_count,
            "failed_count": self.failed_count,
            "skipped_count": self.skipped_count,
            "aborted_count": self.aborted_count,
            "run_count": self.run_count,
            "last_run_time": self.last_run_time,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ModuleStatistics":
        return cls(
            module_name=data.get("module_name", ""),
            display_name=data.get("display_name", ""),
            success_count=data.get("success_count", 0),
            failed_count=data.get("failed_count", 0),
            skipped_count=data.get("skipped_count", 0),
            aborted_count=data.get("aborted_count", 0),
            run_count=data.get("run_count", 0),
            last_run_time=data.get("last_run_time"),
        )
